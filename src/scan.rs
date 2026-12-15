use anyhow::{ensure, Context, Result};
use clap::Args;
use std::io::{self, BufWriter, Write};
use std::path::{Path, PathBuf};
use tintype::detector::{self, Detector, Device, ModelSpec};
use tintype::review::{self, Reason, Review, ReviewArgs};
use tintype::yunet::YuNet;
use tintype::assessment::{self, Assessment, SecondOpinion};
use tintype::{face, ingest, video};

/// `batch` scores its inputs in chunks and writes a chunk's rows when the
/// chunk is done. Every chunk fills and drains the photo pipeline (decode
/// workers feeding the network) once, and once more for the second opinion,
/// with the network waiting each time, so photos go in large chunks. Rows
/// and scores do not depend on the chunk size.
const CHUNK: usize = 4096;
/// A clip takes far longer than a photo, so a chunk is also closed at this
/// many clips, and a folder of videos shows its rows as soon as it did.
const VIDEO_CHUNK: usize = 256;
/// `--precise`: a photo is flagged when its final score is above this,
/// instead of above 0.5. It is fitted on the benchmark's open split to half
/// GPTTrace's false flags, by the rule of TPB's strict-claim protocol, on the
/// scale every photo shares since `PhotoSecondOpinion::alone`
/// (`docs/research/score-scale/fit.json`; before that it was 0.9899). The
/// score itself is the default profile's.
pub const PRECISE_CUTOFF: f32 = 0.996_155_3;

#[derive(Args)]
pub struct DemoOptions {
    /// Photo weights.
    #[arg(long)]
    weights: Option<PathBuf>,
    /// Write the score and fixture label as JSON.
    #[arg(long)]
    json: bool,
    /// Use the more sensitive photo profile.
    #[arg(long)]
    sensitive: bool,
    /// Inference engine (auto, gpu, gpu-f32, or cpu; cpu-int8 runs the block linear layers in eight-bit integers).
    #[arg(long, default_value = "auto")]
    device: String,
}

pub fn demo(options: DemoOptions) -> Result<()> {
    let weights = resolve_weights(options.weights)?;
    let mut spec = ModelSpec::load_for(&weights)?;
    let profile = if options.sensitive {
        Detector::use_sensitive_profile(&mut spec);
        Profile::Sensitive
    } else {
        Profile::Default
    };
    ensure!(
        !spec.views.is_empty(),
        "photo model must declare at least one view"
    );
    let bytes = include_bytes!("../site/assets/demo.png");
    let image = tintype::image_io::decode(bytes)?;
    let device = super::parse_device(&options.device)?;
    let det = Detector::load(&weights, Some(spec.clone()), spec.views.len(), device)?;
    let results = det.score_images(&[image]);
    let views = &results[0];
    let evaluated;
    let logits = if let Some(exit) = spec.early_exit.clone().filter(|exit| exit.covers(views.len())) {
        evaluated = exit.looked_at(views, det.threshold_logit());
        &evaluated
    } else {
        views
    };
    let mut row = Row::empty(Path::new("demo.png"), "image", profile.name());
    row.set_score(
        det.probability(logits),
        mean(logits),
        det.threshold_logit(),
    );
    row.views = Some(logits.len());
    // The same second opinion `detect` gives, in the default profile only:
    // the bundled network, when the first score is inside the model's band.
    // It reads files, so the sample goes through a temporary one.
    let second = spec
        .second_opinion
        .filter(|_| matches!(profile, Profile::Default))
        .zip(detector::bundled_photo_second(&weights, &spec));
    if let Some((band, weights2)) = second {
        let first = det.calibrated_logit(logits);
        let alone = band.alone(first);
        row.score = row.score.map(|_| alone);
        row.calibrated = review::logit_of(alone);
        if band.wanted(first) {
            let dir = std::env::temp_dir().join(format!("tintype-demo-{}", std::process::id()));
            std::fs::create_dir_all(&dir)?;
            let path = dir.join("demo.png");
            let scored = std::fs::write(&path, bytes).map_err(anyhow::Error::from).and_then(|()| {
                detector::photo_second_opinion(&band, &weights2, &[path], &[Some(first)], device, 1)
            });
            let _ = std::fs::remove_dir_all(&dir);
            for (_, score) in scored?.0 {
                if score.is_finite() {
                    row.score = Some(score);
                    row.calibrated = review::logit_of(score);
                    row.second_opinion = true;
                }
            }
        }
    }
    ensure!(
        row.score.is_some(),
        "the demo model returned a non-finite score"
    );
    row.fixture_label = Some("ai-generated");
    let mut output = io::stdout().lock();
    if !options.json {
        writeln!(output, "Included sample • AI-generated (known label)")?;
    }
    row.write(&mut output, options.json)
}

#[derive(Args)]
pub struct ScanOptions {
    /// Photo weights. Defaults to the installed models, or models/ in a source checkout.
    #[arg(long)]
    weights: Option<PathBuf>,
    /// Video weights. Defaults to the sibling checkpoint if present.
    #[arg(long)]
    video_weights: Option<PathBuf>,
    /// Frames scored per video (default: the model profile).
    #[arg(long, value_parser = parse_frames)]
    frames: Option<usize>,
    /// Two views per image at the strict threshold, for higher throughput.
    #[arg(long)]
    fast: bool,
    /// Find more AI images, with more false alarms.
    #[arg(long, conflicts_with = "fast")]
    sensitive: bool,
    /// Flag fewer real images, with lower recall.
    #[arg(long, conflicts_with_all = ["fast", "sensitive"])]
    strict: bool,
    /// Flag a photo only when its default score is above 0.9962 (t₂), not
    /// 0.5: the default pipeline at the cutoff of TPB blind-3's precision
    /// result. About a third as many real photos flagged, about 12 points
    /// less recall. Photos only.
    #[arg(long, conflicts_with_all = ["fast", "sensitive", "strict"])]
    precise: bool,
    /// Score every photo view and every sampled frame.
    #[arg(long)]
    all_views: bool,
    /// Spread samples over the first N seconds of video. Use 0 for the whole clip.
    #[arg(long, default_value_t = 30.0, value_parser = parse_seconds)]
    max_seconds: f64,
    /// Opt-in video coverage that scores every planned frame (no early exit)
    /// and reports each window beside the clip's score: `uniform` (the
    /// default sampling positions), `segments` (the same frames divided
    /// between equal windows of the whole clip) or `shots` (as `segments`,
    /// with window boundaries moved onto nearby cuts). `segments` and
    /// `shots` always span the whole clip, whatever `--max-seconds` says.
    #[arg(long, value_parser = video::CoverageMode::parse)]
    coverage: Option<video::CoverageMode>,
    /// Windows for `--coverage segments` and `shots`: early, middle and late by default.
    #[arg(long, default_value_t = 3, value_parser = parse_segments, requires = "coverage")]
    segments: usize,
    /// Write one JSON object per file.
    #[arg(long)]
    json: bool,
    /// Inference engine (auto, gpu, gpu-f32, or cpu; cpu-int8 runs the block linear layers in eight-bit integers).
    #[arg(long, default_value = "auto")]
    device: String,
    /// Turbo mode: score photos with the eight-bit CPU engine (`cpu-int8`),
    /// same model and cutoffs. About 1.5 to 2 times the throughput of `cpu`
    /// on processors with an eight-bit dot product (ARM64, x86-64 with
    /// VNNI). Videos keep the standard engine.
    #[arg(long, conflicts_with = "device")]
    turbo: bool,
    /// Opt-in check for locally edited photos: weights of the edit model
    /// (not bundled). A photo is flagged when the usual decision flags it or
    /// the edit model's logit is above its fixed cutoff. Runs a second
    /// network on every photo; Apple GPU only. Finds more inpainted and
    /// partly regenerated photos and flags more authentic ones.
    #[arg(long, value_name = "WEIGHTS", conflicts_with = "turbo")]
    edit_check: Option<PathBuf>,
    /// Views the edit check scores per photo: 1 (the centre square) or 3
    /// (both ends of the longer side and the centre, the highest logit
    /// against its own cutoff). Three finds more edits away from the
    /// centre, flags more authentic photos and takes about three times as
    /// long.
    #[arg(long, value_name = "N", default_value_t = 1, value_parser = parse_edit_views, requires = "edit_check")]
    edit_views: usize,
    /// Opt-in check for manipulated faces (face swaps): weights of the face
    /// model (not bundled or distributed). In each photo the usual decision
    /// does not flag, the largest face is found and scored, and the photo is
    /// flagged when the face model's logit is above its fixed cutoff. Needs
    /// `--face-finder-model`. Slower; the score is unchanged.
    #[arg(long, value_name = "WEIGHTS", requires = "face_finder_model")]
    face_check: Option<PathBuf>,
    /// The face finder of `--face-check`: `face_detection_yunet_2023mar.onnx`
    /// from the OpenCV Zoo (not bundled).
    #[arg(long, value_name = "ONNX", requires = "face_check")]
    face_finder_model: Option<PathBuf>,
    #[command(flatten)]
    review: ReviewArgs,
}

