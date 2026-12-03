//! Photos contributed through the public demo (`serve --demo
//! --contributions <DIR>`), for training.
//!
//! Nothing here runs unless the server was started with a contributions
//! directory and the request carried the consent the page shows
//! ([`CONSENT_VERSION`]). What is kept, for each contributed photo:
//!
//! - a crop of its pixels at native resolution, at most [`KEEP_SIDE`] pixels
//!   a side, re-encoded as PNG: no metadata of the original file survives,
//!   and the detector's evidence does (it reads native-resolution crops; a
//!   downscaled copy would destroy what it learns from);
//! - a record: the UTC day, the consent version, the size and format of the
//!   original, the detector's result, and a hash of the deletion key;
//! - what the contributor later says the picture is, in a file of its own.
//!
//! Nothing about the caller is kept: no address and no file name, and the
//! record names the day, not the time. A contributor deletes a contribution with the key the response
//! gave them; the server deletes every contribution [`RETENTION_DAYS`]
//! after its day. The website, the privacy notice and
//! `docs/CONTRIBUTIONS.md` state these constants; tests check they agree.

use crate::{demo, image_io};
use anyhow::{bail, ensure, Context, Result};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::path::{Path, PathBuf};
use subtle::ConstantTimeEq;

/// The version of the consent text on the page. A request contributes only
/// when it sends this exact value; change it whenever the text in
/// `site/index.html` (`#consent-text`) changes what a visitor agrees to.
pub const CONSENT_VERSION: &str = "2026-12-02";

/// The longest side of the kept crop, in pixels of the original.
pub const KEEP_SIDE: u32 = 768;

/// Days a contribution is kept, counted from its UTC day: 24 months.
pub const RETENTION_DAYS: u64 = 730;

/// The generators a contributor can name, by key. The page lists the same
/// keys (`the_page_offers_the_generators_the_server_accepts`). `other`
/// takes a short name typed by the contributor; `unknown` is "I don't know".
pub const GENERATORS: &[&str] = &[
    "midjourney",
    "openai",
    "google",
    "flux",
    "stable-diffusion",
    "firefly",
    "grok",
    "meta",
    "ideogram",
    "leonardo",
    "seedream",
    "recraft",
    "other",
    "unknown",
];

/// What the contributor says the picture is.
pub const LABELS: &[&str] = &["ai", "real", "edited", "unsure"];

/// How the contributor knows: they made or took it, its source says so, or
/// it is their guess. Only the first two are ground truth for training.
pub const BASES: &[&str] = &["own", "source", "guess"];

/// The longest generator name a contributor may type.
const MAX_NAME: usize = 60;

const DAY: u64 = 86_400;

/// A contributed photo, cut down and re-encoded, not yet stored.
pub struct Prepared {
    png: Vec<u8>,
    source: Value,
    crop: Value,
}

/// The centred crop of a `w` by `h` photo: at most [`KEEP_SIDE`] a side,
/// its corner on a multiple of 16 so that a JPEG's block grid stays where
/// it was. `(x, y, w, h)`.
pub fn crop_of(w: u32, h: u32) -> (u32, u32, u32, u32) {
    let side = |full: u32| {
        let keep = full.min(KEEP_SIDE);
        ((full - keep) / 2 / 16 * 16, keep)
    };
    let ((x, cw), (y, ch)) = (side(w), side(h));
    (x, y, cw, ch)
}

