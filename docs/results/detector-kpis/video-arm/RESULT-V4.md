# Result: video arm V4, the shipped decision fused with V-B4

Computed 2026-11-23 under [PROTOCOL-V4.md](PROTOCOL-V4.md) with
[fused_metrics.py](fused_metrics.py), from scores already on disk.

## Reading

**The fused rule does not qualify: it flags too many authentic clips.
No blind read; ViF-Bench was not downloaded. The arm is closed as
registered.** It ranks and finds better than anything else tried, and
at the registered cutoff it flags 201 of 10,000 GenVideo authentic
clips (157 allowed) and 1 of 296 ComGenVid authentic clips (0
allowed).

## Bars

`sa` 1.5725, `sb` 3.8255, cutoff −0.5447 (8 of 950 calibration clips
exceed it).

| Bar | Needed | Fused | Shipped v0.3.0 | V-B4 alone (V3) |
|---|---|---|---|---|
| 1. GenVideo average AP | at least 0.9197 | 0.9308, pass | 0.8897 | 0.9253 |
| 2. GenVideo authentic flagged | at most 157 of 10,000 | 201, fail | 157 | 94 |
| 3. GenVideo Sora found | at least 42 of 56 | 49, pass | 36 | 47 |
| 4. ComGenVid generated found | at least 267 of 298 | 282, pass | 270 | 272 |
| 4. ComGenVid authentic flagged | 0 of 296 | 1, fail | 0 | 2 |

## GenVideo per subset, fused at the registered cutoff

| Subset | n | Found | Recall | F1 | AP | Shipped recall | Shipped AP |
|---|---|---|---|---|---|---|---|
| Sora | 56 | 49 | 0.8750 | 0.3203 | 0.5961 | 0.6429 | 0.3132 |
| MorphStudio | 700 | 697 | 0.9957 | 0.8723 | 0.9942 | 0.9886 | 0.9887 |
| Gen2 | 1,380 | 1,379 | 0.9993 | 0.9318 | 0.9995 | 0.9971 | 0.9975 |
| HotShot | 700 | 651 | 0.9300 | 0.8389 | 0.9535 | 0.8900 | 0.9251 |
| Lavie | 1,400 | 1,378 | 0.9843 | 0.9251 | 0.9908 | 0.9671 | 0.9842 |
| Show-1 | 700 | 673 | 0.9614 | 0.8551 | 0.9683 | 0.9143 | 0.9464 |
| MoonValley | 626 | 626 | 1.0000 | 0.8617 | 0.9995 | 1.0000 | 0.9986 |
| Crafter | 1,398 | 1,396 | 0.9986 | 0.9322 | 0.9994 | 0.9993 | 0.9990 |
| ModelScope | 700 | 690 | 0.9857 | 0.8674 | 0.9877 | 0.9714 | 0.9746 |
| WildScrape | 927 | 674 | 0.7271 | 0.7481 | 0.8189 | 0.6451 | 0.7692 |
| **Average** | | | **0.9457** | **0.8153** | **0.9308** | 0.9016 | 0.8897 |

## What this says

- The two models' errors do differ: the average ranks every subset at
  or above shipped, and average AP rises by 0.041 with no retraining.
- The operating point does not transfer. A cutoff that 8 of 950
  calibration clips exceed (0.84%) lets through 2.0% of GenVideo's
  MSR-VTT clips. The calibration clips do not stand for that source,
  so average recall 0.9457 (above the published DeMamba-XCLIP-FT's
  0.9392) is bought with 44 more false flags than shipped and is not a
  like-for-like win. Average F1 is level with shipped (0.8153 against
  0.8186).
- The remaining gap to DeMamba-XCLIP-FT on average AP is 0.040 (0.9308
  against 0.9710), almost all Sora (0.60 against 0.93) and WildScrape
  (0.82 against 0.96).

No further cutoff is tried on these sets. The lead for a later arm,
under its own protocol and with ViF-Bench still unread: the fused rule
with its cutoff fitted on a larger and more varied authentic
calibration set that no bar is measured on.
