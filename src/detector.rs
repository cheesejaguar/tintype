//! The detector: weights + preprocessing views + calibration, and a
//! multi-threaded decode -> batch -> GPU scoring pipeline.
use crate::image_io::{self, Pixels, Rgb, View};
use crate::metrics::sigmoid;
#[cfg(target_os = "macos")]
use crate::mps::{Executable, Graph, Precision};
#[cfg(target_os = "macos")]
use crate::mps_vit::{build_head, build_vit_cls_with, Shared};
use crate::vit::VitConfig;
use crate::weights::Weights;
use anyhow::{Context, Result};
use serde::{Deserialize, Serialize};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicUsize, Ordering};

#[derive(Clone, Copy, Debug, Serialize, Deserialize, PartialEq)]
#[serde(rename_all = "snake_case")]
pub enum ViewSpec {
    Fit { resize: u32, crop: u32 },
    Native { crop: u32 },
    NativeAt { crop: u32, fx: u32, fy: u32 },
    NativeRich { crop: u32, rank: u32 },
    FitPillow { resize: u32, crop: u32 },
    SquashPillow { size: u32 },
    ShortPillowBicubic { size: u32 },
    ShortPillowBicubicAt { size: u32, at: u32 },
    CenterPad { crop: u32 },
}

impl From<ViewSpec> for View {
    fn from(v: ViewSpec) -> Self {
        match v {
            ViewSpec::Fit { resize, crop } => View::Fit { resize, crop },
            ViewSpec::Native { crop } => View::Native { crop },
            ViewSpec::NativeAt { crop, fx, fy } => View::NativeAt { crop, fx, fy },
            ViewSpec::NativeRich { crop, rank } => View::NativeRich { crop, rank },
            ViewSpec::FitPillow { resize, crop } => View::FitPillow { resize, crop },
            ViewSpec::SquashPillow { size } => View::SquashPillow { size },
            ViewSpec::ShortPillowBicubic { size } => View::ShortPillowBicubic { size },
            ViewSpec::ShortPillowBicubicAt { size, at } => View::ShortPillowBicubicAt { size, at },
            ViewSpec::CenterPad { crop } => View::CenterPad { crop },
        }
    }
}

/// Relative centres (thousandths) of the four off-centre native crops.
const QUADS: [(u32, u32); 4] = [(280, 280), (720, 280), (280, 720), (720, 720)];

/// The default views: the whole image, the centre native-resolution crop and
/// the four most textured native-resolution crops.
pub fn thorough_views(size: u32, fit_resize: u32) -> Vec<ViewSpec> {
    let mut v = vec![ViewSpec::Fit { resize: fit_resize, crop: size }, ViewSpec::Native { crop: size }];
    v.extend((0..4).map(|rank| ViewSpec::NativeRich { crop: size, rank }));
    v
}

/// The fast views: the whole image plus the single most textured native crop.
pub fn fast_views(size: u32, fit_resize: u32) -> Vec<ViewSpec> {
    vec![ViewSpec::Fit { resize: fit_resize, crop: size }, ViewSpec::NativeRich { crop: size, rank: 0 }]
}

/// A cheaper alternative view set with its own calibration.
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Profile {
    pub views: Vec<ViewSpec>,
    #[serde(default = "one")]
    pub logit_scale: f32,
    #[serde(default)]
    pub logit_bias: f32,
}

/// One checkpoint of the early exit: after `views` views, stop if their mean
/// logit is at least `above` over the decision threshold or at least `below`
/// under it.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct ExitStage {
    pub views: usize,
    pub below: f32,
    pub above: f32,
}

/// Early exit for the six-view photo profiles: the views are looked at in
/// `order`, and an image whose answer is already clear part-way through is
/// not shown the rest. The verdict and probability then come from
/// the views that were looked at.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct EarlyExit {
    /// Indices into the profile's view list, in the order they are looked at.
    pub order: Vec<usize>,
    pub stages: Vec<ExitStage>,
}

impl EarlyExit {
    /// The schedule fitted on the development sets: most textured native crop
    /// first, then the whole image, then the remaining crops, with a check
    /// after every view. The margins are the tightest that left pooled
    /// precision and recall on those sets where they were (within 0.001).
    pub fn standard() -> Self {
        Self {
            order: vec![2, 0, 1, 3, 4, 5],
            stages: vec![
                ExitStage { views: 1, below: 6.0, above: 6.0 },
                ExitStage { views: 2, below: 3.0, above: 3.0 },
                ExitStage { views: 3, below: 2.0, above: 2.0 },
                ExitStage { views: 4, below: 1.5, above: 1.5 },
                ExitStage { views: 5, below: 1.0, above: 1.0 },
            ],
        }
    }

    /// The schedule for clips, counted in frames: the first and last frame
    /// of the clip's first half, then two more from it, then the rest of it,
    /// then the second half. On the development clips it changed no verdict.
    /// Keeping to the first half first lets decoding stop there for the four
    /// clips in five that are decided by then.
    pub fn video_standard() -> Self {
        Self {
            order: vec![0, 7, 3, 5, 1, 2, 4, 6, 8, 12, 10, 14, 9, 13, 11, 15],
            stages: vec![ExitStage { views: 2, below: 4.0, above: 4.0 }, ExitStage { views: 4, below: 3.0, above: 3.0 }, ExitStage { views: 8, below: 3.0, above: 3.0 }],
        }
    }

    /// Whether to stop after `seen` (the logits of the views looked at so
    /// far), given the profile's threshold on the mean logit.
    pub fn decided(&self, seen: &[f32], threshold: f32) -> bool {
        let Some(st) = self.stages.iter().find(|st| st.views == seen.len()) else { return false };
        let margin = seen.iter().sum::<f32>() / seen.len() as f32 - threshold;
        margin >= st.above || margin <= -st.below
    }

    /// View counts at which the next decision is taken: each stage, then all.
    pub fn checkpoints(&self, total: usize) -> Vec<usize> {
        let mut c: Vec<usize> = self.stages.iter().map(|s| s.views).filter(|&v| v < total).collect();
        c.push(total);
        c
    }

    /// Whether this schedule was defined for the full set of sampled units.
    pub fn covers(&self, total: usize) -> bool {
        let mut order = self.order.clone();
        order.sort_unstable();
        order.into_iter().eq(0..total)
            && self.stages.iter().all(|s| s.views > 0 && s.views <= total)
            && self.stages.windows(2).all(|s| s[0].views < s[1].views)
    }

    /// The logits early exit would have looked at, from all of an image's
    /// view logits (in the profile's view order): the same arithmetic as
    /// running it.
    pub fn looked_at(&self, all: &[f32], threshold: f32) -> Vec<f32> {
        let mut seen = Vec::with_capacity(all.len());
        for n in self.checkpoints(all.len()) {
            while seen.len() < n {
                seen.push(all[self.order[seen.len()]]);
            }
            if self.decided(&seen, threshold) {
                break;
            }
        }
        seen
    }
}

/// Parse a comma-separated view list: `fit`, `native`, `quads` (four
/// off-centre native crops). Used to try alternative view sets.
pub fn parse_views(list: &str, size: u32, fit_resize: u32) -> Result<Vec<ViewSpec>> {
    let mut out = Vec::new();
    for tok in list.split(',').map(str::trim).filter(|t| !t.is_empty()) {
        match tok {
            "fit" => out.push(ViewSpec::Fit { resize: fit_resize, crop: size }),
            "native" => out.push(ViewSpec::Native { crop: size }),
            "quads" => out.extend(QUADS.map(|(fx, fy)| ViewSpec::NativeAt { crop: size, fx, fy })),
            t if t.starts_with("rich") => {
                let k: u32 = t[4..].parse().map_err(|_| anyhow::anyhow!("use richN, e.g. rich5"))?;
                out.extend((0..k).map(|rank| ViewSpec::NativeRich { crop: size, rank }));
            }
            "grid3" => {
                for fy in [200, 500, 800] {
                    for fx in [200, 500, 800] {
                        out.push(ViewSpec::NativeAt { crop: size, fx, fy });
                    }
                }
            }
            other => anyhow::bail!("unknown view `{other}` (use fit, native, quads, grid3)"),
        }
    }
    anyhow::ensure!(!out.is_empty(), "empty view list");
    Ok(out)
}

/// Optional second stage for video. A clip whose first-stage logit lies
/// strictly between `lo` and `hi` is also scored by the WaveRep network (its
/// released weights and pipeline: the first 64 frames at native resolution),
/// and it is flagged when the two clip logits add up to more than `threshold`.
/// Clips outside the band keep the first-stage verdict.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct SecondOpinion {
    pub lo: f32,
    pub hi: f32,
    pub threshold: f32,
}

impl SecondOpinion {
    pub fn wanted(&self, first_logit: f32) -> bool {
        first_logit > self.lo && first_logit < self.hi
    }

    /// P(AI-generated) for a clip inside the band, from both clip logits.
    pub fn probability(&self, first_logit: f32, second_logit: f32) -> f32 {
        sigmoid(0.5 * (first_logit + second_logit - self.threshold))
    }
}

/// Optional second stage for photos (`--photo-second-opinion`). A photo whose
/// first-stage logit lies strictly between `lo` and `hi` is also scored by
/// the Community Forensics network (its released 384-pixel weights and
/// preprocessing), and it is flagged when `weight` times the first logit plus
/// the second network's logit comes to more than `threshold`. Photos outside
/// the band keep the first-stage verdict.
///
/// Unlike the video band, this one is in calibrated logits: the logit of the
/// probability the default profile reports, so 0 is its decision threshold.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct PhotoSecondOpinion {
    pub lo: f32,
    pub hi: f32,
    pub weight: f32,
    pub threshold: f32,
}

impl PhotoSecondOpinion {
    pub fn wanted(&self, first_logit: f32) -> bool {
        first_logit > self.lo && first_logit < self.hi
    }

    /// P(AI-generated) for a photo inside the band, from both logits.
    pub fn probability(&self, first_logit: f32, second_logit: f32) -> f32 {
        sigmoid(0.5 * (self.weight * first_logit + second_logit - self.threshold))
    }

    /// P(AI-generated) for a photo the second network was not asked about:
    /// [`Self::probability`] with a neutral second logit, so that scores on
    /// the two sides of the band's edge are on one scale and a more confident
    /// photo never scores lower for being outside it. The verdict at 0.5 is
    /// the first stage's: a spec whose scale would change it keeps the first
    /// stage's own score (`docs/research/score-scale/PROTOCOL.md`).
    pub fn alone(&self, first_logit: f32) -> f32 {
        let scaled = 0.5 * (self.weight * first_logit - self.threshold);
        sigmoid(if (scaled > 0.0) == (first_logit > 0.0) { scaled } else { first_logit })
    }
}

/// The JPEG-quality rule (v0.6.0), defined on the default profile like the
/// second-opinion band: a photo file that is a JPEG of estimated quality
/// ([`crate::jpeg_quality`]) at most `max_quality` is flagged when its final
/// score is above `cutoff`, where every other photo needs 0.5. It is applied
/// as a shift of that photo's final calibrated logit by
/// [`JpegRule::shift`], so the cutoff stays 0.5 everywhere and order within
/// each group of photos is kept. Fitted on development sets and passed on
/// blind-2 (research record: `docs/generators/or26/diag/jpeg-rule-joint.md`,
/// `docs/results/detector-kpis/tpb-blind2/RESULT.md`, bar 3).
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct JpegRule {
    pub max_quality: u8,
    pub cutoff: f32,
}

impl JpegRule {
    /// Whether a photo of this estimated quality (`None`: not a JPEG) is in the rule's bin.
    pub fn applies(&self, quality: Option<u8>) -> bool {
        quality.is_some_and(|q| q <= self.max_quality)
    }

    /// ln((1 − cutoff) / cutoff): the logit shift under which a score above
    /// 0.5 is one that was above `cutoff`.
    pub fn shift(&self) -> f32 {
        let t = self.cutoff as f64;
        ((1.0 - t) / t).ln() as f32
    }

    /// The final calibrated logit of a photo of this quality.
    pub fn adjust(&self, calibrated: f32, quality: Option<u8>) -> f32 {
        if self.applies(quality) {
            calibrated + self.shift()
        } else {
            calibrated
        }
    }
}

/// Run the photo second stage: the photos whose first-stage calibrated logit
/// (`first`, `None` for an unreadable file) lies inside `band` are scored by
/// the Community Forensics network at `weights2`. Returns `(index,
/// probability)` for each of them that could be read, how many were asked
/// about, and the time taken.
pub fn photo_second_opinion(band: &PhotoSecondOpinion, weights2: &Path, paths: &[PathBuf], first: &[Option<f32>], device: Device, threads: usize) -> Result<(Vec<(usize, f32)>, usize, Timing)> {
    let wanted = first.iter().filter(|z| z.is_some_and(|z| band.wanted(z))).count();
    if wanted == 0 {
        return Ok((Vec::new(), 0, Timing { images: 0, wall_s: 0.0, model_s: 0.0 }));
    }
    let det = load_photo_second(weights2, 64.min(wanted), device)?;
    Ok(photo_second_opinion_with(&det, band, paths, first, threads))
}

/// File name of the bundled Community Forensics 384 px network: the photo
/// second opinion that `detect`, `batch` and `serve` give by default when it
/// is installed beside the photo weights.
pub const BUNDLED_PHOTO_SECOND: &str = "commfor-384.safetensors";

/// The bundled second network beside `weights`, if it is there and the
/// model's spec stores a band for it.
pub fn bundled_photo_second(weights: &Path, spec: &ModelSpec) -> Option<PathBuf> {
    spec.second_opinion?;
    let path = weights.parent()?.join(BUNDLED_PHOTO_SECOND);
    path.is_file().then_some(path)
}

/// The network of the photo second stage (Community Forensics, 384 px),
/// loaded for batches of up to `batch` photos. A process that scores more
/// than one chunk or request loads it once and passes it to
/// [`photo_second_opinion_with`]. Batches of many photos, as `batch` has,
/// are a whole number of runs of [`SECOND_RUN_VIEWS`] (64 photos become 63);
/// batches of 16 to 35, as `serve` has (32), run that many views at a time
/// too, so that a request's few photos in the band fill one short run.
/// Smaller batches, as `detect` has for a few photos, run whole.
pub fn load_photo_second(weights2: &Path, batch: usize, device: Device) -> Result<Detector> {
    let (batch, runs) = if batch >= SECOND_MANY_PHOTOS {
        (batch / SECOND_RUN_VIEWS * SECOND_RUN_VIEWS, SECOND_RUN_VIEWS)
    } else if batch >= 16 {
        (batch, SECOND_RUN_VIEWS)
    } else {
        (batch.max(1), 16)
    };
    let mut det = Detector::load(weights2, Some(ModelSpec::commfor(384)), batch, device)?;
    det.prefer_runs_of(runs);
    Ok(det)
}

/// From this many photos to a batch, the second network runs
/// [`SECOND_RUN_VIEWS`] at a time.
const SECOND_MANY_PHOTOS: usize = 4 * SECOND_RUN_VIEWS;

/// Views per GPU run of the second network. A batch is split into runs of
/// this size (see [`Detector::prefer_runs_of`]). At 384 pixels the network
/// is held up by memory traffic: a run's attention maps and activations
/// outgrow the GPU's caches as the run grows, and in a pipeline the CPU
/// competes for the same memory. On the M6, `tintype profile` gets 472 views
/// per second through runs of 9, 449 through 16 and 442 through 32; in
/// `batch` on TPB v1's speed sample, runs of 9 took about 4% off the whole
/// run against runs of 16 (`docs/benchmark/v1/speed/gpu-fed/`). Below nine
/// views the GPU picks other kernels and the logits change, so runs of 9
/// are the smallest kept (see [`gpu_runs`]).
pub const SECOND_RUN_VIEWS: usize = 9;

/// Views per GPU run of the photo network in `batch`, where its batches are
/// 64 views: for the same reason, runs of 16 views go through the GPU
/// faster than runs of 64 (1,497 views per second against 1,464 on their
/// own, and about 6% off the whole run on the speed sample), with the same
/// logits bit for bit.
pub const PHOTO_RUN_VIEWS: usize = 16;

