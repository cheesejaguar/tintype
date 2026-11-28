//! `tintype train`: fine-tune the detector on the Apple GPU.
#![cfg(target_os = "macos")]

use crate::data::{spawn_loader, AugConfig};
use crate::detector::{ModelSpec, ViewSpec};
use crate::image_io::{self, View};
use crate::ingest::Item;
use crate::metrics::{self, sigmoid};
use crate::sampling::{self, Recipe};
use crate::trainer::{OptConfig, Teacher, Trainer};
use crate::vit::VitConfig;
use crate::weights::Weights;
use anyhow::Result;
use rayon::prelude::*;
use std::io::Write;
use std::path::PathBuf;
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::Arc;
use std::time::Instant;

pub struct TrainArgs {
    pub init: PathBuf,
    pub init_prefix: String,
    pub manifests: Vec<PathBuf>,
    pub out: PathBuf,
    pub steps: u64,
    pub batch: usize,
    pub lr: f32,
    pub warmup: u64,
    pub val_pct: u64,
    pub val_max: usize,
    pub eval_every: u64,
    pub threads: usize,
    pub seed: u64,
    pub aug: AugConfig,
    pub opt: OptConfig,
    pub sampler_alpha: f64,
    /// Explicit manifest and family weights and the replay pool; the default
    /// is the plain `count^alpha` sampler.
    pub sampling: sampling::Options,
    /// Print the effective sampling shares of the recipe and stop.
    pub print_sampling: bool,
    /// What a shallower student is and learns from; the default trains the
    /// twelve-block network on labels alone, as before.
    pub student: Student,
}

/// `train --blocks`, `--init-blocks` and `--distill`.
#[derive(Default)]
pub struct Student {
    /// Blocks of the trained network (default: twelve).
    pub blocks: Option<usize>,
    /// Which blocks of `--init` it starts from, e.g. `0,1,2,3,5,7,9,11`
    /// (default: the first ones).
    pub init_blocks: Option<String>,
    /// A frozen teacher checkpoint (with its spec beside it).
    pub teacher: Option<PathBuf>,
    /// Share of the target that is the teacher's.
    pub teacher_weight: f64,
    pub teacher_temperature: f64,
}

struct ValSet {
    labels: Vec<u8>,
    /// Preprocessed views, `[view][item]` flattened CHW.
    views: Vec<Vec<f32>>,
    n: usize,
}

fn build_val(items: &[Item], views: &[View], max: usize, seed: u64) -> ValSet {
    // Class-balanced, deterministic subsample.
    let mut rng = crate::rng::Rng::new(seed ^ 0xA11CE);
    let mut by: [Vec<&Item>; 2] = [vec![], vec![]];
    for it in items {
        by[it.label as usize].push(it);
    }
    let mut chosen: Vec<&Item> = Vec::new();
    for c in by.iter_mut() {
        rng.shuffle(c);
        chosen.extend(c.iter().take(max / 2));
    }
    let vl = (views[0].size() * views[0].size() * 3) as usize;
    let loaded: Vec<(u8, Vec<Vec<f32>>)> = chosen
        .par_iter()
        .filter_map(|it| {
            let img = if crate::ingest::is_video(&it.path) { crate::video::middle_frame(&it.path).ok()? } else { image_io::load(&it.path).ok()? };
            Some((it.label, views.iter().map(|v| { let mut o = vec![0f32; vl]; v.apply(&img).write_chw(&mut o); o }).collect()))
        })
        .collect();
    let n = loaded.len();
    let mut out = ValSet { labels: Vec::with_capacity(n), views: vec![Vec::with_capacity(n * vl); views.len()], n };
    for (l, vs) in loaded {
        out.labels.push(l);
        for (k, v) in vs.into_iter().enumerate() {
            out.views[k].extend_from_slice(&v);
        }
    }
    out
}

