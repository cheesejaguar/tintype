# RA-Bench: ForgeLens run here on the same files (registered 2026-11-24)

Why: [RESULT-RA.md](RESULT-RA.md) and
[RESULT-RA-NORM.md](RESULT-RA-NORM.md) compare Tintype with published
rows that were not produced on the same files. This runs the paper's
best continuous detector here.

**Status: frames are prepared now; the detector itself is not
downloaded or run until the user approves it.**

Fixed before any ForgeLens score exists:

- **Detector**: official code `github.com/Yingjian-Chen/ForgeLens`,
  checkpoint `training_setting_1.pth` (the README's recommended one;
  the RA-Bench paper does not name its checkpoint), architecture flags
  as in the repository's `inference.sh`. Loaded with
  `torch.load(weights_only=True)`. Nothing is fitted.
- **Input**, as the paper's Appendix B.1 describes: eight uniformly
  spaced frames over the whole clip; the repository's preprocessing
  (no resize, centre crop 224, CLIP normalisation). Frames are saved
  here as the centre 224 x 224 crop in PNG (`ra_fl_frames.py`), which
  is the same pixels the detector would see; every RA-Bench clip is at
  least 224 on its short side. Frame i of 8 is index
  `round(i * (n - 1) / 7)` of the n decodable frames.
- **Clip score**: mean of the eight per-frame fake probabilities, not
  inverted.
- **Files**: (a) all 17,375 original clips; (b) the 4,019 converted
  clips of PROTOCOL-RA-NORM.
- **Read**: `ra_read_ref.py` unchanged (score = mean probability,
  decision = score > 0.5), beside the Tintype rows of the two results.
- **Check of the reproduction**: on (a), nine-source mean AUC and
  T@5% beside the paper's 61.1 and 13.5 (which use all 1,830 anchors).
  If the AUC here is more than 5 points from 61.1, the row is reported
  as "ForgeLens as run here, not matching the paper" and the other
  three released checkpoints are run and all four reported; none is
  picked by its score.
- **Reading**: Tintype is ahead of ForgeLens on this set only if the
  shipped detector's nine-source mean AUC and T@5% are above ForgeLens
  as run here on both (a) and (b), with 95% intervals (pairs resampled
  within source) that do not overlap. Speed: seconds per clip for
  both on the same machine is reported with it.
