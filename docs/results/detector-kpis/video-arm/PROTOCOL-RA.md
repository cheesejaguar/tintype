# Protocol: blind read on RA-Bench

Registered 2026-11-24 while the benchmark was still downloading and
before any of its clips was decoded or scored by any Tintype model.
Only its metadata tables have been read (source counts, columns).

## Why this set, and why all of it

RA-Bench (arXiv 2608.14391, `liangshuo0111/RA-Bench`): 1,830 real
anchor clips of crisis and news events and 16,056 clips generated
from each anchor's first frame by nine image-to-video sources (Wan
2.2, Wan 2.2-Lightning, LTX, OmniWeaving, HappyHorse, Runway, Kling,
Seedance 2.0, Hailuo). Image-to-video is where every Tintype video
candidate is weakest, and ViF-Bench is no longer blind.
`I2V-TRAIN-SCOUT.md` raised using part of it for training. It is used
here **whole, as a test set, and never for training or calibration**:
the paper's figures are for the whole set, and a blind read is worth
more than 16,000 more training clips of unstated licence.

No Tintype model has seen it: it is not in arm V's sources, ViF-CoT,
or the calibration clips. Two of its generators' families (Wan 2.2,
LTX) appear in ViF-CoT or ViF-Bench under other clips.

## Clips

`metadata/ra_bench_main.csv`, rows with `release_mode = media`. The
paper's 1,830 anchors include 511 released as links only; those and
their generated clips' pairing are handled as below and counted in
the result. A generated clip is evaluated with its own anchor
(`paired_real_id`); pairs whose anchor has no media are reported
separately against all available anchors and are not in the headline.

## Systems, fixed now

1. **Candidate: the fused rule of PROTOCOL-V11** (shipped logit,
   V-B6, V-M11; constants of `RESULT-V11.md`: 1.6208, 4.9235, 7.5547,
   sa 1.4165, sb 3.6095, sc 4.7643, cutoff −0.5154). Its fused value
   is the continuous score; its decision is the registered cutoff.
2. Shipped Tintype v0.3.0, default decision and logit, for reference.
3. The fused rule of RESULT-V6, for reference.

No constant is refitted. Inputs as in PROTOCOL-V11 (`vwin.py`,
`extract_eval_frames.py`).

## Metrics, as the paper defines them

Per source, on the matched anchor and generated clips: paired AUC and
recall at 5% of anchors flagged (T@5%) from the continuous score;
balanced accuracy and recall on generated clips (FakeR) at the
decision. Headline: the mean over the nine sources, each weighted
equally. The paper's Wan 2.2 fixed-duration control is not in the
release.

## Published figures to compare with (as extracted from the paper's
HTML by a fetch agent; to be re-read from the paper before any claim)

- Continuous: ForgeLens, nine-source mean AUC 61.1 and T@5% 13.5
  (mean of its per-source column); DeCoF AUC 60.9.
- Decision: Skyra-RL with official timestamps, source-equal balanced
  accuracy 69.5.
- Zero-shot: Gemini-3.1-Pro-Preview, balanced accuracy 63.4.

## Readings

- **Ahead of every published row**: candidate nine-source mean AUC
  above 61.1 and T@5% above 13.5, and balanced accuracy above 69.5,
  each with the lower end of a 95% bootstrap interval (resampling
  anchors, 2,000 draws) above the published figure.
- **Ahead on ranking only** or **on decision only**, if one holds.
- **Not ahead** otherwise.

Whatever the outcome, this is one benchmark of one kind of clip. The
comparison is limited by the 511 anchors that are links only, by the
paper's detectors being run as released (as Tintype is), and by the
published figures not being reproduced here.

## Speed

Seconds per clip on the Mac's CPU for the shipped detector and for
the two added models on a random 200 of these clips (seed 20261124),
beside the 500-clip GenVideo figures. The paper reports no detector
speed, so there is no published speed to compare with.

## One read

The read script is committed before scoring. One run. The set is not
blind afterwards and is never used for training.

## Addendum, 2026-11-24, before any score of this set was read

A reference detector is added so the read has a detector run here
beside Tintype, not only published rows: **DeMamba (DaVODi
checkpoint)**, `eval_demamba_standalone.py` with `best_acc.pth`
(Hugging Face `Ahsanz/DeMamba-GenVideo100K`), script defaults,
decision `prob_fake > 0.5`, run on the 5090's GPU over the same
clips. Nothing is fitted. It is not shown to be the weights behind
the GenVideo paper's DeMamba-XCLIP-FT row and is named as above. It
is read with the same metrics (score `prob_fake`, decision `pred`).
The script also writes its own `metrics.txt`, which is not opened
before the read. Speed: its seconds per clip on the 5090 is reported
but is not comparable with the Mac CPU figures.

Also fixed now: the shipped scoring passes the clips through the
network volume in 18 parts (space), which changes nothing about the
scores.
