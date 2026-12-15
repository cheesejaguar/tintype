//! The assessment record of `detect`: for one file, what was looked at, how
//! much of it, what was planned and not looked at, and what the check
//! leaves out. It describes work already done. Building it runs no
//! inference and decodes nothing: it reads the logits, frame times and
//! sizes the scoring pass already has.
//!
//! The record never claims more than was checked. A view or frame is listed
//! as scored only when its logit is part of the score; frames are instants,
//! so a span between two scored frames is a span, not coverage of every
//! moment in it.
use crate::detector::{EarlyExit, ViewSpec};
use crate::image_io::Decoded;
use crate::video::VideoInfo;
use serde::Serialize;

/// One file's record: a scored photo, a scored clip, or a file that got no
/// score.
#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(untagged)]
pub enum Assessment {
    Photo(Photo),
    Video(Video),
    Unscored(Unscored),
}

/// A file that got no score: it could not be read or decoded, or it was
/// not scored for another stated reason. Nothing about it was assessed.
#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Unscored {
    pub kind: &'static str,
    pub scored: bool,
    pub reason: String,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Photo {
    pub kind: &'static str,
    pub scored: bool,
    pub input: PhotoInput,
    /// Every view the profile plans, in the order they are looked at.
    pub views: Vec<ViewLook>,
    pub early_exit: ExitRecord,
    pub coverage: PhotoCoverage,
    /// The planned views that are not part of the score, with the reason.
    pub missed: Vec<MissedView>,
    pub second_opinion: SecondOpinion,
    /// Whether the JPEG-quality rule shifted the score; absent when the
    /// profile has no such rule.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub jpeg_rule: Option<&'static str>,
    pub limits: Vec<String>,
}

/// The photo as decoded. Size and format are `null` only if decoding did
/// not report them.
#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct PhotoInput {
    pub format: Option<&'static str>,
    pub width: Option<u32>,
    pub height: Option<u32>,
    pub jpeg_quality: Option<u8>,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct ViewLook {
    pub name: String,
    /// What the view takes from the picture, and how it is resized.
    pub how: String,
    /// Whether the view's pixels were resampled rather than taken at
    /// native resolution; `null` when the picture's size is unknown.
    pub resampled: Option<bool>,
    pub scored: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub logit: Option<f32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub reason: Option<&'static str>,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct PhotoCoverage {
    pub views: usize,
    pub views_planned: usize,
    /// Share of the picture's area inside the scored whole-picture view (a
    /// centre square of the resized picture); `null` without one.
    pub whole_view_area: Option<f64>,
    /// Upper bound on the share of the picture's pixels seen at native
    /// resolution by the scored windows (they may overlap); `null` when
    /// none was scored at native resolution.
    pub native_area_at_most: Option<f64>,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct MissedView {
    pub view: String,
    pub reason: &'static str,
}

/// Early exit as it went for this file.
#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct ExitRecord {
    /// Early exit was in use for this file.
    pub ran: bool,
    /// It stopped before every planned view or frame was looked at.
    pub stopped: bool,
    /// Views (photos) or frames (clips) looked at.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub after: Option<usize>,
    /// When it stopped: the mean logit minus the threshold at that point.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub margin: Option<f32>,
    /// When it stopped: the distance from the threshold that point required.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub needed: Option<f32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub rule: Option<String>,
}

/// Whether a second network was asked about the file.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "kebab-case")]
pub enum SecondOpinion {
    /// It was asked, and its answer is part of the score.
    Used,
    /// It was available but not asked: the first score was outside its
    /// band (or, for a clip, the coverage was incomplete).
    NotAsked,
    /// It was asked and gave no result; the score is the first stage's.
    NoResult,
    /// No second network in this run.
    Off,
}

impl SecondOpinion {
    fn limit(self) -> &'static str {
        match self {
            SecondOpinion::Used => "second opinion used",
            SecondOpinion::NotAsked => "second opinion available but not asked",
            SecondOpinion::NoResult => "second opinion asked but gave no result",
            SecondOpinion::Off => "no second opinion",
        }
    }
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Video {
    pub kind: &'static str,
    pub scored: bool,
    pub input: VideoInput,
    pub sampling: VideoSampling,
    /// Every planned frame, in clip order.
    pub frames: Vec<FrameLook>,
    pub early_exit: ExitRecord,
    pub coverage: VideoCoverage,
    /// The planned frames that are not part of the score, with the reason.
    pub missed: Vec<MissedFrame>,
    pub second_opinion: SecondOpinion,
    pub limits: Vec<String>,
}