fn parse_edit_views(value: &str) -> Result<usize, String> {
    match value {
        "1" => Ok(1),
        "3" => Ok(3),
        _ => Err("the edit check scores 1 or 3 views".into()),
    }
}

fn parse_frames(value: &str) -> Result<usize, String> {
    value
        .parse()
        .ok()
        .filter(|n| (1..=256).contains(n))
        .ok_or_else(|| "expected an integer between 1 and 256".into())
}

fn parse_segments(value: &str) -> Result<usize, String> {
    value
        .parse()
        .ok()
        .filter(|n| (1..=64).contains(n))
        .ok_or_else(|| "expected an integer between 1 and 64".into())
}

fn parse_seconds(value: &str) -> Result<f64, String> {
    value
        .parse::<f64>()
        .ok()
        .filter(|n| n.is_finite() && *n >= 0.0)
        .ok_or_else(|| "expected a finite, non-negative number of seconds".into())
}

pub fn resolve_weights(explicit: Option<PathBuf>) -> Result<PathBuf> {
    if let Some(path) = explicit {
        return Ok(path);
    }
    // An empty value counts as unset, as PowerShell and some service managers
    // define variables with empty values rather than removing them.
    if let Some(dir) = std::env::var_os("TINTYPE_MODEL_DIR").filter(|d| !d.is_empty()) {
        let path = PathBuf::from(dir).join("tintype.safetensors");
        ensure!(
            path.is_file(),
            "TINTYPE_MODEL_DIR does not contain {}",
            path.display()
        );
        return Ok(path);
    }
    let executable = std::env::current_exe()
        .ok()
        .and_then(|p| p.canonicalize().ok());
    if let Some(bin) = executable.as_deref().and_then(Path::parent) {
        for dir in [bin.join("models"), bin.join("../share/tintype/models")] {
            let path = dir.join("tintype.safetensors");
            if path.is_file() {
                return Ok(path);
            }
        }
    }
    let checkout = PathBuf::from("models/tintype.safetensors");
    ensure!(checkout.is_file(), "could not find the Tintype photo weights. Set --weights or TINTYPE_MODEL_DIR, or install a release bundle");
    Ok(checkout)
}

#[derive(Clone, Copy)]
enum Profile {
    Default,
    Fast,
    Strict,
    Sensitive,
}

impl Profile {
    fn name(self) -> &'static str {
        match self {
            Self::Default => "default",
            Self::Fast => "fast",
            Self::Strict => "strict",
            Self::Sensitive => "sensitive",
        }
    }
}

struct Scan {
    options: ScanOptions,
    profile: Profile,
    device: Device,
    /// The photo engine: `device`, or `cpu-int8` in turbo mode.
    photo_device: Device,
    threads: usize,
    photo: Option<Detector>,
    video: Option<Detector>,
    video_frames: usize,
    /// The review band in use for photos and for clips; `None` adds nothing
    /// to the output.
    photo_review: Option<Review>,
    video_review: Option<Review>,
    photo_second: Option<PathBuf>,
    /// `detect` and `batch` without a flag about it: use the bundled second
    /// network if it sits beside the photo weights (see
    /// [`detector::bundled_photo_second`]). Resolved once, with the photo model.
    photo_second_bundled: bool,
    /// The second network, kept between the chunks of `batch`.
    photo_second_det: Option<Detector>,
    /// The edit model of `--edit-check`, kept between the chunks of `batch`.
    edit_det: Option<Detector>,
    /// The face finder of `--face-check`, read when the scan starts.
    face_finder: Option<YuNet>,
    /// The face model of `--face-check`, kept between the chunks of `batch`.
    face_det: Option<Detector>,
    video_second: Option<PathBuf>,
    /// Build the assessment record of each file (`detect`). It changes no
    /// score; `batch` leaves it out.
    record: bool,
    /// Write the record under each text line (`detect --explain`).
    explain: bool,
}

impl Scan {
    fn new(
        options: ScanOptions,
        photo_second: Option<PathBuf>,
        video_second: Option<PathBuf>,
    ) -> Result<Self> {
        #[cfg(not(target_os = "macos"))]
        ensure!(
            video_second.is_none(),
            "--second-opinion is available on macOS"
        );
        let profile = if options.fast {
            Profile::Fast
        } else if options.strict {
            Profile::Strict
        } else if options.sensitive {
            Profile::Sensitive
        } else {
            Profile::Default
        };
        ensure!(
            options.coverage.is_none() || video_second.is_none(),
            "--coverage reports the primary model window by window and cannot be combined with --second-opinion"
        );
        let device = super::parse_device(&options.device)?;
        ensure!(
            options.edit_check.is_none() || !device.is_cpu(),
            "--edit-check runs on the Apple GPU engine only"
        );
        // Both files of the face check are opened before any photo is read.
        let face_finder = match (&options.face_check, &options.face_finder_model) {
            (Some(weights), Some(finder)) => {
                std::fs::File::open(weights).with_context(|| format!("--face-check: cannot read {}", weights.display()))?;
                Some(YuNet::load(finder).context("--face-finder-model")?)
            }
            (None, None) => None,
            _ => anyhow::bail!("--face-check and --face-finder-model are given together"),
        };
        let photo_device = if options.turbo { Device::CpuInt8 } else { device };
        if options.turbo && !device.is_cpu() {
            eprintln!("note: turbo runs photos on the eight-bit CPU engine; on this Mac the default GPU engine is faster");
        }
        let threads = std::thread::available_parallelism().map_or(4, usize::from);
        Ok(Self {
            options,
            profile,
            device,
            photo_device,
            threads,
            photo: None,
            video: None,
            video_frames: 0,
            photo_review: None,
            video_review: None,
            photo_second,
            photo_second_bundled: false,
            photo_second_det: None,
            edit_det: None,
            face_finder,
            face_det: None,
            video_second,
            record: false,
            explain: false,
        })
    }

