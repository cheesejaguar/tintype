//! Causal replay of a live check beside a video player
//! (docs/runbooks/live-check.md). Research tooling: nothing in `detect`,
//! `batch` or `serve` uses it.
//!
//! A check makes 16 looks at 2 Hz (0.25, 0.75, ... 7.75 s after it starts).
//! Each look scores the latest frame at or before the player's position at
//! that moment, so nothing from the future is used. A seek or a change of
//! source resets the check: a new one starts at the new position. Every look
//! that could not be made is reported with its reason (the clip ended, the
//! decoder failed, a reset cut the check short), and the bounded-work rule
//! (one inference in flight, one frame pending, a newer frame replacing the
//! pending one) is simulated from the inference time measured for each look.
//!
//! Every look is scored, whatever the rule would have dropped, so that the
//! analysis (`scripts/live-check-report.py`) can replay other latencies. Only
//! the frames looks ask for are converted and scored, and reading a clip
//! stops at the last position any of its looks asks for.
use crate::detector::{Detector, Device, ModelSpec, ViewSpec};
use crate::ingest::Item;
use anyhow::{bail, ensure, Context, Result};
use std::collections::HashMap;
use std::io::Write;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicUsize, Ordering};

/// When a check looks: `looks` looks, the first `first` seconds after the
/// check starts and then every `every` seconds.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Schedule {
    pub looks: usize,
    pub first: f64,
    pub every: f64,
}

impl Schedule {
    /// 16 looks at 2 Hz: 0.25, 0.75, ... 7.75 s.
    pub fn standard() -> Self {
        Self { looks: 16, first: 0.25, every: 0.5 }
    }

    /// Check time of look `k`.
    pub fn at(&self, k: usize) -> f64 {
        self.first + k as f64 * self.every
    }
}

/// Something the viewer does part-way through a session, at session time `at`.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Event {
    /// Jump to clip position `to` (seconds).
    Seek { at: f64, to: f64 },
    /// Change to the other clip of the pair (see [`Options::partners`]), from its start.
    Switch { at: f64 },
}

impl Event {
    fn at(&self) -> f64 {
        match *self {
            Event::Seek { at, .. } | Event::Switch { at } => at,
        }
    }
}

/// One simulated viewing of a clip: playback from `start` seconds, with
/// `events` at the given session times.
#[derive(Clone, Debug, PartialEq)]
pub struct Session {
    pub start: f64,
    pub events: Vec<Event>,
}

impl Session {
    /// `START[;seek@AT=TO][;switch@AT]...`, times in seconds: `0`, `0;seek@4=12`, `0;switch@4`.
    pub fn parse(s: &str) -> Result<Self> {
        let mut parts = s.split(';').map(str::trim);
        let num = |v: &str| -> Result<f64> {
            let x: f64 = v.parse().with_context(|| format!("`{v}` is not a number of seconds in session `{s}`"))?;
            ensure!(x.is_finite() && x >= 0.0, "times must be finite and not negative in session `{s}`");
            Ok(x)
        };
        let start = num(parts.next().unwrap_or(""))?;
        let mut events = Vec::new();
        for p in parts {
            if let Some(rest) = p.strip_prefix("seek@") {
                let (at, to) = rest.split_once('=').ok_or_else(|| anyhow::anyhow!("a seek is `seek@AT=TO`, not `{p}`"))?;
                events.push(Event::Seek { at: num(at)?, to: num(to)? });
            } else if let Some(at) = p.strip_prefix("switch@") {
                events.push(Event::Switch { at: num(at)? });
            } else {
                bail!("unknown event `{p}` in session `{s}` (use seek@AT=TO or switch@AT)");
            }
        }
        ensure!(events.windows(2).all(|w| w[0].at() < w[1].at()), "events must be in increasing time in session `{s}`");
        ensure!(events.first().is_none_or(|e| e.at() > 0.0), "the first event must come after the session starts in `{s}`");
        Ok(Self { start, events })
    }

