# Protocol: video arm V, a retrained frame model, read once on ViF-Bench

Registered 2026-11-23, before any of the new training clips or any
ViF-Bench file was downloaded, and before any training for this arm.
Follows [../video-genvideo/RESULT.md](../video-genvideo/RESULT.md) and
[../video-long-clips/RESULT.md](../video-long-clips/RESULT.md).

## Why

On GenVideo, Tintype v0.3.0 is behind DeMamba-XCLIP-FT (average AP
0.8897 against 0.9710), weakest on Sora (36 of 56) and on WildScrape
clips of 8 s or more (26 of 78). The long-clip study ruled out frame
aggregation: the frames themselves score low. The training data already
holds about 1,100 Sora clips and roughly 3,500 generated clips of 8 s or
more (sampled 2026-11-23), so this arm changes two things: clips from
current commercial generators, and a stronger frame backbone.

## Training data

Everything the shipped video checkpoint trained on (the video stores of
`train-video`, phases 2 to 5 in `docs/DATA.md`), plus:

| Name | Source | Label | What is taken |
|---|---|---|---|
| `veo3` | `artificialguybr/veo3-video-prompts` | 1 | first 3,000 videos by sorted path |
| `graftset` | `simuler/GraftSet-Video` | 1 | all 9,588 |
| `kling` | `nyuuzyou/klingai`, archives `resource_ag`, `_ah`, `_ai` | 1 | every video in them |
| `seedance2` | `GokuScraper/seedance-2-prompts-datasets` | 1 | first 1,500 by `metadata.jsonl` order |
| `pexelsc` | `zengxianyu/open-sora-pexels-subset`, shards 5 to 8 | 0 | every clip |

No GenVideo-Val, ViF-Bench or ViF-CoT-4K clip is used for training. No
further Kinetics-400 clips are added, because ViF-Bench draws part of
its authentic clips from Kinetics-400.

Frames: 4 evenly spaced frames per clip (positions 1/8, 3/8, 5/8, 7/8
of the duration), stored as PNG, downscaled (bicubic) so the short side
is at most 320. Amended 2026-11-23 before any frame was extracted:
decoded-size PNGs would not fit the volume, and the trainer resizes the
short side to 224–291 before cropping, so nothing it sees is lost. Groups are clips:
all frames of a clip stay on one side of any split.

Licences: `veo3` is "other", `kling` CC0, `graftset` Apache-2.0,
`seedance2` CC BY 4.0. All are used for training only and none is
redistributed.

## Arms

Both with `photo-phase7-retrain/train_vit.py` on the 5090, one epoch,
`--size 224 --batch 64 --lr 2e-5 --p-dist 0.3 --seed 1`:

- **V-S**: the shipped video weights continued (ViT-S/16). Run only if
  every tensor of `tintype-video.safetensors` loads into the timm model
  by name and the timm model reproduces the shipped logit on 20 frames
  to within 0.01. If not, the arm is dropped and that is recorded.
- **V-B**: `vit_base_patch14_reg4_dinov2` from its public pretraining.

Clip score for an arm: mean logit of 16 evenly spaced frames, each
resized to 256 on the short side and centre-cropped to 224. Cutoff: the
value that flags 0.5% of the calibration authentic clips the shipped
video checkpoint was calibrated on (same rule as `finalize-video`).
Clarified 2026-11-23, before any arm was trained: the calibration clips
are the authentic clips of the development video stores `vdev`,
`genvideo-val`, `comgenvid` and `wasitai` (950 clips: Kinetics-400,
MSR-VTT, MSVD, Frontier), and the cutoff is the value exactly
floor(0.5%) of them exceed.

## Development bars (not blind)

Every existing video set has been read, so these only gate the blind
read. An arm qualifies if all hold:

1. GenVideo full set, average AP over the ten subsets: at least 0.9197
   (shipped 0.8897 plus 0.03).
2. GenVideo authentic clips flagged at the arm's cutoff: at most 157 of
   10,000 (shipped).