/// Cutoff of the local-edit check, on the edit model's logit. Frozen on
/// development data before the blind reads (research `EDIT-HEAD.md`): a
/// photo is flagged when the usual decision flags it or this logit is
/// above the cutoff.
pub const EDIT_CHECK_CUTOFF: f32 = 3.2845;

/// Cutoff of the three-view edit check (`--edit-views 3`), on the highest
/// of the three logits. Frozen on development data before its blind read
/// (research `EDIT-HEAD.md`, `BLIND14.md`).
pub const EDIT_CHECK_CUTOFF_THREE: f32 = 3.5492;

/// The cutoff that goes with `views` views of the edit model.
pub fn edit_check_cutoff(views: usize) -> f32 {
    if views == 3 { EDIT_CHECK_CUTOFF_THREE } else { EDIT_CHECK_CUTOFF }
}

/// The local-edit network (see [`ModelSpec::edit_check`]), loaded for
/// batches of up to `batch` photos, each scored on `views` views (1 or 3).
pub fn load_edit_check(weights: &Path, batch: usize, device: Device, views: usize) -> Result<Detector> {
    let spec = if views == 3 { ModelSpec::edit_check_three() } else { ModelSpec::edit_check() };
    Detector::load(weights, Some(spec), batch.max(1), device)
}

/// The edit model's logit for each photo that could be read: the highest
/// over the views the network was loaded with.
pub fn edit_check_with(det: &Detector, paths: &[PathBuf], threads: usize) -> (Vec<Option<f32>>, Timing) {
    let (res, t) = det.score_files(paths, threads);
    (res.into_iter().map(|r| r.map(|l| l.iter().copied().fold(f32::NEG_INFINITY, f32::max))).collect(), t)
}

/// [`photo_second_opinion`] with the second network already loaded.
pub fn photo_second_opinion_with(det: &Detector, band: &PhotoSecondOpinion, paths: &[PathBuf], first: &[Option<f32>], threads: usize) -> (Vec<(usize, f32)>, usize, Timing) {
    photo_second_opinion_kept(det, band, paths, first, threads, &KeptPhotos::none())
}

/// Bytes of decoded photos that one first stage may keep for its second
/// opinion (see [`KeptPhotos`]).
pub const SECOND_KEPT_BYTES: usize = 512 << 20;

/// Decoded photos kept from the first stage for the second opinion, so that a
/// photo the second network is asked about is not decoded twice. At most
/// `budget` bytes of pixels are held at once: a photo that does not fit is
/// decoded again when it is asked for, as before. Its pixels are the same
/// either way, so no score depends on what was kept.
pub struct KeptPhotos {
    slots: Vec<std::sync::Mutex<Option<std::sync::Arc<Rgb>>>>,
    room: AtomicUsize,
}

impl KeptPhotos {
    /// Room for items `0..n`, holding at most `budget` bytes.
    pub fn new(n: usize, budget: usize) -> Self {
        Self { slots: (0..n).map(|_| std::sync::Mutex::new(None)).collect(), room: AtomicUsize::new(budget) }
    }

    /// Keeps nothing.
    pub fn none() -> Self {
        Self::new(0, 0)
    }

    /// Keep a copy of item `i`'s photo, if it fits in what is left.
    pub fn keep(&self, i: usize, image: &Rgb) {
        let bytes = image.data.len();
        let Some(slot) = self.slots.get(i) else { return };
        if bytes > 0 && self.reserve(bytes) {
            if let Some(old) = slot.lock().expect("kept photo").replace(std::sync::Arc::new(image.clone())) {
                self.room.fetch_add(old.data.len(), Ordering::AcqRel);
            }
        }
    }

    /// Keep item `i`'s photo itself, without copying it, if it fits in what
    /// is left, and hand it back as a frame for the first stage: shared with
    /// this keeper when it is kept, the photo alone otherwise. The pixels
    /// are the same either way.
    pub fn keep_shared(&self, i: usize, image: Rgb) -> crate::video::Frame {
        let bytes = image.data.len();
        let Some(slot) = self.slots.get(i) else { return crate::video::Frame::Rgb(image) };
        if bytes == 0 || !self.reserve(bytes) {
            return crate::video::Frame::Rgb(image);
        }
        let image = std::sync::Arc::new(image);
        if let Some(old) = slot.lock().expect("kept photo").replace(image.clone()) {
            self.room.fetch_add(old.data.len(), Ordering::AcqRel);
        }
        crate::video::Frame::Shared(image)
    }

    /// Take `bytes` from the room left, if there is that much.
    fn reserve(&self, bytes: usize) -> bool {
        let mut left = self.room.load(Ordering::Acquire);
        while let Some(rest) = left.checked_sub(bytes) {
            match self.room.compare_exchange_weak(left, rest, Ordering::AcqRel, Ordering::Acquire) {
                Ok(_) => return true,
                Err(now) => left = now,
            }
        }
        false
    }

    /// Item `i`'s kept photo, if there is one; its room is given back. A
    /// photo shared with a first stage that still holds it is copied.
    pub fn take(&self, i: usize) -> Option<Rgb> {
        self.take_shared(i).map(|image| std::sync::Arc::try_unwrap(image).unwrap_or_else(|shared| (*shared).clone()))
    }

    /// Item `i`'s kept photo as it is held, still shared with a first stage
    /// that holds it, so never copied; its room is given back.
    pub fn take_shared(&self, i: usize) -> Option<std::sync::Arc<Rgb>> {
        let image = self.slots.get(i)?.lock().expect("kept photo").take()?;
        self.room.fetch_add(image.data.len(), Ordering::AcqRel);
        Some(image)
    }

    /// Forget item `i`'s photo (it is not asked about).
    pub fn discard(&self, i: usize) {
        drop(self.take(i));
    }

    /// Item `i`'s photo: the kept one, or else `path` decoded again.
    fn take_or_load(&self, i: usize, path: &Path) -> Option<Rgb> {
        self.take(i).or_else(|| image_io::load(path).ok())
    }
}

/// [`photo_second_opinion_with`], taking each photo it is asked about from
/// `kept` where the first stage left it there.
pub fn photo_second_opinion_kept(det: &Detector, band: &PhotoSecondOpinion, paths: &[PathBuf], first: &[Option<f32>], threads: usize, kept: &KeptPhotos) -> (Vec<(usize, f32)>, usize, Timing) {
    let pick: Vec<usize> = (0..paths.len()).filter(|&i| first[i].is_some_and(|z| band.wanted(z))).collect();
    for (i, z) in first.iter().enumerate() {
        if !z.is_some_and(|z| band.wanted(z)) {
            kept.discard(i);
        }
    }
    if pick.is_empty() {
        return (Vec::new(), 0, Timing { images: 0, wall_s: 0.0, model_s: 0.0 });
    }
    let (res, t) = det.score_stream(pick.len(), threads, |j| kept.take_or_load(pick[j], &paths[pick[j]]).map(|im| vec![im]));
    let res: Vec<_> = res.into_iter().map(|r| r.map(|mut v| v.remove(0))).collect();
    let out = pick.iter().zip(res).filter_map(|(&i, r)| Some((i, band.probability(first[i]?, r?[0])))).collect();
    (out, pick.len(), t)
}

/// How clips are analysed: which frames, which views of each frame, and the
/// clip-level calibration.
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct VideoSpec {
    pub frames: usize,
    pub views: Vec<ViewSpec>,
    #[serde(default = "one")]
    pub logit_scale: f32,
    #[serde(default)]
    pub logit_bias: f32,
    /// Band and threshold of the optional second stage (`--second-opinion`).
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub second_opinion: Option<SecondOpinion>,
    /// Early exit over frames (see [`Detector::score_videos_adaptive`]);
    /// absent means every frame of every clip is looked at.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub early_exit: Option<EarlyExit>,
    /// When a clip is marked as needing review (see [`crate::review`]):
    /// the margin is on the clip's calibrated logit and the disagreement is
    /// among its frame logits. Absent means no clip is marked.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub review: Option<crate::review::Review>,
}

impl VideoSpec {
    /// One whole-frame view plus five native-resolution crops (centre and
    /// four quadrants) on each of 16 frames.
    pub fn standard(size: u32, fit_resize: u32) -> Self {
        Self { frames: 16, views: thorough_views(size, fit_resize), logit_scale: 1.0, logit_bias: 0.0, second_opinion: None, early_exit: None, review: None }
    }
}

/// Sidecar `<weights>.json` describing how to run a checkpoint.
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct ModelSpec {
    pub img: usize,
    pub views: Vec<ViewSpec>,
    /// Calibration applied to the mean logit: `p = sigmoid(scale * z + bias)`.
    #[serde(default = "one")]
    pub logit_scale: f32,
    #[serde(default)]
    pub logit_bias: f32,
    #[serde(default = "half")]
    pub threshold: f32,
    /// Prefix stripped from tensor names (e.g. `vit.` for upstream checkpoints).
    #[serde(default)]
    pub prefix: String,
    /// Video profile; absent means "treat frames like photos".
    #[serde(default)]
    pub video: Option<VideoSpec>,
    /// Two-view photo profile for when throughput matters more than recall.
    #[serde(default)]
    pub fast: Option<Profile>,
    /// Same views as the default profile, calibrated to flag more: for
    /// triage, where a missed fake costs more than a false alarm.
    #[serde(default)]
    pub sensitive: Option<Profile>,
    /// Same views again, calibrated to flag less: for when a positive
    /// verdict has to stand on its own.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub strict: Option<Profile>,
    /// Early exit for the six-view photo profiles; absent means every view
    /// of every image is looked at.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub early_exit: Option<EarlyExit>,
    /// Band and rule of the optional second stage for photos
    /// (`--photo-second-opinion`), defined on the default profile.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub second_opinion: Option<PhotoSecondOpinion>,
    /// The JPEG-quality rule, on the default profile's final score; absent
    /// means none.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub jpeg_rule: Option<JpegRule>,
    /// When a photo is marked as needing review (see [`crate::review`]),
    /// defined on the default profile like the second-opinion band: the
    /// margin is in its calibrated logits. Absent means no photo is marked
    /// unless `--review-margin` or `--review-disagreement` asks.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub review: Option<crate::review::Review>,
    /// Network architecture; empty means the ViT-S/16 Tintype ships.
    #[serde(default)]
    pub arch: String,
    /// Profiles (`photo`, `fast`, `video`) whose calibration in this spec was
    /// never fitted to these weights. `tintype interpolate` writes it beside
    /// the weights it makes, with the calibration reset to the identity;
    /// `calibrate` removes a profile from the list when it fits it. Absent
    /// for every finished model.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub uncalibrated: Option<Vec<String>>,
}
fn one() -> f32 {
    1.0
}
fn half() -> f32 {
    0.5
}

impl ModelSpec {
    /// The SwinV2 reference detector (`haywoodsloan/ai-image-detector-deploy`):
    /// squash to 256x256 with Pillow's bicubic filter; class 0 is "artificial".
    pub fn swinv2() -> Self {
        Self {
            img: 256,
            views: vec![ViewSpec::SquashPillow { size: 256 }],
            logit_scale: 1.0,
            logit_bias: 0.0,
            threshold: 0.5,
            prefix: String::new(),
            video: None,
            fast: None,
            sensitive: None,
            strict: None,
            early_exit: None,
            second_opinion: None,
            jpeg_rule: None,
            review: None,
            arch: "swinv2_large_w16_256".into(),
            uncalibrated: None,
        }
    }

    /// WaveRep's reference pipeline: 504 px centre crop (zero padded, no
    /// resizing) of each frame through a DINOv2 ViT-B/14 with registers.
    pub fn waverep() -> Self {
        Self {
            img: 504,
            views: vec![ViewSpec::CenterPad { crop: 504 }],
            logit_scale: 1.0,
            logit_bias: 0.0,
            threshold: 0.5,
            prefix: "model.".into(),
            video: None,
            fast: None,
            sensitive: None,
            strict: None,
            early_exit: None,
            second_opinion: None,
            jpeg_rule: None,
            review: None,
            arch: "vit_base_patch14_reg4_dinov2".into(),
            uncalibrated: None,
        }
    }

    /// The local-edit model (`--edit-check`): a DINOv2 ViT-B/14 with
    /// registers at 224 px, one logit, on the shorter side resized to 224
    /// with Pillow's bicubic filter and centre-cropped.
    pub fn edit_check() -> Self {
        Self { img: 224, views: vec![ViewSpec::ShortPillowBicubic { size: 224 }], prefix: String::new(), arch: "vit_base_patch14_reg4_dinov2".into(), ..Self::commfor(224) }
    }

    /// [`ModelSpec::edit_check`] on three squares of the same resize: both
    /// ends of the longer side and the centre (`--edit-views 3`). An edit
    /// near an end of a wide or tall photo is outside the centre square.
    pub fn edit_check_three() -> Self {
        let views = vec![ViewSpec::ShortPillowBicubicAt { size: 224, at: 0 }, ViewSpec::ShortPillowBicubic { size: 224 }, ViewSpec::ShortPillowBicubicAt { size: 224, at: 1000 }];
        Self { views, ..Self::edit_check() }
    }

    /// The Community Forensics baseline's own preprocessing.
    pub fn commfor(img: usize) -> Self {
        let resize = if img == 384 { 440 } else { 256 };
        Self { img, views: vec![ViewSpec::FitPillow { resize, crop: img as u32 }], logit_scale: 1.0, logit_bias: 0.0, threshold: 0.5, prefix: "vit.".into(), video: None, fast: None, sensitive: None, strict: None, early_exit: None, second_opinion: None, jpeg_rule: None, review: None, arch: String::new(), uncalibrated: None }
    }

    pub fn sidecar(weights: &Path) -> PathBuf {
        weights.with_extension("json")
    }

    pub fn load_for(weights: &Path) -> Result<Self> {
        let p = Self::sidecar(weights);
        Ok(serde_json::from_str(&std::fs::read_to_string(&p).with_context(|| format!("reading {}", p.display()))?)?)
    }

    pub fn save_for(&self, weights: &Path) -> Result<()> {
        Ok(std::fs::write(Self::sidecar(weights), serde_json::to_string_pretty(self)?)?)
    }

    /// One line for standard error when this spec's calibration was never
    /// fitted to its weights (see [`ModelSpec::uncalibrated`]): such a
    /// checkpoint still gives scores and verdicts, and nothing else in the
    /// output says that they are not at any false-positive target.
    pub fn uncalibrated_warning(&self, weights: &Path) -> Option<String> {
        let profiles = self.uncalibrated.as_ref().filter(|p| !p.is_empty())?;
        Some(format!("warning: {} is not calibrated ({}): its scores and verdicts are not at any false-positive target; fit it with `tintype calibrate --weights {}`", weights.display(), profiles.join(", "), weights.display()))
    }
}

/// The video checkpoint that goes with a photo checkpoint:
/// `<name>-video.safetensors` beside it when that exists, otherwise the photo
/// checkpoint itself (its own video profile).
pub fn video_weights_for(weights: &Path) -> std::path::PathBuf {
    let stem = weights.file_stem().and_then(|s| s.to_str()).unwrap_or("tintype");
    let sibling = weights.with_file_name(format!("{stem}-video.safetensors"));
    if sibling.exists() {
        sibling
    } else {
        weights.to_path_buf()
    }
}

#[derive(Clone)]
pub struct Preprocessor {
    views: Vec<View>,
    view_len: usize,
    #[cfg(target_os = "macos")]
    feed: Option<std::sync::Arc<PixelFeed>>,
}

impl Preprocessor {
    /// Write all views of `img` into `out` (`views * img * img * 3` bytes:
    /// interleaved 8-bit RGB, which is what the engines take).
    pub fn apply(&self, img: &Rgb, out: &mut [u8]) {
        for (crop, chunk) in self.crops(img).iter().zip(out.chunks_exact_mut(self.view_len)) {
            chunk.copy_from_slice(&crop.data);
        }
    }

    /// Bytes of one view in the form the engine is fed (see
    /// [`Detector::logits_fed`]).
    pub fn fed_len(&self) -> usize {
        #[cfg(target_os = "macos")]
        if let Some(f) = &self.feed {
            return self.view_len * f.width();
        }
        self.view_len
    }