/// The clip as its container describes it. `container` is read from the
/// file's first bytes; the rest is what the decoder reported.
#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct VideoInput {
    pub container: Option<&'static str>,
    pub width: Option<u32>,
    pub height: Option<u32>,
    pub duration_s: Option<f64>,
    pub fps: Option<f64>,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct VideoSampling {
    /// `spread` (the default), or the `--coverage` mode.
    pub mode: &'static str,
    pub frames: usize,
    /// Only the first this many seconds are sampled; `null`: the whole clip.
    pub max_seconds: Option<f64>,
    pub views_per_frame: usize,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct FrameLook {
    pub index: usize,
    /// Where sampling aimed, in seconds from the first frame.
    pub target_s: f64,
    pub decoded: bool,
    /// Time of the frame decoded for this target, in seconds from the first
    /// frame: the decoder takes the frame nearest the target.
    pub time_s: Option<f64>,
    pub scored: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub views: Option<usize>,
    /// The mean of the frame's view logits.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub logit: Option<f32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub reason: Option<&'static str>,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct VideoCoverage {
    pub frames_planned: usize,
    pub frames_decoded: usize,
    pub frames_scored: usize,
    /// Different decoded frames among the scored ones: in a short clip two
    /// targets can fall on the same frame.
    pub distinct_frames: usize,
    /// First and last scored frame, seconds from the first frame.
    pub span_s: Option<[f64; 2]>,
    pub duration_s: Option<f64>,
    /// The span as a share of the duration. Frames are instants: this is
    /// how far apart the scored frames are, not how much of the clip was seen.
    pub share: Option<f64>,
    pub complete: bool,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct MissedFrame {
    pub frame: usize,
    pub target_s: f64,
    pub reason: &'static str,
}

/// Why a planned view or frame is not part of the score.
pub mod reason {
    /// Early exit had decided before it.
    pub const EARLY_EXIT: &str = "early-exit";
    /// The clip ended before the target (it is shorter than the sampling
    /// asked for); the verdict is complete without it.
    pub const PAST_END: &str = "past-end";
    /// Decoding stopped before the target although the clip is stated to
    /// run on (a damaged or cut-off file); the verdict is `inconclusive`.
    pub const DECODING_STOPPED: &str = "decoding-stopped";
}

/// Fixed limits.
pub mod limit {
    pub const ORIENTATION: &str = "orientation metadata ignored (pixels scored as stored)";
    pub const FIRST_FRAME: &str = "only the first frame or page of an animated or multi-page file";
    pub const CREDENTIALS: &str = "content credentials (C2PA) not checked by this command";
    pub const INSTANTS: &str = "frames are single instants: what lies between them was not looked at";
    pub const INDEPENDENT: &str = "frames scored independently (no motion model)";
    pub const AUDIO: &str = "audio not checked";
    pub const ROTATION: &str = "rotation metadata ignored (frames scored as stored)";
}

/// What a photo's record is built from.
pub struct PhotoFacts<'a> {
    pub decoded: Option<Decoded>,
    /// `Some(None)`: not a JPEG; `None`: not read.
    pub jpeg_quality: Option<Option<u8>>,
    /// The profile's views, in its own order.
    pub views: &'a [ViewSpec],
    /// The early exit that ran, if any: the logits are then in its looking order.
    pub exit: Option<&'a EarlyExit>,
    /// The logits that make up the score.
    pub logits: &'a [f32],
    /// The threshold on their mean.
    pub threshold: f32,
    pub second_opinion: SecondOpinion,
    /// `None`: no JPEG-quality rule in this profile; otherwise whether it applied.
    pub jpeg_rule: Option<bool>,
}

/// A view's name, and what it takes from a picture of `size`, if known.
pub fn view_name(v: ViewSpec) -> String {
    match v {
        ViewSpec::Fit { .. } => "whole".into(),
        ViewSpec::Native { .. } => "centre".into(),
        ViewSpec::NativeRich { rank, .. } => format!("textured-{}", rank + 1),
        ViewSpec::NativeAt { fx, fy, .. } => format!("at-{fx}-{fy}"),
        ViewSpec::FitPillow { .. } => "whole-pillow".into(),
        ViewSpec::SquashPillow { .. } => "squashed".into(),
        ViewSpec::ShortPillowBicubic { .. } => "short-side".into(),
        ViewSpec::ShortPillowBicubicAt { at, .. } => format!("short-side-at-{at}"),
        ViewSpec::CenterPad { .. } => "centre-padded".into(),
    }
}

fn ordinal(n: u32) -> String {
    const WORDS: [&str; 8] = ["", "second ", "third ", "fourth ", "fifth ", "sixth ", "seventh ", "eighth "];
    match WORDS.get(n.saturating_sub(1) as usize) {
        Some(w) => format!("{w}most"),
        None => format!("number {n} most"),
    }
}

/// How `v` takes its pixels from a picture of `size`, and whether they are
/// resampled (`None` when the size is unknown and that depends on it).
fn view_how(v: ViewSpec, size: Option<(u32, u32)>) -> (String, Option<bool>) {
    let short = size.map(|(w, h)| w.min(h));
    let small = |crop: u32| short.map(|s| s < crop);
    let upscaled = |crop: u32| format!("picture smaller than {crop} px: shorter side upscaled to {crop} px, centre {crop} px square");
    match v {
        ViewSpec::Fit { resize, crop } => {
            let same = short.map(|s| s == resize);
            let how = if same == Some(true) {
                format!("whole picture: centre {crop} px square of a picture whose shorter side is already {resize} px")
            } else {
                format!("whole picture: shorter side resized to {resize} px, then the centre {crop} px square")
            };
            (how, same.map(|s| !s))
        }
        ViewSpec::Native { crop } => match small(crop) {
            Some(true) => (upscaled(crop), Some(true)),
            s => (format!("centre {crop} px square at native resolution"), s),
        },
        ViewSpec::NativeRich { crop, rank } => match small(crop) {
            Some(true) => (upscaled(crop), Some(true)),
            s => (format!("{crop} px square at native resolution, the {} textured", ordinal(rank + 1)), s),
        },
        ViewSpec::NativeAt { crop, fx, fy } => match small(crop) {
            Some(true) => (upscaled(crop), Some(true)),
            s => (format!("{crop} px square at native resolution centred at {:.1}%, {:.1}%", fx as f64 / 10.0, fy as f64 / 10.0), s),
        },
        ViewSpec::FitPillow { resize, crop } => (format!("whole picture: shorter side resized to {resize} px (Pillow), then the centre {crop} px square"), Some(true)),
        ViewSpec::SquashPillow { size } => (format!("whole picture squashed to {size} x {size} px"), Some(true)),
        ViewSpec::ShortPillowBicubic { size } => (format!("shorter side resized to {size} px, then the centre {size} px square"), Some(true)),
        ViewSpec::ShortPillowBicubicAt { size, at } => (format!("shorter side resized to {size} px, then a {size} px square {:.1}% along the longer side", at as f64 / 10.0), Some(true)),
        ViewSpec::CenterPad { crop } => (format!("centre {crop} px square at native resolution, padded with black"), Some(false)),
    }
}

/// Share of a `w` x `h` picture's area inside a `Fit { resize, crop }` view:
/// the centre `crop` square of the picture resized to a shorter side of `resize`.
fn whole_view_area(resize: u32, crop: u32, w: u32, h: u32) -> f64 {
    let (short, long) = (w.min(h) as f64, w.max(h) as f64);
    let (r, c) = (resize as f64, crop as f64);
    let long_resized = long * r / short;
    (c.min(r) / r) * (c.min(long_resized) / long_resized)
}

fn round(x: f64, places: i32) -> f64 {
    let k = 10f64.powi(places);
    (x * k).round() / k
}

fn mean(xs: &[f32]) -> f32 {
    xs.iter().sum::<f32>() / xs.len().max(1) as f32
}

/// The early-exit record for `n` units looked at out of `planned`.
fn exit_record(exit: Option<&EarlyExit>, logits: &[f32], planned: usize, stopped: bool, threshold: f32, unit: &str) -> ExitRecord {
    let Some(exit) = exit else {
        return ExitRecord { ran: false, stopped: false, after: None, margin: None, needed: None, rule: None };
    };
    let n = logits.len();
    let stage = exit.stages.iter().find(|s| s.views == n).filter(|_| stopped);
    let Some(stage) = stage else {
        return ExitRecord { ran: true, stopped: false, after: Some(n), margin: None, needed: None, rule: None };
    };
    let margin = mean(logits) - threshold;
    let (needed, side) = if margin >= 0.0 { (stage.above, "above") } else { (stage.below, "below") };
    let rule = format!("stopped after {n} of {planned} {unit}: the mean logit was {:.2} {side} the threshold, and this check stops at {needed}", margin.abs());
    ExitRecord { ran: true, stopped: true, after: Some(n), margin: Some(margin), needed: Some(needed), rule: Some(rule) }
}

pub fn photo(f: PhotoFacts) -> Photo {
    let size = f.decoded.map(|d| (d.width, d.height));
    let order: Vec<usize> = match f.exit {
        Some(e) => e.order.clone(),
        None => (0..f.views.len()).collect(),
    };
    let n = f.logits.len();
    let stopped = f.exit.is_some() && n < f.views.len();
    let mut views = Vec::with_capacity(order.len());
    let mut missed = Vec::new();
    let (mut whole, mut native) = (None::<f64>, 0f64);
    let mut any_native = false;
    for (j, &k) in order.iter().enumerate() {
        let v = f.views[k];
        let name = view_name(v);
        let (how, resampled) = view_how(v, size);
        let scored = j < n;
        if scored {
            if let (Some((w, h)), ViewSpec::Fit { resize, crop }) = (size, v) {
                whole = Some(whole.unwrap_or(0.0).max(whole_view_area(resize, crop, w, h)));
            }
            if let (Some((w, h)), Some(false)) = (size, resampled) {
                if matches!(v, ViewSpec::Native { .. } | ViewSpec::NativeRich { .. } | ViewSpec::NativeAt { .. } | ViewSpec::CenterPad { .. }) {
                    let crop = crate::image_io::View::from(v).size() as f64;
                    native += crop * crop / (w as f64 * h as f64);
                    any_native = true;
                }
            }
        } else {
            missed.push(MissedView { view: name.clone(), reason: reason::EARLY_EXIT });
        }
        views.push(ViewLook {
            name,
            how,
            resampled,
            scored,
            logit: scored.then(|| f.logits[j]),
            reason: (!scored).then_some(reason::EARLY_EXIT),
        });
    }
    let format = f.decoded.and_then(|d| d.format);
    let mut limits = vec![limit::ORIENTATION.to_string()];
    if matches!(format, Some("gif" | "webp" | "tiff")) {
        limits.push(limit::FIRST_FRAME.into());
    }
    limits.push(limit::CREDENTIALS.into());
    limits.push(f.second_opinion.limit().into());
    Photo {
        kind: "image",
        scored: true,
        input: PhotoInput { format, width: size.map(|s| s.0), height: size.map(|s| s.1), jpeg_quality: f.jpeg_quality.flatten() },
        early_exit: exit_record(f.exit, f.logits, f.views.len(), stopped, f.threshold, "views"),
        coverage: PhotoCoverage {
            views: n,
            views_planned: f.views.len(),
            whole_view_area: whole.map(|a| round(a, 4)),
            native_area_at_most: any_native.then(|| round(native.min(1.0), 4)),
        },
        views,
        missed,
        second_opinion: f.second_opinion,
        jpeg_rule: f.jpeg_rule.map(|applied| if applied { "applied" } else { "not-applied" }),
        limits,
    }
}

/// One scored frame: which planned frame it is, its mean logit, and how
/// many views it was scored on.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ScoredFrame {
    pub planned: usize,
    pub logit: f32,
    pub views: usize,
}

