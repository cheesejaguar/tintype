# Pilot: self-generated image-to-video clips (diagnostic)

Registered 2026-11-26 by the Mac research fork, before any model was
downloaded or any clip made. A diagnostic, not a training run and not
a judge.

## Question

Tintype finds 11 to 34% of ViF-Bench image-to-video clips. The
licensed training sources for image-to-video (I2V-TRAIN-SCOUT.md) all
carry licence caveats that need the user. Can we instead make our own
image-to-video training clips with an Apache-2.0 open-weight model? This
is worth doing only if Tintype misses such clips about as often as it
misses ViF-Bench's. This pilot measures that.

## Design

- **Generator:** `Wan-AI/Wan2.2-TI2V-5B-Diffusers` (Apache-2.0, checked
  through the Hugging Face API), in image-to-video mode, on the 5090,
  diffusers as installed in `A:\tintype-train\venv` (used read-only;
  nothing installed there). Settings fixed here: 704x1280 or 1280x704
  following the photo's orientation if memory allows, else 480p; 121
  frames at 24 fps (about 5 s); 40 steps (the model card's default);
  guidance 5.0; seed = row index. Generic prompt "a realistic video
  continuing this photo, natural camera and subject motion".
  LTX-Video was considered and dropped: its licence tag is "other".
- **First frames:** 60 photos drawn with seed 31 from the 1,000 Open
  Images photos of batch 17 (CC BY 2.0). These were source photos for
  the photo development sets; using them as first frames does not touch
  any photo judge.
- **Overlap with the video judges:** Wan 2.2 I2V A14B is a ViF-Bench
  generator. TI2V-5B is a different, smaller model of the same family,
  so ViF-Bench's Wan 2.2 row is "related generator" for anything
  trained on these clips later. No ViF-Bench, GenVideo-Val, ComGenVid,
  DF26 or RA-Bench clip or frame is used.

## Read-out (once)

Shipped Tintype video default (`tintype batch --json`, as released)
on the 60 clips: share flagged, with a Wilson 95% interval, beside the
ViF-Bench image-to-video range of 11 to 34%. Also generation time per
clip.

## What follows

- Flagged share under about 50%: self-generated clips reproduce the
  gap; a training protocol on a larger self-generated set (with the
  main session, which owns the video arm) is worth registering.
- Over about 80%: Tintype already catches this generator; it is not a
  useful training source and the gap lies with the commercial
  generators.
- In between: report and decide with the main session.

## Limits

One generator, 60 clips, generic prompt, one seed per photo.

## Result (read once, 2026-11-26)

Full read-out in `pilot-i2v/pilot-read.txt`; per-clip rows in
`pilot-i2v/pilot-v040.jsonl`.

**Shipped Tintype v0.4.0 flags 33 of 60 clips: 55.0% (Wilson 95%
42.5 to 66.9).** All 60 were analysed completely. 47 used all 16
sampled frames and 13 stopped early (2, 4 or 8 frames). The median
logit was 2.01, against a cutoff of 1.62.

**Reading:** this falls in the registered middle band (50 to 80%), so
the next step is decided with the main session. The interval
straddles 50%. Wan2.2-TI2V-5B is caught more often than the ViF-Bench
image-to-video generators (11 to 34%), but nearly half its clips still
pass.

**Generation time:** median 579 s per clip (min 511, max 583), on the
40 clips whose times survived in the log (the run's captured output
kept only its last 80 lines). 60 clips took about 9.7 hours on the
5090.

**Details not fixed above:**
- Clips were encoded as H.264, crf 18, yuv420p.
- First frames were Lanczos-resized to the output size.
- 35 of the 40 logged clips were landscape (1280x704) and 5 portrait;
  none fell back to 480p.

**Other work on the 5090 during generation** (none of it on the GPU):
- 02:48–02:52: building an environment (CPU and disk).
- 03:10:35–03:10:50 and 03:11:06–03:11:36: CPU exports.
- 06:39–07:22: extracting DFDC frames (CPU, disk and network, at below-normal
  priority).