    /// One crop in the form the engine is fed, written into `out`
    /// (`fed_len` bytes). Decode workers do this, so that putting a batch
    /// together is a plain copy.
    pub fn encode(&self, crop: &Rgb, out: &mut [u8]) {
        let start = std::time::Instant::now();
        #[cfg(target_os = "macos")]
        if let Some(f) = &self.feed {
            f.convert_view(&crop.data, out);
            return crate::stats::VIEWS_TIME.since(start);
        }
        out.copy_from_slice(&crop.data);
        crate::stats::VIEWS_TIME.since(start);
    }

    /// Every view of `img` in the form the engine is fed, one after another.
    pub fn encoded(&self, img: &Rgb) -> Vec<u8> {
        let n = self.fed_len();
        let mut out = vec![0u8; self.views.len() * n];
        for (crop, o) in self.crops(img).iter().zip(out.chunks_exact_mut(n)) {
            self.encode(crop, o);
        }
        out
    }

    /// Every view of `img` as a cropped image, in view order.
    pub fn crops(&self, img: &Rgb) -> Vec<Rgb> {
        self.plan(img).into_iter().map(|p| p.render(img)).collect()
    }

    /// What every view comes to on `img`, in view order, without cutting
    /// anything out yet. Views with equal entries have the same pixels.
    pub fn plan(&self, img: &Rgb) -> Vec<Pixels> {
        // Texture ranking is computed once and shared by all "rich" views.
        let need = self.views.iter().filter_map(|v| if let View::NativeRich { crop, rank } = v { Some((*crop, *rank as usize + 1)) } else { None }).max_by_key(|x| x.1);
        let rich = need.filter(|(crop, _)| img.w.min(img.h) >= *crop).map(|(crop, k)| image_io::rich_windows(img, crop, k));
        self.views.iter().map(|v| v.resolve(img, rich.as_deref())).collect()
    }

    /// The views of `img` that have to go through the network, one after
    /// another (in the engine's form when `fed`, as plain RGB otherwise), and
    /// for each view of the profile the index of its score among them. With
    /// `reuse`, views that come to the same pixels share one; without, every
    /// view is its own.
    fn distinct(&self, img: &Rgb, reuse: bool, fed: bool) -> (Vec<usize>, Vec<u8>) {
        let plan = self.plan(img);
        let n = if fed { self.fed_len() } else { self.view_len };
        let mut at: Vec<usize> = Vec::with_capacity(plan.len());
        let mut out = Vec::with_capacity(plan.len() * n);
        for (k, p) in plan.iter().enumerate() {
            match (0..k).find(|&j| reuse && plan[j] == *p) {
                Some(j) => at.push(at[j]),
                None => {
                    at.push(out.len() / n);
                    let crop = p.render(img);
                    if fed {
                        let start = out.len();
                        out.resize(start + n, 0);
                        self.encode(&crop, &mut out[start..]);
                    } else {
                        out.extend_from_slice(&crop.data);
                    }
                }
            }
        }
        crate::stats::REUSED_VIEWS.add(plan.len() - out.len() / n);
        (at, out)
    }
}

/// When views of one image that come to the same pixels (see
/// [`image_io::Pixels`]) are scored once, the score standing in the place of
/// each of them. The mean over views, the number of views looked at and the
/// early-exit checks are the same either way; only the repeated network runs
/// go.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ViewReuse {
    /// Wherever every score stays bit for bit what it was (the default): on
    /// the GPU engine and the pure-Rust CPU kernels, where a view's logit
    /// does not depend on what it is run with, always; with Accelerate, where
    /// it depends on the size of the run, only where every run holds a single
    /// view anyway (one photo going through early exit).
    WhenExact,
    /// Never: every view goes through the network.
    Never,
    /// Always. With Accelerate this moves logits by about 1e-6 where the
    /// default would not reuse, because runs get smaller.
    Always,
}

impl ViewReuse {
    /// `TINTYPE_VIEW_REUSE=off` or `=on` selects [`ViewReuse::Never`] or
    /// [`ViewReuse::Always`]; unset or anything else, the default. For
    /// checking that reuse leaves scores alone, and for measuring it.
    pub fn from_env() -> Self {
        match std::env::var("TINTYPE_VIEW_REUSE").as_deref() {
            Ok("off") => ViewReuse::Never,
            Ok("on") => ViewReuse::Always,
            _ => ViewReuse::WhenExact,
        }
    }
}

/// Where the network runs.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Device {
    /// Apple GPU through MPSGraph, half precision (fastest; macOS only).
    Gpu,
    /// Apple GPU, single precision.
    GpuF32,
    /// Portable CPU engine.
    Cpu,
    /// The CPU engine simulating eight-bit linear layers
    /// ([`crate::cpu_vit::Int8`]): for measuring what INT8 would do to the
    /// scores. Slower than [`Device::Cpu`], never chosen automatically.
    CpuInt8,
}

impl Device {
    /// Whether the network runs on the CPU engine.
    pub fn is_cpu(self) -> bool {
        matches!(self, Device::Cpu | Device::CpuInt8)
    }


    pub fn best() -> Self {
        #[cfg(target_os = "macos")]
        if objc2_metal::MTLCreateSystemDefaultDevice().is_some() {
            return Device::Gpu;
        }
        Device::Cpu
    }
}

enum Engine {
    #[cfg(target_os = "macos")]
    /// `runs` are the network compiled for one or more batch sizes, smallest
    /// first; the largest is the detector's batch. A run of fewer views goes
    /// through the smallest that holds them (see [`gpu_runs`]).
    /// `warm` is a first run on zeros still going on another thread (see
    /// [`Executable::warm_up`]); the first real run waits for it.
    Mps { g: Graph, runs: Vec<Executable>, pixels: std::sync::Arc<PixelFeed>, warm: Warm },
    /// The engine in `cpu_vit`: Accelerate on macOS, pure Rust elsewhere.
    Cpu { vit: crate::cpu_vit::CpuVit },
}

/// Turns interleaved 8-bit RGB into what the GPU graph takes: planar,
/// normalised values already in the graph's precision, by table lookup.
/// Half-precision values go across as they are, so the GPU neither receives
/// 32-bit floats nor has to cast them. Decode workers do the conversion.
#[cfg(target_os = "macos")]
pub struct PixelFeed {
    half: bool,
    lut16: [[u16; 256]; 3],
    lut32: [[f32; 256]; 3],
}

#[cfg(target_os = "macos")]
impl PixelFeed {
    fn new(prec: Precision) -> Self {
        let (k, o) = image_io::norm_consts();
        let lut32: [[f32; 256]; 3] = std::array::from_fn(|c| std::array::from_fn(|v| v as f32 * k[c] - o[c]));
        let lut16 = std::array::from_fn(|c| std::array::from_fn(|v| half::f16::from_f32(lut32[c][v]).to_bits()));
        Self { half: prec == Precision::F16, lut16, lut32 }
    }

    /// Bytes per value handed to the graph.
    fn width(&self) -> usize {
        if self.half {
            2
        } else {
            4
        }
    }

    /// One view: `src` is `n * 3` interleaved bytes, `dst` receives the three
    /// planes, `width()` bytes per value.
    fn convert_view(&self, src: &[u8], dst: &mut [u8]) {
        let n = src.len() / 3;
        if self.half {
            for (i, px) in src.chunks_exact(3).enumerate() {
                for c in 0..3 {
                    dst[(c * n + i) * 2..][..2].copy_from_slice(&self.lut16[c][px[c] as usize].to_ne_bytes());
                }
            }
        } else {
            for (i, px) in src.chunks_exact(3).enumerate() {
                for c in 0..3 {
                    dst[(c * n + i) * 4..][..4].copy_from_slice(&self.lut32[c][px[c] as usize].to_ne_bytes());
                }
            }
        }
    }
}

pub struct ScoredVideo {
    pub frame_logits: Vec<Vec<f32>>,
    pub coverage: crate::video::Coverage,
    /// What the container said about the clip, when it could be read.
    pub info: Option<crate::video::VideoInfo>,
    /// For each entry of `frame_logits`, which of the sampled frames it is
    /// (an index into the `sampling.frames` targets).
    pub planned: Vec<usize>,
    /// For each sampled frame, the time in seconds after the clip's first
    /// frame of the frame decoded for it; `None` if none was. Frames decoded
    /// and then not looked at have a time too.
    pub decoded: Vec<Option<f64>>,
    /// Early exit ran over this clip's frames (`frame_logits` are in its
    /// looking order), and `decided` says whether one of its stages stopped it.
    pub early_exit: bool,
    pub decided: bool,
}

struct VideoFrames {
    logits: Vec<Vec<f32>>,
    in_looking_order: bool,
    decided: bool,
    /// Per sampled frame, the time of the frame decoded for it.
    times: Vec<Option<f64>>,
}

impl VideoFrames {
    fn plain(logits: Vec<Vec<f32>>, times: Vec<Option<f64>>) -> Self {
        Self { logits, in_looking_order: false, decided: false, times }
    }
}

/// Bytes of frames (counted as RGB) the early-exit pipeline keeps, across all
/// clips in flight, so that the frames of later stages can be converted and
/// cut up when a stage asks for them. Past this a clip's views are all cut
/// out by its worker and its frames dropped.
const KEPT_IMAGE_BYTES: usize = 256 << 20;

/// One item of the early-exit pipeline between stages. A unit is one view of
/// one of the item's images.
struct Staged {
    /// The item's images, each until nothing is left to cut out of it.
    images: Vec<Option<crate::video::Frame>>,
    /// What each image's views come to, once the image has been looked at.
    plans: Vec<Option<Vec<Pixels>>>,
    /// For each unit of an image that has been looked at, the first unit of
    /// that image with the same pixels (the unit itself when there is none,
    /// or when scores are not reused).
    same: Vec<usize>,
    /// Units whose view has been cut out.
    cut: Vec<bool>,
    /// The units' views in the engine's form, from when they are cut out
    /// until they are scored. Only units that are their own `same` have one.
    fed: Vec<Option<Vec<u8>>>,
    /// Logits of the units that went through the network.
    logit: Vec<Option<f32>>,
    /// Logits of the units looked at so far, in looking order.
    seen: Vec<f32>,
    /// Index of the checkpoint the item is working towards.
    stage: usize,
    /// Units that stage still has to put through the network.
    todo: Vec<usize>,
    /// Units of later stages going through the network with `todo`, in
    /// slots the run would otherwise fill with padding.
    ahead: Vec<usize>,
    /// Units that went through the network before their stage was reached.
    early: Vec<bool>,
    /// Bytes of its images counted against [`KEPT_IMAGE_BYTES`] (a shared
    /// photo counts nothing; see [`crate::video::Frame::own_bytes`]).
    kept: usize,
}

impl Staged {
    fn new(images: Vec<crate::video::Frame>, units: usize) -> Self {
        let n = images.len();
        Self {
            images: images.into_iter().map(Some).collect(),
            plans: vec![None; n],
            same: vec![usize::MAX; units],
            cut: vec![false; units],
            fed: vec![None; units],
            logit: vec![None; units],
            seen: Vec::with_capacity(units),
            stage: 0,
            todo: Vec::new(),
            ahead: Vec::new(),
            early: vec![false; units],
            kept: 0,
        }
    }

    fn kept_bytes(&self) -> usize {
        self.images.iter().flatten().map(|f| f.own_bytes()).sum()
    }
}

/// What every item of one early-exit run shares, and the steps an item goes
/// through. Nothing is prepared before it is needed: an image is converted
/// and its views resolved when a stage first looks at it, and a view is cut
/// out when a stage is about to score it.
struct Stages<'a> {
    exit: &'a EarlyExit,
    checkpoints: Vec<usize>,
    /// Views per image and units per item.
    nv: usize,
    units: usize,
    thr: f32,
    reuse: bool,
    pre: Preprocessor,
    /// Bytes of one view in the engine's form.
    vl: usize,
}

impl Stages<'_> {
    /// Units an item at stage `k` looks at, in looking order.
    fn looked(&self, k: usize) -> &[usize] {
        &self.exit.order[if k == 0 { 0 } else { self.checkpoints[k - 1] }..self.checkpoints[k]]
    }

    /// Whether every network run of this many items holds one view.
    fn single_view_runs(&self, n_items: usize) -> bool {
        n_items == 1 && (0..self.checkpoints.len()).all(|k| self.looked(k).len() == 1)
    }

    /// Resolve image `f`'s views, converting it first if it is still as decoded.
    fn resolve(&self, it: &mut Staged, f: usize) {
        if it.plans[f].is_some() {
            return;
        }
        let plan = self.pre.plan(it.images[f].as_mut().expect("an image is kept until it has been looked at").rgb());
        let first = if self.reuse { image_io::first_uses(&plan) } else { (0..self.nv).collect() };
        for (v, first) in first.into_iter().enumerate() {
            it.same[f * self.nv + v] = f * self.nv + first;
        }
        it.plans[f] = Some(plan);
    }

    /// Cut unit `u`'s view out, into the engine's form.
    fn cut(&self, it: &mut Staged, u: usize) {
        if it.cut[u] {
            return;
        }
        let f = u / self.nv;
        let pixels = it.plans[f].as_ref().expect("resolved before cutting")[u % self.nv];
        let crop = pixels.render(it.images[f].as_mut().expect("an image is kept while views are left to cut").rgb());
        let mut o = vec![0u8; self.vl];
        self.pre.encode(&crop, &mut o);
        it.fed[u] = Some(o);
        it.cut[u] = true;
    }

    /// Drop image `f` once every distinct view of it has been cut out.
    fn release(&self, it: &mut Staged, f: usize) {
        let units = f * self.nv..(f + 1) * self.nv;
        if it.plans[f].is_some() && units.into_iter().all(|u| it.same[u] != u || it.cut[u]) {
            it.images[f] = None;
        }
    }

    /// Get stage `k` ready: resolve the images it looks at, work out which
    /// of its views have to go through the network (not those whose pixels
    /// were scored already, and each distinct view once) and cut those out.
    fn prepare(&self, it: &mut Staged, k: usize) {
        let looked = self.looked(k);
        for &u in looked {
            self.resolve(it, u / self.nv);
        }
        let mut todo: Vec<usize> = Vec::with_capacity(looked.len());
        for &u in looked {
            let first = it.same[u];
            if it.logit[first].is_none() && !todo.contains(&first) {
                todo.push(first);
            }
        }
        for &u in &todo {
            self.cut(it, u);
        }
        for &u in &todo {
            self.release(it, u / self.nv);
        }
        it.todo = todo;
    }

    /// Up to `free` units of the stages after the one `it` is waiting for,
    /// nearest stage first, to go through the network in a run's padding
    /// slots: units that are their own `same`, are cut out already and have
    /// no logit yet. Each joins `it.ahead`. A photo still kept whole offers
    /// its views that are not cut out yet too; [`Stages::cut_ahead`] cuts
    /// them out before the run is put together.
    fn ahead(&self, it: &mut Staged, depth: usize, free: &mut usize) -> bool {
        let k = it.stage + depth;
        if k >= self.checkpoints.len() {
            return false;
        }
        for &u in self.looked(k) {
            if *free == 0 {
                break;
            }
            // A unit the stage scores already, as the first with its pixels, is left out.
            let ready = it.fed[u].is_some() || (self.units == self.nv && !it.cut[u] && it.images[u / self.nv].is_some());
            if it.same[u] == u && it.logit[u].is_none() && ready && !it.todo.contains(&u) && !it.ahead.contains(&u) {
                it.ahead.push(u);
                *free -= 1;
            }
        }
        true
    }

    /// Cut out the units [`Stages::ahead`] took that are not cut out yet,
    /// and drop the photo once nothing is left to cut out of it.
    fn cut_ahead(&self, it: &mut Staged) {
        let todo: Vec<usize> = it.ahead.iter().copied().filter(|&u| !it.cut[u]).collect();
        for &u in &todo {
            self.cut(it, u);
        }
        for &u in &todo {
            self.release(it, u / self.nv);
        }
    }

    /// Cut out every view of every image now and drop the images: what the
    /// pipeline did for every item before it kept images.
    fn prepare_everything(&self, it: &mut Staged) {
        for f in 0..it.images.len() {
            self.resolve(it, f);
            for u in f * self.nv..(f + 1) * self.nv {
                if it.same[u] == u {
                    self.cut(it, u);
                }
            }
            self.release(it, f);
        }
    }

    /// After the `scored` views the item's stage was waiting for have their
    /// logits: note the stage's views in looking order, each with its own
    /// score or that of the view it repeats, then go on through any stages
    /// that need nothing new from the network. True when the item is done.
    fn advance(&self, it: &mut Staged, mut scored: usize) -> bool {
        loop {
            let looked = self.looked(it.stage);
            let early = looked.iter().filter(|&&u| it.early[u]).count();
            crate::stats::REUSED_VIEWS.add(looked.len() - scored - early);
            scored = 0;
            it.seen.extend(looked.iter().map(|&u| it.logit[it.same[u]].expect("scored in this stage or an earlier one")));
            if it.seen.len() == self.units || self.exit.decided(&it.seen, self.thr) {
                return true;
            }
            it.stage += 1;
            self.prepare(it, it.stage);
            if !it.todo.is_empty() {
                return false;
            }
        }
    }
}

