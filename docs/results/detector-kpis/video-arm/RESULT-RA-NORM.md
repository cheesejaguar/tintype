# RA-Bench in one common format: result (2026-11-24)

Protocol: [PROTOCOL-RA-NORM.md](PROTOCOL-RA-NORM.md). 4,019 clips
(all 1,319 anchors, 300 generated per source) converted to at most
5 s, 16 fps, 480 on the short side, one encoder; `ra_read.py` run
unchanged. Raw output: [ra-norm-read.txt](ra-norm-read.txt),
[ra-norm-format.txt](ra-norm-format.txt).

## Nine-source means (%), 300 pairs per source

| System | Paired AUC | Recall at 5% of anchors flagged | Generated found | Anchors flagged | Balanced accuracy |
|---|---|---|---|---|---|
| Shipped v0.3.0 | 83.78 (original files: 89.07) | 51.96 (75.44) | 32.93 | 1.3 to 2.3 | 65.61 (75.58) |
| Fused V6 | 87.30, interval 86.70 to 88.00 (92.08) | 55.22, 51.55 to 57.48 (74.27) | 42.63 | 1.7 to 3.7 | 69.98, 69.15 to 70.85 (77.29) |
| Fused V11 | 86.50, 85.86 to 87.23 (90.87) | 51.07, 47.56 to 54.48 (69.70) | 39.04 | 1.0 to 3.3 | 68.43, 67.50 to 69.30 (75.75) |
| Best published, original files | 63.6 | 13.5 | | | 69.5 |

Lowest sources for the shipped detector: Seedance 2.0 (AUC 69.29),
HappyHorse (76.24), LTX (79.58).

## Reading

- By the registered rule, **the ranking lead is not explained by
  size, frame rate, length or encoder**: with those made equal, the
  shipped detector's mean AUC is 83.78 and V6/V11's lower bounds are
  above 85, against 63.6 for the best published row.
- **Conversion costs 4 to 5 points of AUC and about 20 points of
  recall at 5% of anchors flagged**, and anchors flagged rise from
  under 1% to about 2 to 3%. Part of the original figures was
  therefore format (or the converted clips are simply harder: smaller
  and recompressed). The two are not separated here.
- **Balanced accuracy at the shipped cutoffs no longer clears the
  published 69.5**: shipped 65.61, V11 68.43, V6 69.98 with an
  interval that spans 69.5.
- **A file-level cue remains.** The format-only classifier on the
  converted files still reaches mean AUC 98.15; with bytes per frame
  alone it is 55.30. What is left is aspect ratio (widths differ by a
  few pixels between sources) and frame count for clips shorter than
  5 s. Tintype's models read pixels, not these fields, but a
  centre-crop or letterbox difference tied to aspect ratio is not
  excluded.
- V11 is again behind V6.

## Standing

Supporting evidence, not a claim: the published detectors were not
run here on either the 1,319-anchor subset or the converted clips, and
the paper's figures use all 1,830 anchors. To turn it into a claim,
one published detector (ForgeLens is the best continuous row) would
have to be run here on the same files.