    /// The session written back as [`Session::parse`] reads it.
    pub fn spec(&self) -> String {
        let mut s = format!("{}", self.start);
        for e in &self.events {
            match *e {
                Event::Seek { at, to } => s.push_str(&format!(";seek@{at}={to}")),
                Event::Switch { at } => s.push_str(&format!(";switch@{at}")),
            }
        }
        s
    }

    pub fn needs_partner(&self) -> bool {
        self.events.iter().any(|e| matches!(e, Event::Switch { .. }))
    }
}

/// Why a check began.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Kind {
    /// At the start of the session.
    Start,
    /// After a seek reset the previous check.
    Seek,
    /// After a change of source reset the previous check.
    Switch,
    /// The counterfactual without resets: one check from the session's
    /// start that keeps its looks across every seek and change of source.
    Carry,
}

impl Kind {
    pub fn name(self) -> &'static str {
        match self {
            Kind::Start => "start",
            Kind::Seek => "seek",
            Kind::Switch => "switch",
            Kind::Carry => "carry",
        }
    }
}

/// One look as planned: when, and which frame it asks for.
#[derive(Clone, Debug, PartialEq)]
pub struct LookPlan {
    pub k: usize,
    /// Seconds after the check started.
    pub t: f64,
    /// Clip (manifest index) on screen at that moment.
    pub source: usize,
    /// Player position in that clip, seconds after its first frame.
    pub pos: f64,
    /// A seek or a change of source reset the check before this look.
    pub reset: bool,
}

#[derive(Clone, Debug, PartialEq)]
pub struct CheckPlan {
    pub kind: Kind,
    /// Session time at which the check started.
    pub begin: f64,
    pub looks: Vec<LookPlan>,
}

/// The checks of one session on `clip`. A session with a change of source
/// and no partner has none. Each stretch of playback between events gets
/// its own check, cut short (looks marked `reset`) by the next event; with
/// events, one more check, of kind [`Kind::Carry`], keeps its looks across
/// them all.
pub fn plan(s: &Session, clip: usize, partner: Option<usize>, sch: &Schedule) -> Vec<CheckPlan> {
    if s.needs_partner() && partner.is_none() {
        return Vec::new();
    }
    // Stretches of playback: (session time it starts, clip, position at that time, why).
    let mut stretches = vec![(0.0, clip, s.start, Kind::Start)];
    for e in &s.events {
        let (_, source, _, _) = *stretches.last().unwrap();
        stretches.push(match *e {
            Event::Seek { at, to } => (at, source, to, Kind::Seek),
            Event::Switch { at } => (at, if source == clip { partner.unwrap() } else { clip }, 0.0, Kind::Switch),
        });
    }
    // Where the player is at session time `tau` (an event applies to looks at or after it).
    let place = |tau: f64| {
        let &(from, source, pos, _) = stretches.iter().rev().find(|st| st.0 <= tau).unwrap();
        (source, pos + (tau - from))
    };
    let mut checks: Vec<CheckPlan> = stretches
        .iter()
        .enumerate()
        .map(|(i, &(from, source, pos, kind))| {
            let next = stretches.get(i + 1).map(|st| st.0);
            let looks = (0..sch.looks)
                .map(|k| {
                    let t = sch.at(k);
                    LookPlan { k, t, source, pos: pos + t, reset: next.is_some_and(|n| from + t >= n) }
                })
                .collect();
            CheckPlan { kind, begin: from, looks }
        })
        .collect();
    if !s.events.is_empty() {
        let looks = (0..sch.looks)
            .map(|k| {
                let t = sch.at(k);
                let (source, pos) = place(t);
                LookPlan { k, t, source, pos, reset: false }
            })
            .collect();
        checks.push(CheckPlan { kind: Kind::Carry, begin: 0.0, looks });
    }
    checks
}

/// The mean over the made looks among the last `w` (look `k` and the
/// `w - 1` before it), for every look; `None` where none of them was made.
/// With `w` at least the number of looks this is the prefix mean.
pub fn trailing(values: &[Option<f32>], w: usize) -> Vec<Option<f32>> {
    let w = w.max(1);
    (0..values.len())
        .map(|k| {
            let window = &values[(k + 1).saturating_sub(w)..=k];
            let made: Vec<f32> = window.iter().flatten().copied().collect();
            (!made.is_empty()).then(|| made.iter().sum::<f32>() / made.len() as f32)
        })
        .collect()
}