    fn photos(&mut self, paths: &[PathBuf], warm: bool) -> Result<Vec<Row>> {
        if paths.is_empty() {
            return Ok(Vec::new());
        }
        if self.photo.is_none() {
            let weights = resolve_weights(self.options.weights.clone())?;
            let mut spec = ModelSpec::load_for(&weights)?;
            // A band stored with the model is in the default profile's calibrated
            // logits; the other profiles take one from the flags only.
            // `--precise` keeps the default pipeline but not its band, which
            // was fitted around 0.5.
            let stored = spec.review.filter(|_| matches!(self.profile, Profile::Default) && !self.options.precise);
            self.photo_review = self.options.review.resolve(stored);
            if let Some(warning) = spec.uncalibrated_warning(&weights) {
                eprintln!("{warning}");
            }
            if std::mem::take(&mut self.photo_second_bundled)
                && matches!(self.profile, Profile::Default)
                && !self.options.turbo
            {
                self.photo_second = detector::bundled_photo_second(&weights, &spec);
            }
            match self.profile {
                Profile::Default => {}
                Profile::Fast => Detector::use_fast_profile(&mut spec),
                Profile::Strict => Detector::use_strict_profile(&mut spec),
                Profile::Sensitive => Detector::use_sensitive_profile(&mut spec),
            }
            ensure!(
                !spec.views.is_empty(),
                "photo model must declare at least one view"
            );
            let batch = if warm {
                64
            } else {
                64.min(paths.len().saturating_mul(spec.views.len()))
            };
            let mut det = Detector::load(&weights, Some(spec), batch, self.photo_device)?;
            // Many photos: batches of 64 views, run 16 at a time on the GPU
            // (see `detector::PHOTO_RUN_VIEWS`). A few photos to `detect` go
            // through in one run, as before.
            if batch >= 4 * detector::PHOTO_RUN_VIEWS {
                det.prefer_runs_of(detector::PHOTO_RUN_VIEWS);
            }
            self.photo = Some(det);
        }
        let det = self.photo.as_ref().unwrap();
        let threshold = det.threshold_logit();
        // The JPEG-quality rule belongs to the default profile, as the
        // second-opinion band does. The files' qualities are read from their
        // headers on a thread of their own while the photos are scored.
        let jpeg_rule = det.spec.jpeg_rule.filter(|_| matches!(self.profile, Profile::Default));
        let qualities = {
            let paths = paths.to_vec();
            std::thread::spawn(move || paths.iter().map(tintype::jpeg_quality::quality).collect::<Vec<_>>())
        };
        let exit = det.spec.early_exit.as_ref().filter(|e| {
            !self.options.fast && !self.options.all_views && e.covers(det.spec.views.len())
        });
        let threads = self.threads.min(paths.len());
        let band = det.spec.second_opinion;
        // A few photos to `detect` are scored in one go, without early exit.
        let few = !warm && !self.photo_device.is_cpu() && paths.len() <= 64 / det.spec.views.len();
        // On the GPU engine the second opinion runs beside early exit (see
        // `Detector::score_files_adaptive_with_second`).
        let beside = cfg!(target_os = "macos")
            && exit.is_some()
            && !few
            && self.photo_second.is_some()
            && band.is_some()
            && !self.photo_device.is_cpu()
            && !self.device.is_cpu();
        if beside && self.photo_second_det.is_none() {
            let batch = if warm { 64 } else { 64.min(paths.len()) };
            let weights = self.photo_second.as_ref().unwrap();
            self.photo_second_det = Some(detector::load_photo_second(weights, batch, self.device)?);
        }
        // Where the second opinion runs after the first stage, the photos the
        // first stage decodes are kept for it (see `detector::KeptPhotos`).
        let kept = match (&self.photo_second, band) {
            (Some(_), Some(_)) if !beside => detector::KeptPhotos::new(paths.len(), detector::SECOND_KEPT_BYTES),
            _ => detector::KeptPhotos::none(),
        };
        // What decoding finds about each photo, for the record.
        let notes = if self.record { tintype::image_io::DecodeNotes::new(paths.len()) } else { tintype::image_io::DecodeNotes::none() };
        let (record_views, record_exit) = (det.spec.views.clone(), exit.cloned());
        let (logits, asked) = match exit {
            #[cfg(target_os = "macos")]
            Some(e) if beside => {
                let second = self.photo_second_det.as_ref().unwrap();
                let (logits, asked) = det.score_files_adaptive_with_second_noting(paths, threads, e, second, band.as_ref().unwrap(), (threads / 2).max(1), &notes);
                (logits, Some(asked))
            }
            Some(e) if few => {
                let (all, _) = det.score_files_keeping_noting(paths, threads, &kept, &notes);
                let seen = all
                    .into_iter()
                    .map(|r| r.map(|l| e.looked_at(&l, det.threshold_logit())))
                    .collect();
                (seen, None)
            }
            Some(e) => (det.score_files_adaptive_noting(paths, threads, e, &notes).0, None),
            None => (det.score_files_keeping_noting(paths, threads, &kept, &notes).0, None),
        };
        let mut rows: Vec<_> = paths
            .iter()
            .zip(&logits)
            .map(|(path, result)| {
                let mut row = Row::empty(path, "image", self.profile.name());
                row.turbo = self.options.turbo;
                if let Some(values) = result {
                    row.set_score(det.probability(values), mean(values), det.threshold_logit());
                    row.calibrated = det.calibrated_logit(values);
                    row.views = Some(values.len());
                } else {
                    row.error = Some(decode_error(tintype::image_io::load(path)));
                }
                row
            })
            .collect();
        // The first stage's calibrated logits: whether the second opinion was wanted.
        let first_calibrated: Vec<f32> = rows.iter().map(|row| row.calibrated).collect();
        if let Some(weights) = &self.photo_second {
            let band = band.context("the photo model has no second-opinion band")?;
            let scored = match asked {
                Some(scored) => scored,
                None => {
                    let first: Vec<_> = logits
                        .iter()
                        .map(|r| r.as_ref().map(|l| det.calibrated_logit(l)))
                        .collect();
                    if !warm {
                        // One chunk only: make room for the second network.
                        self.photo = None;
                    }
                    if self.photo_second_det.is_none() {
                        let batch = if warm { 64 } else { 64.min(paths.len()) };
                        self.photo_second_det =
                            Some(detector::load_photo_second(weights, batch, self.device)?);
                    }
                    let second = self.photo_second_det.as_ref().unwrap();
                    detector::photo_second_opinion_kept(second, &band, paths, &first, threads, &kept).0
                }
            };
            // Every photo on the blend's scale, then the blended ones' own scores.
            for row in rows.iter_mut().filter(|row| row.score.is_some()) {
                let score = band.alone(row.calibrated);
                row.score = Some(score);
                row.calibrated = review::logit_of(score);
            }
            for (i, score) in scored {
                if score.is_finite() {
                    rows[i].score = Some(score);
                    rows[i].calibrated = review::logit_of(score);
                    rows[i].second_opinion = true;
                }
            }
        }
        // The JPEG-quality rule, on the final score, after the second
        // opinion: a photo in its bin has its final calibrated logit shifted
        // (see `detector::JpegRule`). Every scored photo reports its quality.
        let qualities = qualities.join().expect("the JPEG-quality thread finishes");
        for (row, &quality) in rows.iter_mut().zip(&qualities) {
            if row.score.is_none() {
                continue;
            }
            row.jpeg_quality = Some(quality);
            if let Some(rule) = jpeg_rule.filter(|r| r.applies(quality)) {
                row.calibrated = rule.adjust(row.calibrated, quality);
                row.score = Some(tintype::metrics::sigmoid(row.calibrated));
            }
        }
        // `--precise` changes the verdict's cutoff only, after the final
        // score, so the edit and face checks below see its verdicts.
        if self.options.precise {
            for row in &mut rows {
                row.precise();
            }
        }
        if let Some(weights) = self.options.edit_check.clone() {
            if !warm {
                // One chunk only: make room for the edit network.
                self.photo = None;
                self.photo_second_det = None;
            }
            if self.edit_det.is_none() {
                let batch = if warm { 64 } else { 64.min(paths.len()) };
                self.edit_det = Some(detector::load_edit_check(&weights, batch, self.device, self.options.edit_views)?);
            }
            let edit = self.edit_det.as_ref().unwrap();
            for (row, logit) in rows.iter_mut().zip(detector::edit_check_with(edit, paths, threads).0) {
                if row.score.is_some() {
                    row.edit_logit = logit.filter(|l| l.is_finite());
                    row.edit_views = self.options.edit_views;
                }
            }
        }
        if let (Some(weights), Some(finder)) = (self.options.face_check.clone(), self.face_finder.as_ref()) {
            // Only photos nothing has flagged yet are looked at.
            let pick: Vec<usize> = (0..rows.len()).filter(|&i| rows[i].score.is_some() && !rows[i].flagged()).collect();
            for row in rows.iter_mut().filter(|r| r.score.is_some()) {
                row.face = Some(FaceCheck::Skipped);
            }
            if !pick.is_empty() {
                if !warm {
                    // One chunk only: make room for the face network.
                    self.photo = None;
                    self.photo_second_det = None;
                    self.edit_det = None;
                }
                if self.face_det.is_none() {
                    let batch = if warm { 64 } else { 64.min(pick.len()) };
                    // The run's engine; faces have no eight-bit path, so an
                    // explicit `cpu-int8` run scores them on the plain CPU engine.
                    let device = if self.device == Device::CpuInt8 { Device::Cpu } else { self.device };
                    self.face_det = Some(face::load(&weights, batch, device).with_context(|| format!("--face-check: loading {}", weights.display()))?);
                }
                let picked: Vec<PathBuf> = pick.iter().map(|&i| paths[i].clone()).collect();
                let found = face::check(self.face_det.as_ref().unwrap(), finder, &picked, threads)?;
                for (i, found) in pick.into_iter().zip(found) {
                    rows[i].face = Some(FaceCheck::of(&found));
                }
            }
        }
        if let Some(band) = self.photo_review {
            // From the view logits already scored: no further inference.
            for (row, values) in rows.iter_mut().zip(&logits) {
                if let (Some(values), true) = (values, row.score.is_some()) {
                    row.review = Some(band.reason(row.calibrated, values, threshold));
                }
            }
        }
        if self.record {
            for (i, (row, values)) in rows.iter_mut().zip(&logits).enumerate() {
                let (Some(values), true) = (values, row.score.is_some()) else { continue };
                let second_opinion = match (&self.photo_second, band) {
                    (Some(_), Some(_)) if row.second_opinion => SecondOpinion::Used,
                    (Some(_), Some(b)) if b.wanted(first_calibrated[i]) => SecondOpinion::NoResult,
                    (Some(_), Some(_)) => SecondOpinion::NotAsked,
                    _ => SecondOpinion::Off,
                };
                row.assessed = Some(Assessment::Photo(assessment::photo(assessment::PhotoFacts {
                    decoded: notes.get(i),
                    jpeg_quality: row.jpeg_quality,
                    views: &record_views,
                    exit: record_exit.as_ref(),
                    logits: values,
                    threshold,
                    second_opinion,
                    jpeg_rule: jpeg_rule.map(|r| r.applies(qualities[i])),
                })));
            }
        }
        Ok(rows)
    }

