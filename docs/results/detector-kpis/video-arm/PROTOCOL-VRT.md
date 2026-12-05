# Protocol: blind read of two video systems on Video Reality Test

Registered 2026-11-24, before any file of the set was downloaded.
Agreed the same day by the video arm's owner (the main session) and
approved by the user. It replaces the proposed draft
`PROPOSED-VRT-BLIND.md`.

## Why

Video has no blind result. ViF-Bench has been read twice, DF26 waits
on a gate only the user can accept, and RA-Bench's use is undecided.
Video Reality Test is open and small. It is spent once, on both
systems below, in a single read.

## Data

`kolerk/Video_Reality_Test` on Hugging Face (MIT, not gated, 4.3 GB;
arXiv 2512.13281): about 149 real ASMR clips and about 1,300 generated
ones made from their first frames or prompts by Wan 2.2, OpenSora-V2,
HunyuanVideo, Sora 2, Veo 3.1-fast and StepVideo. Every clip in the
public release is used. The clip list (path, label, generator, mode,
and the real clip each generated clip is paired with, where the
release gives it) is built from the release's own layout and metadata
and committed with the read script before any score is looked at.

Overlap, stated now: no clip of this set is in any training set here.
The Wan 2.2 and HunyuanVideo families are in the candidate's ViF-CoT
training data as different clips, so for those generators this is
"seen family, unseen clips"; OpenSora-V2, Sora 2, Veo 3.1-fast and
StepVideo are to be checked against the training lists and stated in
the result.

## Systems, fixed now

1. **Shipped product, v0.4.0:** `tintype batch --json` on the video
   files, no extra flags, released video weights, built-in sampling
   and decision.
2. **V11 candidate,** exactly as fixed in
   [PROTOCOL-RA.md](PROTOCOL-RA.md): constants 1.6208, 4.9235, 7.5547;
   sa 1.4165, sb 3.6095, sc 4.7643; cutoff -0.5154; inputs per
   `vwin.py` and `extract_eval_frames.py`; nothing refitted. Its
   shipped term was calibrated with v0.3.0 logits, so the clips are
   also scored with the v0.3.0 binary (`batch --json --device cpu`)
   and that output, not the v0.4.0 one, feeds the candidate. Its other
   terms (V-B6, V-M11) are scored by the main session on the 5090.

## Procedure

The side session downloads the set to the network volume, builds the
clip list, and runs the two shipped scorings to jsonl. It does not
compute or look at any metric or per-class summary. It hands the
folder and clip list to the main session, which scores the
candidate's other terms. The read script is committed before either
session runs it; it is run once.

## Read

Per generator against the paired real clips, and pooled: AUROC; at
each system's own decision, generated clips found, real clips flagged
and balanced accuracy. Image-to-video and text-to-video modes apart;
Sora 2 with and without its watermark apart. The published
vision-language model accuracies on this set are set beside them as
context only: they are not at a matched false-positive rate and are
not a detector head-to-head.

## Limits, fixed now

ASMR close-ups only; about 149 real clips; one read. Whatever it
shows, it says little about other content.

## What the release holds, and rules fixed from it (added 2026-11-24, before any score was looked at)

The set was downloaded (revision `920a97e5`) and both shipped scorings
were run by an agent told to compute no metric or summary; nothing
about how either binary scored has been seen by anyone. The layout
differs from the registration above, so these points are fixed now.

The release is 1,628 clips: 148 real (100 "hard", 48 "easy"; the
49th easy clip named in the README is not in the repository) and 1,480
generated. All are H.264 MP4, readable. The clip list is
`vrt_cliplist.tsv` (sha256 `1277a9f1…a8e6`), built by
`vrt_build_cliplist.py`; generator and mode come from folder names.

| Arm | Clips | Mode |
|---|---|---|
| HunyuanVideo | 100 + 100 | i2v, t2v |
| OpenSora-V2 | 100 + 100 + 100 | i2v, t2i2v (from a generated first frame), t2v |
| Sora 2 | 97 + 97 + 100 | it2v with watermark, it2v without, t2v (watermark not stated) |
| StepVideo | 100 | t2v |
| Veo 3.1-fast | 100 | not stated by the release |
| Wan 2.2 A14B | 90 + 100 | i2v, t2v |
| Wan 2.2 5B | 100 | it2v |
| Easy subset: "opensora", "wan" (versions not stated) | 49 x 4 | i2v and it2v, as read from folder names |

Rules:

- **Real side.** Pairing metadata is missing for five folders and is
  not by file index for Sora 2, so nothing is computed per pair. Each
  hard arm is read against all 100 hard real clips, each easy arm
  against the 48 easy real clips, and the pooled figures use all 148
  real clips against all 1,480 generated.
- **Modes.** Reported as the release names them. For the
  image-to-video summary, i2v, it2v and t2i2v count as image-conditioned
  and t2v as text-only; Veo 3.1-fast is reported apart as unstated.
