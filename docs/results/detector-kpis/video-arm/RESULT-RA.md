# RA-Bench blind read: result (2026-11-24)

Protocol: [PROTOCOL-RA.md](PROTOCOL-RA.md) and its addendum. Read
scripts `ra_read.py` and `ra_read_ref.py` were committed before any
score was opened and were run once. Raw output:
[ra-read.txt](ra-read.txt), [ra-read-demamba.txt](ra-read-demamba.txt).

## What was scored

All 17,375 clips in the public release (`liangshuo0111/RA-Bench`):
1,319 real anchors and the generated clips from nine image-to-video
sources. Every clip has a score from every system. The headline uses
only generated clips whose real anchor is in the release (1,110 to
1,319 pairs per source); 4,477 generated clips whose anchor is
links-only are left out.

## Nine-source means (%)

| System | Paired AUC | Recall at 5% of anchors flagged | Generated found | Anchors flagged | Balanced accuracy |
|---|---|---|---|---|---|
| Candidate, fused V11 | 90.87 (90.58 to 91.19) | 69.70 (68.52 to 71.03) | 52.47 | about 1.0 | 75.75 (75.32 to 76.17) |
| Fused V6 (reference) | 92.08 (91.80 to 92.37) | 74.27 (73.26 to 75.46) | 55.42 | about 0.8 | 77.29 (76.86 to 77.69) |
| Shipped v0.3.0 (reference) | 89.07 | 75.44 | 51.53 | about 0.4 | 75.58 |
| DeMamba (DaVODi checkpoint), run here | 51.35 (50.93 to 51.79) | 5.56 (5.23 to 6.07) | 50.86 | about 50.6 | 50.13 (49.69 to 50.57) |
| Published: ForgeLens | 61.1 | 13.5 | n/a | n/a | n/a |
| Published: Gemini-3.1-Pro-Preview, rating prompt | 63.6 | n/a | n/a | n/a | n/a |
| Published: Skyra-RL, official timestamps | n/a | n/a | n/a | n/a | 69.5 |

Brackets are 95% intervals, pairs resampled within source, 2,000
draws. Hardest source for every Tintype row is Seedance 2.0 (candidate
AUC 74.26, 15.50% found); next are HappyHorse, Hailuo and LTX.

## Against the registered bars

The candidate clears all three (AUC above 61.1, recall at 5% above
13.5, balanced accuracy above 69.5) with the lower interval bound
above each figure.

## What this does and does not show

- The candidate (V11) is **not better than what already exists**:
  fused V6 is ahead of it on every mean, and the shipped detector has
  the highest recall at 5% of anchors flagged. Adding the 16-frame
  model did not help on this set either.
- **Not the paper's table.** The paper scores all 1,830 anchors; the
  public release has media for 1,319. The published rows were not
  reproduced here on the 1,319.
- **Published figures re-read (arXiv 2608.14391v2).** 61.1 and 13.5
  are not printed: they are (4 x Open avg + 5 x Closed avg) / 9 from
  Table 2 (ForgeLens AUC 64.2 / 58.7, T@5% 18.3 / 9.7). 69.5 is stated
  in the prose of Section 4.1.3. A higher AUC row exists that the
  protocol did not list: Gemini-3.1-Pro-Preview with a rating prompt,
  63.6. The re-read covered the paper's text to partway through
  Section 4.3; later sections and the appendices (decision thresholds,
  licence) were read only in summary.
- **Shortcut not ruled out.** The paper keeps each generator's native
  resolution and frame rate, and real and generated clips differ in
  duration (3 to 15 s against 2 to 8 s); the paper itself finds
  duration shortcuts in other detectors. Tintype's models see only the
  first 96 frames, resized, so duration is not an input, but a
  resolution or frame-rate cue has not been tested. The gap to every
  published row (about 28 points of AUC) is large enough that this
  check is needed before the result is used as a claim.
- The DeMamba checkpoint flags half the real anchors and is at chance.
  It is the DaVODi checkpoint, not shown to be the GenVideo paper's
  weights.
- No licence is stated for the release. Nothing was trained or tuned
  on it.

## Speed

Not measured to protocol yet (200 random clips, seed 20261124, quiet
Mac). Indicative only: the shipped binary on the Mac CPU, during the
scoring run with other jobs on the machine, took 14,624 s for 16,357
clips (0.89 s per clip). DeMamba on the 5090 GPU took 4,956 s for
17,375 clips (0.29 s per clip); not comparable. The paper reports no
speed.

## Not done

- The resolution and frame-rate shortcut check.
- The protocol's speed measurement.
- Reproducing a published row on the 1,319 anchors.