    /// Load the video model once, with its video profile switched on.
    fn load_video(&mut self) -> Result<()> {
        if self.video.is_none() {
            let weights = match &self.options.video_weights {
                Some(path) => path.clone(),
                None => {
                    detector::video_weights_for(&resolve_weights(self.options.weights.clone())?)
                }
            };
            let spec = ModelSpec::load_for(&weights)?;
            if let Some(warning) = spec.uncalibrated_warning(&weights) {
                eprintln!("{warning}");
            }
            let batch = if self.video_second.is_none()
                && !self.options.all_views
                && spec.video.as_ref().is_some_and(|v| v.early_exit.is_some())
            {
                96
            } else {
                64
            };
            self.video_review = self.options.review.resolve(spec.video.as_ref().and_then(|v| v.review));
            let mut det = Detector::load(&weights, Some(spec), batch, self.device)?;
            self.video_frames = det.use_video_profile();
            ensure!(
                !det.spec.views.is_empty(),
                "video model must declare at least one view"
            );
            self.video = Some(det);
        }
        Ok(())
    }

    /// The opt-in coverage modes (`--coverage`): plan windows over the clip,
    /// score every frame of every window, and report each window beside the
    /// clip's score. Early exit is off: a window that was never looked at
    /// could not be reported, and a clip cleared from its first frames is
    /// exactly what this mode is for checking. The clip's score is still the
    /// mean over all scored frames, and it is complete only when every
    /// planned frame was scored.
    fn videos_covered(&self, paths: &[PathBuf], mode: video::CoverageMode) -> Result<Vec<Row>> {
        struct Plan {
            info: Option<video::VideoInfo>,
            duration: Option<f64>,
            cuts: Option<Vec<f64>>,
            windows: Vec<video::Window>,
            /// Per planned frame, the time of the frame that was scored for it.
            times: Vec<Option<f64>>,
        }
        let det = self.video.as_ref().unwrap();
        let frames = self.options.frames.unwrap_or(self.video_frames);
        ensure!(
            (1..=256).contains(&frames),
            "video profile must request between 1 and 256 frames"
        );
        let (segments, max_seconds) = (self.options.segments, self.options.max_seconds);
        let plans: Vec<std::sync::Mutex<Option<Plan>>> =
            paths.iter().map(|_| std::sync::Mutex::new(None)).collect();
        let threads = self
            .threads
            .min(paths.len())
            .min(if frames > 32 { 1 } else { 4 });
        let (results, _) = det.score_stream(paths.len(), threads, |i| {
            let info = video::probe(&paths[i]).ok();
            let duration = info.map(|info| info.duration).filter(|d| d.is_finite() && *d > 0.0);
            let whole = video::span(duration.unwrap_or(0.0), 0.0);
            let (windows, cuts) = match mode {
                video::CoverageMode::Uniform => {
                    let span = video::span(duration.unwrap_or(0.0), max_seconds);
                    (vec![video::uniform_window(span, frames)], None)
                }
                video::CoverageMode::Segments => {
                    (video::plan_windows(whole, segments, frames, &[]), None)
                }
                video::CoverageMode::Shots => {
                    let cuts = video::cut_times(&paths[i]).ok()?;
                    (video::plan_windows(whole, segments, frames, &cuts), Some(cuts))
                }
            };
            let targets: Vec<f64> = windows.iter().flat_map(|w| w.targets.iter().copied()).collect();
            let got = video::sample_frames_at(&paths[i], &targets).ok()?;
            let times = got.iter().map(|f| f.as_ref().map(|f| f.0)).collect();
            *plans[i].lock().unwrap() = Some(Plan { info, duration, cuts, windows, times });
            Some(got.into_iter().flatten().map(|f| f.1).collect())
        });
        let rows = paths
            .iter()
            .zip(results)
            .zip(plans)
            .map(|((path, result), plan)| {
                let mut row = Row::empty(path, "video", "video");
                let (Some(result), Some(plan)) = (result, plan.into_inner().unwrap()) else {
                    row.error = Some(decode_error(video::frame_at(path, 0.0)));
                    return row;
                };
                let frame_logits: Vec<f32> = result.iter().map(|v| mean(v)).collect();
                let logit = video::aggregate(&frame_logits);
                row.set_score(det.probability(&[logit]), logit, det.threshold_logit());
                let planned = plan.times.len();
                let targets: Vec<f64> = plan.windows.iter().flat_map(|w| w.targets.iter().copied()).collect();
                let until = plan.times.iter().zip(&targets).filter(|(t, _)| t.is_some()).map(|(_, &t)| t).last();
                row.coverage = Some(video::Coverage {
                    frames: frame_logits.len(),
                    frames_expected: planned,
                    duration: plan.duration,
                    until,
                    complete: !frame_logits.is_empty() && frame_logits.len() == planned,
                });
                // Scored frames are in plan order: hand them back to their windows.
                let mut scored = frame_logits.iter().copied();
                let mut at = 0;
                let names: &[&str] = if plan.windows.len() == 3 { &["early", "middle", "late"] } else { &[] };
                let windows = plan
                    .windows
                    .iter()
                    .enumerate()
                    .map(|(k, w)| {
                        let times: Vec<f64> = plan.times[at..at + w.targets.len()].iter().flatten().copied().collect();
                        at += w.targets.len();
                        let logits: Vec<f32> = scored.by_ref().take(times.len()).collect();
                        let name = match (mode, names.get(k)) {
                            (video::CoverageMode::Uniform, _) => "span".to_string(),
                            (_, Some(name)) => name.to_string(),
                            _ => (k + 1).to_string(),
                        };
                        let logit = (!logits.is_empty()).then(|| video::aggregate(&logits));
                        Segment { name, start: w.start, end: w.end, expected: w.targets.len(), score: logit.map(|z| det.probability(&[z])), logit, times, logits }
                    })
                    .collect();
                if self.record {
                    // Scored frames are the decoded ones, in plan order.
                    let decoded: Vec<usize> = (0..planned).filter(|&k| plan.times[k].is_some()).collect();
                    let scored: Vec<assessment::ScoredFrame> = decoded
                        .iter()
                        .zip(result.iter().zip(&frame_logits))
                        .map(|(&k, (views, &logit))| assessment::ScoredFrame { planned: k, logit, views: views.len() })
                        .collect();
                    let complete = row.coverage.is_some_and(|c| c.complete);
                    row.assessed = Some(Assessment::Video(assessment::video(assessment::VideoFacts {
                        container: assessment::container_of(&assessment::head_of(path)),
                        info: plan.info,
                        mode: mode.name(),
                        max_seconds: matches!(mode, video::CoverageMode::Uniform).then_some(max_seconds).filter(|m| *m > 0.0),
                        views_per_frame: det.spec.views.len(),
                        targets: &targets,
                        decoded: &plan.times,
                        scored: &scored,
                        exit: None,
                        stopped: false,
                        threshold: det.threshold_logit(),
                        complete,
                        second_opinion: SecondOpinion::Off,
                    })));
                }
                row.covered = Some(Covered { mode, cuts: plan.cuts, windows });
                row
            })
            .collect();
        Ok(rows)
    }

