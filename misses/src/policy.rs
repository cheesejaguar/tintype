//! What a report may say and how it is counted. No network and no storage.

use std::net::{IpAddr, Ipv4Addr, Ipv6Addr};

use hmac::{Hmac, KeyInit, Mac};
use serde::de::{Deserialize, Deserializer, Error, MapAccess, Visitor};
use serde_json::{Map, Value};
use sha2::{Digest, Sha256};

use crate::store::{increment, nested, Document};

/// The photo terms in force. Clients compare it before offering an upload.
pub const CONSENT: &str = "2026-12-12";
pub const MAX_BYTES: u32 = 10_000_000;
pub const MAX_PIXELS: u32 = 50_000_000;
/// The largest JSON body.
pub const BODY_LIMIT: usize = 2048;
/// Reports a day from one network, and from everyone.
pub const NETWORK_LIMIT: i64 = 30;
pub const DAILY_LIMIT: i64 = 2000;
pub const DAY: u64 = 86_400;

/// Detector versions whose reports count. Add a release here before its
/// clients ship, and keep the versions people still have installed.
const MODELS: &[&str] = &["0.6.0", "0.6.1"];
const GENERATORS: &[&str] = &[
    "chatgpt",
    "gemini",
    "midjourney",
    "stable-diffusion",
    "flux",
    "firefly",
    "grok",
    "other",
    "unknown",
];
const TRANSFORMS: &[(&str, &str)] = &[
    ("repost", "flip_repost"),
    ("resize", "flip_resize"),
    ("jpeg", "flip_jpeg"),
    ("screen", "flip_screen"),
];
const DIRECTIONS: &[(&str, &str)] = &[
    ("ai_to_real", "flip_ai_to_real"),
    ("real_to_ai", "flip_real_to_ai"),
];

/// A refusal, as its HTTP status. Carries nothing about the request.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Refused(pub u16);

pub type Result<T> = std::result::Result<T, Refused>;

pub fn ensure(condition: bool, status: u16) -> Result<()> {
    if condition {
        Ok(())
    } else {
        Err(Refused(status))
    }
}

/// Log a fault and turn the request away with 503. The log gets the fixed
/// text alone: never a body, token, address, ID or provider's reply.
pub fn unavailable(what: &'static str) -> Refused {
    eprintln!("Misses service unavailable: {what}");
    Refused(503)
}

/// A 256-bit secret. It has no `Debug`, so it cannot reach a log.
pub struct Key([u8; 32]);

impl Key {
    pub fn from_hex(text: &str) -> Option<Self> {
        unhex(text.trim()).map(Key)
    }

    pub fn sign(&self, data: &[u8]) -> String {
        let mut mac =
            Hmac::<Sha256>::new_from_slice(&self.0).expect("HMAC takes a key of any length");
        mac.update(data);
        hex(&mac.finalize().into_bytes())
    }
}

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}

fn unhex(text: &str) -> Option<[u8; 32]> {
    if text.len() != 64 || !text.bytes().all(|b| b.is_ascii_hexdigit()) {
        return None;
    }
    let mut out = [0; 32];
    for (byte, pair) in out.iter_mut().zip(text.as_bytes().chunks(2)) {
        *byte = u8::from_str_radix(std::str::from_utf8(pair).ok()?, 16).ok()?;
    }
    Some(out)
}

fn lower_hex(text: &str, length: usize) -> bool {
    text.len() == length && text.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'))
}

pub fn check_id(id: &str) -> Result<()> {
    ensure(lower_hex(id, 32), 400)
}

/// RFC 3339 in UTC, from Unix seconds.
pub fn timestamp(unix: u64) -> String {
    // Howard Hinnant's days-to-civil.
    let z = (unix / DAY) as i64 + 719_468;
    let era = z.div_euclid(146_097);
    let doe = z - era * 146_097;
    let yoe = (doe - doe / 1_460 + doe / 36_524 - doe / 146_096) / 365;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let day = doy - (153 * mp + 2) / 5 + 1;
    let month = if mp < 10 { mp + 3 } else { mp - 9 };
    let year = yoe + era * 400 + i64::from(month <= 2);
    let (h, m, s) = (unix % DAY / 3600, unix % 3600 / 60, unix % 60);
    format!("{year:04}-{month:02}-{day:02}T{h:02}:{m:02}:{s:02}Z")
}

/// The UTC date, `YYYY-MM-DD`.
pub fn day(unix: u64) -> String {
    let mut date = timestamp(unix);
    date.truncate(10);
    date
}

/// A name for the sender's network that changes every day: a keyed hash of
/// the date and the address's /24 or /64.
pub fn network_key(key: &Key, now: u64, address: &str) -> Result<String> {
    let address: IpAddr = address
        .parse()
        .map_err(|_| unavailable("no usable client address"))?;
    let subnet = match address.to_canonical() {
        IpAddr::V4(v4) => format!("{}/24", Ipv4Addr::from(u32::from(v4) & !0xff)),
        IpAddr::V6(v6) => format!("{}/64", Ipv6Addr::from(u128::from(v6) & (!0 << 64))),
    };
    Ok(key.sign(format!("{}:{subnet}", day(now)).as_bytes()))
}

/// A JSON object in which every name is unique.
struct Fields(Map<String, Value>);

impl<'de> Deserialize<'de> for Fields {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> std::result::Result<Self, D::Error> {
        struct Unique;
        impl<'de> Visitor<'de> for Unique {
            type Value = Fields;

            fn expecting(&self, out: &mut std::fmt::Formatter) -> std::fmt::Result {
                out.write_str("an object")
            }