/// What a clip's record is built from.
pub struct VideoFacts<'a> {
    pub container: Option<&'static str>,
    pub info: Option<VideoInfo>,
    /// `spread`, or the `--coverage` mode's name.
    pub mode: &'static str,
    /// `None`: the whole clip is sampled.
    pub max_seconds: Option<f64>,
    pub views_per_frame: usize,
    /// Where sampling aimed for each planned frame, seconds from the first frame.
    pub targets: &'a [f64],
    /// For each planned frame, the time of the frame decoded for it.
    pub decoded: &'a [Option<f64>],
    /// The frames that make up the score, in the order they were scored.
    pub scored: &'a [ScoredFrame],
    /// The early exit that ran over the frames, if any.
    pub exit: Option<&'a EarlyExit>,
    /// Early exit stopped before every planned frame was looked at.
    pub stopped: bool,
    pub threshold: f32,
    /// The verdict had the frames it needed (not `inconclusive`).
    pub complete: bool,
    pub second_opinion: SecondOpinion,
}

/// Times to the microsecond: decoders report them as floats.
fn time(t: f64) -> f64 {
    round(t, 6)
}

pub fn video(f: VideoFacts) -> Video {
    let duration = f.info.map(|i| i.duration).filter(|d| d.is_finite() && *d > 0.0);
    let planned = f.targets.len();
    let mut frames: Vec<FrameLook> = f
        .targets
        .iter()
        .enumerate()
        .map(|(k, &t)| {
            let at = f.decoded.get(k).copied().flatten();
            FrameLook { index: k, target_s: time(t), decoded: at.is_some(), time_s: at.map(time), scored: false, views: None, logit: None, reason: None }
        })
        .collect();
    for s in f.scored {
        if let Some(fr) = frames.get_mut(s.planned) {
            fr.scored = true;
            fr.views = Some(s.views);
            fr.logit = Some(s.logit);
        }
    }
    let why = if f.stopped {
        reason::EARLY_EXIT
    } else if f.complete {
        reason::PAST_END
    } else {
        reason::DECODING_STOPPED
    };
    let mut missed = Vec::new();
    for fr in frames.iter_mut().filter(|fr| !fr.scored) {
        fr.reason = Some(why);
        missed.push(MissedFrame { frame: fr.index, target_s: fr.target_s, reason: why });
    }
    // When each scored frame is: the decoder's time, or else where sampling aimed.
    let at = |k: usize| f.decoded.get(k).copied().flatten().or_else(|| f.targets.get(k).copied());
    let times: Vec<f64> = f.scored.iter().filter_map(|s| at(s.planned)).collect();
    let span = (!times.is_empty()).then(|| [times.iter().copied().fold(f64::INFINITY, f64::min), times.iter().copied().fold(f64::NEG_INFINITY, f64::max)]);
    let mut distinct: Vec<f64> = f.scored.iter().filter_map(|s| f.decoded.get(s.planned).copied().flatten()).collect();
    let unknown = f.scored.len() - distinct.len();
    distinct.sort_by(f64::total_cmp);
    distinct.dedup();
    let logits: Vec<f32> = f.scored.iter().map(|s| s.logit).collect();
    let mut limits = Vec::new();
    if let Some(m) = f.max_seconds.filter(|m| *m > 0.0) {
        if duration.is_none_or(|d| d > m) {
            limits.push(format!("only the first {} s sampled", round(m, 3)));
        }
    }
    limits.extend([limit::INSTANTS, limit::INDEPENDENT, limit::AUDIO, limit::ROTATION, limit::CREDENTIALS, f.second_opinion.limit()].map(String::from));
    Video {
        kind: "video",
        scored: true,
        input: VideoInput {
            container: f.container,
            width: f.info.map(|i| i.width).filter(|&w| w > 0),
            height: f.info.map(|i| i.height).filter(|&h| h > 0),
            duration_s: duration.map(time),
            fps: f.info.map(|i| i.fps).filter(|r| r.is_finite() && *r > 0.0).map(|r| round(r, 3)),
        },
        sampling: VideoSampling { mode: f.mode, frames: planned, max_seconds: f.max_seconds.filter(|m| *m > 0.0), views_per_frame: f.views_per_frame },
        early_exit: exit_record(f.exit, &logits, planned, f.stopped, f.threshold, "frames"),
        coverage: VideoCoverage {
            frames_planned: planned,
            frames_decoded: frames.iter().filter(|fr| fr.decoded).count(),
            frames_scored: f.scored.len(),
            distinct_frames: distinct.len() + unknown,
            span_s: span.map(|[a, b]| [time(a), time(b)]),
            duration_s: duration.map(time),
            share: span.zip(duration).map(|([a, b], d)| round(((b - a) / d).clamp(0.0, 1.0), 4)),
            complete: f.complete,
        },
        frames,
        missed,
        second_opinion: f.second_opinion,
        limits,
    }
}

