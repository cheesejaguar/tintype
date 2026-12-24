# Pilot result: frame differences as input

Computed 2026-11-24 under [PILOT-V7.md](PILOT-V7.md). Held-out pairs
of ViF-CoT-4K: 715 authentic and 715 generated clips; neither arm saw
them. No ViF-Bench read.

## Reading

**Not worth building.** Frame differences are worse than frames on
the image-to-video generators (mean AUROC 0.880 against 0.928), not
better by the 0.05 that would justify an arm. Adding the two scores
helps a little (0.942) and is not pursued.

| Generator | Held-out clips | Frames: AUROC / recall at 1% | Differences | Sum of both |
|---|---|---|---|---|
| CogVideoX1.5-5B-I2V | 104 | 0.9670 / 61.5% | 0.9488 / 66.3% | 0.9743 / 75.0% |
| HunyuanVideo-I2V | 119 | 0.9426 / 45.4% | 0.8686 / 9.2% | 0.9513 / 42.9% |
| Wan2.2-TI2V-5B-I | 45 | 0.8743 / 33.3% | 0.8224 / 15.6% | 0.9016 / 33.3% |
| CogVideoX1.5-5B-T | 128 | 0.9949 / 91.4% | 0.9811 / 77.3% | 0.9974 / 93.0% |
| HunyuanVideo | 128 | 0.9923 / 87.5% | 0.9785 / 70.3% | 0.9964 / 93.8% |
| Wan2.1-T2V-1.3B | 119 | 0.9885 / 83.2% | 0.9811 / 69.7% | 0.9951 / 89.1% |
| Wan2.2-TI2V-5B-T | 72 | 0.9859 / 83.3% | 0.9811 / 72.2% | 0.9951 / 94.4% |

"Recall at 1%" uses the cutoff 7 of the 715 held-out authentic clips
exceed, so it is coarse.

## What else it shows

Image-to-video clips stay the hard case even with new clips of
generators seen in training and a cutoff set on the same kind of
authentic clip: a third to two thirds found at 1% false alarms.
Frames alone carry most of what there is; one adjacent-frame
difference adds little. What the published leader uses and this
does not is a model that looks at many frames together.

The before-registration check that motivated this (V-B6 on its own
training clips: AUROC 0.997 to 1.000, but only 24% to 63% of the
image-to-video clips above the cutoff 4.9235) also shows the cutoff
matters: that cutoff is set on other authentic footage, and ViF's
authentic clips score far below it (none of 3,347 above).
