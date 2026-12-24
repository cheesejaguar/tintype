# RA-Bench: format shortcut check (registered 2026-11-24, after the read)

Post-hoc diagnostic on a set already read ([RESULT-RA.md](RESULT-RA.md)).
Nothing is fitted for use; no cutoff changes.

Question: could resolution, frame rate or clip length, which the
release does not normalise, explain Tintype's paired AUC of about 90?

Inputs: per-clip width, height, frame rate, frame count and file size
(OpenCV, on the 5090), plus the score files of the read.

Fixed before the format file is opened (`ra_format_diag.py`):

1. **Format-only detector.** Per source, the paired AUC of a
   five-fold cross-validated gradient-boosted classifier that sees
   only width, height, frame rate, frame count and bytes per frame.
   This is the ceiling of what format alone can give.
2. **Same-format pairs.** Per source, the pairs whose generated clip
   and anchor have the same width, height and rounded frame rate; the
   paired AUC of shipped, V6 and V11 on those pairs, if at least 50.
3. **Aspect-matched pairs.** As 2, with the same aspect ratio (within
   2%) and frame rate within 1 fps instead of identical size.
4. **Within anchor format.** Shipped AUC per source, split by whether
   the anchor is at or above 720 lines.

Reading: if the format-only detector is near 50 on a source, format
is not the cue there. If it is high, lines 2 and 3 say whether
Tintype still separates clips that share a format. If it is high and
there are no same-format pairs, the question stays open for that
source and the write-up says so.

## Result (2026-11-24)

Raw output: [ra-format-diag.txt](ra-format-diag.txt).

- **Format alone separates the set.** The format-only classifier has
  paired AUC 99.94 to 100.00 on every source (mean 99.97). Each
  generator writes one fixed size and frame rate (for example Wan2.2
  832x464 at 16 fps, LTX 1536x1024 at 24 fps), while anchors are
  mostly 1920x1080 at 24 to 60 fps with a median of 324 frames.
- **Same-format pairs do not exist** (0 or 1 per source), so line 2
  gives nothing.
- **Aspect-matched pairs** exist for two sources only. Runway, 192
  pairs: shipped 88.45, V6 90.73, V11 90.32 (all pairs: 90.06, 95.12,
  95.25). Seedance 2.0, 153 pairs: shipped 58.55, V6 69.20, V11 66.31
  (all pairs: 66.20, 77.50, 74.26). Published ForgeLens on those
  sources: 59.5 and 48.1.
- **Anchor size matters for some sources.** Shipped AUC against
  anchors under 720 lines is higher than against larger anchors on
  Runway (98.29 against 88.30), Seedance 2.0 (81.19 against 63.47),
  Kling and Wan2.2-Lightning; it is level on LTX, Hailuo and
  HappyHorse.

Reading, by the rule fixed above: format is a perfect cue on all nine
sources, and for seven of them there are no format-matched pairs, so
the question stays open there. On the two sources that can be
tested, Tintype still separates format-matched clips, with a loss of
2 to 9 points. Tintype's models see resized frames, not the file's
size or frame rate, and the published detectors score near 50 on the
same files, so the cue is not trivially picked up; but a trace of
the original size surviving the resize is not excluded. The RA-Bench
figures stay a supporting result, not a claim, until clips are scored
after conversion to one common format.