pub fn unscored(kind: &'static str, reason: &str) -> Unscored {
    Unscored { kind, scored: false, reason: reason.to_string() }
}

/// The container of a clip, from its first bytes: `mp4` or `mov` (an ISO
/// base media file, by its major brand), `webm` or `matroska`.
pub fn container_of(head: &[u8]) -> Option<&'static str> {
    if head.len() >= 12 && &head[4..8] == b"ftyp" {
        return Some(if &head[8..12] == b"qt  " { "mov" } else { "mp4" });
    }
    if head.starts_with(&[0x1A, 0x45, 0xDF, 0xA3]) {
        return Some(if head.windows(4).any(|w| w == b"webm") { "webm" } else { "matroska" });
    }
    None
}

/// The first bytes of a file, enough for [`container_of`].
pub fn head_of(path: &std::path::Path) -> Vec<u8> {
    use std::io::Read;
    let mut head = Vec::with_capacity(64);
    if let Ok(f) = std::fs::File::open(path) {
        let _ = f.take(64).read_to_end(&mut head);
    }
    head
}

fn percent(share: f64) -> String {
    let p = share * 100.0;
    if p >= 10.0 {
        format!("{p:.0}%")
    } else if p >= 1.0 {
        format!("{p:.1}%")
    } else {
        format!("{p:.2}%")
    }
}