/// A batch of the early-exit pipeline that the GPU has finished: its logits,
/// and the seconds it held the GPU, from when it was handed over or the
/// batch before it was over, whichever was later (counted in
/// `stats::MODEL_TIME` too, as runs that are waited for are).
fn ran_on_gpu((logits, at): (Vec<f32>, std::time::Instant), handed: &mut std::collections::VecDeque<std::time::Instant>, last_done: &mut std::time::Instant) -> (Vec<f32>, f64) {
    let from = handed.pop_front().expect("a batch was handed over").max(*last_done);
    *last_done = at;
    let secs = at.saturating_duration_since(from);
    crate::stats::MODEL_TIME.add_nanos(secs.as_nanos() as u64);
    (logits, secs.as_secs_f64())
}

/// A warm-up run of the GPU engine, joined before the engine's first run.
#[cfg(target_os = "macos")]
type Warm = std::cell::RefCell<Option<std::thread::JoinHandle<()>>>;

/// Start a warm-up run where it costs next to nothing: a detector with one
/// small batch size, as for a few photos, whose first run would otherwise
/// pay for setting up after the photos are decoded. Bigger jobs fill a batch
/// first, and warming their larger sizes would hold the GPU up instead.
#[cfg(target_os = "macos")]
fn warm(g: &Graph, runs: &[Executable]) -> Warm {
    std::cell::RefCell::new(match runs {
        [only] if only.batch() <= SHORT_RUNS[0] => Some(only.warm_up(g)),
        _ => None,
    })
}

/// Batch sizes compiled besides the full one, for runs with fewer views.
#[cfg(target_os = "macos")]
const SHORT_RUNS: [usize; 2] = [16, 32];

/// The short batch sizes compiled for a network of `batch` views:
/// [`SHORT_RUNS`], or for the second opinion's 384-pixel network, which runs
/// [`SECOND_RUN_VIEWS`] views at a time where its batches hold 16 photos or
/// more (see [`load_photo_second`]), that size as well; alone, where the
/// batch is a whole number of such runs.
#[cfg(target_os = "macos")]
fn short_runs(cfg: &VitConfig, batch: usize) -> &'static [usize] {
    if cfg.img != 384 || batch < 16 {
        &SHORT_RUNS
    } else if batch >= SECOND_MANY_PHOTOS && batch % SECOND_RUN_VIEWS == 0 {
        &[SECOND_RUN_VIEWS]
    } else {
        &[SECOND_RUN_VIEWS, 16, 32]
    }
}

/// The ViT detector network compiled for `batch` views, and for the sizes
/// of [`short_runs`] below it that give the same logits bit for bit, all
/// sharing one copy of the weights; smallest first. Which sizes those are
/// depends on the kernels the GPU picks for each shape, so each is checked
/// here, on this machine, against the full batch on probe views (on an M6,
/// batches of nine views and more agree with a batch of 64; eight and fewer
/// do not).
#[cfg(target_os = "macos")]
fn gpu_runs(g: &Graph, w: &Weights, cfg: &VitConfig, batch: usize) -> Result<Vec<Executable>> {
    let mut sizes: Vec<usize> = short_runs(cfg, batch).iter().copied().filter(|&b| b < batch).collect();
    sizes.push(batch);
    let s = cfg.img as isize;
    let mut p = Shared::default();
    let mut runs = Vec::with_capacity(sizes.len());
    for &b in &sizes {
        let shape = [b as isize, 3, s, s];
        let inp = g.placeholder_native(&shape);
        let v = build_vit_cls_with(g, w, &mut p, cfg, &inp, b)?;
        let out = g.cast_out(&build_head(g, w, &mut p, &v.cls)?);
        runs.push(g.compile_native(&inp, &shape, &[out]));
    }
    let full = runs.pop().expect("the full batch is always compiled");
    if runs.is_empty() {
        return Ok(vec![full]);
    }
    // Probe views: fixed pseudo-random values in the working precision, in
    // the full batch's first slots and the rest padding.
    let fl = 3 * cfg.img * cfg.img * if g.prec == Precision::F16 { 2 } else { 4 };
    let probe_views = runs.last().unwrap().batch();
    let mut probe = vec![0u8; batch * fl];
    let mut state = 0x9e37_79b9_7f4a_7c15u64;
    let mut value = || {
        state = state.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        ((state >> 40) as f32 / (1u64 << 24) as f32) * 4.0 - 2.0
    };
    for chunk in probe[..probe_views * fl].chunks_exact_mut(if g.prec == Precision::F16 { 2 } else { 4 }) {
        let v = value();
        if g.prec == Precision::F16 {
            chunk.copy_from_slice(&half::f16::from_f32(v).to_bits().to_ne_bytes());
        } else {
            chunk.copy_from_slice(&v.to_ne_bytes());
        }
    }
    let want: Vec<u32> = g.run_executable(&full, &probe).remove(0).iter().map(|x| x.to_bits()).collect();
    let mut kept: Vec<Executable> = runs
        .into_iter()
        .filter(|e| {
            let got = g.run_executable(e, &probe[..e.batch() * fl]).remove(0);
            got.iter().zip(&want).all(|(a, b)| a.to_bits() == *b)
        })
        .collect();
    kept.push(full);
    Ok(kept)
}

/// Logits for the views in `x` (`fl` bytes each, any number of them):
/// runs of `unit` views (the largest batch when `None`), then one run of the
/// smallest batch size that holds what is left, padded. `unit` is one of the
/// batch sizes in `runs`. All the runs are handed to the GPU at once (see
/// [`gpu_submit_then`]), and this waits for the last.
#[cfg(target_os = "macos")]
fn gpu_run(g: &Graph, runs: &[Executable], x: &[u8], fl: usize, unit: Option<usize>) -> Vec<f32> {
    let (tx, rx) = std::sync::mpsc::sync_channel(1);
    gpu_submit_then(g, runs, x, fl, unit, move |logits| {
        let _ = tx.send(logits);
    });
    rx.recv().expect("the GPU finishes every run it is handed")
}

/// [`gpu_run`] without waiting: the runs are handed to the GPU one after
/// another, each as soon as its bytes are copied, and `done` is called with
/// all their logits, in order, once the last is over (on a thread of
/// Metal's). The GPU goes from one run to the next with nothing in between,
/// and what each run computes is what it computes on its own.
#[cfg(target_os = "macos")]
fn gpu_submit_then(g: &Graph, runs: &[Executable], x: &[u8], fl: usize, unit: Option<usize>, done: impl FnOnce(Vec<f32>) + Send + 'static) {
    let n = x.len() / fl;
    if n == 0 {
        return done(Vec::new());
    }
    let unit = unit.unwrap_or_else(|| runs.last().expect("at least one batch size").batch());
    let chunks = n.div_ceil(unit);
    // Each run's logits as they come in, the runs still out, and `done`.
    type Parts<D> = (Vec<Vec<f32>>, usize, Option<D>);
    let parts: std::sync::Arc<std::sync::Mutex<Parts<_>>> = std::sync::Arc::new(std::sync::Mutex::new((vec![Vec::new(); chunks], chunks, Some(done))));
    let mut padded = Vec::new();
    for (c, chunk) in x[..n * fl].chunks(unit * fl).enumerate() {
        let k = chunk.len() / fl;
        let exe = runs.iter().find(|e| e.batch() >= k).expect("the largest batch holds every chunk");
        let feed = if k == exe.batch() {
            chunk
        } else {
            padded.clear();
            padded.extend_from_slice(chunk);
            padded.resize(exe.batch() * fl, 0);
            &padded[..]
        };
        crate::stats::NETWORK_RUNS.add(1);
        let parts = parts.clone();
        g.submit_then(exe, feed, move |mut out| {
            let mut p = parts.lock().unwrap_or_else(|e| e.into_inner());
            out[0].truncate(k);
            p.0[c] = out.swap_remove(0);
            p.1 -= 1;
            if p.1 == 0 {
                let logits = std::mem::take(&mut p.0).concat();
                let done = p.2.take().expect("the last run hands the logits on once");
                drop(p);
                done(logits);
            }
        });
    }
}

/// A detector lent to one other thread, which alone uses its engine until
/// it gives it back. The GPU engine's Objective-C objects are not marked
/// `Send` or `Sync`, but Metal and MPSGraph allow an object to be used from
/// any thread so long as no two threads use it at once; the second-opinion
/// thread of [`Detector::score_files_adaptive_with_second`] is the only user
/// of the second network while it runs, and the rest of the detector it
/// reads is plain data.
struct OneThreadAtATime<'a>(&'a Detector);
unsafe impl Send for OneThreadAtATime<'_> {}

pub struct Detector {
    engine: Engine,
    device: Device,
    pub batch: usize,
    pub spec: ModelSpec,
    /// Whether identical views of one image are scored once.
    pub reuse: ViewReuse,
    /// Views per GPU run when it is not the whole batch (see
    /// [`Detector::prefer_runs_of`]).
    #[cfg_attr(not(target_os = "macos"), allow(dead_code))]
    run_views: Option<usize>,
}

#[derive(Clone, Copy, Debug)]
pub struct Timing {
    pub images: usize,
    pub wall_s: f64,
    /// Seconds spent inside GPU runs.
    pub model_s: f64,
}

impl Detector {
    /// The engine this detector was loaded on.
    pub fn device(&self) -> Device {
        self.device
    }