/// Decode a photo and cut its training crop. The pixels are those of the
/// file as stored: no rotation, no resizing, no colour conversion beyond
/// 8-bit RGB, exactly what the detector scores.
pub fn prepare(bytes: &[u8], decode: impl FnOnce(&[u8]) -> Result<image_io::Rgb>) -> Result<Prepared> {
    let format = match image::guess_format(bytes) {
        Ok(image::ImageFormat::Jpeg) => "jpeg",
        Ok(image::ImageFormat::Png) => "png",
        Ok(image::ImageFormat::WebP) => "webp",
        _ => bail!("not a JPEG, PNG or WebP photo"),
    };
    let quality = crate::jpeg_quality::quality_of_bytes(bytes);
    let image = decode(bytes)?;
    let (x, y, w, h) = crop_of(image.w, image.h);
    let row = image.w as usize * 3;
    let mut pixels = Vec::with_capacity(w as usize * h as usize * 3);
    for line in y..y + h {
        let start = line as usize * row + x as usize * 3;
        pixels.extend_from_slice(&image.data[start..start + w as usize * 3]);
    }
    let mut png = Vec::new();
    {
        use image::codecs::png::{CompressionType, FilterType, PngEncoder};
        use image::ImageEncoder;
        PngEncoder::new_with_quality(&mut png, CompressionType::Default, FilterType::Adaptive)
            .write_image(&pixels, w, h, image::ExtendedColorType::Rgb8)
            .context("encoding the crop")?;
    }
    Ok(Prepared {
        png,
        source: json!({"format": format, "width": image.w, "height": image.h, "jpeg_quality": quality}),
        crop: json!({"x": x, "y": y, "width": w, "height": h}),
    })
}

/// What a contributor gets back: the contribution's id, the key that
/// deletes it or attaches feedback, and the last day it is kept (the server
/// deletes it after that day).
#[derive(Debug)]
pub struct Receipt {
    pub id: String,
    pub token: String,
    pub expires: String,
}

/// What the contributor says about a contributed photo.
#[derive(Debug, PartialEq, Eq)]
pub struct Feedback {
    pub label: String,
    pub basis: Option<String>,
    pub generator: Option<String>,
    pub generator_name: Option<String>,
}

impl Feedback {
    /// From the request's JSON: every value from a fixed list, except the
    /// name of an `other` generator, which is short and plain.
    pub fn parse(body: &Value) -> std::result::Result<Self, &'static str> {
        let text = |key: &str| match &body[key] {
            Value::Null => Ok(None),
            Value::String(s) => Ok(Some(s.as_str())),
            _ => Err("feedback fields are strings"),
        };
        let one_of = |key: &str, allowed: &[&str], error: &'static str| match text(key)? {
            Some(v) if allowed.contains(&v) => Ok(Some(v.to_owned())),
            Some(_) => Err(error),
            None => Ok(None),
        };
        let label = one_of("label", LABELS, "label must be ai, real, edited or unsure")?
            .ok_or("feedback needs a label")?;
        let basis = one_of("basis", BASES, "basis must be own, source or guess")?;
        let generated = matches!(label.as_str(), "ai" | "edited");
        let generator = one_of("generator", GENERATORS, "unknown generator")?.filter(|_| generated);
        let generator_name = match text("generator_name")?.map(str::trim) {
            Some(name) if generator.as_deref() == Some("other") && !name.is_empty() => {
                let plain = name.len() <= MAX_NAME
                    && name.chars().all(|c| c.is_ascii_alphanumeric() || matches!(c, ' ' | '.' | '-' | '_' | '+'));
                if !plain {
                    return Err("a generator name is at most 60 letters, digits, spaces and . - _ +");
                }
                Some(name.to_owned())
            }
            _ => None,
        };
        Ok(Self { label, basis, generator, generator_name })
    }

    fn json(&self) -> Value {
        json!({
            "version": 1,
            "label": self.label,
            "basis": self.basis,
            "generator": self.generator,
            "generator_name": self.generator_name,
        })
    }
}

/// Why a request about a stored contribution failed.
#[derive(Debug)]
pub enum Refused {
    /// No such contribution, or not its key: one answer for both, so that
    /// a guess learns nothing.
    NotFound,
    Failed(anyhow::Error),
}

/// The contributions directory. On Cloud Run it is a Cloud Storage bucket
/// mounted as a volume: every file is written once, whole.
pub struct Store {
    dir: PathBuf,
}

