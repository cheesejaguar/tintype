# Diagnostic after V11: where the ViF-Bench gap is

Not a result and not a claim: the cutoffs below are chosen on the
benchmark itself, so each figure is an upper bound. Scripts
`oracle_v11.py`, `oracle_cost_v11.py`; output `oracle-v11.txt`.

Best mean accuracy over the 19 generators that any single cutoff
could give (published best 91.02 / F1 90.27):

| Score | Best accuracy | F1 there | Authentic flagged of 165 |
|---|---|---|---|
| Shipped | 82.63 | 78.15 | 12 |
| V-B6 | 87.73 | 85.79 | 11 |
| V-M11 | 84.57 | 82.76 | 20 |
| Shipped + V-B6 (V6 rule) | 85.72 | 82.35 | 10 |
| Shipped + V-B6 + V-M11 (V11 rule) | 88.95 | 87.66 | 13 |
| V-B6 + V-M11, no shipped term | 90.92 | 89.47 | 6 |

Two readings:

1. The two video models together, without the shipped term, could
   reach the published figure only at a cutoff picked on the
   benchmark. The shipped term lowers the ceiling on this benchmark
   (88.95 with it).
2. That cutoff is not usable as a product default. For V-B6 + V-M11
   it flags 9.1% of GenVideo's 10,000 authentic clips, 10.0% of the
   950 old calibration clips and 9.2% of the 11,611 new ones, against
   0.7 to 1.5% at the calibrated operating point. ViF-Bench's own
   authentic clips are flagged at 3.6% there, so they are easier than
   the wild authentic clips Tintype is calibrated on.

So the gap at the registered operating point is a calibration gap as
much as a ranking gap: published ViF-Bench rows are for detectors
whose threshold is fitted to the benchmark's training distribution.
What would close it honestly is better separation of image-to-video
clips at a low false-flag rate, which needs more image-to-video
training clips than ViF-CoT's roughly 1,500, and a blind set to
confirm on (see `BLIND-SET-SCOUT.md`).