/// The bounded-work rule: one inference in flight and one frame pending; a
/// frame that arrives while one is pending replaces it, and the replaced
/// one is dropped. `arrivals[k]` is the arrival time of look `k`'s frame
/// and its inference time, `None` for a look that had no frame. Returns,
/// per look, when its result is ready; `None` for a look that was dropped
/// or had no frame. Arrivals must be in increasing time.
pub fn bounded(arrivals: &[Option<(f64, f64)>]) -> Vec<Option<f64>> {
    let mut done = vec![None; arrivals.len()];
    let mut free_at = f64::NEG_INFINITY;
    let mut pending: Option<usize> = None;
    for (k, a) in arrivals.iter().enumerate() {
        let Some((t, latency)) = *a else { continue };
        if let Some(p) = pending.filter(|_| free_at <= t) {
            free_at += arrivals[p].unwrap().1;
            done[p] = Some(free_at);
            pending = None;
        }
        if free_at <= t {
            free_at = t + latency;
            done[k] = Some(free_at);
        } else {
            pending = Some(k);
        }
    }
    if let Some(p) = pending {
        done[p] = Some(free_at + arrivals[p].unwrap().1);
    }
    done
}

/// Why a look was not made.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Gap {
    /// The clip had ended: the position is past its last frame.
    Ended,
    /// The decoder failed before reaching the position.
    Decode,
    /// A seek or change of source reset the check first.
    Reset,
}

impl Gap {
    pub fn name(self) -> &'static str {
        match self {
            Gap::Ended => "ended",
            Gap::Decode => "decode",
            Gap::Reset => "reset",
        }
    }
}

/// What a look found once decoded and scored.
#[derive(Clone, Debug, Default)]
pub struct Scored {
    /// Time of the frame used, seconds after the clip's first frame.
    pub frame_t: Option<f64>,
    pub gap: Option<Gap>,
    /// Raw logits of the views, in `--views` order.
    pub logits: Vec<f32>,
    /// Cutting and converting the views, on a decode thread.
    pub prep_ms: f32,
    /// The network on the views of this one look, alone.
    pub infer_ms: f32,
}

pub struct Options {
    pub weights: PathBuf,
    pub manifests: Vec<PathBuf>,
    pub out: PathBuf,
    pub sessions: Vec<Session>,
    /// Pairs of clips (paths as in the manifests) that a change of source
    /// moves between, either way.
    pub partners: Option<PathBuf>,
    /// Indices into the video profile's views; empty means all of them.
    pub views: Vec<usize>,
    /// Trailing windows, in looks.
    pub windows: Vec<usize>,
    pub schedule: Schedule,
    pub device: Device,
    pub threads: usize,
    /// Score only the first N clips of the manifests (a pipeline check).
    pub limit: Option<usize>,
}

/// One clip's decoded looks on their way to the network.
struct Prepared {
    clip: usize,
    info: ClipInfo,
    /// Per requested position (in milliseconds): the frame time and its views in the engine's form, or the gap.
    looks: Vec<(i64, Result<(f64, Vec<u8>, f32), Gap>)>,
}

#[derive(Clone, Debug, Default)]
struct ClipInfo {
    duration: f64,
    /// Frames read from the clip, the time of the last one, and the time
    /// between the last two.
    read: usize,
    last_read: Option<f64>,
    step: f64,
    /// Frames converted to RGB (each distinct frame used, once).
    converted: usize,
    requested: usize,
    max_pos: f64,
    error: Option<String>,
}

fn ms(pos: f64) -> i64 {
    (pos * 1000.0).round() as i64
}