impl Store {
    /// Open the directory, creating it, and check it can be written: a
    /// server that promises to store contributions must be able to.
    pub fn open(dir: &Path) -> Result<Self> {
        std::fs::create_dir_all(dir).with_context(|| format!("creating {}", dir.display()))?;
        let probe = dir.join(".tintype-write-check");
        std::fs::write(&probe, b"").with_context(|| format!("{} is not writable", dir.display()))?;
        let _ = std::fs::remove_file(&probe);
        Ok(Self { dir: dir.to_owned() })
    }

    /// Store a prepared photo with the detector's result (the row the
    /// caller received). The record names the day only.
    pub fn save(&self, prepared: Prepared, result: &Value, now: u64) -> Result<Receipt> {
        let day = day_of(now);
        let id = format!("{}-{}", day.replace('-', ""), random_hex()?);
        let token = random_hex()?;
        let stem = self.stem(&id).expect("an id made here is valid");
        std::fs::create_dir_all(stem.parent().expect("a day directory"))?;
        let mut kept = serde_json::Map::new();
        for key in ["score", "verdict", "logit", "threshold_logit", "views", "second_opinion"] {
            if let Some(value) = result.get(key) {
                kept.insert(key.to_owned(), value.clone());
            }
        }
        let record = json!({
            "version": 1,
            "id": id,
            "day": day,
            "consent": CONSENT_VERSION,
            "token_sha256": hex(&Sha256::digest(token.as_bytes())),
            "tintype": env!("CARGO_PKG_VERSION"),
            "source": prepared.source,
            "crop": prepared.crop,
            "result": kept,
        });
        // The record last: a contribution exists once its record does.
        std::fs::write(stem.with_extension("png"), &prepared.png)?;
        if let Err(error) = std::fs::write(stem.with_extension("json"), serde_json::to_vec_pretty(&record)?) {
            let _ = std::fs::remove_file(stem.with_extension("png"));
            return Err(error.into());
        }
        Ok(Receipt { id, token, expires: day_of(now + RETENTION_DAYS * DAY) })
    }

    /// Attach, or replace, what the contributor says the photo is.
    pub fn feedback(&self, id: &str, token: &str, feedback: &Feedback) -> std::result::Result<(), Refused> {
        let stem = self.authorized(id, token)?;
        std::fs::write(stem.with_extension("feedback.json"), feedback.json().to_string())
            .map_err(|e| Refused::Failed(e.into()))
    }

    /// Delete a contribution: its crop, its record and its feedback.
    pub fn delete(&self, id: &str, token: &str) -> std::result::Result<(), Refused> {
        let stem = self.authorized(id, token)?;
        // The record last, so a failure part-way can be tried again.
        for extension in ["png", "feedback.json", "json"] {
            match std::fs::remove_file(stem.with_extension(extension)) {
                Ok(()) => {}
                Err(e) if e.kind() == std::io::ErrorKind::NotFound => {}
                Err(e) => return Err(Refused::Failed(e.into())),
            }
        }
        Ok(())
    }

    /// Delete every contribution whose day is more than [`RETENTION_DAYS`]
    /// ago. Returns how many day directories went. The server runs this at
    /// start and every few hours; a lifecycle rule on the bucket is the
    /// backstop (docs/CONTRIBUTIONS.md).
    pub fn prune(&self, now: u64) -> Result<usize> {
        let cutoff = day_of(now.saturating_sub(RETENTION_DAYS * DAY)).replace('-', "/");
        let numbered = |dir: &Path, digits: usize| -> Vec<(String, PathBuf)> {
            let Ok(entries) = std::fs::read_dir(dir) else { return Vec::new() };
            entries
                .flatten()
                .filter_map(|e| {
                    let name = e.file_name().into_string().ok()?;
                    (name.len() == digits && name.bytes().all(|b| b.is_ascii_digit()) && e.path().is_dir())
                        .then(|| (name, e.path()))
                })
                .collect()
        };
        let mut removed = 0;
        for (year, year_dir) in numbered(&self.dir, 4) {
            for (month, month_dir) in numbered(&year_dir, 2) {
                for (day, day_dir) in numbered(&month_dir, 2) {
                    if format!("{year}/{month}/{day}") < cutoff {
                        std::fs::remove_dir_all(&day_dir).with_context(|| format!("removing {}", day_dir.display()))?;
                        removed += 1;
                    }
                }
                let _ = std::fs::remove_dir(&month_dir); // only if empty
            }
            let _ = std::fs::remove_dir(&year_dir);
        }
        Ok(removed)
    }

