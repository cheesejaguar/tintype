# Runbook: a causal live check beside a video player

Item 2 of the plan to check video live, beside a player: a replay harness
that plays clips back the way a live check would see them, and a first
exploratory measurement on development clips. Every target below is a
hypothesis. **Nothing here ships, and no cutoff, window or view budget is
chosen for release.**

**Status.** Tooling built and tested: `tintype live-replay` (`src/live.rs`),
`scripts/live-check-manifests.py`, `scripts/live-check-report.py`, and the
Darkroom pipeline in [docs/results/live-check/](../results/live-check/).
The gate below was committed before any clip was scored. The run is queued
in Darkroom: [Results](#results-exploratory-development-clips-only).

## The proposal under test

- **The check.** A causal 8-second check at 2 Hz: 16 looks at 0.25, 0.75,
  … 7.75 s after the check starts. A look uses the latest frame at or
  before the player's position at that moment, never a later one.
- **Seeks and source changes** reset the check: a new one starts at the new
  position. Looks that could not be made are gaps: the clip ended, the
  decoder failed, a reset cut the check short, or the bounded-work rule
  dropped the look.
- **Bounded work.** At most one inference in flight and one pending frame;
  a newer frame replaces the pending one, so slow inference drops looks.
- **Signals**, from the shipped frame encoder, at the same view budget:
  the prefix mean (mean calibrated logit of the looks so far) against
  trailing means of the last 2, 4 and 8 looks (1, 2 and 4 s).
- **Calibrating the maximum.** An alert fires if the signal crosses the
  cutoff at any of the 16 looks, so the cutoff is set on the maximum over
  the looks of authentic checks, not per frame. False alerts are counted
  per independent authentic check: a clip, or the source video several
  clips were cut from, counts once. Frames are not independent trials.
- **No early positive** without quality and independently validated
  evidence gates. Here the replay only measures how early and how often
  the signal would cross. There is no quality gate and no abstention on
  poor copies yet.

## Data: development clips only

| Set | Where | Clips | Why it is allowed |
|---|---|---|---|
| Video calibration clips | `/Volumes/veracity-data/data/varm-eval/calib/clips` | 950 authentic (Kinetics-400, MSR-VTT, MSVD, Frontier) | Calibration data of the shipped video model ([DATA.md](../DATA.md)); used for cutoffs in every video arm since |
| `vcal2` | `/Volumes/veracity-data/downloads/vcal2/list.tsv` | 11,611 authentic (LSVQ, TikTok, EPIC-KITCHENS, HMDB51, Charades, YT-UGC, NExT-QA, KoNViD) | Authentic calibration pool of PROTOCOL-V5; no training source of the shipped model |
| ComGenVid batch 3 (confirmation 4) | `/Volumes/veracity-data/data/varm-eval/confirm4-comgenvid/videos` | 296 authentic (MSVD), 298 generated (Sora, Veo 3) | Development data for the video checkpoint since 2026-11-14 ([video-audit.md](video-audit.md)); read in VP1 |
| GenVideo-Val | `/Volumes/veracity-data/downloads/genvideo/val/GenVideo-Val` | 8,302 generated (.mp4/.mov), 10,000 authentic (MSR-VTT) | Development data, read in VP1; the GIFs are left out |

The authentic calibration pool is the first three rows' authentic clips.
GenVideo-Val's authentic clips, less the MSR-VTT clips already in the
calibration clips, are a second authentic set the cutoffs are **not** set
on (the transfer check). None of these is blind, frozen or
evaluation-only, none is MintVid, OpenVid-1M, HDTF, VFHQ, Rapidata or DFDC
footage, and no excluded-footage list or clean-set or SWAPDIAG score file
is read. The manifest builder refuses any path naming those sets.

**Groups.** Kinetics-400 and MSVD clips group by YouTube ID, EPIC-KITCHENS
clips by recording, HMDB51 clips by source video, YT-UGC by video, and
ComGenVid's Sora clips by posting user. Every other clip is its own group.
MSR-VTT clips cannot be grouped by source video from what is on disk
(10,000 clips come from 7,180 videos), so MSR-VTT counts are slightly
optimistic about independence.

**Durations** (from VP1's scoring of the same files): most generated clips
are too short for an 8-second check. Of GenVideo-Val's generated clips only
its Sora clips and about one WildScrape clip in eight reach 8 s; of
ComGenVid's, all Veo 3 clips (8.0 s) and 20 of 150 Sora clips. About 300
generated clips allow a complete check. Most EPIC-KITCHENS, HMDB51 and
LSVQ clips are also shorter than 8 s.

## The gate, before any command

Written and committed before any clip was scored. Exploratory: the clips
are development data, read before, and the cutoffs are set on the clips
they are reported on.

**Definitions.**
- The *primary checks* are one check per clip from its start (session `0`).
- A check is *complete* when all 16 looks had a frame. Dropped looks (the
  bounded-work rule) do not make a check incomplete.
- **Primary rule:** a complete check alerts if its signal exceeds the
  cutoff at any look. An incomplete check (clip too short, decode failure)
  is an abstention: a miss for a generated clip, no alert for an authentic
  one. A secondary rule, where partial checks may alert, is reported beside it.
- Cutoffs are set on the authentic pool's complete primary checks, one
  value per group (the largest maximum among its checks), at 1% and 0.1%
  false alerts per independent check: *empirical* (the
  ⌊target × groups⌋ + 1-th largest group maximum) and *bound-held* (the
  most false alerts whose one-sided 95% Clopper–Pearson upper bound stays
  at or under the target). Every false-alert rate is given with its
  one-sided 95% upper bound.
- *Recall, complete*: alerts among complete generated primary checks.
  *Recall, all*: alerts among all generated primary checks, with short
  clips and decode failures as misses.
- View budgets: 6 views per look (the video profile), 2 (whole frame and
  the most textured native crop: the fast profile's pair) and 1 (whole
  frame). One scoring of all six views serves all three.
- Latency: each look's views are prepared on a decode thread and run
  through the network alone, one look at a time, on the Mac's own engine
  (half-precision GPU, as `detect`). Its time is the look's latency.

**1. Harness checks.** All must pass before any number is read:
causality (no look uses a frame after the player's position); decode
economy (no clip converts more frames than its looks ask for, and none
reads beyond the first frame after the last position asked for); the report
script's own recomputation of every signal and of the bounded-work
simulation agrees with the harness's columns (within 0.002); every clip
has a primary check.

**2. Prefix against trailing.** At 6 views, no latency, the 1% empirical
cutoff: a trailing window *looks better on development clips* only if its
recall on complete generated checks exceeds the prefix mean's with a
paired bootstrap 95% interval above zero (2,000 draws; authentic and
generated groups resampled, cutoffs refitted in every draw; seed
20261214). An interval below zero reads "prefix better"; otherwise "not
shown". The same at 0.1% only if the pool holds at least 2,995 independent
complete authentic checks; otherwise "not resolvable" is reported, not a
number.

**3. Bounded work.** The rule *costs little at the measured latency* if it
drops at most 5% of looks and recall at a 1% cutoff refitted under it is
within 1 point of the no-latency replay, for the prefix mean and the best
trailing window. Otherwise the size of the loss is reported. Slower
devices are simulated by multiplying the measured times (×2, ×4, ×8) and
by fixed times (0.25, 0.5, 1 and 2 s a look).

**4. Transfer.** The pool's cutoffs are applied to GenVideo-Val's
authentic clips; their false-alert rate and bound are reported, and a
rate above the target with its lower end above the target says the pool's
cutoff does not carry over.

**5. Resets.** Reported, not gated: alerts on the check after a seek;
after a change of source, alerts on the new clip with a reset against
carrying the looks over (from authentic to generated alerts are wanted;
from generated to authentic each alert after the change is a false alert).

**6. What follows.** No result here is a release number. A signal, window
or budget goes forward only through a registered protocol on clips not
used here, with a quality gate and abstention defined first.

## Commands

Everything runs through Darkroom; [docs/results/live-check/](../results/live-check/)
holds `run.sh`, `pilot.toml` and `pipeline.toml`.

```sh
# frozen binary
cargo +stable build --release --locked -j 4 --bin tintype
mkdir -p runs/live-replay/bin && cp target/release/tintype runs/live-replay/bin/tintype
# the pipeline: manifests, the replay, the transfer replay, the report
~/Code/veracity-scratch/darkroom/bin/dr submit docs/results/live-check/pipeline.toml
```

The replay itself:

```sh
tintype live-replay --weights models/tintype-video.safetensors \
  --manifest pool.tsv --manifest generated.tsv --partners partners.tsv \
  --session 0 --session '0;seek@4=12' --session '0;switch@4' \
  --windows 2,4,8 --threads 3 --out runs/live-replay/main
python3.14 -I scripts/live-check-report.py --run runs/live-replay/main \
  --transfer runs/live-replay/transfer --out docs/results/live-check
```

- `--session START[;seek@AT=TO][;switch@AT]` (repeatable): a viewing from
  `START` seconds, with a seek to `TO` or a change to the clip's partner
  (from `--partners`, either way) at session time `AT`. Each stretch
  between events gets its own check; with events, a `carry` check keeps
  its looks across them, for comparison with the reset.
- `--views` picks views of the video profile (default all six);
  `--windows` the trailing windows in looks; `--looks`, `--first` and
  `--every` the schedule (default 16, 0.25 s, 0.5 s).
- Output: `clips.tsv` (decode counts per clip), `looks.tsv.gz` (one row per
  look: check, time, position, the frame's time, the gap if any, every
  view's logit, the calibrated logit, prefix and trailing means, the
  measured latency, when the result is ready under the bounded-work rule,
  whether it was dropped, and the signals under that rule) and `meta.json`.

## Limits of the replay

- **One model:** the shipped v0.6.0 video model (`models/tintype-video.safetensors`,
  SHA-256 `77010f7c…4881`). VN3 was not run.
- **Reading is sequential** from a clip's start to the last position its
  looks ask for. Frames between looks are decoded (inter-frame coding needs
  them) but never converted or scored. A simulated seek decodes through the
  stretch it jumps over, as a player would not; that costs replay time and
  changes no look.
- **Decode failure or end of clip:** a look with no frame counts as a decode
  failure when the decoder stopped more than a second before the clip's
  stated duration, and as the clip's end otherwise (a container's duration
  can include an audio tail).
- **Latency** is measured inside the replay, with decode threads working
  beside the network and other Darkroom jobs on the same Mac; both inflate
  it. Each run records the load averages and Darkroom's Mac resource holders
  at its start and end.
- No quality gate, no abstention on poor copies and no early positive are
  implemented; crossing times are measured only.

## Results (exploratory, development clips only)

The pipeline's report stage writes [report.md](../results/live-check/report.md)
and `summary.json` beside it and commits them on this branch, with the
binary and model hashes and both runs' `meta.json`.

**Queued, not run yet** (2026-12-14): Darkroom pipeline `live-replay`,
jobs #1777 (replay, Mac GPU), #1778 (transfer, Mac GPU), #1779 (report,
read once), priority −10. Binary `runs/live-replay/bin/tintype`, SHA-256
`7e30755d…790c`, built at `d82f75d1`.

### Before the run: what the clips allow

From VP1's durations of the same files (no scoring): 6,435 authentic pool
clips in 6,248 groups are long enough for a complete check, so 0.1% per
check is resolvable, barely: at that size the bound-held cutoff allows at
most one false alert. Only 302 generated clips are (ComGenVid: 148 Veo 3,
20 Sora; GenVideo-Val: 56 Sora, 78 WildScrape); the other 8,298 generated
clips are too short and count as misses in "recall, all". Recall on
complete checks rests on those 302 (a 95% interval of about ±5 points).

### Pipeline checks (not results)

- `cargo +stable test --release --locked`: every test passes (lib 281, the
  new `tests/live_replay.rs` on the fixture clips), as on `origin/main`.
- The fixture clips through the binary and the report with a short
  schedule: all four harness checks pass.
- Darkroom pipeline `live-replay-pilot` (#1774–#1776), every 400th clip of
  each manifest plus three pairs, on the CPU engine: 61 clips, 262 checks,
  4,192 looks; all four harness checks pass (no look used a later frame;
  10,926 frames read, 708 converted; the report's recomputation agrees
  within 0.00007). The CPU engine took a median 305 ms per look of six
  views (p90 593 ms) on a Mac with load averages of 55 to 99. Its numbers
  are not results.