/// Read the pairs file: two tab-separated paths a line, as written in the manifests.
fn read_partners(path: &Path, index: &HashMap<String, usize>) -> Result<HashMap<usize, usize>> {
    let text = std::fs::read_to_string(path).with_context(|| format!("reading {}", path.display()))?;
    let mut out = HashMap::new();
    for line in text.lines().filter(|l| !l.is_empty()) {
        let (a, b) = line.split_once('\t').ok_or_else(|| anyhow::anyhow!("a partners line is two paths separated by a tab: {line}"))?;
        let find = |p: &str| index.get(p).copied().ok_or_else(|| anyhow::anyhow!("partner {p} is not in the manifests"));
        let (a, b) = (find(a)?, find(b)?);
        ensure!(a != b, "a clip cannot be its own partner: {line}");
        for (x, y) in [(a, b), (b, a)] {
            if let Some(old) = out.insert(x, y) {
                ensure!(old == y, "clip {x} has two partners");
            }
        }
    }
    Ok(out)
}

fn fmt_opt(v: Option<f32>) -> String {
    v.map_or(String::new(), |x| format!("{x:.4}"))
}

/// Run the replay and write `clips.tsv`, `looks.tsv.gz` and `meta.json` to `o.out`.
pub fn run(o: &Options) -> Result<()> {
    ensure!(!o.sessions.is_empty(), "at least one session");
    ensure!(o.schedule.looks >= 1 && o.schedule.every > 0.0 && o.schedule.first >= 0.0, "a schedule needs looks, a positive interval and a first look not before the start");
    let mut items: Vec<Item> = Vec::new();
    for m in &o.manifests {
        items.extend(crate::ingest::read_manifest(m)?);
    }
    if let Some(n) = o.limit {
        items.truncate(n);
    }
    ensure!(!items.is_empty(), "the manifests list no clips");
    let index: HashMap<String, usize> = items.iter().enumerate().map(|(i, it)| (it.path.to_string_lossy().into_owned(), i)).collect();
    ensure!(index.len() == items.len(), "a clip is listed twice in the manifests");
    let partners = match &o.partners {
        Some(p) => read_partners(p, &index)?,
        None => HashMap::new(),
    };

    // Plan every check, then what each clip has to show.
    struct Planned {
        clip: usize,
        session: usize,
        check: usize,
        plan: CheckPlan,
    }
    let mut checks: Vec<Planned> = Vec::new();
    for clip in 0..items.len() {
        for (si, s) in o.sessions.iter().enumerate() {
            for (ci, plan) in plan(s, clip, partners.get(&clip).copied(), &o.schedule).into_iter().enumerate() {
                checks.push(Planned { clip, session: si, check: ci, plan });
            }
        }
    }
    let mut wanted: Vec<Vec<f64>> = vec![Vec::new(); items.len()];
    for c in &checks {
        for l in c.plan.looks.iter().filter(|l| !l.reset) {
            wanted[l.source].push(l.pos);
        }
    }
    for w in &mut wanted {
        w.sort_by(f64::total_cmp);
        w.dedup_by(|a, b| ms(*a) == ms(*b));
    }

    // The model: the video profile's views (or the ones asked for), every look on its own.
    let spec = ModelSpec::load_for(&o.weights)?;
    let video = spec.video.clone().ok_or_else(|| anyhow::anyhow!("{} has no video profile", o.weights.display()))?;
    let picked: Vec<usize> = if o.views.is_empty() { (0..video.views.len()).collect() } else { o.views.clone() };
    ensure!(picked.iter().all(|&v| v < video.views.len()), "--views are indices into the video profile's {} views", video.views.len());
    let views: Vec<ViewSpec> = picked.iter().map(|&v| video.views[v]).collect();
    let mut s = spec.clone();
    s.views = views.clone();
    s.logit_scale = video.logit_scale;
    s.logit_bias = video.logit_bias;
    s.early_exit = None;
    let det = Detector::load(&o.weights, Some(s), views.len(), o.device)?;
    let pre = det.preprocessor();
    let fed = pre.fed_len();
    // Warm the engine so first-run costs are not counted as a look's latency.
    for _ in 0..3 {
        det.logits_fed(&vec![0u8; views.len() * fed]);
    }

    let started = std::time::Instant::now();
    let order: Vec<usize> = (0..items.len()).filter(|&i| !wanted[i].is_empty()).collect();
    let next = AtomicUsize::new(0);
    let threads = o.threads.max(1);
    let mut results: HashMap<(usize, i64), Scored> = HashMap::new();
    let mut infos: Vec<ClipInfo> = vec![ClipInfo::default(); items.len()];
    let mut infer_total = 0f64;
    std::thread::scope(|scope| -> Result<()> {
        let (tx, rx) = crossbeam_channel::bounded::<Prepared>(threads + 1);
        for _ in 0..threads {
            let tx = tx.clone();
            let (next, order, items, wanted, pre) = (&next, &order, &items, &wanted, &pre);
            scope.spawn(move || loop {
                let n = next.fetch_add(1, Ordering::Relaxed);
                let Some(&clip) = order.get(n) else { break };
                let positions = &wanted[clip];
                let mut info = ClipInfo { requested: positions.len(), max_pos: positions.last().copied().unwrap_or(0.0), ..Default::default() };
                let looks = match crate::video::sample_frames_at_or_before(&items[clip].path, positions) {
                    Ok(c) => {
                        info.duration = c.duration;
                        info.read = c.read;
                        info.last_read = c.last_read;
                        info.step = c.step;
                        info.converted = c.converted;
                        positions
                            .iter()
                            .zip(c.frames)
                            .map(|(&p, f)| {
                                let got = match f {
                                    Some((t, rgb)) => {
                                        let start = std::time::Instant::now();
                                        let v = pre.encoded(&rgb);
                                        Ok((t, v, start.elapsed().as_secs_f32() * 1000.0))
                                    }
                                    // More than a second short of the stated end: the decoder stopped early.
                                    // (A container's duration can run past the video by an audio tail.)
                                    None if c.duration > 0.0 && p + 1.0 < c.duration => Err(Gap::Decode),
                                    None => Err(Gap::Ended),
                                };
                                (ms(p), got)
                            })
                            .collect()
                    }
                    Err(e) => {
                        info.error = Some(e.to_string().replace(['\t', '\n'], " "));
                        positions.iter().map(|&p| (ms(p), Err(Gap::Decode))).collect()
                    }
                };
                if tx.send(Prepared { clip, info, looks }).is_err() {
                    break;
                }
            });
        }
        drop(tx);
        let mut done = 0usize;
        for p in rx {
            for (key, got) in p.looks {
                let scored = match got {
                    Ok((t, v, prep_ms)) => {
                        let start = std::time::Instant::now();
                        let logits = det.logits_fed(&v);
                        let infer = start.elapsed().as_secs_f64();
                        infer_total += infer;
                        Scored { frame_t: Some(t), gap: None, logits, prep_ms, infer_ms: (infer * 1000.0) as f32 }
                    }
                    Err(g) => Scored { gap: Some(g), ..Default::default() },
                };
                results.insert((p.clip, key), scored);
            }
            infos[p.clip] = p.info;
            done += 1;
            if done % 200 == 0 || done == order.len() {
                eprintln!("{done} of {} clips", order.len());
            }
        }
        Ok(())
    })?;
    let wall = started.elapsed().as_secs_f64();

    // Write the clips, then every look of every check.
    std::fs::create_dir_all(&o.out)?;
    let mut clips = std::io::BufWriter::new(std::fs::File::create(o.out.join("clips.tsv"))?);
    writeln!(clips, "clip\tpath\tlabel\tgenerator\tdataset\tgroup\tcollection\tduration\tread\tlast_read\tstep\tconverted\trequested\tmax_pos\terror")?;
    for (i, it) in items.iter().enumerate() {
        let f = &infos[i];
        let group = it.parent_id().map_or_else(|| it.path.to_string_lossy().into_owned(), str::to_string);
        writeln!(
            clips,
            "{i}\t{}\t{}\t{}\t{}\t{group}\t{}\t{:.3}\t{}\t{}\t{:.4}\t{}\t{}\t{:.3}\t{}",
            it.path.display(),
            it.label,
            it.generator,
            it.dataset,
            it.source_id().unwrap_or("-"),
            f.duration,
            f.read,
            f.last_read.map_or(String::new(), |t| format!("{t:.4}")),
            f.step,
            f.converted,
            f.requested,
            f.max_pos,
            f.error.as_deref().unwrap_or("")
        )?;
    }
    clips.flush()?;

    let file = std::fs::File::create(o.out.join("looks.tsv.gz"))?;
    let mut w = std::io::BufWriter::new(flate2::write::GzEncoder::new(file, flate2::Compression::default()));
    let wins: Vec<String> = o.windows.iter().map(|w| format!("trail{w}")).collect();
    let live_wins: Vec<String> = o.windows.iter().map(|w| format!("live_trail{w}")).collect();
    writeln!(
        w,
        "clip\tsession\tcheck\tkind\tbegin\tk\tt\tsource\tpos\tframe_t\tgap\tviews\tlogit\tprefix\t{}\tprep_ms\tinfer_ms\tdone_t\tdropped\tlive_prefix\t{}",
        wins.join("\t"),
        live_wins.join("\t")
    )?;
    let calibrated = |l: &[f32]| video.logit_scale * l.iter().sum::<f32>() / l.len() as f32 + video.logit_bias;
    let (mut looks_written, mut made, mut dropped) = (0usize, 0usize, 0usize);
    for c in &checks {
        let found: Vec<Option<&Scored>> = c.plan.looks.iter().map(|l| (!l.reset).then(|| results.get(&(l.source, ms(l.pos)))).flatten()).collect();
        let logit: Vec<Option<f32>> = found.iter().map(|f| f.filter(|s| s.gap.is_none()).map(|s| calibrated(&s.logits))).collect();
        let prefix = trailing(&logit, c.plan.looks.len());
        let trails: Vec<Vec<Option<f32>>> = o.windows.iter().map(|&w| trailing(&logit, w)).collect();
        let arrivals: Vec<Option<(f64, f64)>> =
            c.plan.looks.iter().zip(&found).map(|(l, f)| f.filter(|s| s.gap.is_none()).map(|s| (l.t, (s.prep_ms + s.infer_ms) as f64 / 1000.0))).collect();
        let ready = bounded(&arrivals);
        let live: Vec<Option<f32>> = logit.iter().zip(&ready).map(|(v, r)| r.and(*v)).collect();
        let live_prefix = trailing(&live, c.plan.looks.len());
        let live_trails: Vec<Vec<Option<f32>>> = o.windows.iter().map(|&w| trailing(&live, w)).collect();
        for (k, l) in c.plan.looks.iter().enumerate() {
            let s = found[k];
            let gap = if l.reset { Some(Gap::Reset) } else { s.and_then(|s| s.gap) };
            let is_made = logit[k].is_some();
            let was_dropped = is_made && ready[k].is_none();
            looks_written += 1;
            made += usize::from(is_made);
            dropped += usize::from(was_dropped);
            // Signals are computed when a look's result comes in, so only at looks that were made.
            let cols: Vec<String> = trails.iter().map(|t| fmt_opt(if is_made { t[k] } else { None })).collect();
            let live_cols: Vec<String> = live_trails.iter().map(|t| fmt_opt(if ready[k].is_some() { t[k] } else { None })).collect();
            writeln!(
                w,
                "{}\t{}\t{}\t{}\t{:.3}\t{}\t{:.3}\t{}\t{:.3}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                c.clip,
                c.session,
                c.check,
                c.plan.kind.name(),
                c.plan.begin,
                l.k,
                l.t,
                l.source,
                l.pos,
                s.and_then(|s| s.frame_t).filter(|_| !l.reset).map_or(String::new(), |t| format!("{t:.4}")),
                gap.map_or("", Gap::name),
                s.filter(|s| is_made && s.gap.is_none()).map_or(String::new(), |s| s.logits.iter().map(|v| format!("{v:.4}")).collect::<Vec<_>>().join(",")),
                fmt_opt(logit[k]),
                fmt_opt(if is_made { prefix[k] } else { None }),
                cols.join("\t"),
                s.filter(|_| is_made).map_or(String::new(), |s| format!("{:.4}", s.prep_ms)),
                s.filter(|_| is_made).map_or(String::new(), |s| format!("{:.4}", s.infer_ms)),
                ready[k].map_or(String::new(), |t| format!("{t:.4}")),
                u8::from(was_dropped),
                fmt_opt(if ready[k].is_some() { live_prefix[k] } else { None }),
                live_cols.join("\t"),
            )?;
        }
    }
    w.into_inner().map_err(|e| anyhow::anyhow!("writing looks: {e}"))?.finish()?;

    let meta = serde_json::json!({
        "what": "tintype live-replay: causal 8-second check replay (docs/runbooks/live-check.md); exploratory research tooling",
        "version": env!("CARGO_PKG_VERSION"),
        "weights": o.weights.display().to_string(),
        "weights_sha256": crate::integrity::sha256_file(&o.weights).unwrap_or_default(),
        "manifests": o.manifests.iter().map(|m| m.display().to_string()).collect::<Vec<_>>(),
        "partners": o.partners.as_ref().map(|p| p.display().to_string()),
        "sessions": o.sessions.iter().map(Session::spec).collect::<Vec<_>>(),
        "schedule": {"looks": o.schedule.looks, "first": o.schedule.first, "every": o.schedule.every},
        "views": picked,
        "view_specs": views,
        "logit_scale": video.logit_scale,
        "logit_bias": video.logit_bias,
        "cutoff_logit_shipped": 0.0,
        "windows": o.windows,
        "device": format!("{:?}", o.device),
        "threads": threads,
        "clips": items.len(),
        "clips_decoded": infos.iter().filter(|f| f.requested > 0 && f.error.is_none()).count(),
        "checks": checks.len(),
        "looks": looks_written,
        "looks_made": made,
        "looks_dropped_at_measured_latency": dropped,
        "inferences": results.values().filter(|s| s.gap.is_none()).count(),
        "infer_s": infer_total,
        "wall_s": wall,
    });
    std::fs::write(o.out.join("meta.json"), serde_json::to_string_pretty(&meta)?)?;
    eprintln!(
        "{}: {} clips, {} checks, {} looks ({} made, {} dropped at measured latency), {:.1} s ({:.1} s in the network)",
        o.out.display(),
        items.len(),
        checks.len(),
        looks_written,
        made,
        dropped,
        wall,
        infer_total
    );
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_standard_schedule_looks_at_2_hz_for_8_seconds() {
        let s = Schedule::standard();
        let t: Vec<f64> = (0..s.looks).map(|k| s.at(k)).collect();
        assert_eq!((t.len(), t[0], t[1], t[15]), (16, 0.25, 0.75, 7.75));
    }

    #[test]
    fn sessions_parse_and_bad_ones_are_refused() {
        assert_eq!(Session::parse("0").unwrap(), Session { start: 0.0, events: vec![] });
        for spec in ["0", "2.5;seek@4=12", "0;switch@4", "1;seek@2=0.5;switch@3"] {
            assert_eq!(Session::parse(spec).unwrap().spec(), spec);
        }
        assert_eq!(
            Session::parse("2;seek@4=12;switch@6").unwrap(),
            Session { start: 2.0, events: vec![Event::Seek { at: 4.0, to: 12.0 }, Event::Switch { at: 6.0 }] }
        );
        for bad in ["", "x", "0;seek@4", "0;jump@3", "0;switch@4;seek@3=1", "0;switch@0", "-1"] {
            assert!(Session::parse(bad).is_err(), "{bad}");
        }
    }

    #[test]
    fn a_plain_session_is_one_check_on_the_clip() {
        let c = plan(&Session::parse("10").unwrap(), 3, None, &Schedule::standard());
        assert_eq!(c.len(), 1);
        assert_eq!(c[0].kind, Kind::Start);
        assert!(c[0].looks.iter().all(|l| l.source == 3 && !l.reset));
        assert_eq!((c[0].looks[0].pos, c[0].looks[15].pos), (10.25, 17.75));
    }

    #[test]
    fn a_seek_resets_the_check_and_the_carry_check_keeps_going() {
        let c = plan(&Session::parse("0;seek@4=12").unwrap(), 0, None, &Schedule::standard());
        assert_eq!(c.iter().map(|c| c.kind).collect::<Vec<_>>(), vec![Kind::Start, Kind::Seek, Kind::Carry]);
        // The first check makes its looks before 4 s and is reset after.
        assert_eq!(c[0].looks.iter().filter(|l| !l.reset).count(), 8);
        assert!(c[0].looks[8].reset && !c[0].looks[7].reset);
        // The new check starts at 12 s.
        assert_eq!((c[1].begin, c[1].looks[0].pos, c[1].looks[15].pos), (4.0, 12.25, 19.75));
        assert!(c[1].looks.iter().all(|l| !l.reset));
        // Without a reset the looks run on across the seek.
        assert_eq!((c[2].looks[7].pos, c[2].looks[8].pos), (3.75, 12.25));
    }

    #[test]
    fn a_change_of_source_needs_a_partner_and_moves_to_its_start() {
        let s = Session::parse("0;switch@4").unwrap();
        assert!(plan(&s, 0, None, &Schedule::standard()).is_empty());
        let c = plan(&s, 0, Some(9), &Schedule::standard());
        assert_eq!(c.iter().map(|c| c.kind).collect::<Vec<_>>(), vec![Kind::Start, Kind::Switch, Kind::Carry]);
        assert!(c[1].looks.iter().all(|l| l.source == 9));
        assert_eq!(c[1].looks[0].pos, 0.25);
        // The carry check: the first clip until 4 s, then the partner from its start.
        assert_eq!((c[2].looks[7].source, c[2].looks[7].pos), (0, 3.75));
        assert_eq!((c[2].looks[8].source, c[2].looks[8].pos), (9, 0.25));
        // Switching twice comes back to the first clip, at its start.
        let c = plan(&Session::parse("0;switch@2;switch@3").unwrap(), 0, Some(9), &Schedule::standard());
        assert_eq!((c[2].looks[0].source, c[2].looks[0].pos), (0, 0.25));
    }

    #[test]
    fn trailing_means_skip_missing_looks_and_the_widest_is_the_prefix_mean() {
        let v = [Some(1.0), None, Some(3.0), Some(5.0)];
        assert_eq!(trailing(&v, 2), vec![Some(1.0), Some(1.0), Some(3.0), Some(4.0)]);
        assert_eq!(trailing(&v, 16), vec![Some(1.0), Some(1.0), Some(2.0), Some(3.0)]);
        assert_eq!(trailing(&[None, None], 4), vec![None, None]);
    }

    #[test]
    fn fast_inference_drops_nothing() {
        let a: Vec<_> = (0..4).map(|k| Some((0.25 + 0.5 * k as f64, 0.1))).collect();
        let d = bounded(&a);
        assert!(d.iter().zip(&a).all(|(d, a)| (d.unwrap() - (a.unwrap().0 + 0.1)).abs() < 1e-9));
    }

    #[test]
    fn slow_inference_keeps_only_the_newest_pending_frame() {
        // Looks every 0.5 s, each taking 1.2 s: look 0 runs 0.25-1.45; look 1 waits; look 2 (1.25)
        // replaces it; look 2 runs 1.45-2.65; look 3 (1.75) waits, look 4 (2.25) replaces it, and
        // runs 2.65-3.85; look 5 (2.75) waits alone and runs 3.85-5.05.
        let a: Vec<_> = (0..6).map(|k| Some((0.25 + 0.5 * k as f64, 1.2))).collect();
        let d = bounded(&a);
        let near = |x: Option<f64>, y: f64| x.is_some_and(|x| (x - y).abs() < 1e-9);
        assert!(near(d[0], 1.45) && d[1].is_none() && near(d[2], 2.65) && d[3].is_none() && near(d[4], 3.85) && near(d[5], 5.05));
    }

    #[test]
    fn looks_without_a_frame_do_not_take_the_queue() {
        let d = bounded(&[Some((0.25, 0.6)), None, Some((1.25, 0.1))]);
        assert_eq!(d[1], None);
        assert!((d[0].unwrap() - 0.85).abs() < 1e-9 && (d[2].unwrap() - 1.35).abs() < 1e-9);
        // A pending frame starts when the one in flight ends, even if nothing else arrives.
        let d = bounded(&[Some((0.25, 1.0)), Some((0.75, 0.2))]);
        assert!((d[1].unwrap() - 1.45).abs() < 1e-9);
    }
}