fn eval(tr: &Trainer, val: &ValSet) -> (Vec<Vec<f32>>, String) {
    let vl = 3 * tr.cfg.img * tr.cfg.img;
    let mut logits: Vec<Vec<f32>> = Vec::new();
    let mut buf = vec![0f32; tr.batch * vl];
    for v in &val.views {
        let mut l = Vec::with_capacity(val.n);
        for chunk in v.chunks(tr.batch * vl) {
            buf[..chunk.len()].copy_from_slice(chunk);
            l.extend_from_slice(&tr.logits(&buf)[..chunk.len() / vl]);
        }
        logits.push(l);
    }
    let mut parts = Vec::new();
    let mut report = |name: &str, z: &[f32]| {
        let p: Vec<f32> = z.iter().map(|&x| sigmoid(x)).collect();
        let m = metrics::compute(&p, &val.labels, 0.5);
        parts.push(format!("{name}: auc {:.4} acc {:.4} P {:.3} R {:.3}", m.auroc, m.accuracy, m.precision, m.recall));
    };
    let names = ["fit", "native"];
    for (k, l) in logits.iter().enumerate() {
        report(names.get(k).copied().unwrap_or("view"), l);
    }
    if logits.len() > 1 {
        let mean: Vec<f32> = (0..val.n).map(|i| logits.iter().map(|l| l[i]).sum::<f32>() / logits.len() as f32).collect();
        report("fused", &mean);
    }
    (logits, parts.join(" | "))
}