    /// `<dir>/YYYY/MM/DD/<id>` for a well-formed id, and nothing else: an
    /// id is `YYYYMMDD-` and 32 lowercase hex digits, so it names no other
    /// path.
    fn stem(&self, id: &str) -> Option<PathBuf> {
        let (date, random) = id.split_once('-')?;
        let valid = date.len() == 8
            && date.bytes().all(|b| b.is_ascii_digit())
            && random.len() == 32
            && random.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'));
        valid.then(|| self.dir.join(&date[..4]).join(&date[4..6]).join(&date[6..]).join(id))
    }

    /// The contribution's path, if `token` is its key.
    fn authorized(&self, id: &str, token: &str) -> std::result::Result<PathBuf, Refused> {
        let stem = self.stem(id).ok_or(Refused::NotFound)?;
        let record = match std::fs::read(stem.with_extension("json")) {
            Ok(bytes) => bytes,
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => return Err(Refused::NotFound),
            Err(e) => return Err(Refused::Failed(e.into())),
        };
        let record: Value = serde_json::from_slice(&record).map_err(|e| Refused::Failed(e.into()))?;
        let expected = record["token_sha256"].as_str().unwrap_or("");
        let given = hex(&Sha256::digest(token.as_bytes()));
        if bool::from(expected.as_bytes().ct_eq(given.as_bytes())) {
            Ok(stem)
        } else {
            Err(Refused::NotFound)
        }
    }
}

/// `YYYY-MM-DD` in UTC.
pub fn day_of(unix: u64) -> String {
    demo::timestamp(unix)[..10].to_owned()
}

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