3. GenVideo Sora: at least 42 of 56 found (shipped 36).
4. Confirmation batch 4 (`confirm4`), its ComGenVid and GenVideo-Val
   parts pooled (1,260 of its 2,056 clips): recall at the arm's cutoff
   not more than 1.0 point below the shipped video checkpoint's default
   decision on the same clips, and authentic flagged not higher.
   Amended 2026-11-23, before any arm was trained: the batch's clips
   are no longer on disk. The ComGenVid clips are re-fetched by exact
   name and the GenVideo-Val clips are in the archive; the AIGVDBench
   part (796 clips) would need 48 GB of archives re-downloaded and is
   left out.

The candidate is the qualifying arm with the higher GenVideo average
AP. If none qualifies there is no blind read and ViF-Bench stays
unopened.

## Blind read: ViF-Bench

`JoeLeelyf/ViF-Bench`, `source_videos.zip` (0.61 GB), downloaded only
after a candidate is fixed. Authentic sources Kinetics-400, Panda-70M
and HD-VILA-100M; generators include Sora-2, Hailuo-02, Gen4-Turbo,
Kling-V1, Wan 2.1/2.2. Clips are about 5 s at 256 pixels, so this is
not a long-clip test.

Scored once: shipped Tintype v0.3.0 with its default decision
(`tintype batch --json --device cpu`) and the candidate at its cutoff.
Metrics as in Table 1 of arXiv 2512.15693 (accuracy, recall, F1, mean
over generators); the exact definition is checked against the paper
before the read and written into the result. Also AUROC and AP.

Readings, fixed now:

- **Ahead of the published best**: candidate mean accuracy at least
  91.02 and mean F1 at least 90.27 (Skyra-RL).
- **Ahead of DeMamba as published**: mean accuracy above 64.29 and mean
  F1 above 73.00, but not the line above.
- **Improved**: neither, but mean accuracy at least 2.0 points above
  shipped Tintype's.
- Otherwise **no gain**.

Known limits, written before the read:

- The published baselines were retrained on the ViF authors' training
  set; Tintype is not. The comparison is each system as released.
- `graftset` contains Sora 2, Hailuo, Kling and Wan 2.2 clips from a
  different project, so for the candidate those generators are seen;
  the read is cross-source, not unseen-generator.
- Authentic ViF clips from Kinetics-400 may coincide with training
  clips. If the archive identifies the source, results are also given
  without Kinetics-400 clips; if it does not, that is stated.
- ViF-Bench states no licence. It is used for evaluation only and not
  redistributed.

## Speed

Clips per second for shipped Tintype and for the candidate, same 500
ViF clips, on the Mac's CPU and on the 5090, reported with the read.
A candidate slower than shipped is reported as slower; no bar.

## What a pass changes

Nothing shipped by itself. A pass makes the candidate the subject of a
release decision under the selection rule in
`docs/runbooks/frozen-eval.md`.

## Status notes

- 2026-11-23, arm V-S check: all 152 tensors of `tintype-video.safetensors`
  load into timm `vit_small_patch16_224` by name; on 20 frames (10
  generated, 10 authentic, 256 x 256, single fit view, no calibration)
  the largest difference from the shipped binary's logit is 0.00005. The
  arm runs, with ImageNet normalisation (`--imagenet-norm`).
- Frames extracted from the 17 existing video stores: 266,605 frames of
  66,663 clips (214 GenVideo-100K, 15 Kinetics and 7 AIGVDBench clips gave
  no frame).
- 2026-11-23, scoring-path check before training: the shipped video
  weights scored through `score_frames.py` and `arm_metrics.py` (single
  view, mean of 16 frames, cutoff 2.8516 from the 950 calibration clips)
  give GenVideo average AP 0.8910 (the shipped binary: 0.8897), 56 of
  10,000 authentic flagged, Sora 26 of 56, average recall 0.8311; on the
  ComGenVid part of batch 4, 212 of 298 generated found and 0 of 296
  authentic flagged (shipped binary's default decision: 270 of 298, 0 of
  296; six clips failed to re-download). The arm rule's cutoff is
  stricter than the shipped binary's operating point, which makes bars
  2 to 4 harder for an arm than for the binary. The bars stay as
  registered.
