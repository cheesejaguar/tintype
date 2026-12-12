# Result: 14 published detectors on TPB v1 `blind`

Read once on 2026-12-12 (Darkroom #744), under [PROTOCOL.md](PROTOCOL.md) and [addendum 1](ADDENDUM-1.md). 23,843 files:
13,244 generated and 10,599 real. All were rebuilt from their sources with matching SHA-256. Every detector scored every
file, with no errors. The four published rows reproduce through the same code. Raw output: [RESULT-raw.txt](RESULT-raw.txt)
and [result.json](result.json), with every set.

## Table

Each detector at its publisher's cutoff. Percentages, except AUROC; 95% bootstrap intervals for the new rows. The published
rows' report gave no AUROC.

| Detector | F1 | Precision | Recall | Real flagged | Recall at 1% FPR | AUROC |
|---|---|---|---|---|---|---|
| **Tintype v0.4.0** (published) | 95.90 | 98.98 | 93.01 | 1.20 | 92.49 | - |
| RAIW Source Classify | 91.30 [90.96, 91.66] | 99.16 [98.99, 99.32] | 84.60 [84.03, 85.20] | 0.90 [0.73, 1.08] | 85.63 [83.82, 87.41] | 0.984 [0.983, 0.985] |
| Community Forensics (published) | 89.29 | 95.25 | 84.03 | 5.24 | 69.96 | - |
| Smaug | 89.10 [88.70, 89.49] | 93.17 [92.74, 93.58] | 85.37 [84.79, 85.96] | 7.82 [7.31, 8.35] | 60.13 [57.99, 62.16] | 0.955 [0.953, 0.958] |
| BSF | 88.82 [88.44, 89.20] | 89.78 [89.35, 90.24] | 87.87 [87.32, 88.41] | 12.49 [11.87, 13.08] | 36.80 [32.99, 40.45] | 0.909 [0.905, 0.913] |
| DFFreq | 87.33 [86.93, 87.73] | 88.53 [88.04, 89.00] | 86.17 [85.57, 86.76] | 13.95 [13.30, 14.64] | 28.01 [25.77, 30.79] | 0.903 [0.899, 0.907] |
| GPTTrace (published) | 85.38 | 99.21 | 74.93 | 0.75 | 78.41 | - |
| Detectra v3 | 83.27 [82.72, 83.79] | 98.54 [98.31, 98.77] | 72.09 [71.30, 72.84] | 1.33 [1.12, 1.55] | 68.93 [66.88, 71.12] | 0.967 [0.966, 0.969] |
| FreqNet | 79.38 [78.87, 79.88] | 80.49 [79.96, 81.01] | 78.30 [77.55, 78.99] | 23.72 [22.95, 24.50] | 18.81 [16.56, 20.19] | 0.856 [0.852, 0.861] |
| FatFormer | 76.30 [75.72, 76.92] | 90.63 [90.09, 91.16] | 65.88 [65.11, 66.68] | 8.51 [7.99, 9.05] | 52.08 [50.97, 53.35] | 0.830 [0.825, 0.835] |
| SPAI | 75.48 [74.96, 75.97] | 71.76 [71.22, 72.28] | 79.60 [78.88, 80.27] | 39.15 [38.22, 40.09] | 0.00 [0.00, 0.00] | 0.746 [0.739, 0.752] |
| RINE | 73.33 [72.69, 74.02] | 93.65 [93.16, 94.14] | 60.25 [59.44, 61.11] | 5.10 [4.69, 5.52] | 50.39 [48.91, 51.68] | 0.852 [0.848, 0.857] |
| NPR | 66.43 [65.71, 67.16] | 88.52 [87.87, 89.15] | 53.16 [52.33, 54.05] | 8.61 [8.10, 9.17] | 20.25 [19.10, 22.30] | 0.871 [0.866, 0.875] |
| SwinV2 (published) | 62.98 | 85.92 | 49.71 | 10.18 | 28.94 | - |
| CLIP-based detector | 61.84 [61.18, 62.54] | 69.03 [68.38, 69.70] | 56.01 [55.19, 56.89] | 31.40 [30.54, 32.28] | 6.20 [5.21, 7.14] | 0.699 [0.693, 0.705] |
| ResNet-50 | 59.19 [58.39, 59.99] | 92.29 [91.66, 92.91] | 43.57 [42.73, 44.41] | 4.55 [4.15, 4.94] | 26.44 [24.58, 28.29] | 0.835 [0.830, 0.839] |
| DMImageDetection | 56.27 [55.37, 57.14] | 94.73 [94.12, 95.32] | 40.03 [39.17, 40.88] | 2.78 [2.47, 3.11] | 33.35 [32.33, 34.76] | 0.791 [0.786, 0.797] |
| UniversalFakeDetect | 54.85 [54.05, 55.69] | 90.35 [89.63, 91.06] | 39.38 [38.61, 40.20] | 5.26 [4.84, 5.67] | 24.65 [22.90, 25.94] | 0.749 [0.743, 0.755] |

SimLBR has no row: its backbone is awaiting access.

## Against the open split

Blind minus open, in percentage points, with unpaired 95% intervals. This is a description, with no pass mark.

| Detector | Precision | Recall | Real flagged |
|---|---|---|---|
| RAIW Source Classify | -0.06 [-0.29, +0.17] | -0.41 [-1.26, +0.42] | +0.11 [-0.12, +0.35] |
| Smaug | +0.42 [-0.17, +0.99] | +0.28 [-0.57, +1.11] | +0.01 [-0.66, +0.71] |
| BSF | +0.33 [-0.29, +1.02] | +0.14 [-0.63, +0.91] | +0.36 [-0.55, +1.18] |
| DFFreq | +0.65 [-0.01, +1.33] | -0.16 [-1.01, +0.67] | -0.02 [-0.94, +0.86] |
| Detectra v3 | +0.44 [+0.08, +0.80] | -0.41 [-1.47, +0.67] | -0.32 [-0.64, +0.01] |
| FreqNet | +1.21 [+0.43, +2.01] | +0.21 [-0.83, +1.20] | -0.22 [-1.39, +0.92] |
| FatFormer | +0.91 [+0.15, +1.67] | -0.51 [-1.62, +0.64] | -0.41 [-1.16, +0.31] |
| SPAI | +1.38 [+0.65, +2.11] | -0.51 [-1.51, +0.41] | -0.41 [-1.70, +0.91] |
| RINE | -0.07 [-0.79, +0.67] | +0.21 [-0.94, +1.37] | +0.39 [-0.22, +0.96] |
| NPR | -0.28 [-1.22, +0.63] | -0.05 [-1.20, +1.17] | +0.74 [+0.01, +1.48] |
| CLIP-based detector | +0.69 [-0.26, +1.61] | -1.14 [-2.28, +0.05] | +0.34 [-0.83, +1.58] |
| ResNet-50 | -0.01 [-0.93, +0.94] | +0.68 [-0.46, +1.85] | +0.35 [-0.22, +0.92] |
| DMImageDetection | +0.70 [-0.14, +1.57] | +0.53 [-0.69, +1.64] | -0.16 [-0.62, +0.27] |
| UniversalFakeDetect | -0.04 [-1.05, +0.97] | -0.68 [-1.78, +0.44] | +0.26 [-0.32, +0.83] |

- **The two splits agree.** No detector's F1 moves by more than 0.70 points, and these 14 rank in the same
  order by F1. In the full table, SwinV2 and the CLIP-based detector swap places.
- Of the 42 differences, 5 have an interval that excludes zero. About two would by chance. All are 1.4 points or less.
- Agreement is expected. Both splits are random draws from the same 27 sets, and nothing was tuned on the open split for
  these detectors. It says nothing about other sources.

## Reading it

- **RAIW Source Classify is the closest to Tintype,** with higher precision and fewer real photos flagged (0.90% against
  1.20%). Tintype finds 8 points more of the generated images. The two were not compared with a paired interval.
- **High F1 can hide false alarms.** BSF and DFFreq flag 12% and 14% of real photos, FreqNet 24%, the CLIP-based detector
  31% and SPAI 39%.
- **Home advantage is the same as on the open split:** see [its report](../leaderboard-open/RESULT.md#home-advantage). For
  example, FatFormer finds 98% on the CNNDetection sets it was developed for and 5% on So-Fake-OOD. By source family:
  [RESULT-by-family.txt](RESULT-by-family.txt).
- **This split is blind for Tintype only.** It comes from public datasets that several of these detectors trained on or
  report on.

## Results that need care

None looks broken. No AUROC is below 0.69, and none gives nearly all files one label.

- **SPAI:** its recall at 1% false positives is 0.00 again. 292 real photos (2.8%) get its maximum score, so no cutoff
  reaches 1%. On the raw logit it would be 4.16.
- **CLIP-based:** it flags 97% of the real faces in the classic deepfake set and 88% in StarGAN's. The repository's default
  fusion with its second network, a description only, has F1 76.14, recall 77.96 and 33.51% of real photos flagged.
- **DMImageDetection:** photos above 1.5 megapixels were computed in overlapping tiles. On 12 check images, the tiled and
  whole-image logits differed by at most 0.0013.

The adapters are the open run's, unchanged. [Its report](../leaderboard-open/RESULT.md) says how far they were verified.
