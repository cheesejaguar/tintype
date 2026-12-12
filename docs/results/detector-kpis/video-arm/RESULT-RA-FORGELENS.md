# RA-Bench: shipped Tintype against ForgeLens run here (2026-11-25)

Protocol: [PROTOCOL-RA-FORGELENS.md](PROTOCOL-RA-FORGELENS.md). Read
script `ra_fl_compare.py`, committed before any ForgeLens score was
read. Raw output: [ra-fl-compare.txt](ra-fl-compare.txt) and
`ra-fl-compare-{training_setting_2,training_setting_3,genimage}.txt`,
[ra-read-forgelens.txt](ra-read-forgelens.txt).

ForgeLens is the best continuous-score detector in the RA-Bench paper
(arXiv 2608.14391). It was run here from its official code and
released checkpoints (loaded weights-only, every key matched), eight
uniformly spaced frames per clip, centre crop 224, mean of the frame
probabilities, on the same files as Tintype: (a) all 17,375 clips of
the public release, (b) the 4,019 clips converted to one common
format. Shipped Tintype is v0.3.0, nothing fitted for this set.

## Reproduction check: failed, so all four checkpoints are reported

The recommended checkpoint gives nine-source mean AUC 73.97 and T@5%
26.27 on (a); the paper's figures are 61.1 and 13.5 (on all 1,830
anchors; the release has 1,319). That is more than the registered 5
points away, so this is **"ForgeLens as run here, not matching the
paper"**, and all four released checkpoints are given. Why it is
higher here is not established. One observation: with no resize, a
centre 224 crop covers a different share of the picture at each
generator's native size, and in the common format the same
checkpoints fall to 53 to 67, around the paper's figure.

## Nine-source means (%), same pairs, 95% intervals

Shipped Tintype: (a) AUC 89.07 (88.67 to 89.46), T@5% 75.44 (74.34 to
76.24); (b) AUC 83.78 (83.11 to 84.56), T@5% 51.96 (48.85 to 55.00).

| ForgeLens checkpoint | Files | ForgeLens AUC | ForgeLens T@5% | Shipped minus ForgeLens, AUC | Shipped minus ForgeLens, T@5% |
|---|---|---|---|---|---|
| training_setting_1 (recommended) | (a) | 73.97 | 26.27 | +15.10 (+14.47 to +15.72) | +49.17 (+47.75 to +50.25) |
| | (b) | 66.96 | 15.63 | +16.82 (+15.70 to +18.00) | +36.33 (+32.33 to +39.45) |
| training_setting_2 | (a) | 75.75 | 23.72 | +13.32 (+12.66 to +13.97) | +51.72 (+50.07 to +52.60) |
| | (b) | 59.61 | 10.85 | +24.17 (+23.04 to +25.46) | +41.11 (+37.81 to +44.41) |
| training_setting_3 | (a) | 76.79 | 24.50 | +12.28 (+11.61 to +12.91) | +50.94 (+49.33 to +51.90) |
| | (b) | 60.21 | 10.26 | +23.58 (+22.46 to +24.83) | +41.70 (+38.26 to +44.82) |
| GenImage | (a) | 74.64 | 18.40 | +14.43 (+13.82 to +15.00) | +57.04 (+55.60 to +58.08) |
| | (b) | 53.16 | 5.26 | +30.63 (+29.67 to +31.71) | +46.70 (+43.33 to +49.67) |

With the recommended checkpoint the shipped detector is ahead on every
one of the nine sources in both file sets (closest: Wan2.2-Lightning
on original files, 94.09 against 92.81).

At each detector's own cutoff on (a): shipped Tintype finds 51.53% of
generated clips and flags about 0.4% of anchors; ForgeLens
(recommended checkpoint, 0.5) finds 17.01% and flags 1.7%; balanced
accuracy 75.58 against 57.66.

## Reading, by the registered rule

**On RA-Bench's public release, shipped Tintype is ahead of ForgeLens
as run here**: higher nine-source mean AUC and T@5% on both file sets,
intervals not overlapping, for all four released checkpoints.

## Limits

- ForgeLens as run here does not match the paper's row, and the
  paper's own run could not be reproduced (it names no checkpoint and
  releases no code). The comparison is with the public ForgeLens, not
  with the paper's table.
- One baseline. The paper's other continuous detectors have no
  downloadable weights (DeCoF, ReStraV); its vision-language rows
  (Gemini rating AUC 63.6, Skyra-RL balanced accuracy 69.5) were not
  run here. Shipped Tintype's balanced accuracy is 75.58 on original
  files and 65.61 in the common format, so against Skyra-RL's
  published 69.5 it is not ahead once format is equalised.
- ForgeLens is an image detector trained on ProGAN or GenImage; it was
  not built for video. Being ahead of it is being ahead of the
  paper's best classical row, not of a video detector trained for
  this.
- 1,319 of the paper's 1,830 anchors; no licence stated for the
  release; file-level format cue documented in
  DIAGNOSTIC-RA-FORMAT.md.
- Speed: ForgeLens's model time on the 5090's GPU was 0.012 s per
  clip with frames already decoded; Tintype was timed on the Mac's
  CPU from files (SPEED-RA.md). Not comparable; a same-machine timing
  has not been done.
