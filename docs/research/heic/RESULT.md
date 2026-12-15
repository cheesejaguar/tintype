# HEIC photos and the shipped photo network: the result

Scored once on 2026-12-14, as [PROTOCOL.md](PROTOCOL.md) fixed: 2,439 real
photos and 2,649 AI images from the training stores' held-out parts, each as
delivered and in four copies. All 25,440 files were read. Scoring ran on the
CPU engine, which the protocol did not specify.

**Saving an image as HEIC makes version 0.6.0 miss more AI images. It does not
make it flag more real photos.** By the protocol's rule, HEIC is clearly worse
for AI images.

| Copy | Real photos flagged (of 2,439) | AI images found (of 2,649) |
|---|---|---|
| As delivered | 6 · 0.25% [0.11, 0.54] | 2,266 · 85.5% [84.2, 86.8] |
| **HEIC 80**, close to an iPhone's setting | 3 · 0.12% [0.04, 0.36] | 2,022 · **76.3%** [74.7, 77.9] |
| HEIC 60 | 2 · 0.08% [0.02, 0.30] | 1,935 · 73.0% [71.3, 74.7] |
| HEIC 90 | 5 · 0.21% [0.09, 0.48] | 2,150 · 81.2% [79.6, 82.6] |
| JPEG 90, about IJG quality 95 | 6 · 0.25% [0.11, 0.54] | 2,232 · 84.3% [82.8, 85.6] |

Brackets are 95% Wilson intervals. The shares themselves are not estimates for
new photos: the weights may have been trained on some of these items. The
differences between copies of the same photo are the result:

| HEIC 80 minus | Real photos flagged | AI images found |
|---|---|---|
| as delivered | −0.12 points [−0.29, 0.00] | **−9.2 points [−10.4, −8.1]** |
| JPEG 90 | −0.12 points [−0.29, 0.00] | **−7.9 points [−9.0, −6.9]** |

- **Without the JPEG-quality rule**, which lowers the cutoff for JPEG files
  and never for HEIC, the losses are 8.3 and 7.1 points. So the rule explains
  about one point of the gap.
- **AI images delivered as PNG** (1,391) lose the most: from 95.8% found to
  84.1% as HEIC 80, and to 91.8% as JPEG 90.
- **Real photos with a shorter side of 2,000 pixels or more** (883), the
  closest to phone photos: one flagged as delivered, none as HEIC.
- **The score itself drops.** The network's mean logit on AI images falls from
  6.8 to 5.3, and the second opinion is asked about 53% of them instead of 36%,
  so a folder of HEIC files also takes longer to score.

## How to read it

- Part of the loss may be compression in general, not HEIC itself. HEIC 80
  came to 0.77 bits a pixel on the large photos, JPEG 90 to 1.38. HEIC 90, at
  1.12, still lost 3.1 points more than JPEG 90. A JPEG copy as small as HEIC
  80 was not scored, so the two effects are not separated.
- No photo straight from an iPhone was scored. These are web and dataset
  images saved again as HEIC with Apple's encoder.
- Too few real photos are flagged (2 to 6) to say that HEIC lowers false
  alarms. It only shows no sign of raising them.