    /// The eight-bit engine's integer kernel, when this detector runs it.
    pub fn int8_kernel(&self) -> Option<&'static str> {
        match &self.engine {
            Engine::Cpu { vit } if matches!(self.device, Device::CpuInt8) => vit.int8_kernel(),
            _ => None,
        }
    }

    pub fn new(w: &Weights, spec: ModelSpec, batch: usize, device: Device) -> Result<Self> {
        #[cfg(target_os = "macos")]
        if spec.arch == "swinv2_large_w16_256" {
            anyhow::ensure!(!device.is_cpu(), "the SwinV2 reference network runs on the GPU engine only");
            let g = Graph::new(if device == Device::Gpu { Precision::F16 } else { Precision::F32 })?;
            let s = spec.img as isize;
            let shape = [batch as isize, 3, s, s];
            let inp = g.placeholder_native(&shape);
            let out = g.cast_out(&crate::swin::build_swin(&g, w, &crate::swin::SwinConfig::large_w16_256(), &inp, batch)?);
            let runs = vec![g.compile_native(&inp, &shape, &[out])];
            let pixels = std::sync::Arc::new(PixelFeed::new(g.prec));
            let warm = Warm::default();
            return Ok(Self { engine: Engine::Mps { g, runs, pixels, warm }, device, batch, spec, reuse: ViewReuse::from_env(), run_views: None });
        }
        let cfg = VitConfig::by_name(&spec.arch, spec.img).ok_or_else(|| anyhow::anyhow!("unknown architecture `{}`", spec.arch))?;
        let engine = match device {
            #[cfg(target_os = "macos")]
            Device::Gpu | Device::GpuF32 => {
                let g = Graph::new(if device == Device::Gpu { Precision::F16 } else { Precision::F32 })?;
                let runs = gpu_runs(&g, w, &cfg, batch)?;
                let pixels = std::sync::Arc::new(PixelFeed::new(g.prec));
                let warm = warm(&g, &runs);
                Engine::Mps { g, runs, pixels, warm }
            }
            #[cfg(not(target_os = "macos"))]
            Device::Gpu | Device::GpuF32 => anyhow::bail!("the GPU engine is only available on macOS; use the CPU engine"),
            Device::Cpu => Engine::Cpu { vit: crate::cpu_vit::CpuVit::new(w, cfg)? },
            Device::CpuInt8 => {
                let vit = crate::cpu_vit::CpuVit::with_int8(w, cfg, Some(crate::cpu_vit::Int8::from_env()?))?;
                if let Some(note) = vit.int8_speed_warning() {
                    static ONCE: std::sync::Once = std::sync::Once::new();
                    ONCE.call_once(|| eprintln!("{note}"));
                }
                Engine::Cpu { vit }
            }
        };
        Ok(Self { engine, device, batch, spec, reuse: ViewReuse::from_env(), run_views: None })
    }

    pub fn load(weights: &Path, spec: Option<ModelSpec>, batch: usize, device: Device) -> Result<Self> {
        let spec = match spec {
            Some(s) => s,
            None => ModelSpec::load_for(weights)?,
        };
        let is_torch = weights.extension().and_then(|e| e.to_str()).is_some_and(|e| e == "ckpt" || e == "pth" || e == "pt");
        #[cfg(target_os = "macos")]
        if matches!(device, Device::Gpu | Device::GpuF32) && !is_torch && spec.arch != "swinv2_large_w16_256" && VitConfig::by_name(&spec.arch, spec.img).is_some() {
            return Self::load_cached(weights, spec, batch, device);
        }
        let w = if is_torch { Weights::load_torch(weights, &spec.prefix)? } else { Weights::load(weights, &spec.prefix)? };
        Self::new(&w, spec, batch, device)
    }

    /// [`Detector::load`] on the GPU engine through [`crate::gpu_cache`]:
    /// the compiled network comes from the cache when it is there, and goes
    /// into it when it is built.
    #[cfg(target_os = "macos")]
    fn load_cached(weights: &Path, spec: ModelSpec, batch: usize, device: Device) -> Result<Self> {
        let g = Graph::new(if device == Device::Gpu { Precision::F16 } else { Precision::F32 })?;
        let build = crate::gpu_cache::Build { arch: &spec.arch, img: spec.img, prefix: &spec.prefix, prec: g.prec, batch, gpu: g.gpu_name() };
        let entry = crate::gpu_cache::Entry::new(weights, &build);
        let (runs, store) = match entry.as_ref().and_then(|e| e.load()) {
            Some(runs) => (runs, false),
            None => {
                let w = Weights::load(weights, &spec.prefix)?;
                let cfg = VitConfig::by_name(&spec.arch, spec.img).ok_or_else(|| anyhow::anyhow!("unknown architecture `{}`", spec.arch))?;
                (gpu_runs(&g, &w, &cfg, batch)?, true)
            }
        };
        if let (true, Some(e)) = (store, &entry) {
            e.store(&runs);
        }
        let pixels = std::sync::Arc::new(PixelFeed::new(g.prec));
        let warm = warm(&g, &runs);
        Ok(Self { engine: Engine::Mps { g, runs, pixels, warm }, device, batch, spec, reuse: ViewReuse::from_env(), run_views: None })
    }

    fn view_len(&self) -> usize {
        3 * self.spec.img * self.spec.img
    }

    /// Whether a view's logit depends on what is run with it. On the GPU a
    /// view's logit is the same in every slot of a batch and beside any
    /// neighbours (measured bit for bit in both precisions), and the smaller
    /// batch sizes kept for short runs are only those that give the full
    /// batch's logits bit for bit ([`gpu_runs`]); the CPU engine says for
    /// itself.
    fn run_size_changes_logits(&self) -> bool {
        match &self.engine {
            #[cfg(target_os = "macos")]
            Engine::Mps { .. } => false,
            Engine::Cpu { .. } => crate::cpu_vit::RUN_SIZE_CHANGES_LOGITS,
        }
    }

    /// Whether identical views share a score here. `single_view_runs` says
    /// that every network run of the work at hand holds one view whether or
    /// not scores are reused.
    fn reuses(&self, single_view_runs: bool) -> bool {
        match self.reuse {
            ViewReuse::Never => false,
            ViewReuse::Always => true,
            ViewReuse::WhenExact => !self.run_size_changes_logits() || self.batch == 1 || single_view_runs,
        }
    }

    /// Raw logits for `batch` views given as interleaved 8-bit RGB, one
    /// after another.
    pub fn logits(&self, x: &[u8]) -> Vec<f32> {
        #[cfg(target_os = "macos")]
        if let Engine::Mps { pixels, .. } = &self.engine {
            use rayon::prelude::*;
            let (vl, fl) = (self.view_len(), self.view_len() * pixels.width());
            let mut fed = vec![0u8; x.len() / vl * fl];
            fed.par_chunks_mut(fl).zip(x.par_chunks(vl)).for_each(|(o, v)| pixels.convert_view(v, o));
            return self.logits_fed(&fed);
        }
        self.logits_fed(x)
    }

    /// Raw logits for `batch` views already in the form the engine is fed
    /// ([`Preprocessor::encode`]): planar normalised values in the graph's
    /// precision on the GPU, interleaved 8-bit RGB on the CPU.
    pub fn logits_fed(&self, x: &[u8]) -> Vec<f32> {
        let start = std::time::Instant::now();
        let out = self.run(x);
        crate::stats::MODEL_TIME.since(start);
        out
    }

    fn run(&self, x: &[u8]) -> Vec<f32> {
        match &self.engine {
            #[cfg(target_os = "macos")]
            Engine::Mps { g, runs, pixels, warm } => {
                if let Some(warming) = warm.borrow_mut().take() {
                    let _ = warming.join();
                }
                let fl = self.view_len() * pixels.width();
                gpu_run(g, runs, x, fl, self.run_views)
            }
            Engine::Cpu { vit } => {
                crate::stats::NETWORK_RUNS.add(1);
                vit.forward(x)
            }
        }
    }

    /// How many views the engine computes for a run of `n` views: on the GPU
    /// engine `n` padded up to the batch sizes it runs (see [`gpu_run`]), on
    /// the CPU engine `n`.
    fn run_slots(&self, n: usize) -> usize {
        match &self.engine {
            #[cfg(target_os = "macos")]
            Engine::Mps { runs, .. } => {
                let unit = self.run_views.unwrap_or_else(|| runs.last().expect("at least one batch size").batch());
                let rest = n % unit;
                n - rest + if rest == 0 { 0 } else { runs.iter().map(Executable::batch).filter(|&b| b >= rest).min().expect("the largest batch holds every chunk") }
            }
            Engine::Cpu { .. } => n,
        }
    }

    /// On the GPU engine, run the network in runs of the smallest batch size
    /// it has of at least `views` views, rather than of the whole batch;
    /// every batch size it has gives the whole batch's logits bit for bit
    /// ([`gpu_runs`]), so no logit changes. Without such a size, or on the
    /// CPU engine, nothing changes. What the detector is given at a time,
    /// and the pipelines' batches, stay as they are.
    pub fn prefer_runs_of(&mut self, views: usize) {
        #[cfg(target_os = "macos")]
        if let Engine::Mps { runs, .. } = &self.engine {
            self.run_views = runs.iter().map(Executable::batch).filter(|&b| b >= views).min();
        }
        #[cfg(not(target_os = "macos"))]
        let _ = views;
    }

    /// The preprocessing half of the detector; unlike the GPU graph it is
    /// `Send + Sync`, so decode workers can share it.
    pub fn preprocessor(&self) -> Preprocessor {
        Preprocessor {
            views: self.spec.views.iter().map(|&v| v.into()).collect(),
            view_len: self.view_len(),
            #[cfg(target_os = "macos")]
            feed: match &self.engine {
                Engine::Mps { pixels, .. } => Some(pixels.clone()),
                Engine::Cpu { .. } => None,
            },
        }
    }

    /// Switch to the fast photo profile. Call before building a detector
    /// (the profile changes how many views each image needs).
    pub fn use_fast_profile(spec: &mut ModelSpec) {
        match spec.fast.clone() {
            Some(f) => {
                spec.views = f.views;
                spec.logit_scale = f.logit_scale;
                spec.logit_bias = f.logit_bias;
            }
            None => spec.views = fast_views(spec.img as u32, 256),
        }
    }

    /// Switch to the sensitive photo profile (same views, looser threshold).
    pub fn use_sensitive_profile(spec: &mut ModelSpec) {
        if let Some(p) = spec.sensitive.clone() {
            spec.views = p.views;
            spec.logit_scale = p.logit_scale;
            spec.logit_bias = p.logit_bias;
        }
    }

    /// Switch to the strict photo profile (same views, tighter threshold).
    pub fn use_strict_profile(spec: &mut ModelSpec) {
        if let Some(p) = spec.strict.clone() {
            spec.views = p.views;
            spec.logit_scale = p.logit_scale;
            spec.logit_bias = p.logit_bias;
        }
    }

    /// The active profile's decision threshold on the mean view logit.
    pub fn threshold_logit(&self) -> f32 {
        -self.spec.logit_bias / self.spec.logit_scale
    }

    /// Logits for the first `n` views in `x` (in fed form, `fl` bytes each),
    /// whatever the engine's batch size.
    fn logits_n(&self, x: &[u8], n: usize, fl: usize) -> Vec<f32> {
        crate::stats::SCORED_VIEWS.add(n);
        let mut out = Vec::with_capacity(n);
        match &self.engine {
            #[cfg(target_os = "macos")]
            // Any number of views: the engine picks batch sizes and pads.
            Engine::Mps { .. } => out.extend(self.logits_fed(&x[..n * fl])),
            Engine::Cpu { .. } => {
                for chunk in x[..n * fl].chunks(self.batch * fl) {
                    out.extend(self.logits_fed(chunk));
                }
            }
        }
        out
    }

    /// [`Detector::logits_n`] on the GPU engine without waiting: the runs
    /// are handed to the GPU and `done` gets the logits when they are over
    /// (see [`gpu_submit_then`]). The bytes may be reused as soon as this
    /// returns.
    #[cfg(target_os = "macos")]
    fn submit_n_then(&self, x: &[u8], n: usize, fl: usize, done: impl FnOnce(Vec<f32>) + Send + 'static) {
        let Engine::Mps { g, runs, warm, .. } = &self.engine else { unreachable!("the GPU engine only") };
        crate::stats::SCORED_VIEWS.add(n);
        if let Some(warming) = warm.borrow_mut().take() {
            let _ = warming.join();
        }
        gpu_submit_then(g, runs, &x[..n * fl], fl, self.run_views, done);
    }

    /// Early exit for one image whose views are already prepared (all of
    /// them, in the profile's order): the logits of the views looked at.
    /// Every view looked at goes through the network.
    pub fn logits_adaptive(&self, all_views: &[u8], exit: &EarlyExit) -> Vec<f32> {
        let (nv, vl) = (self.spec.views.len(), self.view_len());
        let own: Vec<usize> = (0..nv).collect();
        self.logits_adaptive_with(exit, &own, |v, out| out.copy_from_slice(&all_views[v * vl..(v + 1) * vl]))
    }

    /// Early exit for one image: the logits of the views looked at, in
    /// looking order. `same[v]` is the first view with the same pixels as
    /// view `v` ([`image_io::first_uses`] of the image's
    /// [`Preprocessor::plan`]), and `view(v, out)` writes view `v` as
    /// interleaved 8-bit RGB; it is asked only for views that go through the
    /// network. A view whose pixels were scored already takes that score
    /// where that is exact (see [`ViewReuse`]).
    pub fn logits_adaptive_with(&self, exit: &EarlyExit, same: &[usize], mut view: impl FnMut(usize, &mut [u8])) -> Vec<f32> {
        let (nv, vl, thr) = (self.spec.views.len(), self.view_len(), self.threshold_logit());
        let checkpoints = exit.checkpoints(nv);
        let reuse = self.reuses(checkpoints.iter().scan(0, |from, &c| Some(c - std::mem::replace(from, c))).all(|per| per == 1));
        let of = |v: usize| if reuse { same[v] } else { v };
        let mut logit: Vec<Option<f32>> = vec![None; nv];
        let mut seen: Vec<f32> = Vec::with_capacity(nv);
        let mut buf = Vec::new();
        for upto in checkpoints {
            let stage = &exit.order[seen.len()..upto];
            let mut todo: Vec<usize> = Vec::with_capacity(stage.len());
            for &v in stage {
                if logit[of(v)].is_none() && !todo.contains(&of(v)) {
                    todo.push(of(v));
                }
            }
            let n = todo.len();
            buf.resize(n * vl, 0);
            for (o, &v) in buf.chunks_exact_mut(vl).zip(&todo) {
                view(v, o);
            }
            if n > 0 {
                let l = match &self.engine {
                    #[cfg(target_os = "macos")]
                    Engine::Mps { .. } => {
                        crate::stats::SCORED_VIEWS.add(n);
                        self.logits(&buf[..n * vl])
                    }
                    Engine::Cpu { .. } => self.logits_n(&buf, n, vl),
                };
                for (&v, l) in todo.iter().zip(l) {
                    logit[v] = Some(l);
                }
            }
            crate::stats::REUSED_VIEWS.add(stage.len() - n);
            seen.extend(stage.iter().map(|&v| logit[of(v)].expect("scored in this stage or an earlier one")));
            if exit.decided(&seen, thr) {
                break;
            }
        }
        seen
    }

    /// Score image files with early exit: per file, the logits of the views
    /// that were looked at, in the order they were looked at.
    pub fn score_files_adaptive(&self, paths: &[PathBuf], threads: usize, exit: &EarlyExit) -> (Vec<Option<Vec<f32>>>, Timing) {
        self.score_files_adaptive_noting(paths, threads, exit, &image_io::DecodeNotes::none())
    }

    /// [`Detector::score_files_adaptive`], noting each photo's format and
    /// size in `notes` as it is decoded.
    pub fn score_files_adaptive_noting(&self, paths: &[PathBuf], threads: usize, exit: &EarlyExit, notes: &image_io::DecodeNotes) -> (Vec<Option<Vec<f32>>>, Timing) {
        self.score_staged(paths.len(), threads, exit, 1, |i| notes.load(i, &paths[i]).ok().map(|img| vec![img]))
    }

    /// [`Detector::score_files_adaptive`] and the photo second opinion at
    /// once. Each photo whose first-stage calibrated logit lies inside `band`
    /// goes to `second` (the network of [`load_photo_second`]) as soon as its
    /// first stage is done, while the first stage goes on with the other
    /// photos: `second_threads` workers of its own read the photo again and
    /// prepare its view, and the two networks take turns on the GPU. Returns
    /// the first stage's logits, as [`Detector::score_files_adaptive`] does,
    /// and `(index, probability)` for each photo asked that could be read, in
    /// index order, as [`photo_second_opinion_with`] does.
    ///
    /// The GPU engine only, where a view's logit does not depend on what it
    /// is run with (see [`Detector::run_size_changes_logits`]): which photos
    /// are asked, every view's pixels and every logit are what running the
    /// two stages one after the other gives. Only when each batch runs, and
    /// what it is run with, change.
    #[cfg(target_os = "macos")]
    pub fn score_files_adaptive_with_second(&self, paths: &[PathBuf], threads: usize, exit: &EarlyExit, second: &Detector, band: &PhotoSecondOpinion, second_threads: usize) -> (Vec<Option<Vec<f32>>>, Vec<(usize, f32)>) {
        self.score_files_adaptive_with_second_noting(paths, threads, exit, second, band, second_threads, &image_io::DecodeNotes::none())
    }

    /// [`Detector::score_files_adaptive_with_second`], noting each photo's
    /// format and size in `notes` as the first stage decodes it.
    #[cfg(target_os = "macos")]
    #[allow(clippy::too_many_arguments)]
    pub fn score_files_adaptive_with_second_noting(&self, paths: &[PathBuf], threads: usize, exit: &EarlyExit, second: &Detector, band: &PhotoSecondOpinion, second_threads: usize, notes: &image_io::DecodeNotes) -> (Vec<Option<Vec<f32>>>, Vec<(usize, f32)>) {
        assert!(
            matches!(self.engine, Engine::Mps { .. }) && matches!(second.engine, Engine::Mps { .. }),
            "the second opinion runs beside the first stage on the GPU engine only"
        );
        // A photo decoded for the first stage is kept until its first verdict:
        // the second stage takes it if it is asked about (see `KeptPhotos`).
        let kept = KeptPhotos::new(paths.len(), SECOND_KEPT_BYTES);
        let kept = &kept;
        let (ask, asked) = crossbeam_channel::unbounded::<usize>();
        // The two networks' runs go to the one command queue of the process,
        // so the GPU takes them one after another, never both at once (that
        // takes longer than one after the other), in the order they are
        // handed over.
        let (first, scored) = std::thread::scope(|s| {
            let lent = OneThreadAtATime(second);
            let scoring = s.spawn(move || {
                let second = lent;
                // Up to two batches of photos wait, prepared, for the network.
                let queue = 2 * second.0.batch.max(1);
                second.0.score_stream_from(paths.len(), second_threads, || asked.recv().ok(), queue, |i| kept.take_or_load(i, &paths[i]).map(|img| vec![img])).0
            });
            let frames = |i: usize| Some(vec![kept.keep_shared(i, notes.load(i, &paths[i]).ok()?)]);
            let (first, _) = self.score_staged_frames_then(paths.len(), threads, exit, 1, frames, &mut |i, seen| {
                if band.wanted(self.calibrated_logit(seen)) {
                    ask.send(i).expect("the second-opinion thread takes photos until the first stage is done");
                } else {
                    kept.discard(i);
                }
            }, None);
            // Nothing more to ask: the second stage finishes what it has.
            drop(ask);
            (first, scoring.join().expect("the second-opinion thread finishes"))
        });
        let probabilities = scored
            .into_iter()
            .enumerate()
            .filter_map(|(i, r)| Some((i, band.probability(self.calibrated_logit(first[i].as_ref()?), r?.first()?[0]))))
            .collect();
        (first, probabilities)
    }

    /// Early exit over a few photos at once (one `serve` request) with the
    /// photo second opinion started before the first stage is over. On the
    /// GPU a run of the second network costs the same for one photo as for
    /// the few its smallest batch holds, so it runs once, as soon as it is
    /// known which photos may be asked about: once each photo has either
    /// finished or is still undecided at stage `from_stage` (the index of
    /// the check it is working towards). It then scores the photos that finished inside `band`
    /// and every photo still undecided, while the first stage goes on with
    /// the undecided ones on the GPU. A photo that ends outside the band has
    /// its second score thrown away.
    ///
    /// `load` gives each photo for the first stage, keeping it in `kept`
    /// (see [`KeptPhotos::keep_shared`]); the second stage takes it from
    /// there without copying it, or from `reload` if it was not kept.
    /// Returns the first stage's logits, as [`Detector::score_staged_frames`]
    /// does, and the second network's logit for each photo whose first
    /// calibrated logit is inside `band`.
    ///
    /// The GPU engine only, where a view's logit does not depend on what it
    /// is run with (see [`Detector::run_size_changes_logits`]): every logit
    /// is what running the two stages one after the other gives, and only
    /// when the second network runs, and with which photos, changes.
    #[cfg(target_os = "macos")]
    #[allow(clippy::too_many_arguments)]
    pub fn score_staged_with_early_second<F, R>(&self, n_items: usize, threads: usize, exit: &EarlyExit, second: &Detector, band: &PhotoSecondOpinion, second_threads: usize, from_stage: usize, kept: &KeptPhotos, load: F, reload: R) -> (Vec<Option<Vec<f32>>>, Vec<Option<f32>>)
    where
        F: Fn(usize) -> Option<Vec<crate::video::Frame>> + Sync,
        R: Fn(usize) -> Option<Rgb> + Sync,
    {
        assert!(
            matches!(self.engine, Engine::Mps { .. }) && matches!(second.engine, Engine::Mps { .. }),
            "the second opinion starts early on the GPU engine only"
        );
        let (tx, asked) = crossbeam_channel::unbounded::<usize>();
        // Both callbacks run on this thread: asking is open until the photos
        // that may be asked about are known.
        let ask = std::cell::RefCell::new(Some(tx));
        let was_asked = std::cell::RefCell::new(vec![false; n_items]);
        let send = |i: usize| {
            if let Some(tx) = ask.borrow().as_ref() {
                was_asked.borrow_mut()[i] = true;
                tx.send(i).expect("the second-opinion thread takes photos until asking is over");
            }
        };
        let (first, scored) = std::thread::scope(|s| {
            let lent = OneThreadAtATime(second);
            let reload = &reload;
            let scoring = s.spawn(move || {
                let second = lent;
                let queue = 2 * second.0.batch.max(1);
                second.0.score_stream_from(n_items, second_threads, || asked.recv().ok(), queue, |i| Some(vec![kept.take_shared(i).or_else(|| reload(i).map(std::sync::Arc::new))?])).0
            });
            let (first, _) = self.score_staged_frames_then(
                n_items,
                threads,
                exit,
                1,
                load,
                &mut |i, seen| {
                    if band.wanted(self.calibrated_logit(seen)) {
                        send(i);
                    } else if !was_asked.borrow()[i] {
                        // Asked while undecided, it is the second stage's to take.
                        kept.discard(i);
                    }
                },
                // Once no photo left is short of `from_stage`, the photos
                // that may be asked about are known: those asked already and
                // those left.
                Some(&mut |left: &[(usize, usize)]| {
                    if !left.iter().all(|&(_, stage)| stage >= from_stage) {
                        return false;
                    }
                    for &(i, _) in left {
                        send(i);
                    }
                    drop(ask.borrow_mut().take());
                    true
                }),
            );
            drop(ask.borrow_mut().take());
            (first, scoring.join().expect("the second-opinion thread finishes"))
        });
        let wanted = |i: usize| first[i].as_ref().is_some_and(|l| band.wanted(self.calibrated_logit(l)));
        let mut logits: Vec<Option<f32>> = scored.into_iter().map(|r| r.and_then(|mut v| v.pop()).and_then(|v| v.first().copied())).collect();
        // Every photo that ends inside the band was asked about, finished or
        // undecided; none is left over. Were one left, it is scored now.
        let was_asked = was_asked.into_inner();
        let missed: Vec<usize> = (0..n_items).filter(|&i| wanted(i) && !was_asked[i]).collect();
        debug_assert!(missed.is_empty(), "photos inside the band that were not asked about: {missed:?}");
        if !missed.is_empty() {
            let (res, _) = second.score_stream(missed.len(), second_threads, |j| Some(vec![kept.take(missed[j]).or_else(|| reload(missed[j]))?]));
            for (&i, r) in missed.iter().zip(res) {
                logits[i] = r.and_then(|mut v| v.pop()).and_then(|v| v.first().copied());
            }
        }
        for (i, l) in logits.iter_mut().enumerate() {
            if !wanted(i) {
                *l = None;
            }
        }
        (first, logits)
    }

    /// Score clips with early exit over frames. `exit` is written in frames:
    /// `order` is the order the frames are looked at, and a stage's `views`
    /// is a number of frames. Every view of a frame is looked at; a clip
    /// whose mean logit is already clear after a stage is not shown the rest
    /// of its frames. Returns, per clip, the per-view logits of the frames
    /// looked at, in looking order.
    ///
    /// When the schedule looks at the whole first half of the clip before
    /// anything in the second half, and checks at that point, decoding stops
    /// at the half-way mark too: only the clips still undecided there are
    /// opened again for their second half.
    pub fn score_videos_adaptive(&self, paths: &[PathBuf], sampling: crate::video::Sampling, threads: usize, exit: &EarlyExit) -> (Vec<Option<Vec<Vec<f32>>>>, Timing) {
        let (results, timing) = self.score_video_frames(paths, sampling, threads, Some(exit));
        (results.into_iter().map(|r| r.map(|r| r.logits)).collect(), timing)
    }

    pub fn score_videos_with_coverage(&self, paths: &[PathBuf], sampling: crate::video::Sampling, threads: usize, exit: Option<&EarlyExit>) -> (Vec<Option<ScoredVideo>>, Timing) {
        use rayon::prelude::*;
        let (results, timing) = self.score_video_frames(paths, sampling, threads, exit);
        let scores = paths.par_iter().zip(results).map(|(path, result)| {
            result.map(|r| {
                let info = crate::video::probe(path).ok();
                let order = exit.filter(|_| r.in_looking_order).map(|e| e.order.as_slice());
                let coverage = crate::video::coverage(r.logits.len(), sampling, info, order, r.decided);
                let planned = match order {
                    Some(o) => o.iter().take(r.logits.len()).copied().collect(),
                    None => (0..r.logits.len()).collect(),
                };
                ScoredVideo { frame_logits: r.logits, coverage, info, planned, decoded: r.times, early_exit: order.is_some(), decided: r.decided }
            })
        }).collect();
        (scores, timing)
    }

    fn score_video_frames(&self, paths: &[PathBuf], sampling: crate::video::Sampling, threads: usize, exit: Option<&EarlyExit>) -> (Vec<Option<VideoFrames>>, Timing) {
        let (nv, nf) = (self.spec.views.len(), sampling.frames);
        let Some(exit) = exit.filter(|exit| exit.covers(nf)) else {
            let (plain, t) = self.score_videos_timed(paths, sampling, threads);
            return (plain.into_iter().map(|r| r.map(|(l, times)| VideoFrames::plain(l, times))).collect(), t);
        };
        let thr = self.threshold_logit();
        let order = &exit.order;
        let half = nf / 2;
        let halves = half > 0 && order[..half].iter().all(|&f| f < half) && exit.stages.iter().any(|st| st.views == half);
        // Frames decoded up front, and the schedule counted in views over them.
        let first = if halves { half } else { nf };
        let by_view = EarlyExit {
            order: order[..first].iter().flat_map(|&f| (0..nv).map(move |v| f * nv + v)).collect(),
            stages: exit.stages.iter().filter(|st| st.views <= first && st.views < nf).map(|st| ExitStage { views: st.views * nv, ..*st }).collect(),
        };
        // Clips that do not yield the usual number of frames go the plain way.
        let odd = std::sync::Mutex::new(Vec::new());
        // Per clip and sampled frame, the time of the frame decoded for it.
        let times: Vec<std::sync::Mutex<Vec<Option<f64>>>> = (0..paths.len()).map(|_| std::sync::Mutex::new(vec![None; nf])).collect();
        let (res, mut t) = self.score_staged_frames(paths.len(), threads, &by_view, first, |i| {
            let frames = crate::video::sample_frames_range_unconverted(&paths[i], sampling, 0, first).ok()?;
            if frames.len() != first {
                odd.lock().unwrap().push(i);
                return None;
            }
            let mut at = times[i].lock().unwrap();
            Some(frames.into_iter().enumerate().map(|(k, (time, frame))| {
                at[k] = Some(time);
                frame
            }).collect())
        });
        // Clips that saw the whole first half and are still undecided.
        let more: Vec<usize> = (0..paths.len()).filter(|&i| halves && res[i].as_ref().is_some_and(|l| l.len() == first * nv && !by_view.decided(l, thr))).collect();
        let mut out: Vec<Option<VideoFrames>> = res.into_iter().map(|r| r.map(|l| VideoFrames {
            decided: by_view.decided(&l, thr),
            logits: l.chunks(nv).map(|c| c.to_vec()).collect(),
            in_looking_order: true,
            times: Vec::new(),
        })).collect();
        let mut odd = odd.into_inner().unwrap();
        if !more.is_empty() {
            crate::stats::REOPENED_CLIPS.add(more.len());
            let (rest, t2) = self.score_stream(more.len(), threads, |j| {
                let frames = crate::video::sample_frames_range(&paths[more[j]], sampling, half, nf).ok()?;
                if frames.len() == nf - half {
                    let mut at = times[more[j]].lock().unwrap();
                    for (k, (time, _)) in frames.iter().enumerate() {
                        at[half + k] = Some(*time);
                    }
                }
                Some(frames.into_iter().map(|(_, frame)| frame).collect::<Vec<_>>())
            });
            for (&i, r) in more.iter().zip(rest) {
                // Second-half frames arrive in clip order; file them in looking order.
                let (Some(seen), Some(r)) = (out[i].as_mut(), r) else { continue };
                if r.len() == nf - half {
                    seen.logits.extend(order[half..].iter().map(|&f| r[f - half].clone()));
                } else {
                    odd.push(i);
                }
            }
            t.wall_s += t2.wall_s;
            t.model_s += t2.model_s;
        }
        for (o, at) in out.iter_mut().zip(times) {
            if let Some(o) = o {
                o.times = at.into_inner().unwrap();
            }
        }
        if !odd.is_empty() {
            let (plain, t2) = self.score_videos_timed(&odd.iter().map(|&i| paths[i].clone()).collect::<Vec<_>>(), sampling, threads);
            for (&i, r) in odd.iter().zip(plain) {
                if let Some((r, times)) = r {
                    out[i] = Some(VideoFrames::plain(r, times));
                }
            }
            t.wall_s += t2.wall_s;
            t.model_s += t2.model_s;
        }
        (out, t)
    }

    /// The early-exit pipeline. `load(i)` yields the `images` images of item
    /// `i` (a photo, or the frames of a clip) on worker threads, once; `exit`
    /// is counted in views over all of them, image after image. Every batch
    /// is filled with the next views of whichever items are waiting, whatever
    /// stage they are at. Returns, per item, the logits of the views looked
    /// at, in looking order.
    ///
    /// Views of one image that come to the same pixels are prepared and
    /// scored once where that is exact (see [`ViewReuse`]): the score then
    /// stands in every place the view has, so the list of logits, the checks
    /// and the point where an item stops are what they would have been.
    pub fn score_staged<F>(&self, n_items: usize, threads: usize, exit: &EarlyExit, images: usize, load: F) -> (Vec<Option<Vec<f32>>>, Timing)
    where
        F: Fn(usize) -> Option<Vec<Rgb>> + Sync,
    {
        self.score_staged_frames(n_items, threads, exit, images, |i| load(i).map(|imgs| imgs.into_iter().map(crate::video::Frame::Rgb).collect()))
    }

    /// [`Detector::score_staged`] for images that may still be video frames
    /// as decoded. An item's worker prepares only what its first stage
    /// scores; the images wait in memory with the item, and a later stage's
    /// frames are converted and its views cut out when the item gets there.
    /// What is kept is bounded: the frames of clips up to
    /// [`KEPT_IMAGE_BYTES`] over all clips in flight, and one photo at a
    /// time; an item past that has all its views cut out up front, as every
    /// item used to, and so do all items when several go through the CPU
    /// engine, where the workers would otherwise idle. Which views are
    /// scored, and their pixels, do not depend on when they are prepared.
    pub fn score_staged_frames<F>(&self, n_items: usize, threads: usize, exit: &EarlyExit, images: usize, load: F) -> (Vec<Option<Vec<f32>>>, Timing)
    where
        F: Fn(usize) -> Option<Vec<crate::video::Frame>> + Sync,
    {
        self.score_staged_frames_then(n_items, threads, exit, images, load, &mut |_, _| {}, None)
    }

    /// [`Detector::score_staged_frames`], handing each item's logits to
    /// `done` as soon as the item is finished, on the calling thread. Once
    /// every item has come in, `watch` hears which items are left, each with
    /// the stage it is working towards, in index order (none when every item
    /// is finished), and again whenever that may have changed, until it
    /// returns true.
    #[allow(clippy::too_many_arguments)]
    fn score_staged_frames_then<F>(&self, n_items: usize, threads: usize, exit: &EarlyExit, images: usize, load: F, done: &mut dyn FnMut(usize, &[f32]), mut watch: Option<&mut dyn FnMut(&[(usize, usize)]) -> bool>) -> (Vec<Option<Vec<f32>>>, Timing)
    where
        F: Fn(usize) -> Option<Vec<crate::video::Frame>> + Sync,
    {
        use rayon::prelude::*;
        use std::collections::{HashMap, VecDeque};
        let nv = self.spec.views.len();
        let pre = self.preprocessor();
        let vl = pre.fed_len();
        let mut stages = Stages { exit, checkpoints: exit.checkpoints(images * nv), nv, units: images * nv, thr: self.threshold_logit(), reuse: false, pre, vl };
        stages.reuse = self.reuses(stages.single_view_runs(n_items));
        let stages = &stages;
        // About four batches' worth of photos, fewer of anything larger.
        let in_flight_cap = (4 * self.batch.max(16) / images.max(1)).max(8);
        let start = std::time::Instant::now();
        let mut model_s = 0f64;
        let mut results: Vec<Option<Vec<f32>>> = vec![None; n_items];
        let next = AtomicUsize::new(0);
        // Bytes of images kept by items in flight.
        let kept = AtomicUsize::new(0);
        // Preparing later stages when they are reached pays where the
        // workers set the pace (the GPU engine) or where there is one item
        // and nothing else to do meanwhile. With several items on the CPU
        // engine the network sets the pace and the workers have time to
        // spare: there, preparing everything up front costs nothing, while
        // preparing between network runs would hold the network up.
        let keep = n_items == 1 || !matches!(self.engine, Engine::Cpu { .. });
        std::thread::scope(|s| {
            let (tx, rx) = crossbeam_channel::bounded::<(usize, Staged)>(threads.max(1) * 2);
            for _ in 0..threads.max(1) {
                let tx = tx.clone();
                let (next, load, kept) = (&next, &load, &kept);
                s.spawn(move || loop {
                    let i = next.fetch_add(1, Ordering::Relaxed);
                    if i >= n_items {
                        break;
                    }
                    let Some(imgs) = load(i).filter(|imgs| imgs.len() == images) else { continue };
                    let mut it = Staged::new(imgs, stages.units);
                    // Keep the images for the later stages while there is room
                    // (one item always may); otherwise prepare everything now.
                    // A photo's later views cost little to cut out next to
                    // what the photo costs to keep, so there is room for one
                    // photo at a time and no more: many photos in flight
                    // would hold more memory than their views for no gain.
                    // A photo something else keeps anyway (for its second
                    // opinion) costs nothing more to keep here, so its later
                    // views are cut out only if a stage asks for them.
                    let room = if images > 1 { KEPT_IMAGE_BYTES } else { 0 };
                    let bytes = it.kept_bytes();
                    let before = kept.fetch_add(bytes, Ordering::Relaxed);
                    if !keep || (bytes > 0 && before != 0 && before + bytes > room) {
                        stages.prepare_everything(&mut it);
                    }
                    stages.prepare(&mut it, 0);
                    it.kept = it.kept_bytes();
                    kept.fetch_sub(bytes - it.kept, Ordering::Relaxed);
                    if tx.send((i, it)).is_err() {
                        break;
                    }
                });
            }
            drop(tx);
            let mut items: HashMap<usize, Staged> = HashMap::new();
            // Items waiting for stage k.
            let mut waiting: Vec<VecDeque<usize>> = vec![VecDeque::new(); stages.checkpoints.len()];
            // Views the waiting items have to put through the network.
            let mut pending = 0;
            let mut open = true;
            // On the GPU engine this thread hands each batch to the GPU without
            // waiting for it (see `gpu_submit_then`), and the logits come back
            // on `done_rx`, so that while the GPU runs one batch this thread
            // hands out the logits of the one before and gathers the next.
            // What a batch holds then differs from running them one at a
            // time, which changes no logit there (see
            // `run_size_changes_logits`). On the CPU engine every batch is run
            // and handed out before the next is gathered.
            #[cfg(target_os = "macos")]
            let pipelined = matches!(self.engine, Engine::Mps { .. }) && !self.run_size_changes_logits();
            #[cfg(not(target_os = "macos"))]
            let pipelined = false;
            // A batch's logits and when its last run was over.
            let (done_tx, done_rx) = crossbeam_channel::unbounded::<(Vec<f32>, std::time::Instant)>();
            // Batches given to the network and not yet handed out, oldest
            // first: their items, in slot order, and when each was handed
            // over. On the GPU engine a second batch waits on the GPU behind
            // the one running, so that it goes from one to the next without
            // waiting for this thread, which meanwhile takes in what the
            // workers finish and hands out the logits of the batch before.
            let depth = if pipelined { 2 } else { 1 };
            let mut sent: VecDeque<Vec<usize>> = VecDeque::new();
            let mut handed: VecDeque<std::time::Instant> = VecDeque::new();
            // When the GPU last finished a batch of this pipeline: a batch
            // counts as running from then or from when it was handed over,
            // whichever is later.
            let mut last_done = start;
            // The logits of a batch run on this thread (CPU engine).
            let mut ran: Option<(Vec<f32>, f64)> = None;
            let mut spare: Vec<Vec<u8>> = vec![Vec::new(), Vec::new(), Vec::new()];
            loop {
                if !open {
                    if let Some(w) = watch.as_mut() {
                        let mut left: Vec<(usize, usize)> = items.iter().map(|(&i, it)| (i, it.stage)).collect();
                        left.sort_unstable();
                        if w(&left) {
                            watch = None;
                        }
                    }
                }
                // The next batches: a full one whenever there is room for it,
                // and one that is not full only when nothing more is coming
                // and the network has nothing else, so that the views the
                // batch in flight hands on can join it.
                while sent.len() < depth && pending > 0 && (pending >= self.batch || (sent.is_empty() && (!open || items.len() >= in_flight_cap))) {
                    // One batch, filled from every stage: later stages first,
                    // to finish items and free what they hold.
                    let mut plan: Vec<usize> = Vec::new();
                    let mut n = 0;
                    for k in (0..waiting.len()).rev() {
                        while let Some(&i) = waiting[k].front() {
                            let per = items[&i].todo.len();
                            if !(n + per <= self.batch.max(per) && (n == 0 || n + per <= self.batch)) {
                                break;
                            }
                            waiting[k].pop_front();
                            plan.push(i);
                            n += per;
                        }
                    }
                    // A run that is not full is padded on the GPU engine. Its
                    // padding slots take views the same items would look at
                    // next and that are cut out already: an item that gets
                    // there finds them scored and needs no run of its own for
                    // them. A view's logit does not depend on what it is run
                    // with, so nothing an item looks at changes.
                    pending -= n;
                    let mut free = self.run_slots(n) - n;
                    let mut depth = 1;
                    while free > 0 {
                        let mut further = false;
                        for i in &plan {
                            further |= stages.ahead(items.get_mut(i).unwrap(), depth, &mut free);
                        }
                        if !further {
                            break;
                        }
                        depth += 1;
                    }
                    // Views of kept photos that the padding takes and that are
                    // not cut out yet, cut out side by side.
                    let mut uncut: Vec<&mut Staged> = items.iter_mut().filter(|(i, it)| plan.contains(i) && it.ahead.iter().any(|&u| !it.cut[u])).map(|(_, it)| it).collect();
                    if uncut.len() > 1 {
                        uncut.par_iter_mut().for_each(|it| stages.cut_ahead(it));
                    } else {
                        uncut.iter_mut().for_each(|it| stages.cut_ahead(it));
                    }
                    let mut buf = spare.pop().unwrap_or_default();
                    let mut slot = 0;
                    for i in &plan {
                        let it = items.get_mut(i).unwrap();
                        buf.resize((slot + it.todo.len() + it.ahead.len()) * vl, 0);
                        for &u in it.todo.iter().chain(&it.ahead) {
                            buf[slot * vl..(slot + 1) * vl].copy_from_slice(&it.fed[u].take().expect("a view is prepared until it is scored"));
                            slot += 1;
                        }
                    }
                    let n = slot;
                    buf.truncate(n * vl);
                    if pipelined {
                        handed.push_back(std::time::Instant::now());
                        #[cfg(target_os = "macos")]
                        {
                            let done_tx = done_tx.clone();
                            self.submit_n_then(&buf, n, vl, move |logits| {
                                let _ = done_tx.send((logits, std::time::Instant::now()));
                            });
                        }
                    } else {
                        let t = std::time::Instant::now();
                        let logits = self.logits_n(&buf, n, vl);
                        ran = Some((logits, t.elapsed().as_secs_f64()));
                    }
                    spare.push(buf);
                    sent.push_back(plan);
                }
                if sent.is_empty() {
                    if !open {
                        break;
                    }
                    // Nothing for the network yet: wait for the workers.
                    match rx.recv() {
                        Ok((i, it)) => {
                            pending += it.todo.len();
                            waiting[0].push_back(i);
                            items.insert(i, it);
                        }
                        Err(_) => open = false,
                    }
                    continue;
                }
                // The oldest batch's logits; while they are on their way,
                // take in items for the batch after the ones already sent.
                let (logits, secs) = match ran.take() {
                    Some(r) => r,
                    None if open && pending < self.batch && items.len() < in_flight_cap => crossbeam_channel::select! {
                        recv(rx) -> got => {
                            match got {
                                Ok((i, it)) => {
                                    pending += it.todo.len();
                                    waiting[0].push_back(i);
                                    items.insert(i, it);
                                }
                                Err(_) => open = false,
                            }
                            continue;
                        }
                        recv(done_rx) -> r => ran_on_gpu(r.expect("the GPU runs every batch it is handed"), &mut handed, &mut last_done),
                    },
                    None => ran_on_gpu(done_rx.recv().expect("the GPU runs every batch it is handed"), &mut handed, &mut last_done),
                };
                model_s += secs;
                let plan = sent.pop_front().expect("a batch was sent");
                // Hand each item its logits, then move the items on. Getting
                // an item's next stage ready can mean converting frames and
                // resizing, so several items do it side by side.
                let mut at = 0;
                let mut moved: Vec<(usize, Staged, usize, bool)> = plan
                    .into_iter()
                    .map(|i| {
                        let mut it = items.remove(&i).unwrap();
                        let scored = it.todo.len();
                        for u in std::mem::take(&mut it.todo) {
                            it.logit[u] = Some(logits[at]);
                            at += 1;
                        }
                        for u in std::mem::take(&mut it.ahead) {
                            it.logit[u] = Some(logits[at]);
                            it.early[u] = true;
                            at += 1;
                        }
                        (i, it, scored, false)
                    })
                    .collect();
                let step = |m: &mut (usize, Staged, usize, bool)| m.3 = stages.advance(&mut m.1, m.2);
                if moved.len() > 1 {
                    moved.par_iter_mut().for_each(step);
                } else {
                    moved.iter_mut().for_each(step);
                }
                for (i, mut it, _, finished) in moved {
                    let now = if finished { 0 } else { it.kept_bytes() };
                    kept.fetch_sub(it.kept - now, Ordering::Relaxed);
                    it.kept = now;
                    if finished {
                        // Its images go before `done` hears of it, so that a
                        // photo shared with the second opinion is the second
                        // opinion's alone by then (see `KeptPhotos::take`).
                        it.images = Vec::new();
                        done(i, &it.seen);
                        results[i] = Some(it.seen);
                    } else {
                        pending += it.todo.len();
                        waiting[it.stage].push_back(i);
                        items.insert(i, it);
                    }
                }
            }
        });
        (results, Timing { images: n_items, wall_s: start.elapsed().as_secs_f64(), model_s })
    }

    /// Switch this detector to its video profile (views and calibration).
    /// Returns the number of frames the profile asks for.
    pub fn use_video_profile(&mut self) -> usize {
        match self.spec.video.clone() {
            Some(v) => {
                self.spec.views = v.views;
                self.spec.logit_scale = v.logit_scale;
                self.spec.logit_bias = v.logit_bias;
                v.frames
            }
            None => 8,
        }
    }

    /// Calibrated P(AI-generated) from per-view logits.
    pub fn probability(&self, view_logits: &[f32]) -> f32 {
        sigmoid(self.calibrated_logit(view_logits))
    }

    /// The logit of [`Detector::probability`]: 0 is the decision threshold.
    pub fn calibrated_logit(&self, view_logits: &[f32]) -> f32 {
        let z = view_logits.iter().sum::<f32>() / view_logits.len() as f32;
        self.spec.logit_scale * z + self.spec.logit_bias
    }

    /// Score already-decoded images (e.g. video frames). Returns per-image
    /// per-view logits.
    pub fn score_images(&self, imgs: &[Rgb]) -> Vec<Vec<f32>> {
        let vl = self.view_len();
        use rayon::prelude::*;
        let pre = self.preprocessor();
        let reuse = self.reuses(false);
        // Per image: the views to score, and where each of its views finds its score among them.
        let prepared: Vec<(Vec<usize>, Vec<u8>)> = imgs.par_iter().map(|im| pre.distinct(im, reuse, false)).collect();
        let flat: Vec<u8> = prepared.iter().flat_map(|(_, views)| views.iter().copied()).collect();
        let mut logits = Vec::with_capacity(flat.len() / vl);
        let mut buf = vec![0u8; self.batch * vl];
        for chunk in flat.chunks(self.batch * vl) {
            buf[..chunk.len()].copy_from_slice(chunk);
            crate::stats::SCORED_VIEWS.add(chunk.len() / vl);
            logits.extend_from_slice(&self.logits(&buf)[..chunk.len() / vl]);
        }
        let mut start = 0;
        prepared
            .iter()
            .map(|(at, views)| {
                let own = &logits[start..start + views.len() / vl];
                start += own.len();
                at.iter().map(|&k| own[k]).collect()
            })
            .collect()
    }

    /// Score image files end to end. Decoding and preprocessing run on
    /// `threads` workers while the GPU consumes batches. Returns per-file
    /// per-view logits (`None` for unreadable files) and timing.
    pub fn score_files(&self, paths: &[PathBuf], threads: usize) -> (Vec<Option<Vec<f32>>>, Timing) {
        self.score_files_keeping(paths, threads, &KeptPhotos::none())
    }

    /// [`Detector::score_files`], keeping each decoded photo in `kept` (if it
    /// fits) for a second opinion.
    pub fn score_files_keeping(&self, paths: &[PathBuf], threads: usize, kept: &KeptPhotos) -> (Vec<Option<Vec<f32>>>, Timing) {
        self.score_files_keeping_noting(paths, threads, kept, &image_io::DecodeNotes::none())
    }

    /// [`Detector::score_files_keeping`], noting each photo's format and
    /// size in `notes` as it is decoded.
    pub fn score_files_keeping_noting(&self, paths: &[PathBuf], threads: usize, kept: &KeptPhotos, notes: &image_io::DecodeNotes) -> (Vec<Option<Vec<f32>>>, Timing) {
        let (res, t) = self.score_stream(paths.len(), threads, |i| {
            let image = notes.load(i, &paths[i]).ok()?;
            kept.keep(i, &image);
            Some(vec![image])
        });
        (res.into_iter().map(|r| r.map(|mut v| v.remove(0))).collect(), t)
    }

    /// Score clips: `sampling.frames` frames each, decoded on worker threads.
    /// Returns per-clip, per-frame, per-view logits.
    pub fn score_videos(&self, paths: &[PathBuf], sampling: crate::video::Sampling, threads: usize) -> (Vec<Option<Vec<Vec<f32>>>>, Timing) {
        self.score_stream(paths.len(), threads, |i| crate::video::sample_frames(&paths[i], sampling).ok())
    }

    /// [`Detector::score_videos`], with the time of the frame decoded for
    /// each sampled frame (none for consecutive sampling).
    fn score_videos_timed(&self, paths: &[PathBuf], sampling: crate::video::Sampling, threads: usize) -> (Vec<Option<(Vec<Vec<f32>>, Vec<Option<f64>>)>>, Timing) {
        if sampling.consecutive {
            let (plain, t) = self.score_videos(paths, sampling, threads);
            return (plain.into_iter().map(|r| r.map(|l| (l, Vec::new()))).collect(), t);
        }
        let times: Vec<std::sync::Mutex<Vec<Option<f64>>>> = (0..paths.len()).map(|_| std::sync::Mutex::new(vec![None; sampling.frames])).collect();
        let (res, t) = self.score_stream(paths.len(), threads, |i| {
            let frames = crate::video::sample_frames_range(&paths[i], sampling, 0, sampling.frames).ok()?;
            let mut at = times[i].lock().unwrap();
            Some(frames.into_iter().enumerate().map(|(k, (time, frame))| {
                at[k] = Some(time);
                frame
            }).collect())
        });
        (res.into_iter().zip(times).map(|(r, at)| r.map(|l| (l, at.into_inner().unwrap()))).collect(), t)
    }

    /// Generic pipeline: `load(i)` yields the images of item `i` (one for a
    /// photo, several frames for a clip) on worker threads; views are batched
    /// across items on the GPU. Returns per-item, per-image, per-view logits.
    /// Views of one image that come to the same pixels are scored once where
    /// that is exact (see [`ViewReuse`]), and the score is given to each.
    pub fn score_stream<F>(&self, n_items: usize, threads: usize, load: F) -> (Vec<Option<Vec<Vec<f32>>>>, Timing)
    where
        F: Fn(usize) -> Option<Vec<Rgb>> + Sync,
    {
        let next = AtomicUsize::new(0);
        let next = || Some(next.fetch_add(1, Ordering::Relaxed)).filter(|&i| i < n_items);
        self.score_stream_from(n_items, threads, next, threads.max(1) * 2, load)
    }

    /// [`Detector::score_stream`] over the items that `next` hands out (each
    /// at most once, all below `n_items`) until it returns `None`; `queue`
    /// items may wait, prepared, between the workers and the network.
    fn score_stream_from<N, F, T>(&self, n_items: usize, threads: usize, next: N, queue: usize, load: F) -> (Vec<Option<Vec<Vec<f32>>>>, Timing)
    where
        N: Fn() -> Option<usize> + Sync,
        F: Fn(usize) -> Option<Vec<T>> + Sync,
        T: std::borrow::Borrow<Rgb>,
    {
        let nv = self.spec.views.len();
        let pre = self.preprocessor();
        let vl = pre.fed_len();
        let reuse = self.reuses(false);
        // (item, where each view of each image finds its score among the
        // item's scored views, those views in fed form)
        let (tx, rx) = crossbeam_channel::bounded::<(usize, Vec<usize>, Vec<u8>)>(queue.max(1));
        let mut results: Vec<Option<Vec<Vec<f32>>>> = vec![None; n_items];
        let start = std::time::Instant::now();
        let mut model_s = 0f64;
        std::thread::scope(|s| {
            for _ in 0..threads.max(1) {
                let tx = tx.clone();
                let (next, pre, load) = (&next, &pre, &load);
                s.spawn(move || {
                    while let Some(i) = next() {
                        let Some(imgs) = load(i) else { continue };
                        let mut at = Vec::with_capacity(imgs.len() * nv);
                        let mut v = Vec::with_capacity(imgs.len() * nv * vl);
                        for im in &imgs {
                            let (own, views) = pre.distinct(std::borrow::Borrow::<Rgb>::borrow(im), reuse, true);
                            at.extend(own.iter().map(|k| v.len() / vl + k));
                            v.extend_from_slice(&views);
                        }
                        if tx.send((i, at, v)).is_err() {
                            break;
                        }
                    }
                });
            }
            drop(tx);
            let mut buf = vec![0u8; self.batch * vl];
            // Slots filled in `buf`: which item each view belongs to.
            let mut owners: Vec<usize> = Vec::with_capacity(self.batch);
            let mut acc: std::collections::HashMap<usize, Vec<f32>> = std::collections::HashMap::new();
            let mut flush = |owners: &mut Vec<usize>, buf: &[u8], acc: &mut std::collections::HashMap<usize, Vec<f32>>| {
                if owners.is_empty() {
                    return;
                }
                let t = std::time::Instant::now();
                let logits = self.logits_n(buf, owners.len(), vl);
                model_s += t.elapsed().as_secs_f64();
                for (k, &i) in owners.iter().enumerate() {
                    acc.entry(i).or_default().push(logits[k]);
                }
                owners.clear();
            };
            // Per item: how many views it has in the network's queue, and its map.
            let mut expect: std::collections::HashMap<usize, (usize, Vec<usize>)> = std::collections::HashMap::new();
            // An item's logits per image and view, from the logits of its scored views.
            let spread = |l: &[f32], at: &[usize]| at.chunks_exact(nv).map(|c| c.iter().map(|&k| l[k]).collect()).collect::<Vec<Vec<f32>>>();
            for (i, at, v) in rx {
                expect.insert(i, (v.len() / vl, at));
                for view in v.chunks_exact(vl) {
                    let k = owners.len();
                    buf[k * vl..(k + 1) * vl].copy_from_slice(view);
                    owners.push(i);
                    if owners.len() == self.batch {
                        flush(&mut owners, &buf, &mut acc);
                    }
                }
                // Hand back any item whose views are all scored.
                let done: Vec<usize> = acc.iter().filter(|(k, l)| expect.get(k).map(|e| e.0) == Some(l.len())).map(|(k, _)| *k).collect();
                for k in done {
                    let l = acc.remove(&k).unwrap();
                    let (_, at) = expect.remove(&k).unwrap();
                    results[k] = Some(spread(&l, &at));
                }
            }
            flush(&mut owners, &buf, &mut acc);
            for (k, l) in acc.drain() {
                results[k] = expect.remove(&k).map(|(_, at)| spread(&l, &at));
            }
        });
        (results, Timing { images: n_items, wall_s: start.elapsed().as_secs_f64(), model_s })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn kept_photos_stay_within_their_budget_and_are_taken_once() {
        let photo = |w: u32, v: u8| Rgb { w, h: 1, data: vec![v; w as usize * 3] };
        let kept = KeptPhotos::new(4, 10 * 3);
        kept.keep(0, &photo(4, 1));
        kept.keep(1, &photo(4, 2));
        // 8 of the 10 pixels are taken: a photo of 4 more does not fit.
        kept.keep(2, &photo(4, 3));
        assert!(kept.take(2).is_none());
        assert_eq!(kept.take(1).unwrap().data, vec![2; 12]);
        assert!(kept.take(1).is_none(), "a kept photo is given out once");
        // Its room is back, so now it fits.
        kept.keep(2, &photo(4, 3));
        assert_eq!(kept.take(2).unwrap().data, vec![3; 12]);
        kept.discard(0);
        assert!(kept.take(0).is_none());
        // With everything given back, the whole budget is free again.
        kept.keep(3, &photo(10, 4));
        assert_eq!(kept.take(3).unwrap().w, 10);
        // Out of range, or keeping nothing at all: nothing is kept, nothing breaks.
        kept.keep(9, &photo(1, 5));
        assert!(kept.take(9).is_none());
        let none = KeptPhotos::none();
        none.keep(0, &photo(1, 6));
        assert!(none.take(0).is_none());
    }

    #[test]
    fn a_photo_kept_shared_is_the_first_stages_pixels_within_the_same_budget() {
        use crate::video::Frame;
        let photo = |w: u32, v: u8| Rgb { w, h: 1, data: vec![v; w as usize * 3] };
        let kept = KeptPhotos::new(4, 10 * 3);
        // Kept: the first stage gets the very pixels the keeper holds, and
        // they cost the first stage nothing more.
        let Frame::Shared(first) = kept.keep_shared(0, photo(4, 1)) else { panic!("a photo that fits is shared") };
        let shared = Frame::Shared(first.clone());
        assert_eq!((shared.own_bytes(), shared.rgb_bytes()), (0, 12));
        // Taken while the first stage still holds it: a copy, the same pixels.
        let taken = kept.take(0).unwrap();
        assert_eq!(taken.data, first.data);
        assert_ne!(taken.data.as_ptr(), first.data.as_ptr());
        // Taken after the first stage let go of it: the photo itself, no copy.
        let Frame::Shared(first) = kept.keep_shared(1, photo(4, 2)) else { panic!("its room was given back") };
        let at = first.data.as_ptr();
        drop(first);
        assert_eq!(kept.take(1).unwrap().data.as_ptr(), at);
        // A photo that does not fit is the first stage's alone, and counts.
        let Frame::Shared(_held) = kept.keep_shared(2, photo(8, 3)) else { panic!("8 of 10 fit") };
        let alone = kept.keep_shared(3, photo(4, 4));
        assert!(matches!(alone, Frame::Rgb(_)));
        assert_eq!(alone.own_bytes(), 12);
        assert!(kept.take(3).is_none());
        // Out of range or keeping nothing: the photo goes on alone.
        assert!(matches!(kept.keep_shared(9, photo(1, 5)), Frame::Rgb(_)));
        assert!(matches!(KeptPhotos::none().keep_shared(0, photo(1, 6)), Frame::Rgb(_)));
    }

    #[test]
    fn second_opinion_band_and_verdict() {
        let so = SecondOpinion { lo: -1.0, hi: 4.0, threshold: 1.0 };
        // Only clips strictly inside the band are sent on.
        assert!(so.wanted(0.0) && so.wanted(3.9));
        assert!(!so.wanted(-1.0) && !so.wanted(4.0) && !so.wanted(7.5));
        // Flagged exactly when the two logits add up to more than the threshold.
        assert!(so.probability(2.0, -0.5) > 0.5);
        assert!(so.probability(2.0, -1.5) < 0.5);
        assert!(so.probability(-0.5, 2.0) > 0.5);
    }

    #[test]
    fn photo_second_opinion_band_and_verdict() {
        let so = PhotoSecondOpinion { lo: -7.0, hi: 0.5, weight: 0.5, threshold: 0.0 };
        // Only photos strictly inside the band are sent on.
        assert!(so.wanted(-6.9) && so.wanted(0.0) && so.wanted(0.4));
        assert!(!so.wanted(-7.0) && !so.wanted(0.5) && !so.wanted(3.0));
        // Flagged exactly when half the first logit plus the second is positive:
        // a confident second network overrules a first stage that leant to "real" ...
        assert!(so.probability(-4.0, 2.5) > 0.5);
        assert!(so.probability(-4.0, 1.5) < 0.5);
        // ... and a first stage that only just flagged a photo can be overruled too.
        assert!(so.probability(0.4, -1.0) < 0.5);
        assert!(so.probability(0.4, 0.0) > 0.5);
    }

    #[test]
    fn a_photo_outside_the_band_is_scored_on_the_band_s_scale() {
        let so = PhotoSecondOpinion { lo: -4.0, hi: 4.0, weight: 4.3, threshold: 0.94 };
        // Just inside with a neutral second network, and just outside: the same score, not a lower one.
        assert!((so.alone(4.0) - so.probability(3.999, 0.0)).abs() < 1e-5);
        assert!(so.alone(4.01) > so.probability(3.99, 0.0));
        // Order and the verdict at 0.5 are the first stage's, on both sides.
        let z = [-30.0f32, -9.0, -5.0, -4.0, 4.0, 4.5, 6.0];
        assert!(z.windows(2).all(|w| so.alone(w[0]) < so.alone(w[1])));
        assert!(z.iter().all(|&z| (so.alone(z) > 0.5) == (z > 0.0)));
        // A spec whose scale would flip a verdict keeps the first stage's score.
        let odd = PhotoSecondOpinion { lo: -1.0, hi: 0.1, weight: 1.0, threshold: 2.0 };
        assert_eq!(odd.alone(0.5), sigmoid(0.5));
    }

    #[test]
    fn the_jpeg_rule_moves_the_cutoff_of_its_bin_only() {
        let rule = JpegRule { max_quality: 95, cutoff: 0.388389 };
        // ln(0.611611 / 0.388389) = 0.454089.
        assert!((rule.shift() - 0.454089).abs() < 1e-6, "{}", rule.shift());
        assert!(rule.applies(Some(95)) && rule.applies(Some(1)));
        assert!(!rule.applies(Some(96)) && !rule.applies(None));
        assert_eq!(rule.adjust(-1.25, Some(96)), -1.25);
        assert_eq!(rule.adjust(-1.25, None), -1.25);
        // In the bin, a score above 0.5 is one that was above the cutoff,
        // away from a hair's breadth around it; order is kept.
        let mut last = f32::NEG_INFINITY;
        for k in -4000..=4000 {
            let c = k as f32 / 1000.0;
            let (old, new) = (sigmoid(c), sigmoid(rule.adjust(c, Some(90))));
            if (c + rule.shift()).abs() > 1e-5 {
                assert_eq!(new > 0.5, old as f64 > 0.388389, "calibrated logit {c}");
            }
            assert!(new >= last);
            last = new;
        }
    }

    #[test]
    fn photo_spec_keeps_its_band_and_older_specs_have_none() {
        let old = r#"{"img":224,"views":[{"native":{"crop":224}}]}"#;
        let mut m: ModelSpec = serde_json::from_str(old).unwrap();
        assert!(m.second_opinion.is_none());
        assert!(!serde_json::to_string(&m).unwrap().contains("second_opinion"));
        m.second_opinion = Some(PhotoSecondOpinion { lo: -7.0, hi: 0.5, weight: 0.5, threshold: 0.0 });
        let again: ModelSpec = serde_json::from_str(&serde_json::to_string(&m).unwrap()).unwrap();
        assert_eq!(again.second_opinion, m.second_opinion);
    }

    #[test]
    fn video_spec_without_second_opinion_still_parses() {
        let old = r#"{"frames":16,"views":[{"native":{"crop":224}}],"logit_scale":1.0,"logit_bias":0.0}"#;
        let v: VideoSpec = serde_json::from_str(old).unwrap();
        assert!(v.second_opinion.is_none());
        assert!(!serde_json::to_string(&v).unwrap().contains("second_opinion"));
    }

    #[test]
    fn early_exit_stops_only_when_clear() {
        let e = EarlyExit::standard();
        let thr = 2.0;
        // Order is view 2, 0, 1, 3, 4, 5. First view far below the threshold: one look.
        assert_eq!(e.looked_at(&[0.0, 0.0, -6.0, 0.0, 0.0, 0.0], thr), vec![-6.0]);
        // First view far above: one look.
        assert_eq!(e.looked_at(&[0.0, 0.0, 11.5, 0.0, 0.0, 0.0], thr).len(), 1);
        // Undecided after one, clear after two (mean 8 is 6 over).
        assert_eq!(e.looked_at(&[9.0, 0.0, 7.0, 0.0, 0.0, 0.0], thr), vec![7.0, 9.0]);
        // Clear after four (mean 0 is 2 under).
        assert_eq!(e.looked_at(&[0.5, 1.0, 0.0, -1.5, 5.0, 5.0], thr).len(), 4);
        // Near the threshold throughout: all six, in looking order.
        assert_eq!(e.looked_at(&[2.0, 3.0, 1.0, 2.5, 4.0, 5.0], thr), vec![1.0, 2.0, 3.0, 2.5, 4.0, 5.0]);
    }

    #[test]
    fn clip_schedule_covers_every_frame_once() {
        let e = EarlyExit::video_standard();
        let mut o = e.order.clone();
        o.sort_unstable();
        assert_eq!(o, (0..16).collect::<Vec<_>>());
        // The first half of the clip is looked at before the second, with a
        // check when it is done, so decoding can stop there.
        assert!(e.order[..8].iter().all(|&f| f < 8) && e.stages.iter().any(|st| st.views == 8));
        assert!(e.stages.windows(2).all(|w| w[0].views < w[1].views));
        // Margins stay outside the second-opinion band's reach from the threshold on the low side.
        assert!(e.stages.iter().all(|st| st.below >= 3.0 && st.above >= 3.0));
    }

    #[cfg(target_os = "macos")]
    #[test]
    fn fed_pixels_match_the_float_normalisation() {
        let mut im = Rgb::new(4, 4);
        for (i, v) in im.data.iter_mut().enumerate() {
            *v = (i * 37 % 256) as u8;
        }
        let mut want = vec![0f32; 48];
        im.write_chw(&mut want);
        for prec in [Precision::F32, Precision::F16] {
            let f = PixelFeed::new(prec);
            let mut got = vec![0u8; 48 * f.width()];
            f.convert_view(&im.data, &mut got);
            for (i, w) in want.iter().enumerate() {
                let g = if prec == Precision::F32 {
                    f32::from_ne_bytes(got[i * 4..][..4].try_into().unwrap())
                } else {
                    half::f16::from_bits(u16::from_ne_bytes(got[i * 2..][..2].try_into().unwrap())).to_f32()
                };
                assert!((g - w).abs() < 2e-3, "{prec:?} value {i}: {g} vs {w}");
            }
        }
    }

    #[test]
    fn specs_without_the_new_fields_still_parse() {
        let old = r#"{"img":224,"views":[{"native":{"crop":224}}]}"#;
        let m: ModelSpec = serde_json::from_str(old).unwrap();
        assert!(m.early_exit.is_none() && m.strict.is_none());
    }

    #[test]
    fn the_shipped_specs_load_and_write_back_byte_for_byte() {
        // Read only: a new optional field must not change what a released spec says or how it is written.
        for name in ["tintype.json", "tintype-video.json"] {
            let path = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("models").join(name);
            let text = std::fs::read_to_string(&path).unwrap();
            let spec: ModelSpec = serde_json::from_str(&text).unwrap();
            assert!(spec.review.is_none() && spec.video.as_ref().is_some_and(|v| v.review.is_none()), "{name}");
            assert_eq!(serde_json::to_string_pretty(&spec).unwrap(), text, "{name} does not round-trip");
            assert!(!text.contains("review"), "{name}");
        }
    }

    #[test]
    fn a_review_band_is_stored_only_when_set() {
        let old = r#"{"img":224,"views":[{"native":{"crop":224}}],"video":{"frames":16,"views":[{"native":{"crop":224}}]}}"#;
        let mut m: ModelSpec = serde_json::from_str(old).unwrap();
        assert!(m.review.is_none() && m.video.as_ref().unwrap().review.is_none());
        assert!(!serde_json::to_string(&m).unwrap().contains("review"));
        m.review = Some(crate::review::Review { margin: 1.5, view_disagreement: None });
        m.video.as_mut().unwrap().review = Some(crate::review::Review { margin: 2.0, view_disagreement: Some(0.5) });
        let text = serde_json::to_string(&m).unwrap();
        assert!(text.contains(r#""review":{"margin":1.5}"#) && text.contains(r#""review":{"margin":2.0,"view_disagreement":0.5}"#), "{text}");
        let again: ModelSpec = serde_json::from_str(&text).unwrap();
        assert_eq!((again.review, again.video.unwrap().review), (m.review, m.video.unwrap().review));
    }

    #[test]
    fn released_specs_round_trip_byte_for_byte_and_carry_no_unfitted_mark() {
        // The new optional field must not appear in, or change, a finished model's spec.
        for name in ["models/tintype.json", "models/tintype-video.json"] {
            let text = std::fs::read_to_string(std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join(name)).unwrap();
            let spec: ModelSpec = serde_json::from_str(&text).unwrap();
            assert!(spec.uncalibrated.is_none() && spec.uncalibrated_warning(std::path::Path::new(name)).is_none(), "{name}");
            assert_eq!(serde_json::to_string_pretty(&spec).unwrap(), text, "{name} does not round-trip");
        }
        // A marked spec keeps its mark through a save and a load, and says which profiles are unfitted.
        let mut spec = ModelSpec::commfor(224);
        spec.uncalibrated = Some(vec!["photo".into(), "video".into()]);
        let again: ModelSpec = serde_json::from_str(&serde_json::to_string(&spec).unwrap()).unwrap();
        assert_eq!(again.uncalibrated, spec.uncalibrated);
        let warning = again.uncalibrated_warning(std::path::Path::new("runs/x.safetensors")).unwrap();
        assert!(warning.contains("runs/x.safetensors is not calibrated (photo, video)"), "{warning}");
        // An empty list is the same as none.
        spec.uncalibrated = Some(vec![]);
        assert!(spec.uncalibrated_warning(std::path::Path::new("x")).is_none());
    }

    #[test]
    fn video_weights_default_to_the_photo_checkpoint() {
        let p = std::path::Path::new("/nonexistent/dir/tintype.safetensors");
        assert_eq!(video_weights_for(p), p);
    }
}
