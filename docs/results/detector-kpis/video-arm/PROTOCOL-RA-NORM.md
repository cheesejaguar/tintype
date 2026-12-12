# RA-Bench in one common format (registered 2026-11-24)

Why: [DIAGNOSTIC-RA-FORMAT.md](DIAGNOSTIC-RA-FORMAT.md) found that
each RA-Bench generator writes one fixed size and frame rate, so file
format alone separates generated clips from anchors. This read
removes that difference and asks whether Tintype's lead survives.

Fixed before any converted clip is scored:

- **Clips** (`ra_norm_sample.py`, seed 20261124): all 1,319 anchors
  with media, and 300 generated clips per source drawn from those
  whose anchor has media (2,700). 4,019 clips.
- **Conversion**, identical for every clip, on the 5090:
  `ffmpeg -t 5 -i in -an -vf "fps=16,scale=-2:480:flags=bicubic"`
  (portrait or square clips: `scale=480:-2`), `-c:v libx264 -preset
  medium -crf 17 -pix_fmt yuv420p`. So every clip is at most 5 s, 16
  fps, 480 on the short side, same encoder. Aspect ratio is kept, so
  width still differs between sources; anchors smaller than 480 lines
  are enlarged.
- **Systems and rules**: unchanged from PROTOCOL-RA (shipped v0.3.0,
  fused V6, fused V11; same cutoffs). `ra_read.py` is run unchanged
  on the converted clips' scores; generated clips outside the sample
  show as pairs without a score.
- **Format-only control**: the format-only classifier of
  `ra_format_diag.py` line 1 on the converted files, to show how much
  cue is left.
- **Reading.** Reported beside the original read. If the nine-source
  mean AUC of the shipped detector on converted clips is still above
  63.6 (the best published row, on unconverted clips) with the 95%
  lower bound of V6/V11 also above, the lead is not explained by file
  format. This remains a supporting result: the published detectors
  were not run on converted clips, and conversion itself (downscaling,
  recompression) may hide or add traces for any detector.
