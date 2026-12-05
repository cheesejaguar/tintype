# Result: the blind ViF-Bench read (2026-11-24)

Protocol: [PROTOCOL.md](PROTOCOL.md) (readings), [PROTOCOL-V5.md](PROTOCOL-V5.md)
and [RESULT-V5.md](RESULT-V5.md) (the candidate),
[VIF-READ-PLAN.md](VIF-READ-PLAN.md) (metric definition). One read,
with [vif_read.py](vif_read.py) committed before the scores existed.
Full output: [vif-read.txt](vif-read.txt).

## Reading

**Improved.** The candidate's mean accuracy is 79.46 against shipped
Tintype's 76.48 (+2.98, bar +2.0). It is **not** ahead of the published
best (Skyra-RL: 91.02 accuracy, 90.27 F1), and not "ahead of DeMamba as
published" either: accuracy is above DeMamba's 64.29 but mean F1 69.37
is below its 73.00, and that reading needed both.

## Table

`source_videos.zip` (SHA-256 `41e79dff…907a8`): 165 authentic clips
(30 Kinetics-400, 70 Panda-70M, 65 HD-VILA by file-name pattern) and
2,995 generated clips from 19 generators, paired by file name. Each
generator is scored against its own paired authentic clips. Mean over
the 19 generators, in percent:

| System | Accuracy | Recall | F1 | Authentic flagged | Pooled AUROC |
|---|---|---|---|---|---|
| Shipped Tintype v0.3.0, default | 76.48 | 56.58 | 65.49 | 6 of 165 | 0.866 |
| Candidate (shipped fused with V-B4) | 79.46 | 60.14 | 69.37 | 2 of 165 | 0.892 |
| Skyra-RL, as published | 91.02 | 88.35 | 90.27 | | |
| DeMamba, as published | 64.29 | 96.66 | 73.00 | | |
| AIGVDet, as published | 69.08 | 44.88 | 56.76 | | |

Without the Kinetics-400 pairs (135 authentic): shipped 76.02 / 55.81 /
64.46, candidate 79.37 / 59.53 / 68.82. The reading does not depend on
them.

## Where the misses are

Text-to-video generators are found; clips made from a real first frame
are not. Candidate recall by generator:

- 90% or more: Pixverse 4.5 (100), Pika 2 (94), HunyuanVideo (93),
  Wan2.2-TI2V-5B text (92), SkyReels-V2 (90).
- 69 to 85%: Wan2.1-T2V (85), LTX text (83), Wan2.2-T2V-14B (78),
  Kling 1 (78), CogVideoX 1.5 (69).
- 56 to 64%: Hailuo (64), LTX image-to-video (56).
- Under 35%: Wan2.1-VACE (35), Gen4-Turbo (31), Sora 2 (31),
  SkyReels-V2 image-to-video (23), Wan2.2-TI2V-5B image (16),
  Wan2.2-I2V-14B (14), HunyuanVideo image-to-video (10).

The candidate beats shipped on 17 of 19 generators in accuracy and
loses on two (HunyuanVideo-I2V, Wan2.1-VACE). Shipped's own mean
accuracy is already above DeMamba's published 64.29, because DeMamba
flags nearly everything (recall 96.66); its F1 is still higher.

## Limits, as written before the read and found in it

- The published rows are for models retrained on the ViF authors'
  training set; Tintype was not. Each system as released.
- The paper's metric definition was inferred from its table (generated
  positive, balanced columns, mean of columns). The release's pairing
  made the columns balanced, as assumed.
- `graftset` in V-B4's training holds Sora 2, Hailuo, Kling and Wan 2.2
  clips from another project, so those are seen generators for the
  candidate. It still finds only 31% of ViF's Sora 2 clips.
- 165 authentic clips: one clip is 0.6 points of false-flag rate.
- ViF clips are about 5 s at low resolution; this is not a long-clip
  test.
- V-B4 was scored on the Mac's CPU in full precision; on 1,600
  calibration frames its logits differ from the 5090's half-precision
  ones by 0.010 on average, 0.096 at most.

## Speed

Whole benchmark, Mac CPU, machine shared with other jobs, one run:
shipped 1,630 s for 3,160 clips (0.52 s per clip). The candidate adds
frame extraction (699 s) and V-B4 on the CPU (2,049 s): 1.39 s per
clip, about 2.7 times slower than shipped, as a research pipeline with
no shared decoding. The registered 500-clip timing on the 5090 was not
run: the 5090 was occupied. No published ViF speed exists to compare.

## What this changes

Nothing shipped. The candidate is an improvement over shipped on a
blind set and is not state of the art on it. The next lead it points
to is image-to-video generation from a real first frame, which no
Tintype video model finds, and which frame-level evidence may not
show at all.