/// 128 bits from the operating system, as 32 hex digits.
fn random_hex() -> Result<String> {
    let mut bytes = [0u8; 16];
    getrandom::fill(&mut bytes).map_err(|e| anyhow::anyhow!("no random numbers from the system: {e}"))?;
    ensure!(bytes != [0u8; 16], "the system returned no randomness");
    Ok(hex(&bytes))
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Cursor;

    const NOON: u64 = 1_796_212_800; // 2026-12-02T12:00:00Z

    fn decode(bytes: &[u8]) -> Result<image_io::Rgb> {
        let image = image::load_from_memory(bytes)?.into_rgb8();
        Ok(image_io::Rgb { w: image.width(), h: image.height(), data: image.into_raw() })
    }

    /// A photo whose every pixel says where it is.
    fn photo(w: u32, h: u32, format: image::ImageFormat) -> Vec<u8> {
        let mut bytes = Vec::new();
        image::RgbImage::from_fn(w, h, |x, y| image::Rgb([(x % 256) as u8, (y % 256) as u8, ((x / 256) * 16 + y / 256) as u8]))
            .write_to(&mut Cursor::new(&mut bytes), format)
            .unwrap();
        bytes
    }

    fn row() -> Value {
        json!({"name": "photo.png", "kind": "image", "score": 0.91, "verdict": "ai-generated", "views": 5, "logit": 2.3, "threshold_logit": 0.0, "second_opinion": true, "jpeg_quality": null})
    }

    #[test]
    fn the_crop_is_centred_native_resolution_and_on_the_jpeg_grid() {
        assert_eq!(crop_of(640, 480), (0, 0, 640, 480), "a small photo is kept whole");
        assert_eq!(crop_of(768, 768), (0, 0, 768, 768));
        // 4032 by 3024: (4032 - 768) / 2 = 1632 and (3024 - 768) / 2 = 1128, both down to a multiple of 16.
        assert_eq!(crop_of(4032, 3024), (1632, 1120, 768, 768));
        assert_eq!(crop_of(1000, 500), (112, 0, 768, 500));
        let (x, y, ..) = crop_of(5001, 3333);
        assert_eq!((x % 16, y % 16), (0, 0));

        let prepared = prepare(&photo(1000, 900, image::ImageFormat::Png), decode).unwrap();
        assert_eq!(prepared.source, json!({"format": "png", "width": 1000, "height": 900, "jpeg_quality": null}));
        assert_eq!(prepared.crop, json!({"x": 112, "y": 64, "width": 768, "height": 768}));
        let kept = image::load_from_memory(&prepared.png).unwrap().into_rgb8();
        assert_eq!(kept.dimensions(), (768, 768));
        // The pixels are the original's, unscaled: each still says where it was.
        for (cx, cy) in [(0u32, 0u32), (767, 767), (300, 5)] {
            let (x, y) = (cx + 112, cy + 64);
            assert_eq!(kept.get_pixel(cx, cy).0, [(x % 256) as u8, (y % 256) as u8, ((x / 256) * 16 + y / 256) as u8]);
        }
    }

    #[test]
    fn nothing_of_the_original_file_but_its_pixels_is_kept() {
        // A JPEG with an EXIF block naming a camera and a comment naming a person.
        let plain = photo(320, 240, image::ImageFormat::Jpeg);
        let mut jpeg = plain[..2].to_vec();
        let exif = b"Exif\0\0CAMERA-SERIAL-12345 GPS 52.52,13.40";
        jpeg.extend_from_slice(&[0xFF, 0xE1]);
        jpeg.extend_from_slice(&((exif.len() + 2) as u16).to_be_bytes());
        jpeg.extend_from_slice(exif);
        let comment = b"taken by Jane Example";
        jpeg.extend_from_slice(&[0xFF, 0xFE]);
        jpeg.extend_from_slice(&((comment.len() + 2) as u16).to_be_bytes());
        jpeg.extend_from_slice(comment);
        jpeg.extend_from_slice(&plain[2..]);
        let prepared = prepare(&jpeg, decode).unwrap();
        assert_eq!(prepared.source["format"], "jpeg");
        assert!(prepared.source["jpeg_quality"].is_number());
        let has = |needle: &[u8]| prepared.png.windows(needle.len()).any(|w| w == needle);
        assert!(!has(b"CAMERA-SERIAL") && !has(b"Jane") && !has(b"Exif") && !has(b"GPS"));
        // Only the chunks a plain image needs.
        let mut at = 8;
        let mut chunks = Vec::new();
        while at + 8 <= prepared.png.len() {
            let length = u32::from_be_bytes(prepared.png[at..at + 4].try_into().unwrap()) as usize;
            chunks.push(String::from_utf8_lossy(&prepared.png[at + 4..at + 8]).into_owned());
            at += 12 + length;
        }
        assert!(chunks.iter().all(|c| matches!(c.as_str(), "IHDR" | "IDAT" | "IEND")), "{chunks:?}");
        assert!(prepare(b"GIF89a....", decode).is_err());
    }

    #[test]
    fn a_contribution_is_stored_by_day_labelled_and_deleted_with_its_key() {
        let dir = tempfile::tempdir().unwrap();
        let store = Store::open(dir.path()).unwrap();
        let prepared = prepare(&photo(64, 48, image::ImageFormat::Png), decode).unwrap();
        let receipt = store.save(prepared, &row(), NOON + 3_723).unwrap();
        assert!(receipt.id.starts_with("20261202-") && receipt.id.len() == 41, "{}", receipt.id);
        assert_eq!(receipt.token.len(), 32);
        assert_eq!(receipt.expires, "2028-12-01");
        let stem = dir.path().join("2026/12/02").join(&receipt.id);
        let text = std::fs::read_to_string(stem.with_extension("json")).unwrap();
        let record: Value = serde_json::from_str(&text).unwrap();
        let mut keys: Vec<_> = record.as_object().unwrap().keys().map(String::as_str).collect();
        keys.sort_unstable();
        // Exactly these: the day, never the time; a hash of the key, never the key.
        assert_eq!(keys, ["consent", "crop", "day", "id", "result", "source", "tintype", "token_sha256", "version"]);
        assert_eq!(record["day"], "2026-12-02");
        assert_eq!(record["consent"], CONSENT_VERSION);
        assert_eq!(record["result"], json!({"score": 0.91, "verdict": "ai-generated", "views": 5, "logit": 2.3, "threshold_logit": 0.0, "second_opinion": true}));
        assert!(!text.contains(&receipt.token) && !text.contains("photo.png"));
        assert!(image::load_from_memory(&std::fs::read(stem.with_extension("png")).unwrap()).is_ok());

        // Feedback needs the key, and one answer covers "no such id" and "wrong key".
        let said = Feedback::parse(&json!({"label": "ai", "basis": "own", "generator": "midjourney"})).unwrap();
        let wrong = "0".repeat(32);
        assert!(matches!(store.feedback(&receipt.id, &wrong, &said), Err(Refused::NotFound)));
        assert!(matches!(store.feedback("20261202-00000000000000000000000000000000", &receipt.token, &said), Err(Refused::NotFound)));
        for id in ["", "../../etc/passwd", "20261202-../../../../../etc/x", "2026120-0123456789abcdef0123456789abcdef", "20261202-0123456789ABCDEF0123456789abcdef"] {
            assert!(matches!(store.feedback(id, &receipt.token, &said), Err(Refused::NotFound)), "{id}");
        }
        assert!(!stem.with_extension("feedback.json").exists());
        store.feedback(&receipt.id, &receipt.token, &said).unwrap();
        let feedback: Value = serde_json::from_slice(&std::fs::read(stem.with_extension("feedback.json")).unwrap()).unwrap();
        assert_eq!(feedback, json!({"version": 1, "label": "ai", "basis": "own", "generator": "midjourney", "generator_name": null}));
        // A second answer replaces the first; the record is not rewritten.
        store.feedback(&receipt.id, &receipt.token, &Feedback::parse(&json!({"label": "real"})).unwrap()).unwrap();
        assert_eq!(std::fs::read_to_string(stem.with_extension("json")).unwrap(), text);

        assert!(matches!(store.delete(&receipt.id, &wrong), Err(Refused::NotFound)));
        assert!(stem.with_extension("png").exists());
        store.delete(&receipt.id, &receipt.token).unwrap();
        for extension in ["png", "json", "feedback.json"] {
            assert!(!stem.with_extension(extension).exists(), "{extension}");
        }
        assert!(matches!(store.delete(&receipt.id, &receipt.token), Err(Refused::NotFound)), "gone is gone");
    }

    #[test]
    fn contributions_are_deleted_after_the_retention_period() {
        let dir = tempfile::tempdir().unwrap();
        let store = Store::open(dir.path()).unwrap();
        let save = |at: u64| store.save(prepare(&photo(32, 32, image::ImageFormat::Png), decode).unwrap(), &row(), at).unwrap();
        let old = save(NOON);
        let newer = save(NOON + DAY);
        // The last day the first is kept: 730 days after its own.
        assert_eq!(store.prune(NOON + RETENTION_DAYS * DAY).unwrap(), 0);
        assert!(dir.path().join("2026/12/02").exists());
        assert_eq!(store.prune(NOON + (RETENTION_DAYS + 1) * DAY).unwrap(), 1);
        assert!(!dir.path().join("2026/12/02").exists());
        assert!(matches!(store.delete(&old.id, &old.token), Err(Refused::NotFound)));
        assert!(dir.path().join("2026/12/03").join(format!("{}.png", newer.id)).exists());
        assert_eq!(old.expires, day_of(NOON + RETENTION_DAYS * DAY));
        // Empty months and years go with their last day; other files are left alone.
        std::fs::write(dir.path().join("README"), b"").unwrap();
        assert_eq!(store.prune(NOON + (RETENTION_DAYS + 3) * DAY).unwrap(), 1);
        assert!(!dir.path().join("2026").exists());
        assert!(dir.path().join("README").exists());
    }

    #[test]
    fn feedback_takes_listed_values_and_a_plain_generator_name() {
        let parse = |v: Value| Feedback::parse(&v);
        assert_eq!(
            parse(json!({"label": "edited", "basis": "source", "generator": "other", "generator_name": "  Krea 1.5 "})).unwrap(),
            Feedback { label: "edited".into(), basis: Some("source".into()), generator: Some("other".into()), generator_name: Some("Krea 1.5".into()) }
        );
        // A real photo has no generator; a name without "other" is dropped.
        let real = parse(json!({"label": "real", "generator": "midjourney", "generator_name": "x"})).unwrap();
        assert_eq!((real.generator, real.generator_name), (None, None));
        assert_eq!(parse(json!({"label": "ai", "generator": "flux", "generator_name": "x"})).unwrap().generator_name, None);
        for bad in [
            json!({}),
            json!({"label": "fake"}),
            json!({"label": 1}),
            json!({"label": "ai", "basis": "trust me"}),
            json!({"label": "ai", "generator": "skynet"}),
            json!({"label": "ai", "generator": "other", "generator_name": "x".repeat(61)}),
            json!({"label": "ai", "generator": "other", "generator_name": "jane@example.org"}),
            json!({"label": "ai", "generator": "other", "generator_name": "<script>"}),
        ] {
            assert!(parse(bad.clone()).is_err(), "{bad}");
        }
        for (list, name) in [(GENERATORS, "generators"), (LABELS, "labels"), (BASES, "bases")] {
            assert!(list.iter().all(|k| !k.is_empty() && k.bytes().all(|b| b.is_ascii_lowercase() || b == b'-')), "{name}");
        }
    }

    #[test]
    fn the_page_offers_the_generators_the_server_accepts() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR"));
        let page = std::fs::read_to_string(root.join("site/index.html")).unwrap();
        let select = page.split("id=\"feedback-generator\"").nth(1).expect("the generator list").split("</select>").next().unwrap();
        let offered: Vec<&str> = select.split("value=\"").skip(1).map(|o| o.split('"').next().unwrap()).filter(|v| !v.is_empty()).collect();
        assert_eq!(offered, GENERATORS, "site/index.html #feedback-generator");
        for (name, list) in [("label", LABELS), ("basis", BASES)] {
            let offered: Vec<&str> = page.split(&format!("name=\"{name}\" value=\"")).skip(1).map(|o| o.split('"').next().unwrap()).collect();
            assert_eq!(offered, list, "site/index.html {name} choices");
        }
    }

    #[test]
    fn the_pages_state_what_is_kept_and_for_how_long() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR"));
        let months = format!("{} months", RETENTION_DAYS * 12 / 365);
        let side = format!("{KEEP_SIDE} pixels");
        for page in ["site/index.html", "site/privacy.html", "docs/CONTRIBUTIONS.md", "docs/API.md"] {
            let text = std::fs::read_to_string(root.join(page)).unwrap();
            let text = text.split_whitespace().collect::<Vec<_>>().join(" ");
            assert!(text.contains(&months), "{page} must say \"{months}\"");
            assert!(text.contains(&side), "{page} must say \"{side}\"");
        }
        // The page sends the consent version the server expects.
        let page = std::fs::read_to_string(root.join("site/index.html")).unwrap();
        assert!(page.contains(&format!("data-consent=\"{CONSENT_VERSION}\"")), "site/index.html must carry data-consent=\"{CONSENT_VERSION}\"");
    }
}