    fn videos(&mut self, paths: &[PathBuf]) -> Result<Vec<Row>> {
        if paths.is_empty() {
            return Ok(Vec::new());
        }
        self.load_video()?;
        if let Some(mode) = self.options.coverage {
            return self.videos_covered(paths, mode);
        }
        let det = self.video.as_ref().unwrap();
        let frames = self.options.frames.unwrap_or(self.video_frames);
        ensure!(
            (1..=256).contains(&frames),
            "video profile must request between 1 and 256 frames"
        );
        let sampling = video::Sampling {
            frames,
            max_seconds: self.options.max_seconds,
            consecutive: false,
        };
        let exit = det
            .spec
            .video
            .as_ref()
            .and_then(|v| v.early_exit.as_ref())
            .filter(|_| {
                self.video_second.is_none()
                    && !self.options.all_views
                    && frames == self.video_frames
            });
        let threads = self
            .threads
            .min(paths.len())
            .min(if frames > 32 { 1 } else { 4 });
        let (results, _) = det.score_videos_with_coverage(paths, sampling, threads, exit);
        let threshold = det.threshold_logit();
        let (record_views, record_exit) = (det.spec.views.len(), exit.cloned());
        // One logit per frame looked at (its views averaged), kept for the review band.
        let mut frames_seen: Vec<Vec<f32>> = Vec::with_capacity(paths.len());
        let mut rows: Vec<_> = paths
            .iter()
            .zip(&results)
            .map(|(path, result)| {
                let mut row = Row::empty(path, "video", "video");
                let mut per_frame = Vec::new();
                if let Some(result) = result {
                    per_frame = result.frame_logits.iter().map(|v| mean(v)).collect();
                    let logit = video::aggregate(&per_frame);
                    row.set_score(det.probability(&[logit]), logit, det.threshold_logit());
                    row.calibrated = det.calibrated_logit(&[logit]);
                    row.coverage = Some(result.coverage);
                } else {
                    row.error = Some(decode_error(video::frame_at(path, 0.0)));
                }
                frames_seen.push(per_frame);
                row
            })
            .collect();
        // Clips the video second opinion was asked about, for the record.
        #[allow(unused_mut)]
        let mut asked: Vec<PathBuf> = Vec::new();
        #[cfg(target_os = "macos")]
        if let Some(weights) = &self.video_second {
            let band = det
                .spec
                .video
                .as_ref()
                .and_then(|v| v.second_opinion)
                .context("the video model has no second-opinion band")?;
            let pick: Vec<_> = rows
                .iter()
                .enumerate()
                .filter(|(_, row)| {
                    row.coverage.is_some_and(|c| c.complete)
                        && row.logit.is_some_and(|z| band.wanted(z))
                })
                .map(|(i, row)| (i, row.path.clone()))
                .collect();
            asked.extend(pick.iter().map(|(_, path)| path.clone()));
            if !pick.is_empty() {
                self.video = None;
                let paths: Vec<_> = pick.iter().map(|(_, path)| path.clone()).collect();
                let (second, _) = tintype::eval::waverep_logits(weights, &paths, self.device, 16)?;
                for ((i, _), second) in pick.into_iter().zip(second) {
                    if let Some(z) = second {
                        let score = band.probability(rows[i].logit.unwrap(), z);
                        rows[i].score = Some(score);
                        rows[i].calibrated = review::logit_of(score);
                        rows[i].second_opinion = true;
                    }
                }
            }
        }
        if let Some(band) = self.video_review {
            // From the frame logits already scored: no further decoding or inference.
            for (row, frames) in rows.iter_mut().zip(&frames_seen) {
                if row.score.is_some() {
                    row.review = Some(band.reason(row.calibrated, frames, threshold));
                }
            }
        }
        if self.record {
            for ((row, result), frames) in rows.iter_mut().zip(&results).zip(&frames_seen) {
                let (Some(result), true) = (result, row.score.is_some()) else { continue };
                // Where sampling aimed: the decoder's own rule (see `yuv::uniform_range_with`).
                let span = video::span(result.info.map_or(0.0, |i| i.duration), sampling.max_seconds);
                let targets = video::uniform_window(span, sampling.frames).targets;
                let scored: Vec<assessment::ScoredFrame> = result
                    .planned
                    .iter()
                    .zip(frames)
                    .zip(&result.frame_logits)
                    .map(|((&k, &logit), views)| assessment::ScoredFrame { planned: k, logit, views: views.len() })
                    .collect();
                let second_opinion = match (&self.video_second, row.second_opinion) {
                    (_, true) => SecondOpinion::Used,
                    (Some(_), false) if asked.contains(&row.path) => SecondOpinion::NoResult,
                    (Some(_), false) => SecondOpinion::NotAsked,
                    (None, false) => SecondOpinion::Off,
                };
                row.assessed = Some(Assessment::Video(assessment::video(assessment::VideoFacts {
                    container: assessment::container_of(&assessment::head_of(&row.path)),
                    info: result.info,
                    mode: "spread",
                    max_seconds: Some(sampling.max_seconds).filter(|m| *m > 0.0),
                    views_per_frame: record_views,
                    targets: &targets,
                    decoded: &result.decoded,
                    scored: &scored,
                    exit: record_exit.as_ref().filter(|_| result.early_exit),
                    stopped: result.early_exit && result.decided,
                    threshold,
                    complete: result.coverage.complete,
                    second_opinion,
                })));
            }
        }
        Ok(rows)
    }

    fn run_chunk(
        &mut self,
        inputs: Vec<Input>,
        warm: bool,
        output: &mut impl Write,
        counts: &mut Counts,
    ) -> Result<()> {
        let (mut photos, mut videos) = (Vec::new(), Vec::new());
        for input in &inputs {
            match input {
                Input::Media(path) if ingest::is_video(path) => videos.push(path.clone()),
                Input::Media(path) => photos.push(path.clone()),
                Input::Problem(..) => {}
            }
        }
        if !warm && (!matches!(self.profile, Profile::Default) || self.options.precise) && !videos.is_empty() {
            anyhow::bail!(
                "--fast, --sensitive, --strict and --precise apply to photos only; run videos separately"
            );
        }
        let mut photo_rows = self.photos(&photos, warm)?.into_iter();
        let mut video_rows = if matches!(self.profile, Profile::Default) {
            self.videos(&videos)?
        } else {
            Vec::new()
        }
        .into_iter();
        for input in inputs {
            let row = match input {
                Input::Media(path) if ingest::is_video(&path) => {
                    video_rows.next().unwrap_or_else(|| {
                        Row::failed(path, "video", "the requested profile applies to photos only; scan this clip with the default profile".into())
                    })
                }
                Input::Media(_) => photo_rows.next().unwrap(),
                Input::Problem(path, error) => Row::failed(path, "path", error),
            };
            let mut row = row;
            if self.record && row.score.is_none() {
                let reason = row.error.as_deref().unwrap_or("could not decode");
                row.assessed = Some(Assessment::Unscored(assessment::unscored(row.kind, reason)));
            }
            counts.total += 1;
            counts.failed += usize::from(row.score.is_none());
            row.write(output, self.options.json)?;
            if self.explain && !self.options.json {
                row.write_explanation(output)?;
            }
        }
        output.flush()?;
        Ok(())
    }
}

fn mean(values: &[f32]) -> f32 {
    values.iter().sum::<f32>() / values.len() as f32
}

fn decode_error<T>(r: Result<T>) -> String {
    r.err()
        .map_or_else(|| "could not decode".into(), |e| format!("{e:#}"))
}

#[derive(Default)]
struct Counts {
    total: usize,
    failed: usize,
}

