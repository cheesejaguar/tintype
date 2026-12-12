# Result: one score scale passes

Protocol: [PROTOCOL.md](PROTOCOL.md), registered in 212a4f4a before blind-3 was read for this. Nothing was trained, and no network was run
for the read: it uses the scores version 0.6.0 had already written.

| | Old scale | One scale |
|---|---|---|
| **Blind-3, `--precise`: AI photos found** | 82.02% | **84.19%** (+2.18 [+1.85, +2.52]) |
| Blind-3, `--precise`: real photos flagged | 0.445% | 0.361% (−0.083 [−0.14, −0.03]) |
| Blind-3, `--precise`: precision | 99.59% | 99.68% |
| Blind-3, AUROC | 0.9835 | 0.9924 |
| Open split, AUROC (seen while designing) | 0.9818 | 0.9921 |
| Open split, recall at 45 real flags (the cutoff's budget) | 83.12% | 85.31% |
| Default verdicts changed, both splits | | **0** |

All four conditions pass. The new `--precise` cutoff is 0.9961553, fitted on the open split only.

**Also computed, not registered:** blind-4's saved scores with the new cutoff give 99.61% precision, 73.59% recall and 0.48% of real photos
flagged, against 99.45%, 72.71% and 0.66%.

## Parity of the program

[parity.json](parity.json): the new binary on all 24,961 open-split photos, default and `--precise`. No default verdict changed, every score
equals the formula to within 1.1e-7, and no other field changed. The first run of the check reported one `--precise` mismatch: the real photo that
sits exactly at the cutoff, compared with a 64-bit value while the program holds a 32-bit one. The check now uses the program's cutoff.

## Limits

- **Blind-3 was spent.** This is a retrospective confirmation on sets the open split shares, not a new blind result.
- **Displayed scores change.** A confident photo moves closer to 0 or 1. Anyone with their own cutoff on 0.6.0's scores must refit it.
- **The default finds exactly what it found before.** The gain is in ranking and in `--precise`.
- 3,360 rows in the score file belong to another set (face crops) and aren't in blind-3's manifest; they were left out.
