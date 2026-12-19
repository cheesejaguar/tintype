# HEIC photos and the shipped photo network: what was fixed before scoring

Written 2026-12-14, before any file of this measurement was converted or
scored. It describes how version 0.6.0 behaves on HEIC files. It is not a
release test, and nothing is fitted to its results.

## Question

Tintype's photo network was trained on JPEG, PNG and WebP files. HEIC
compresses photos differently (HEVC intra coding instead of JPEG blocks).
Does saving a photo as HEIC make version 0.6.0 flag more real photos, or find
fewer AI images?

## Photos

Validation items of the image training stores: the 3% of each store that the
training command holds out by a hash of the path.

- **Real photos:** `bgreal`, `celeba-hq`, `commfor-small`, `commfor-small2`,
  `defactify`, `openfake`, `openfake-reddit`, `openfake-test-reals`,
  `openfake2`, `openfake3`, `sofake-set` and `tiny-genimage`.
- **AI images:** `frontier`, `frontier-heldout`, `nano-banana`, `openfake`,
  `openfake-reddit`, `openfake2`, `openfake3` and `sofake-set`.

Every item whose shorter side is at least 512 pixels is used. Left out: the
NTIRE training images and the stores made by shrinking or re-rendering real
photos (they are already processed copies), files with an EXIF rotation, and
second copies of the same bytes.

The weights of version 0.6.0 may have been trained on some of these items, so
the share flagged or found is not an estimate for new photos. The differences
between copies of the same photo are what this measures.

## Copies

Each photo is scored five times:

| Name | File |
|---|---|
| original | as delivered |
| HEIC 80 | `sips -s format heic -s formatOptions 80`, the main comparison |
| HEIC 60, HEIC 90 | the same at 60 and 90 |
| JPEG 90 | `sips -s format jpeg -s formatOptions 90`, about quality 95 on the usual (IJG) scale, 4:2:0 |

HEIC 80 stands for an iPhone's setting. On 24 camera photos of more than 8
megapixels from the same stores it gave a median of 0.67 bits a pixel, and 90
gave 0.97. Published figures put a 48-megapixel HEIC photo from an iPhone at
4.5 to 5 MB, or 0.75 to 0.83.

## Scoring

`tintype batch --json` with the default profile, the second opinion on, and
the weights of version 0.6.0 (`tintype.safetensors`, SHA-256 `1187032f067c…`;
`commfor-384.safetensors`, `b89f36275f3b…`). A photo that fails in any copy is
left out of all five, and counted.

## What is reported

1. Real photos flagged and AI images found in each copy, with 95% Wilson
   intervals.
2. HEIC 80 minus the original, and HEIC 80 minus JPEG 90, for both, with 95%
   intervals from 10,000 paired resamples of the photos.
3. The same without the JPEG-quality rule. The rule lowers the cutoff for
   JPEG files of quality 95 or less, and never applies to HEIC.
4. For description only: HEIC 60 and 90; real photos with a shorter side of
   at least 2,000 pixels, which are closest to phone photos; and originals
   stored as PNG, which have not been through a JPEG.

HEIC is said to be **clearly worse** if the interval of HEIC 80 minus the
original lies wholly above zero for real photos flagged, or wholly below zero
for AI images found.

## Not covered

No photo straight from an iPhone is scored. These are web and dataset photos
saved again as HEIC on a Mac, with Apple's encoder.