- **Extra arms** (the easy subset, OpenSora t2i2v, Wan 2.2 5B) are
  included; "every clip in the public release is used" stands.
- **Product row.** The v0.4.0 binary was built from commit `bb17a4b8`,
  whose tree is identical to tag `v0.4.0` (reported; the tag itself is
  `8ff42bb5`). Released weights, sha256 of the video weights
  `77010f7c…4881`. The v0.3.0 run for the candidate's shipped term used
  the same weights on CPU.

Outputs awaiting the read: `shipped_v040.jsonl` (sha256
`473cae54…0e02`) and `shipped_v030_cpu.jsonl` (`bfc0bdc1…da2c`), 1,628
rows each, no error rows.

## Addendum: a reference detector row (registered 2026-11-24, before it was scored)

[RESULT-VRT.md](RESULT-VRT.md) has no other detector beside Tintype.
This adds one row. **Only this row is new:** the set has already been
read for shipped Tintype and the V11 candidate and is no longer blind
for them; nothing about either is changed or re-read.

- **Detector:** "DeMamba (DaVODi checkpoint)": the DaVODi project's
  standalone script `eval_demamba_standalone.py` with its checkpoint
  `best_acc.pth` (Hugging Face `Ahsanz/DeMamba-GenVideo100K`, "epoch
  15"), X-CLIP with Mamba, trained on GenVideo-100K. It is not shown
  to be the GenVideo paper's DeMamba-XCLIP-FT weights and is not
  called that.
- **Run, by the main session:** `--threshold 0.5 --num_workers 0`,
  defaults otherwise (`--num_clips 1`, batch 8, precision auto), on the
  5090 (device cuda, precision as the script chooses there). Decision:
  `prob_fake > 0.5`, the script's default. Nothing is fitted or tuned
  on this set. The script's own `metrics.txt` is not opened.
- **Clips and reading:** the same 1,628 clips and `vrt_cliplist.tsv`;
  the same arms, real sides and lines as `vrt_read.py`, printed by
  `vrt_read_ref.py` from the script's `predictions.csv` (score
  `prob_fake`, flag `pred`). The read script is committed before the
  model is run and was dry-run only on random scores. Read once, by
  the side session.
- **Overlap:** trained on GenVideo-100K. Whether its generators
  include any of this set's (Wan 2.2, HunyuanVideo, OpenSora-V2,
  Sora 2, StepVideo, Veo 3.1-fast) is not known here and is stated as
  unknown in the result.
- **Known about this checkpoint already:** on a 500-clip GenVideo
  sample it flagged 18 of 100 real clips and on DaVODi 16 of 20, so
  real clips flagged is part of the reading, not only clips found.

What the row can show: how a published video detector at its own
decision compares with shipped Tintype at its own decision on these
clips. It is one checkpoint of one method, on ASMR clips, with 148
real clips.

## Addendum, 2026-11-25: a second reference row, D3 (registered before it is run)

A published, training-free detector on the same clips, for context
only; like the DeMamba row it changes no decision about Tintype.

- **Detector:** D3 ("detection by difference of differences"), the
  authors' code at `github.com/Zig-HS/D3` (MIT per its README), with
  its default encoder (X-CLIP base, patch 16) and default settings:
  up to 2 seconds at 8 frames a second, 224x224, as the README
  describes ([RUNNABLE-BASELINES.md](RUNNABLE-BASELINES.md)). The
  code is read in full before it is run; if it cannot be run as
  published on the Mac (CPU or Apple GPU), that is reported and no
  re-implementation is substituted without saying so.
- **No decision threshold.** D3 gives a score with no published
  cutoff, and none is fitted here. Only the ranking lines are read:
  AUROC per arm, the group means and the pooled AUROC. The `pred`
  column is written as 0 for every clip, so the "found" and
  "flagged" columns `vrt_read_ref.py` prints are empty by
  construction and are not reported. The sign is fixed now: a higher
  `prob_fake` must mean more likely generated, following the repo's
  own convention for its score; if the repo's score runs the other
  way it is negated, and that is stated.
- **Clips and reading:** the same 1,628 clips and `vrt_cliplist.tsv`,
  `vrt_read_ref.py` unchanged, read once by the side session. The run
  is done by an agent that computes nothing by label.
- **Limits, fixed now:** one training-free method at its defaults; a
  set already read for Tintype, so this row is a comparison on
  common files, not a blind result for anyone; D3's published
  RA-Bench AUC is below chance (44.0 and 35.1), so a weak row here
  would not be surprising and would say little about stronger
  published detectors, which need the 5090.

**Status, 2026-11-25:** the D3 row above is registered but **not
run**. Starting it (cloning the repository and running its code on
the Mac) was refused by the session's permission check, and it waits
on the user's decision. No D3 score exists.
