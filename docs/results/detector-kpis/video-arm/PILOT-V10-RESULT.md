# Pilot result: a 16-frame model adds to the frame model on image-to-video clips

Registered in `PILOT-V10.md` (963ff1f5). Run as registered; numbers in
`pilot10-read.txt` from `pilot10_read.py`.

**The bar (0.948) is met by the sum with arm F (0.9546), not by the
16-frame model alone (0.9324).** The many-frame route goes forward to
a registered full build.

Image-to-video generators, held-out clips, AUROC / recall at 1% of
held-out authentic clips flagged:

| Generator | Clips | 16-frame model | Arm F (frames) | Sum |
|---|---|---|---|---|
| CogVideoX1.5-5B-I2V | 104 | 0.9741 / 64.4% | 0.9660 / 61.5% | 0.9842 / 69.2% |
| HunyuanVideo-I2V | 119 | 0.9337 / 31.9% | 0.9413 / 44.5% | 0.9618 / 44.5% |
| Wan2.2-TI2V-5B-I | 45 | 0.8893 / 15.6% | 0.8732 / 31.1% | 0.9178 / 26.7% |
| Mean AUROC | | 0.9324 | 0.9268 | **0.9546** |

Text-to-video generators: sum 0.9929 to 0.9954 (arm F 0.9854 to
0.9946).

## Limits

- **353 of 7,004 clips had no usable windows, 350 of them authentic**:
  the clip was too short to give 16 consecutive frames at 25% or 60%
  of its length. They are absent from training and from the held-out
  read (650 held-out authentic clips instead of 715; arm F is read on
  the same 1,365 clips here, giving 0.9268 instead of 0.928). A full
  build must take windows that every clip can supply.
- AUROC gains are larger than gains in recall at 1%; for two of the
  three image-to-video generators the sum's recall at 1% is no better
  than arm F's.
- One seed. The 16-frame model saw only the ViF-CoT training four
  fifths; held-out groups have 45 to 119 clips.
