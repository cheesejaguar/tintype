# Result: Tintype v0.6.0 on TPB v1 `open` and `blind`

Read on 2026-12-12 under [addendum 2](ADDENDUM-2.md). The detector is the v0.6.0 release (binary 7871ad82…) at its shipped
default, with the second opinion. `blind` was scored once, with 0 errors in 23,843 files. `open` wasn't scored again: its row
comes from v0.6.0's committed scores. Raw output: [RESULT-tintype-raw.txt](RESULT-tintype-raw.txt),
[tintype-v060-blind.json](tintype-v060-blind.json) and [tintype-v060-open.json](tintype-v060-open.json), with every set.

Percentages, except AUROC, with 95% bootstrap intervals. Differences are in points: blind minus open is unpaired, and v0.6.0
minus v0.4.0 is paired on the blind split.

| Measure | v0.6.0 open | v0.6.0 blind | Blind − open | v0.4.0 blind | v0.6.0 − v0.4.0 |
|---|---|---|---|---|---|
| F1 | 96.08 [95.84, 96.32] | 95.92 [95.68, 96.16] | -0.16 [-0.49, +0.18] | 95.90 [95.67, 96.14] | +0.02 [-0.00, +0.04] |
| Precision | 98.95 [98.79, 99.13] | 98.96 [98.79, 99.13] | +0.01 [-0.23, +0.25] | 98.98 [98.81, 99.14] | -0.02 [-0.04, +0.00] |
| Recall | 93.37 [92.95, 93.80] | 93.05 [92.62, 93.48] | -0.31 [-0.90, +0.32] | 93.01 [92.58, 93.43] | +0.05 [+0.02, +0.08] |
| Real flagged | 1.16 [0.96, 1.34] | 1.22 [1.02, 1.42] | +0.06 [-0.22, +0.34] | 1.20 [1.00, 1.41] | +0.02 [+0.00, +0.05] |
| Recall at 1% FPR | 92.33 [91.06, 93.56] | 92.52 [91.37, 93.18] | +0.19 [-1.60, +1.67] | 92.49 [91.38, 93.18] | +0.03 [-0.23, +0.10] |
| AUROC | 0.982 [0.980, 0.984] | 0.981 [0.979, 0.982] | -0.001 [-0.004, +0.001] | 0.981 [0.979, 0.983] | -0.000 [-0.000, -0.000] |

- **Counts:** open TP 12,581, FP 133, FN 894, TN 11,353. Blind TP 12,324, FP 129, FN 920, TN 10,470.
- **v0.6.0 against v0.4.0:** practically the same. Recall is 0.05 points higher (6 more generated images found) and AUROC
  is 0.0002 lower. Both differences are separated from zero, and both are tiny. Two more real photos are flagged.
- **Blind against open:** no difference is separated from zero.

## Limits

- **This is the second Tintype version scored on `blind`.** v0.4.0 was read on it on 2026-11-26, so that result was known while
  v0.5.0 and v0.6.0 were developed. Nothing was trained, calibrated or tuned on the split's files or scores.
- Researchers had read the open split before Tintype's calibration.
- These rows are the released v0.6.0. The main branch has since changed how scores are put on one scale, which affects
  recall at 1% FPR and AUROC, and is not measured here.
- The speed of the blind scoring wasn't measured.