/// A short list: every item up to `max`, then how many more.
fn listed(items: &[String], max: usize, unit: &str) -> String {
    if items.len() <= max {
        format!("{}{unit}", items.join(", "))
    } else {
        format!("{}{unit} and {} more", items[..max].join(", "), items.len() - max)
    }
}

fn plural(n: usize, one: &str, many: &str) -> String {
    format!("{n} {}", if n == 1 { one } else { many })
}

impl Assessment {
    /// The record in a few lines of text, for `detect --explain`.
    pub fn explain(&self) -> Vec<String> {
        match self {
            Assessment::Unscored(u) => vec![format!("nothing assessed: {}", u.reason)],
            Assessment::Photo(p) => {
                let mut input = vec![p.input.format.unwrap_or("unknown format").to_string()];
                if let (Some(w), Some(h)) = (p.input.width, p.input.height) {
                    input.push(format!("{w} x {h} px"));
                }
                if let Some(q) = p.input.jpeg_quality {
                    input.push(format!("JPEG quality {q}"));
                }
                let used: Vec<String> = p.views.iter().filter(|v| v.scored).map(|v| format!("{} {:.2}", v.name, v.logit.unwrap_or(f32::NAN))).collect();
                let mut looked = format!("looked at: {} of {} views (logits: {})", p.coverage.views, p.coverage.views_planned, used.join(", "));
                if p.early_exit.stopped {
                    looked.push_str(&format!("; early exit after {}", plural(p.coverage.views, "view", "views")));
                }
                let mut lines = vec![format!("input: {}", input.join(", ")), looked];
                let mut cover = Vec::new();
                if let Some(a) = p.coverage.whole_view_area {
                    cover.push(format!("whole-picture view {} of the area, resampled", percent(a)));
                }
                if let Some(a) = p.coverage.native_area_at_most {
                    cover.push(format!("native-resolution windows at most {} of the pixels", percent(a)));
                }
                if !cover.is_empty() {
                    lines.push(format!("coverage: {}", cover.join("; ")));
                }
                if !p.missed.is_empty() {
                    let names: Vec<String> = p.missed.iter().map(|m| m.view.clone()).collect();
                    lines.push(format!("not looked at: {} (early exit)", names.join(", ")));
                }
                lines.push(format!("limits: {}", p.limits.join("; ")));
                lines
            }
            Assessment::Video(v) => {
                let mut input = vec![v.input.container.unwrap_or("unknown container").to_string()];
                if let (Some(w), Some(h)) = (v.input.width, v.input.height) {
                    input.push(format!("{w} x {h} px"));
                }
                if let Some(d) = v.input.duration_s {
                    input.push(format!("{d:.1} s"));
                }
                if let Some(r) = v.input.fps {
                    input.push(format!("{r} fps"));
                }
                let times: Vec<String> = v.frames.iter().filter(|f| f.scored).map(|f| format!("{:.2}", f.time_s.unwrap_or(f.target_s))).collect();
                let mut looked = format!(
                    "looked at: {} of {} planned frames, {} views each, at {}",
                    v.coverage.frames_scored,
                    v.coverage.frames_planned,
                    v.sampling.views_per_frame,
                    listed(&times, 8, " s")
                );
                if v.early_exit.stopped {
                    looked.push_str(&format!("; early exit after {}", plural(v.coverage.frames_scored, "frame", "frames")));
                }
                let mut lines = vec![format!("input: {}", input.join(", ")), looked];
                let mut cover = String::from("coverage: ");
                match (v.coverage.span_s, v.coverage.duration_s) {
                    (Some([a, b]), Some(d)) => cover.push_str(&format!("{a:.1}-{b:.1} s of {d:.1} s ({})", percent(v.coverage.share.unwrap_or(0.0)))),
                    (Some([a, b]), None) => cover.push_str(&format!("{a:.1}-{b:.1} s of a clip of unknown length")),
                    _ => cover.push_str("no frame scored"),
                }
                cover.push_str(&format!(", {}; frames are instants", plural(v.coverage.distinct_frames, "distinct frame", "distinct frames")));
                lines.push(cover);
                if !v.missed.is_empty() {
                    let mut counts: Vec<(&str, usize)> = Vec::new();
                    for m in &v.missed {
                        match counts.iter_mut().find(|(r, _)| *r == m.reason) {
                            Some(c) => c.1 += 1,
                            None => counts.push((m.reason, 1)),
                        }
                    }
                    let why: Vec<String> = counts.iter().map(|(r, n)| format!("{} {n}", r.replace('-', " "))).collect();
                    lines.push(format!("not looked at: {} ({})", plural(v.missed.len(), "frame", "frames"), why.join(", ")));
                }
                lines.push(format!("limits: {}", v.limits.join("; ")));
                lines
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::detector::{thorough_views, ExitStage};

    fn photo_facts<'a>(views: &'a [ViewSpec], exit: Option<&'a EarlyExit>, logits: &'a [f32]) -> PhotoFacts<'a> {
        PhotoFacts {
            decoded: Some(Decoded { format: Some("jpeg"), width: 4032, height: 3024 }),
            jpeg_quality: Some(Some(92)),
            views,
            exit,
            logits,
            threshold: 1.5,
            second_opinion: SecondOpinion::Off,
            jpeg_rule: Some(false),
        }
    }

    #[test]
    fn a_photo_decided_early_lists_the_views_it_used_and_the_rest_as_missed() {
        let views = thorough_views(224, 256);
        let exit = EarlyExit::standard();
        // Two views looked at, mean 4.6: 3.1 above the threshold of 1.5, past the second stage's 3.
        let p = photo(photo_facts(&views, Some(&exit), &[4.0, 5.2]));
        assert_eq!(p.views.iter().map(|v| (v.name.as_str(), v.scored)).collect::<Vec<_>>(), vec![
            ("textured-1", true), ("whole", true), ("centre", false), ("textured-2", false), ("textured-3", false), ("textured-4", false)
        ]);
        assert_eq!(p.views[0].logit, Some(4.0));
        assert_eq!(p.views[1].logit, Some(5.2));
        assert_eq!(p.missed.len(), 4);
        assert!(p.missed.iter().all(|m| m.reason == "early-exit"));
        assert!(p.early_exit.ran && p.early_exit.stopped);
        assert_eq!(p.early_exit.after, Some(2));
        assert_eq!(p.early_exit.needed, Some(3.0));
        assert!((p.early_exit.margin.unwrap() - 3.1).abs() < 1e-5);
        assert_eq!((p.coverage.views, p.coverage.views_planned), (2, 6));
        // The whole-picture view: a 4032 x 3024 picture resized to 341 x 256, centre 224 square: 224/256 by 224/341.33.
        assert!((p.coverage.whole_view_area.unwrap() - 0.5742).abs() < 1e-4, "{:?}", p.coverage);
        // One native window of 224 px in 12.2 million pixels.
        assert!((p.coverage.native_area_at_most.unwrap() - 0.0041).abs() < 1e-4, "{:?}", p.coverage);
        assert_eq!(p.views[0].resampled, Some(false));
        assert_eq!(p.views[1].resampled, Some(true));
        assert_eq!(p.input.jpeg_quality, Some(92));
        assert_eq!(p.jpeg_rule, Some("not-applied"));
        assert_eq!(p.limits, vec![limit::ORIENTATION, limit::CREDENTIALS, "no second opinion"]);
    }

    #[test]
    fn a_photo_without_early_exit_has_every_view_in_profile_order() {
        let views = thorough_views(224, 256);
        let logits = [0.5, 1.0, -1.0, 2.0, 0.0, 1.0];
        let p = photo(photo_facts(&views, None, &logits));
        assert_eq!(p.views.iter().map(|v| v.name.as_str()).collect::<Vec<_>>(), vec!["whole", "centre", "textured-1", "textured-2", "textured-3", "textured-4"]);
        assert!(p.views.iter().zip(logits).all(|(v, z)| v.scored && v.logit == Some(z)));
        assert!(p.missed.is_empty());
        assert_eq!(p.early_exit, ExitRecord { ran: false, stopped: false, after: None, margin: None, needed: None, rule: None });
        // Five native windows of 224 px.
        assert!((p.coverage.native_area_at_most.unwrap() - 5.0 * 224.0 * 224.0 / (4032.0 * 3024.0)).abs() < 1e-4);
    }

    #[test]
    fn early_exit_that_looked_at_everything_did_not_stop() {
        let views = thorough_views(224, 256);
        let exit = EarlyExit::standard();
        let p = photo(photo_facts(&views, Some(&exit), &[1.0, 1.2, 1.4, 1.6, 1.8, 2.0]));
        assert!(p.early_exit.ran && !p.early_exit.stopped);
        assert_eq!(p.early_exit.after, Some(6));
        assert!(p.missed.is_empty());
    }

    #[test]
    fn a_small_photo_says_its_native_views_were_upscaled() {
        let views = thorough_views(224, 256);
        let mut f = photo_facts(&views, None, &[0.0; 6]);
        f.decoded = Some(Decoded { format: Some("gif"), width: 200, height: 150 });
        let p = photo(f);
        assert!(p.views.iter().all(|v| v.resampled == Some(true)), "{:?}", p.views);
        assert!(p.views[1].how.starts_with("picture smaller than 224 px"));
        assert_eq!(p.coverage.native_area_at_most, None);
        assert!(p.limits.contains(&limit::FIRST_FRAME.to_string()));
        // A picture whose shorter side is already the resize target is not resampled.
        let mut f = photo_facts(&views, None, &[0.0; 6]);
        f.decoded = Some(Decoded { format: Some("png"), width: 300, height: 256 });
        assert_eq!(photo(f).views[0].resampled, Some(false));
    }

    #[test]
    fn a_photo_of_unknown_size_says_so() {
        let views = thorough_views(224, 256);
        let mut f = photo_facts(&views, None, &[0.0; 6]);
        f.decoded = None;
        let p = photo(f);
        assert_eq!((p.input.format, p.input.width, p.input.height), (None, None, None));
        assert_eq!(p.coverage.whole_view_area, None);
        assert_eq!(p.views[1].resampled, None);
    }

    fn clip(duration: f64, fps: f64) -> Option<VideoInfo> {
        Some(VideoInfo { width: 1920, height: 1080, duration, fps })
    }

    fn spread(span: f64, n: usize) -> Vec<f64> {
        (0..n).map(|k| k as f64 * span / n as f64).collect()
    }

    #[test]
    fn a_clip_decided_after_two_frames() {
        // A 44.3 s clip: sixteen targets over its first 30 s; the first half decoded; frames 0 and 7 scored.
        let targets = spread(30.0, 16);
        let decoded: Vec<Option<f64>> = (0..16).map(|k| (k < 8).then(|| targets[k] + 0.01)).collect();
        let scored = [ScoredFrame { planned: 0, logit: -3.0, views: 6 }, ScoredFrame { planned: 7, logit: -4.0, views: 6 }];
        let exit = EarlyExit::video_standard();
        let v = video(VideoFacts {
            container: Some("mp4"),
            info: clip(44.3, 30.0),
            mode: "spread",
            max_seconds: Some(30.0),
            views_per_frame: 6,
            targets: &targets,
            decoded: &decoded,
            scored: &scored,
            exit: Some(&exit),
            stopped: true,
            threshold: 1.0,
            complete: true,
            second_opinion: SecondOpinion::Off,
        });
        assert_eq!(v.frames.len(), 16);
        assert!(v.frames[0].scored && v.frames[7].scored);
        assert_eq!(v.frames[7].logit, Some(-4.0));
        assert_eq!(v.frames[7].views, Some(6));
        assert_eq!(v.frames[7].time_s, Some(13.135));
        // Decoded but not looked at, and not decoded at all: both early exit.
        assert!(v.frames[3].decoded && !v.frames[3].scored);
        assert!(!v.frames[12].decoded && v.frames[12].time_s.is_none());
        assert_eq!(v.missed.len(), 14);
        assert!(v.missed.iter().all(|m| m.reason == "early-exit"));
        assert_eq!(v.early_exit.after, Some(2));
        assert_eq!(v.early_exit.needed, Some(4.0));
        assert!((v.early_exit.margin.unwrap() + 4.5).abs() < 1e-6);
        let c = &v.coverage;
        assert_eq!((c.frames_planned, c.frames_decoded, c.frames_scored, c.distinct_frames), (16, 8, 2, 2));
        assert_eq!(c.span_s, Some([0.01, 13.135]));
        assert!((c.share.unwrap() - 0.2963).abs() < 1e-4);
        assert_eq!(v.limits[0], "only the first 30 s sampled");
        assert!(v.limits.iter().any(|l| l == limit::AUDIO) && v.limits.iter().any(|l| l == limit::INDEPENDENT));
        let text = Assessment::Video(v).explain();
        assert!(text[1].contains("2 of 16 planned frames") && text[1].contains("early exit after 2 frames"), "{text:?}");
        assert_eq!(text[3], "not looked at: 14 frames (early exit 14)");
    }

    #[test]
    fn a_short_clip_misses_its_last_target_past_the_end() {
        // Twelve frames at 12 fps: the sixteenth target (0.9375 s) lies after the last frame (0.917 s).
        let targets = spread(1.0, 16);
        let frame = |t: f64| ((t * 12.0).ceil() / 12.0).min(11.0 / 12.0);
        let decoded: Vec<Option<f64>> = (0..16).map(|k| (k < 15).then(|| frame(targets[k]))).collect();
        let scored: Vec<ScoredFrame> = (0..15).map(|k| ScoredFrame { planned: k, logit: 0.0, views: 6 }).collect();
        let v = video(VideoFacts {
            container: Some("mp4"),
            info: clip(1.0, 12.0),
            mode: "spread",
            max_seconds: Some(30.0),
            views_per_frame: 6,
            targets: &targets,
            decoded: &decoded,
            scored: &scored,
            exit: None,
            stopped: false,
            threshold: 0.0,
            complete: true,
            second_opinion: SecondOpinion::Off,
        });
        assert_eq!(v.missed, vec![MissedFrame { frame: 15, target_s: 0.9375, reason: "past-end" }]);
        assert!(!v.early_exit.ran);
        // Fifteen targets fall on fewer frames.
        assert!(v.coverage.distinct_frames < 15, "{:?}", v.coverage);
        // The clip is shorter than the cap: no "first 30 s" limit.
        assert!(!v.limits[0].starts_with("only the first"));
    }

    #[test]
    fn a_clip_cut_off_part_way_says_decoding_stopped() {
        let targets = spread(10.0, 16);
        let decoded: Vec<Option<f64>> = (0..16).map(|k| (k < 6).then(|| targets[k])).collect();
        let scored: Vec<ScoredFrame> = (0..6).map(|k| ScoredFrame { planned: k, logit: 1.0, views: 6 }).collect();
        let v = video(VideoFacts {
            container: None,
            info: clip(10.0, 30.0),
            mode: "spread",
            max_seconds: Some(30.0),
            views_per_frame: 6,
            targets: &targets,
            decoded: &decoded,
            scored: &scored,
            exit: None,
            stopped: false,
            threshold: 0.0,
            complete: false,
            second_opinion: SecondOpinion::NotAsked,
        });
        assert_eq!(v.missed.len(), 10);
        assert!(v.missed.iter().all(|m| m.reason == "decoding-stopped"));
        assert!(!v.coverage.complete);
        assert!(v.limits.contains(&"second opinion available but not asked".to_string()));
    }

    #[test]
    fn an_unreadable_file_gets_a_record_and_no_score() {
        let a = Assessment::Unscored(unscored("image", "decoding a.png: unexpected end of file"));
        let v = serde_json::to_value(&a).unwrap();
        assert_eq!(v, serde_json::json!({"kind": "image", "scored": false, "reason": "decoding a.png: unexpected end of file"}));
        assert_eq!(a.explain(), vec!["nothing assessed: decoding a.png: unexpected end of file"]);
    }

    #[test]
    fn containers_are_told_by_their_first_bytes() {
        assert_eq!(container_of(b"\0\0\0\x20ftypisom\0\0\x02\0"), Some("mp4"));
        assert_eq!(container_of(b"\0\0\0\x14ftypqt  \0\0\x02\0"), Some("mov"));
        assert_eq!(container_of(b"\x1a\x45\xdf\xa3\x9f\x42\x86\x81\x01\x42\x82\x84webm"), Some("webm"));
        assert_eq!(container_of(b"\x1a\x45\xdf\xa3\x9f\x42\x86\x81\x01\x42\x82\x88matroska"), Some("matroska"));
        assert_eq!(container_of(b"RIFF....AVI "), None);
        assert_eq!(container_of(b""), None);
    }

    #[test]
    fn a_stage_that_did_not_decide_is_not_reported_as_a_stop() {
        let exit = EarlyExit { order: vec![0, 1, 2], stages: vec![ExitStage { views: 1, below: 9.0, above: 9.0 }] };
        let r = exit_record(Some(&exit), &[0.5], 3, false, 0.0, "views");
        assert!(r.ran && !r.stopped && r.rule.is_none());
    }
}