impl Counts {
    fn finish(self) -> Result<()> {
        if self.failed > 0 {
            eprintln!(
                "{} of {} inputs could not be scored",
                self.failed, self.total
            );
            std::process::exit(2);
        }
        Ok(())
    }
}

enum Input {
    Media(PathBuf),
    Problem(PathBuf, String),
}

pub fn detect(
    paths: Vec<PathBuf>,
    options: ScanOptions,
    photo_second: Option<PathBuf>,
    no_photo_second: bool,
    video_second: Option<PathBuf>,
    explain: bool,
) -> Result<()> {
    let bundled = photo_second.is_none() && !no_photo_second;
    let mut scan = Scan::new(options, photo_second, video_second)?;
    scan.photo_second_bundled = bundled;
    scan.record = true;
    scan.explain = explain;
    let mut counts = Counts::default();
    let mut output = BufWriter::new(io::stdout().lock());
    scan.run_chunk(
        paths.into_iter().map(Input::Media).collect(),
        false,
        &mut output,
        &mut counts,
    )?;
    tintype::stats::report();
    counts.finish()
}

pub fn batch(roots: Vec<PathBuf>, options: ScanOptions, no_photo_second: bool) -> Result<()> {
    let mut scan = Scan::new(options, None, None)?;
    scan.photo_second_bundled = !no_photo_second;
    let mut counts = Counts::default();
    let mut output = BufWriter::new(io::stdout().lock());
    let mut inputs = Vec::with_capacity(CHUNK);
    let mut clips = 0;
    for root in roots {
        // Explicit file paths are attempted even with an unusual suffix.
        // Recursive scans match known media extensions and skip symlink entries.
        for entry in walkdir::WalkDir::new(&root)
            .follow_links(false)
            .follow_root_links(false)
            .sort_by_file_name()
        {
            let input = match entry {
                Ok(e)
                    if e.file_type().is_file()
                        && (e.depth() == 0
                            || ingest::is_image(e.path())
                            || ingest::is_video(e.path())) =>
                {
                    Input::Media(e.into_path())
                }
                Ok(e) if e.depth() == 0 && !e.file_type().is_dir() => {
                    Input::Problem(e.into_path(), "expected a regular file or directory".into())
                }
                Ok(_) => continue,
                Err(e) => Input::Problem(e.path().unwrap_or(&root).to_owned(), e.to_string()),
            };
            clips += usize::from(matches!(&input, Input::Media(p) if ingest::is_video(p)));
            inputs.push(input);
            if inputs.len() == CHUNK || clips == VIDEO_CHUNK {
                scan.run_chunk(std::mem::take(&mut inputs), true, &mut output, &mut counts)?;
                clips = 0;
            }
        }
    }
    scan.run_chunk(inputs, true, &mut output, &mut counts)?;
    tintype::stats::report();
    ensure!(counts.total > 0, "no supported media found");
    counts.finish()
}

/// One window of an opt-in coverage mode: where it lies, the frames scored
/// in it and their mean, through the clip's own calibration.
struct Segment {
    name: String,
    start: f64,
    end: f64,
    expected: usize,
    score: Option<f32>,
    logit: Option<f32>,
    /// Times of the frames scored, seconds from the first frame.
    times: Vec<f64>,
    logits: Vec<f32>,
}

/// What `--coverage` adds to a clip's result.
struct Covered {
    mode: video::CoverageMode,
    /// The cuts found, for `shots`.
    cuts: Option<Vec<f64>>,
    windows: Vec<Segment>,
}

/// What the face check (`--face-check`) made of one photo.
#[derive(Clone, Copy, Debug, PartialEq)]
enum FaceCheck {
    /// Already flagged by the usual decision or the edit check: not looked at.
    Skipped,
    /// No face was found.
    NoFace,
    /// The largest face's square is too small to score.
    Small,
    /// The photo could not be read again for the check.
    Error,
    /// The face model's logit on the largest face's square.
    Scored(f32),
}

impl FaceCheck {
    fn of(row: &face::Row) -> Self {
        match (row.status, row.logit) {
            ("ok", Some(logit)) if logit.is_finite() => Self::Scored(logit),
            ("noface", _) => Self::NoFace,
            ("small", _) => Self::Small,
            _ => Self::Error,
        }
    }

    fn flagged(self) -> bool {
        matches!(self, Self::Scored(logit) if logit > face::FACE_CUTOFF)
    }

    /// `status` and `flagged` always; `found` and `cutoff` when the photo
    /// was looked at; `logit` when a face was scored.
    fn json(self) -> serde_json::Value {
        let status = match self {
            Self::Skipped => "skipped",
            Self::NoFace => "no-face",
            Self::Small => "too-small",
            Self::Error => "error",
            Self::Scored(_) => "scored",
        };
        let mut object = serde_json::json!({"status": status, "flagged": self.flagged()});
        if !matches!(self, Self::Skipped | Self::Error) {
            object["found"] = (!matches!(self, Self::NoFace)).into();
            object["cutoff"] = face::FACE_CUTOFF.into();
        }
        if let Self::Scored(logit) = self {
            object["logit"] = logit.into();
        }
        object
    }
}

/// One file's result. When a second opinion contributes, the logit and
/// threshold still describe the primary model and the score describes the blend.
struct Row {
    path: PathBuf,
    kind: &'static str,
    score: Option<f32>,
    logit: Option<f32>,
    threshold_logit: Option<f32>,
    profile: &'static str,
    second_opinion: bool,
    /// Logit of the edit model (`--edit-check`); above the cutoff it makes
    /// the verdict AI-generated whatever the score says.
    edit_logit: Option<f32>,
    /// Views behind `edit_logit` (1 or 3); it picks the cutoff.
    edit_views: usize,
    /// What the face check (`--face-check`) made of a photo; a face above
    /// the cutoff makes the verdict AI-generated whatever the score says.
    /// `None` without the flag: the output then has no face fields.
    face: Option<FaceCheck>,
    /// Scored in turbo mode (adds `"mode": "turbo"` to JSON output).
    turbo: bool,
    views: Option<usize>,
    coverage: Option<video::Coverage>,
    covered: Option<Covered>,
    fixture_label: Option<&'static str>,
    error: Option<String>,
    /// The logit of `score` (0 at the decision threshold): what the review
    /// margin is measured on.
    calibrated: f32,
    /// `None` when no review band is in use (the output then has no review
    /// fields); otherwise whether, and why, this result needs review.
    review: Option<Option<Reason>>,
    /// A photo's estimated JPEG quality (`Some(None)`: not a JPEG), for the
    /// JPEG-quality rule; `None` adds nothing to the output.
    jpeg_quality: Option<Option<u8>>,
    /// Flagged above this score: 0.5, or [`PRECISE_CUTOFF`] under
    /// `--precise` (then written as `"cutoff"`).
    cutoff: f32,
    /// What was assessed (`detect`); `None` adds nothing to the output.
    assessed: Option<Assessment>,
}

impl Row {
    fn empty(path: &Path, kind: &'static str, profile: &'static str) -> Self {
        Self {
            path: path.to_owned(),
            kind,
            score: None,
            logit: None,
            threshold_logit: None,
            profile,
            second_opinion: false,
            edit_logit: None,
            edit_views: 1,
            face: None,
            turbo: false,
            views: None,
            coverage: None,
            covered: None,
            fixture_label: None,
            error: None,
            calibrated: f32::NAN,
            review: None,
            jpeg_quality: None,
            cutoff: 0.5,
            assessed: None,
        }
    }

    /// Judge this photo at `--precise`'s cutoff; the score is unchanged.
    fn precise(&mut self) {
        self.profile = "precise";
        self.cutoff = PRECISE_CUTOFF;
    }

    /// The record in a few indented lines under the verdict (`--explain`).
    fn write_explanation(&self, out: &mut impl Write) -> Result<()> {
        if let Some(assessed) = &self.assessed {
            for line in assessed.explain() {
                writeln!(out, "    {line}")?;
            }
        }
        Ok(())
    }

    fn failed(path: PathBuf, kind: &'static str, error: String) -> Self {
        let mut row = Self::empty(&path, kind, "");
        row.error = Some(error);
        row
    }