pub fn run(a: TrainArgs) -> Result<()> {
    if a.print_sampling {
        // A dry run: nothing is written and the GPU is not touched.
        let (recipe, val_items) = Recipe::load(&a.manifests, &a.sampling, a.sampler_alpha)?.split_validation(a.val_pct);
        let sampler = recipe.sampler()?;
        println!("train {} images ({}), val pool {}\n", recipe.items.len(), sampler.summary(), val_items.len());
        print!("{}", recipe.shares_report(&sampler, 15));
        return Ok(());
    }
    std::fs::create_dir_all(&a.out)?;
    let mut log = std::fs::OpenOptions::new().create(true).append(true).open(a.out.join("train.log"))?;
    let mut say = |s: String| {
        println!("{s}");
        let _ = writeln!(log, "{s}");
    };

    // With no weights and no replay manifests this is the items of the manifests in the
    // order given, the path-hash validation split, and `Sampler::new`, as it always was.
    let (recipe, val_items) = Recipe::load(&a.manifests, &a.sampling, a.sampler_alpha)?.split_validation(a.val_pct);
    let sampler = Arc::new(recipe.sampler()?);
    if !recipe.is_plain() {
        say(format!("sampling: {} manifest weights, {} family weights, {} replay manifests at share {}", a.sampling.manifest_weights.len(), a.sampling.family_weights.len(), a.sampling.replay_manifests.len(), a.sampling.replay_share));
    }
    let train_items = recipe.items;
    say(format!("train {} images ({}), val pool {}", train_items.len(), sampler.summary(), val_items.len()));

    let size = a.aug.size;
    let specs = vec![ViewSpec::Fit { resize: a.aug.fit_resize, crop: size }, ViewSpec::Native { crop: size }];
    let views: Vec<View> = specs.iter().map(|&v| v.into()).collect();
    let t0 = Instant::now();
    let val = build_val(&val_items, &views, a.val_max, a.seed);
    say(format!("val set: {} images preprocessed in {:.1}s", val.n, t0.elapsed().as_secs_f64()));

    let mut w = Weights::load(&a.init, &a.init_prefix)?;
    // A shallower student starts from blocks of `--init`: the ones named, or the first.
    let init_depth = crate::distill::depth_of(&w);
    let depth = match &a.student.init_blocks {
        Some(list) => {
            let picks = crate::distill::parse_blocks(list, init_depth)?;
            anyhow::ensure!(a.student.blocks.is_none_or(|b| b == picks.len()), "--init-blocks names {} blocks and --blocks says {}", picks.len(), a.student.blocks.unwrap_or(0));
            w = crate::distill::take_blocks(&w, &picks)?;
            picks.len()
        }
        None => a.student.blocks.unwrap_or(12),
    };
    anyhow::ensure!(depth <= init_depth, "--init has {init_depth} blocks, fewer than the {depth} to train");
    let cfg = VitConfig::small_with_depth(size as usize, depth).ok_or_else(|| anyhow::anyhow!("--blocks takes a number from 1 to 12"))?;
    let teacher_weights = match &a.student.teacher {
        Some(path) => {
            let spec = ModelSpec::load_for(path)?;
            let teacher_cfg = VitConfig::by_name(&spec.arch, size as usize).filter(|c| c.dim == cfg.dim && c.reg_tokens == 0).ok_or_else(|| anyhow::anyhow!("the teacher must be a ViT-S/16 photo model"))?;
            say(format!("teacher {} ({} blocks), weight {} at temperature {}", path.display(), teacher_cfg.depth, a.student.teacher_weight, a.student.teacher_temperature));
            Some((Weights::load(path, &spec.prefix)?, teacher_cfg))
        }
        None => None,
    };
    if depth != 12 || a.student.init_blocks.is_some() {
        say(format!("student: {depth} blocks, from blocks {} of {}", a.student.init_blocks.clone().unwrap_or_else(|| format!("0 to {}", depth - 1)), a.init.display()));
    }
    let teacher = teacher_weights.as_ref().map(|(weights, cfg)| Teacher { weights, cfg: *cfg, weight: a.student.teacher_weight, temperature: a.student.teacher_temperature });
    let mut tr = Trainer::with_teacher(&w, cfg, a.batch, a.opt.clone(), teacher)?;
    say(format!("init eval  {}", eval(&tr, &val).1));

    if let Some(chains) = a.aug.chain_summary() {
        say(format!("augmentation beyond the phase-6 recipe: {chains}"));
    }
    let loader_step = Arc::new(AtomicU64::new(0));
    let rx = spawn_loader(Arc::new(train_items), sampler, a.aug.clone(), a.batch, a.threads, a.seed, loader_step.clone());
    let spec = ModelSpec {
        img: size as usize,
        views: crate::detector::thorough_views(size, a.aug.fit_resize),
        fast: Some(crate::detector::Profile { views: crate::detector::fast_views(size, a.aug.fit_resize), logit_scale: 1.0, logit_bias: 0.0 }),
        sensitive: None,
        strict: None,
        early_exit: None,
        second_opinion: None,
        jpeg_rule: None,
        review: None,
        // Empty for twelve blocks, as before; a shallower network is named by its depth.
        arch: VitConfig::small_name(depth),
        logit_scale: 1.0,
        logit_bias: 0.0,
        threshold: 0.5,
        prefix: String::new(),
        video: Some(crate::detector::VideoSpec::standard(size, a.aug.fit_resize)),
        uncalibrated: None,
    };
    let save = |tr: &Trainer, name: &str| -> Result<()> {
        let p = a.out.join(format!("{name}.safetensors"));
        tr.export().save(&p)?;
        spec.save_for(&p)
    };

    let (mut ema, mut wait_s) = (f32::NAN, 0f64);
    let mut tick = Instant::now();
    for step in 1..=a.steps {
        let lr = if step <= a.warmup {
            a.lr * step as f32 / a.warmup as f32
        } else {
            let p = (step - a.warmup) as f32 / (a.steps - a.warmup).max(1) as f32;
            a.lr * 0.5 * (1.0 + (std::f32::consts::PI * p).cos())
        };
        loader_step.store(step, Ordering::Relaxed);
        let tw = Instant::now();
        let b = rx.recv()?;
        wait_s += tw.elapsed().as_secs_f64();
        let loss = tr.train_step(&b.x, &b.y, lr);
        if !loss.is_finite() {
            anyhow::bail!("loss became non-finite at step {step}");
        }
        ema = if ema.is_nan() { loss } else { 0.98 * ema + 0.02 * loss };
        if step % 50 == 0 {
            let dt = tick.elapsed().as_secs_f64();
            say(format!("step {step:>6}/{} loss {ema:.4} lr {lr:.2e} {:.1} img/s (data wait {:.0}%)", a.steps, 50.0 * a.batch as f64 / dt, 100.0 * wait_s / dt));
            tick = Instant::now();
            wait_s = 0.0;
        }
        if step % a.eval_every == 0 || step == a.steps {
            say(format!("eval @{step}  {}", eval(&tr, &val).1));
            save(&tr, &format!("step_{step:06}"))?;
            save(&tr, "last")?;
            tick = Instant::now();
            wait_s = 0.0;
        }
    }
    Ok(())
}
