# Result: video arm V, development bars

Trained and scored 2026-11-23 under [PROTOCOL.md](PROTOCOL.md).

## Reading

**No arm qualifies. No blind read; ViF-Bench was not downloaded.**
V-S (the shipped weights continued) misses bar 1 by 0.0026 AP and bar 3
by two Sora clips, and misses bar 4. V-B (DINOv2 base) is worse than
V-S on every bar.

## Bars

| Bar | Needed | V-S | V-B | Shipped weights, same rule |
|---|---|---|---|---|
| 1. GenVideo average AP | at least 0.9197 | 0.9171, fail | 0.8884, fail | 0.8910 |
| 2. GenVideo authentic flagged | at most 157 of 10,000 | 72, pass | 62, pass | 56 |
| 3. GenVideo Sora found | at least 42 of 56 | 40, fail | 32, fail | 26 |
| 4. Batch 4 ComGenVid part, generated found | at least 267 of 298 (shipped binary 270) | 251, fail | 230, fail | 212 |
| 4. same, authentic flagged | 0 of 296 | 0 | 0 | 0 |

Bar 4's GenVideo-Val part is inside the GenVideo rows; it was not
computed separately because the ComGenVid part already fails.

"Same rule" is the arm rule: one view, mean of 16 frames, cutoff from
the 950 calibration clips (V-S 3.4412, V-B 4.8391, shipped 2.8516).
The bars were set against the shipped binary, which uses six views,
its own calibration and a second opinion.

## What the arm did change

Like for like (same rule, same clips), continuing the shipped weights
on the wider data helped:

| | Shipped weights | V-S |
|---|---|---|
| GenVideo average AP | 0.8910 | 0.9171 |
| GenVideo average recall | 0.8311 | 0.8768 |
| GenVideo authentic flagged | 56 | 72 |
| Sora found (AP) | 26 of 56 (0.4437) | 40 of 56 (0.6373) |
| WildScrape found (AP) | 535 of 925 (0.7451) | 576 of 925 (0.7702) |
| ComGenVid Sora / Veo 3 found | 99 of 150 / 113 of 148 | 118 of 150 / 133 of 148 |

V-S per subset: MorphStudio 0.9917, Gen2 0.9961, HotShot 0.9418, Lavie
0.9759, Show-1 0.9004, MoonValley 0.9964, Crafter 0.9959, ModelScope
0.9651 (AP). The gap to DeMamba-XCLIP-FT (average AP 0.9710) remains:
Sora, WildScrape and Show-1 carry it.

The larger backbone did not help: V-B from DINOv2 pretraining, one
epoch, is below the shipped weights on average AP (0.8884) and recall
(0.8007), ahead only on WildScrape (AP 0.8016).

## Data as trained

326,056 frames: the 17 existing stores (266,605 frames) plus `graftset`
38,352, `veo3` 12,000, `seedance2` 5,999, `kling` 1,940 (the three
archives held 486 videos, far fewer than expected), `pexelsc` 1,160
(290 clips). One epoch, 5,094 steps; V-S 771 img/s, V-B 711 img/s on
the 5090.

## Speed

Frame scoring on the 5090 including PNG decode: V-S 1,541 frames/s,
V-B 1,327 frames/s, shipped weights 1,675 frames/s (decode-bound; not
a model speed comparison). The registered ViF speed comparison was not
run because there was no read.

## Files

Frame scores: `/Volumes/veracity-data/data/varm-eval/scores/`
(`varm_{shipped,vs,vb}_{calib,genvideo,confirm4-comgenvid}.tsv`).
Weights: `A:\tintype-train\runs\varm_vs.pt`, `varm_vb.pt` on the 5090.
[arm_metrics.py](arm_metrics.py) prints every number above.