    fn set_score(&mut self, score: f32, logit: f32, threshold: f32) {
        if score.is_finite() && logit.is_finite() && threshold.is_finite() {
            self.score = Some(score);
            self.logit = Some(logit);
            self.threshold_logit = Some(threshold);
        } else {
            self.error = Some("model returned a non-finite score".into());
        }
    }

    /// The edit check's logit is above the cutoff of its views.
    fn edit_flagged(&self) -> bool {
        self.edit_logit.is_some_and(|l| l > detector::edit_check_cutoff(self.edit_views))
    }

    /// Flagged by the usual decision or the edit check: the face check does
    /// not look at such a photo.
    fn flagged(&self) -> bool {
        self.score.is_some_and(|s| s > self.cutoff) || self.edit_flagged()
    }

    fn write(&self, out: &mut impl Write, json: bool) -> Result<()> {
        let path = self.path.to_string_lossy();
        let Some(score) = self.score else {
            let error = self.error.as_deref().unwrap_or("could not decode");
            if json {
                let mut object = serde_json::json!({"path": path, "kind": self.kind, "error": error});
                if let Some(assessed) = &self.assessed {
                    object["assessed"] = serde_json::to_value(assessed)?;
                }
                writeln!(out, "{object}")?;
            } else {
                writeln!(out, "{:<14} {:>5}  {path}  [{error}]", "unreadable", "-")?;
            }
            return Ok(());
        };
        let edit_cutoff = detector::edit_check_cutoff(self.edit_views);
        let edit_flagged = self.edit_flagged();
        let face_flagged = self.face.is_some_and(|f| f.flagged());
        let (verdict, label) = match self.coverage {
            Some(c) if !c.complete => ("inconclusive", "INCONCLUSIVE"),
            _ if score > self.cutoff || edit_flagged || face_flagged => ("ai-generated", "AI-GENERATED"),
            _ => ("likely-real", "likely real"),
        };
        if json {
            let mut object = serde_json::json!({
                "path": path, "kind": self.kind, "verdict": verdict, "score": score,
                "logit": self.logit, "threshold_logit": self.threshold_logit,
                "profile": self.profile, "second_opinion": self.second_opinion
            });
            if let Some(label) = self.fixture_label {
                object["fixture_label"] = label.into();
            }
            if self.turbo {
                object["mode"] = "turbo".into();
            }
            if self.cutoff != 0.5 {
                object["cutoff"] = self.cutoff.into();
            }
            if let Some(views) = self.views {
                object["views"] = views.into();
            }
            if let Some(quality) = self.jpeg_quality {
                object["jpeg_quality"] = quality.into();
            }
            if let Some(logit) = self.edit_logit {
                object["edit_logit"] = logit.into();
                object["edit_cutoff"] = edit_cutoff.into();
                object["edit_views"] = self.edit_views.into();
                object["edit_flagged"] = edit_flagged.into();
            }
            if let Some(face) = self.face {
                object["face_check"] = face.json();
            }
            if let Some(c) = self.coverage {
                object["frames"] = c.frames.into();
                object["frames_expected"] = c.frames_expected.into();
                object["duration_s"] = c.duration.into();
                object["analysed_until_s"] = c.until.into();
                object["complete"] = c.complete.into();
            }
            if let Some(reason) = self.review {
                review::annotate(&mut object, reason);
            }
            if let Some(covered) = &self.covered {
                object["coverage_mode"] = covered.mode.name().into();
                if let Some(cuts) = &covered.cuts {
                    object["cuts_s"] = cuts.clone().into();
                }
                object["segments"] = covered
                    .windows
                    .iter()
                    .map(|w| {
                        serde_json::json!({
                            "name": w.name, "start_s": w.start, "end_s": w.end,
                            "frames": w.logits.len(), "frames_expected": w.expected,
                            "score": w.score, "logit": w.logit,
                            "sampled_s": w.times, "frame_logits": w.logits
                        })
                    })
                    .collect::<Vec<_>>()
                    .into();
            }
            if let Some(assessed) = &self.assessed {
                object["assessed"] = serde_json::to_value(assessed)?;
            }
            writeln!(out, "{object}")?;
            return Ok(());
        }
        write!(out, "{label:<14} {score:>5.3}  {path}")?;
        if let Some(c) = self.coverage {
            write!(out, "  [")?;
            if let (Some(until), Some(duration)) = (c.until, c.duration) {
                write!(out, "sampled through {until:.1} s of {duration:.1} s, ")?;
            }
            if c.complete {
                write!(out, "{} frames]", c.frames)?;
            } else {
                write!(
                    out,
                    "decoding stopped after {} of {} frames]",
                    c.frames, c.frames_expected
                )?;
            }
        }
        if edit_flagged {
            write!(out, "  [edit check: {:.2}]", self.edit_logit.unwrap_or(f32::NAN))?;
        }
        if let Some(FaceCheck::Scored(logit)) = self.face.filter(|f| f.flagged()) {
            write!(out, "  [face check: {logit:.2}]")?;
        }
        if let Some(Some(reason)) = self.review {
            write!(out, "  [needs review: {}]", reason.name().replace('_', " "))?;
        }
        if let Some(covered) = &self.covered {
            let windows: Vec<String> = covered
                .windows
                .iter()
                .map(|w| match w.score {
                    Some(score) => format!("{} {score:.3} ({} frames)", w.name, w.logits.len()),
                    None => format!("{} not sampled", w.name),
                })
                .collect();
            write!(out, "  {}: {}", covered.mode.name(), windows.join(", "))?;
        }
        writeln!(out)?;
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn photo(score: f32) -> Row {
        let mut row = Row::empty(Path::new("a.jpg"), "image", "default");
        row.set_score(score, 0.25, 1.5);
        row.views = Some(1);
        row
    }

    fn written(row: &Row, json: bool) -> String {
        let mut out = Vec::new();
        row.write(&mut out, json).unwrap();
        String::from_utf8(out).unwrap()
    }

    /// Without `--face-check` a row is written as before the flag existed:
    /// the lines are pinned here, key for key.
    #[test]
    fn a_row_without_the_face_check_is_written_as_before() {
        let row = photo(0.25);
        assert_eq!(written(&row, true), "{\"kind\":\"image\",\"logit\":0.25,\"path\":\"a.jpg\",\"profile\":\"default\",\"score\":0.25,\"second_opinion\":false,\"threshold_logit\":1.5,\"verdict\":\"likely-real\",\"views\":1}\n");
        assert_eq!(written(&row, false), "likely real    0.250  a.jpg\n");
    }

    /// The JPEG quality is written beside the score: a number, or null for
    /// a photo that is not a JPEG; without it the row is as before.
    #[test]
    fn a_row_says_its_jpeg_quality() {
        let mut row = photo(0.25);
        row.jpeg_quality = Some(Some(92));
        assert_eq!(written(&row, true), "{\"jpeg_quality\":92,\"kind\":\"image\",\"logit\":0.25,\"path\":\"a.jpg\",\"profile\":\"default\",\"score\":0.25,\"second_opinion\":false,\"threshold_logit\":1.5,\"verdict\":\"likely-real\",\"views\":1}\n");
        row.jpeg_quality = Some(None);
        assert!(written(&row, true).starts_with("{\"jpeg_quality\":null,\"kind\""));
        assert_eq!(written(&row, false), "likely real    0.250  a.jpg\n");
    }

    /// A face above the cutoff changes the verdict and nothing else: the
    /// score, logit and threshold are the ones the usual decision gave.
    #[test]
    fn a_flagged_face_changes_the_verdict_and_leaves_the_score() {
        let plain: serde_json::Value = serde_json::from_str(&written(&photo(0.25), true)).unwrap();
        let mut row = photo(0.25);
        row.face = Some(FaceCheck::Scored(7.5));
        let v: serde_json::Value = serde_json::from_str(&written(&row, true)).unwrap();
        assert_eq!(v["verdict"], "ai-generated");
        for key in ["score", "logit", "threshold_logit", "views", "second_opinion", "profile"] {
            assert_eq!(v[key], plain[key], "{key}");
        }
        assert_eq!(v["face_check"]["status"], "scored");
        assert_eq!(v["face_check"]["found"], true);
        assert_eq!(v["face_check"]["flagged"], true);
        assert_eq!(v["face_check"]["logit"], 7.5);
        assert!((v["face_check"]["cutoff"].as_f64().unwrap() - 6.328).abs() < 1e-6);
        assert_eq!(written(&row, false), "AI-GENERATED   0.250  a.jpg  [face check: 7.50]\n");
    }

    /// At or under the cutoff, with no face, or with a face too small, the
    /// verdict stays; the outcome is still reported.
    #[test]
    fn a_face_under_the_cutoff_or_no_face_leaves_the_verdict() {
        for (face, status, found) in [
            (FaceCheck::Scored(face::FACE_CUTOFF), "scored", Some(true)),
            (FaceCheck::NoFace, "no-face", Some(false)),
            (FaceCheck::Small, "too-small", Some(true)),
            (FaceCheck::Error, "error", None),
        ] {
            let mut row = photo(0.25);
            row.face = Some(face);
            let v: serde_json::Value = serde_json::from_str(&written(&row, true)).unwrap();
            assert_eq!(v["verdict"], "likely-real", "{status}");
            assert_eq!(v["face_check"]["status"], status);
            assert_eq!(v["face_check"]["flagged"], false, "{status}");
            assert_eq!(v["face_check"].get("found").and_then(|f| f.as_bool()), found, "{status}");
            assert_eq!(v["face_check"].get("logit").is_some(), status == "scored");
            assert_eq!(written(&row, false), "likely real    0.250  a.jpg\n", "{status}");
        }
    }

    /// A photo the usual decision or the edit check already flags is not
    /// looked at, and says so.
    #[test]
    fn an_already_flagged_photo_is_not_looked_at() {
        assert!(photo(0.75).flagged());
        assert!(!photo(0.5).flagged());
        let mut edited = photo(0.25);
        edited.edit_logit = Some(detector::EDIT_CHECK_CUTOFF + 0.5);
        assert!(edited.flagged());
        edited.edit_logit = Some(detector::EDIT_CHECK_CUTOFF);
        assert!(!edited.flagged());
        let mut row = photo(0.75);
        row.face = Some(FaceCheck::Skipped);
        let v: serde_json::Value = serde_json::from_str(&written(&row, true)).unwrap();
        assert_eq!(v["verdict"], "ai-generated");
        assert_eq!(v["face_check"], serde_json::json!({"status": "skipped", "flagged": false}));
    }

    /// `--precise` flags above t₂ (as f32), not at it, and leaves the score;
    /// the constant is t2.json's value.
    #[test]
    fn a_precise_row_is_flagged_above_t2_only() {
        assert!((PRECISE_CUTOFF as f64 - 0.9961553215980529).abs() < 1e-7);
        let mut row = photo(PRECISE_CUTOFF);
        row.precise();
        assert!(!row.flagged());
        let v: serde_json::Value = serde_json::from_str(&written(&row, true)).unwrap();
        assert_eq!(v["verdict"], "likely-real");
        assert_eq!(v["profile"], "precise");
        assert_eq!(v["cutoff"].as_f64(), Some(PRECISE_CUTOFF as f64));
        assert_eq!(v["score"].as_f64(), Some(PRECISE_CUTOFF as f64));
        let mut above = photo(f32::from_bits(PRECISE_CUTOFF.to_bits() + 1));
        above.precise();
        assert!(above.flagged());
        assert!(written(&above, false).starts_with("AI-GENERATED   0.996  a.jpg"));
        let mut middling = photo(0.9);
        assert!(middling.flagged());
        middling.precise();
        assert!(!middling.flagged());
        assert_eq!(written(&middling, false), "likely real    0.900  a.jpg\n");
    }

    /// `detect` run on `inputs` the way `tintype detect --device cpu
    /// <flags>` runs, with or without the assessment record, as its output.
    fn detect_output(flags: &[&str], inputs: &[PathBuf], record: bool, explain: bool) -> String {
        use clap::Parser;
        #[derive(Parser)]
        struct Cli {
            #[command(flatten)]
            options: ScanOptions,
        }
        let mut args = vec!["detect", "--device", "cpu", "--weights", "models/tintype.safetensors"];
        args.extend_from_slice(flags);
        let cli = Cli::try_parse_from(args).unwrap();
        let mut scan = Scan::new(cli.options, None, None).unwrap();
        scan.photo_second_bundled = true;
        scan.record = record;
        scan.explain = explain;
        let mut out = Vec::new();
        let inputs = inputs.iter().map(|p| Input::Media(p.clone())).collect();
        scan.run_chunk(inputs, false, &mut out, &mut Counts::default()).unwrap();
        String::from_utf8(out).unwrap()
    }

    /// The record adds `assessed` and nothing else: every other field of
    /// every row and the text lines are what they are without it, bit for
    /// bit, for photos (with the bundled second opinion and the JPEG-quality
    /// rule), clips with and without early exit, and an unreadable file.
    /// One file per run: on the macOS CPU engine a logit's last bits depend
    /// on what else is in its batch, so a run of several files need not
    /// repeat itself exactly, with or without the record.
    #[test]
    fn the_record_changes_no_score_or_verdict() {
        let dir = std::env::temp_dir().join(format!("tintype-record-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        let broken = dir.join("broken.png");
        std::fs::write(&broken, b"\x89PNG\r\n\x1a\n not an image").unwrap();
        let photos = ["site/assets/demo.png", "site/assets/share.jpg", "site/assets/kingfisher.webp"].map(PathBuf::from);
        let clips = ["tests/fixtures/video.mp4", "tests/fixtures/vp9.mp4", "tests/fixtures/vp9.webm"].map(PathBuf::from);
        let mut cases: Vec<(&[&str], Vec<PathBuf>)> = Vec::new();
        for path in photos.iter().chain(&clips).chain([&broken]) {
            cases.push((&[], vec![path.clone()]));
        }
        for path in &clips {
            cases.push((&["--all-views", "--frames", "4", "--max-seconds", "0"], vec![path.clone()]));
        }
        for (flags, inputs) in &cases {
            let (flags, inputs) = (*flags, inputs.as_slice());
            let with: Vec<serde_json::Value> = detect_output(&[&["--json"], flags].concat(), inputs, true, false).lines().map(|l| serde_json::from_str(l).unwrap()).collect();
            let without: Vec<serde_json::Value> = detect_output(&[&["--json"], flags].concat(), inputs, false, false).lines().map(|l| serde_json::from_str(l).unwrap()).collect();
            assert_eq!(with.len(), inputs.len());
            for (mut a, b) in with.into_iter().zip(without) {
                let record = a.as_object_mut().unwrap().remove("assessed").unwrap_or_else(|| panic!("no record in {a}"));
                assert_eq!(a, b, "{flags:?}");
                assert!(b.get("assessed").is_none());
                // A scored file's record says it was scored; an unreadable one's says why not.
                assert_eq!(record["scored"].as_bool(), Some(b.get("score").is_some()), "{record}");
                assert_eq!(record["kind"], b["kind"]);
                if let Some(error) = b.get("error") {
                    assert_eq!(&record["reason"], error);
                }
            }
            // `--explain` adds indented lines under each verdict line and changes none.
            let plain = detect_output(flags, inputs, false, false);
            let explained = detect_output(flags, inputs, true, true);
            let verdicts: Vec<&str> = explained.lines().filter(|l| !l.starts_with("    ")).collect();
            assert_eq!(verdicts, plain.lines().collect::<Vec<_>>());
            assert!(explained.lines().count() > plain.lines().count());
        }
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn the_face_stage_rows_map_onto_the_check() {
        let row = |status, logit| face::Row { path: PathBuf::new(), status, logit, crop: None, reencoded: None, face: None };
        assert_eq!(FaceCheck::of(&row("ok", Some(7.0))), FaceCheck::Scored(7.0));
        assert_eq!(FaceCheck::of(&row("ok", Some(f32::NAN))), FaceCheck::Error);
        assert_eq!(FaceCheck::of(&row("noface", None)), FaceCheck::NoFace);
        assert_eq!(FaceCheck::of(&row("small", None)), FaceCheck::Small);
        assert_eq!(FaceCheck::of(&row("unreadable", None)), FaceCheck::Error);
    }
}