            fn visit_map<A: MapAccess<'de>>(
                self,
                mut access: A,
            ) -> std::result::Result<Fields, A::Error> {
                let mut fields = Map::new();
                while let Some((name, value)) = access.next_entry::<String, Value>()? {
                    if fields.insert(name, value).is_some() {
                        return Err(A::Error::custom("repeated name"));
                    }
                }
                Ok(Fields(fields))
            }
        }
        deserializer.deserialize_map(Unique)
    }
}

impl Fields {
    fn parse(body: &[u8]) -> Result<Self> {
        serde_json::from_slice(body).map_err(|_| Refused(400))
    }

    /// Take a required string.
    fn text(&mut self, name: &str) -> Result<String> {
        match self.0.remove(name) {
            Some(Value::String(text)) => Ok(text),
            _ => Err(Refused(400)),
        }
    }

    /// Take an optional field and check it.
    fn optional(&mut self, name: &str, valid: impl FnOnce(&Value) -> bool) -> Result<bool> {
        let value = self.0.remove(name);
        ensure(value.as_ref().is_none_or(valid), 400)?;
        Ok(value.is_some())
    }

    /// The ID and model every report carries.
    fn header(&mut self) -> Result<(String, &'static str)> {
        let id = self.text("id")?;
        check_id(&id)?;
        Ok((id, one_of(MODELS, &self.text("model")?)?))
    }

    /// Nothing may be left over.
    fn finish(self) -> Result<()> {
        ensure(self.0.is_empty(), 400)
    }
}

fn one_of(names: &[&'static str], name: &str) -> Result<&'static str> {
    names
        .iter()
        .copied()
        .find(|known| *known == name)
        .ok_or(Refused(400))
}

fn counter(names: &[(&str, &'static str)], name: &str) -> Result<&'static str> {
    names
        .iter()
        .find(|(known, _)| *known == name)
        .map(|(_, counter)| *counter)
        .ok_or(Refused(400))
}

/// What an accepted report adds to the day's totals. The score and the
/// answers themselves are gone by now.
#[derive(Debug)]
pub struct Tally {
    pub id: String,
    pub comparison: bool,
    model: &'static str,
    /// Counted for the day and again for the model.
    shared: Vec<&'static str>,
    /// Counted for the day alone.
    daily: Vec<&'static str>,
    generator: Option<&'static str>,
}

impl Tally {
    pub fn add_to(&self, totals: &mut Document) -> Result<()> {
        for name in self.shared.iter().chain(&self.daily) {
            increment(totals, name)?;
        }
        let model = nested(nested(totals, "models")?, self.model)?;
        for name in &self.shared {
            increment(model, name)?;
        }
        if let Some(generator) = self.generator {
            increment(nested(totals, "generators")?, generator)?;
        }
        Ok(())
    }
}

fn verdict(ios: bool, score: f64) -> &'static str {
    if ios && (0.4..=0.6).contains(&score) {
        "inconclusive"
    } else if score > 0.5 {
        "ai"
    } else {
        "real"
    }
}

/// Check a correction: someone says the answer was wrong.
pub fn correction(body: &[u8]) -> Result<Tally> {
    let mut fields = Fields::parse(body)?;
    let (id, model) = fields.header()?;
    let ios = match fields.text("platform")?.as_str() {
        "ios" => true,
        "web" => false,
        _ => return Err(Refused(400)),
    };
    let score = fields
        .0
        .remove("score")
        .and_then(|score| score.as_f64())
        .ok_or(Refused(400))?;
    let claimed = fields.text("verdict")?;
    ensure(
        (0.0..=1.0).contains(&score) && claimed == verdict(ios, score),
        400,
    )?;
    let label = fields.text("label")?;
    let category = match (label.as_str(), claimed.as_str()) {
        ("edited", _) => "edited",
        ("real" | "ai", "inconclusive") => "inconclusive",
        ("real", "ai") => "false_positives",
        ("ai", "real") => "false_negatives",
        _ => return Err(Refused(400)),
    };
    let mut generator = (label == "ai").then_some("unknown");
    if fields.0.contains_key("generator") {
        ensure(label == "ai", 400)?;
        generator = Some(one_of(GENERATORS, &fields.text("generator")?)?);
    }
    for (name, most) in [("views", 64), ("jpeg_quality", 100)] {
        fields.optional(name, |value| {
            value.as_u64().is_some_and(|n| (1..=most).contains(&n))
        })?;
    }
    for name in ["downsampled", "second_opinion"] {
        fields.optional(name, Value::is_boolean)?;
    }
    let mut shared = vec!["reports", category];
    if fields.optional("declared_before_scan", |value| ios && *value == true)? {
        shared.push("declared_reports");
    }
    fields.finish()?;
    Ok(Tally {
        id,
        comparison: false,
        model,
        shared,
        daily: vec![],
        generator,
    })
}

/// Check a comparison: two copies of one picture got opposite answers.
pub fn comparison(body: &[u8]) -> Result<Tally> {
    let mut fields = Fields::parse(body)?;
    let (id, model) = fields.header()?;
    ensure(fields.text("platform")? == "ios", 400)?;
    let transform = counter(TRANSFORMS, &fields.text("transform")?)?;
    let direction = counter(DIRECTIONS, &fields.text("direction")?)?;
    fields.finish()?;
    Ok(Tally {
        id,
        comparison: true,
        model,
        shared: vec!["flips"],
        daily: vec![transform, direction],
        generator: None,
    })
}

/// Read a withdrawal. Returns the digest a stored photo would carry.
pub fn withdrawal(body: &[u8]) -> Result<String> {
    let mut fields = Fields::parse(body)?;
    let token = fields.text("token")?;
    fields.finish()?;
    ensure(lower_hex(&token, 64), 400)?;
    let token = unhex(&token).ok_or(Refused(400))?;
    Ok(hex(&Sha256::digest(token)))
}
