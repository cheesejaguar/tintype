# Result: 14 published detectors on TPB v1 `open`

Read once on 2026-12-12 (Darkroom #599), under [PROTOCOL.md](PROTOCOL.md), [addendum 1](ADDENDUM-1.md) and
[addendum 2](ADDENDUM-2.md). 24,961 files: 13,475 generated and 11,486 real. Every detector scored every file, with no
errors. The archived scores of the four published detectors reproduce their rows through the same code. Raw output:
[RESULT-raw.txt](RESULT-raw.txt) and [result.json](result.json), with every set.

## Table

Each detector at its publisher's cutoff. Percentages, except AUROC; 95% bootstrap intervals for the new rows.

| Detector | F1 | Precision | Recall | Real flagged | Recall at 1% FPR | AUROC |
|---|---|---|---|---|---|---|
| **Tintype v0.4.0** (published) | 96.05 | 98.95 | 93.31 | 1.16 | 92.29 | 0.982 |
| RAIW Source Classify | 91.57 [91.19, 91.92] | 99.22 [99.06, 99.37] | 85.01 [84.39, 85.60] | 0.78 [0.63, 0.95] | 86.72 [85.47, 88.01] | 0.985 [0.984, 0.986] |
| Community Forensics (published) | 89.33 | 95.24 | 84.12 | 4.94 | 70.93 | 0.970 |
| Smaug | 88.76 [88.36, 89.15] | 92.75 [92.31, 93.18] | 85.10 [84.50, 85.72] | 7.81 [7.30, 8.31] | 60.87 [58.88, 62.48] | 0.956 [0.954, 0.958] |
| BSF | 88.58 [88.18, 88.98] | 89.45 [88.95, 89.95] | 87.73 [87.18, 88.30] | 12.14 [11.50, 12.77] | 37.07 [34.82, 40.70] | 0.910 [0.906, 0.914] |
| DFFreq | 87.10 [86.70, 87.52] | 87.88 [87.40, 88.37] | 86.33 [85.76, 86.93] | 13.97 [13.35, 14.61] | 30.92 [28.93, 33.17] | 0.907 [0.903, 0.911] |
| GPTTrace (published) | 84.79 | 99.11 | 74.09 | 0.78 | 76.51 | 0.976 |
| Detectra v3 | 83.38 [82.88, 83.86] | 98.10 [97.84, 98.37] | 72.50 [71.77, 73.20] | 1.65 [1.41, 1.88] | 68.11 [65.82, 69.62] | 0.968 [0.966, 0.970] |
| FreqNet | 78.68 [78.18, 79.20] | 79.28 [78.75, 79.84] | 78.09 [77.38, 78.82] | 23.94 [23.17, 24.72] | 21.04 [19.47, 22.53] | 0.855 [0.850, 0.859] |
| FatFormer | 76.31 [75.73, 76.96] | 89.72 [89.16, 90.28] | 66.39 [65.57, 67.23] | 8.92 [8.39, 9.45] | 51.96 [50.97, 53.40] | 0.829 [0.824, 0.834] |
| SPAI | 74.93 [74.45, 75.42] | 70.38 [69.90, 70.92] | 80.10 [79.44, 80.76] | 39.55 [38.63, 40.42] | 0.00 [0.00, 0.00] | 0.746 [0.740, 0.753] |
| RINE | 73.20 [72.55, 73.87] | 93.72 [93.26, 94.23] | 60.04 [59.22, 60.91] | 4.72 [4.33, 5.10] | 50.75 [49.12, 52.12] | 0.854 [0.850, 0.859] |
| NPR | 66.55 [65.82, 67.29] | 88.80 [88.15, 89.44] | 53.21 [52.35, 54.09] | 7.87 [7.39, 8.37] | 21.60 [19.96, 23.27] | 0.871 [0.867, 0.875] |
| CLIP-based detector | 62.25 [61.57, 62.88] | 68.34 [67.68, 69.00] | 57.15 [56.31, 57.94] | 31.06 [30.25, 31.91] | 6.16 [5.22, 7.33] | 0.709 [0.703, 0.715] |
| SwinV2 (published) | 61.72 | 83.83 | 48.84 | 11.05 | 28.27 | 0.748 |
| ResNet-50 | 58.56 [57.76, 59.36] | 92.30 [91.68, 92.93] | 42.89 [42.04, 43.72] | 4.20 [3.84, 4.55] | 28.69 [27.08, 30.35] | 0.834 [0.830, 0.840] |
| DMImageDetection | 55.63 [54.75, 56.44] | 94.03 [93.43, 94.59] | 39.50 [38.62, 40.30] | 2.94 [2.65, 3.26] | 32.77 [31.70, 33.91] | 0.793 [0.788, 0.798] |
| UniversalFakeDetect | 55.51 [54.71, 56.33] | 90.39 [89.67, 91.07] | 40.06 [39.28, 40.87] | 5.00 [4.62, 5.42] | 27.90 [26.32, 29.17] | 0.747 [0.741, 0.753] |

**SimLBR has no row.** It needs Meta's DINOv3 weights, whose licence only the user can accept.

## Reading it

- **Tintype v0.4.0 has the highest F1** (96.05) and the highest recall at 1% false positives (92.29).
- **RAIW Source Classify is the closest.** It flags fewer real photos than Tintype (0.78% against 1.16%), its precision is
  slightly higher (99.22 against 98.95), and its AUROC is slightly higher (0.985 against 0.982). Tintype finds 8 points more of the generated images.
  These two were not compared with a paired interval.
- **High F1 can hide false alarms.** BSF and DFFreq rank near the top but flag 12% and 14% of real photos. SPAI flags
  40%, the CLIP-based detector 31% and FreqNet 24%.

## Home advantage

The split is made of public research sets, and several detectors trained on the same sources. Recall and real photos
flagged by source family, from [RESULT-by-family.txt](RESULT-by-family.txt):

| Detectors | What they trained on | Effect seen here |
|---|---|---|
| BSF, DFFreq, FreqNet, NPR, ResNet-50 | AIGIBench's Setting II, by AIGIBench's authors; 17 of the 27 sets are its test archives | BSF and DFFreq find 90–93% there and 40–41% on So-Fake-OOD |
| FatFormer, RINE, UniversalFakeDetect | CNNDetection's ProGAN images; 9 sets are its test set | They find 98%, 91% and 64% on those sets, against 7%, 8% and 5% on So-Fake-OOD |
| CLIP-based, DMImageDetection, SPAI | Latent diffusion images. Their generated images have no known overlap. DMImageDetection and SPAI also trained on real photos from COCO and LSUN, which the split draws on too | DMImageDetection finds 9% of the classic sets, which are mostly GANs |
| RAIW, Smaug, Detectra | Large recent mixes; overlap unknown. Detectra's and RAIW's networks start from Community Forensics | |

Tintype's researchers had read this split before its calibration, so its own row isn't blind either. No file-level overlap
check was made for any of the 14.

## Results that need care

None of the 14 looks broken: every AUROC is above 0.70, and none gives nearly all files one label. Three need a note.

- **SPAI.** Its recall at 1% false positives is 0.00. 312 real photos (2.7%) get its maximum score, exactly 1.0, so no
  cutoff reaches 1% false positives. On the raw logit it would be 3.92. It flags 53% of AIGIBench's real photos. 189 photos
  of 12 megapixels or more were scored in smaller groups of patches. The two group sizes differed by up to 0.66 in the logit
  on check images, which could change at most 23 verdicts.
- **CLIP-based.** It flags 98% of the real faces in the classic deepfake set and 90% in StarGAN's. It does find 97–99% of
  GLIDE, ProGAN and CycleGAN images, so it runs as intended. The repository's default fusion with its second network, a
  description only, has F1 76.07, recall 78.50 and 32.71% of real photos flagged.
- **DMImageDetection.** Photos above 1.5 megapixels were computed in overlapping tiles, because the largest don't fit in
  the GPU's memory. Whole-image and tiled logits differed by at most 0.0013 on 12 check images.

**How far the adapters were verified.** They use each publisher's network, weights and transform. RINE separated its
publisher's two demo images. For the others, no publisher reference score was reproduced, so an adapter fault that leaves
results plausible can't be fully ruled out.

Speed was not measured. These figures say little about 2026 generators.
