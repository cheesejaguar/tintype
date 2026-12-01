# blind-3 result (2026-11-29, read once under PROTOCOL.md)

**All three bars fail.** A25 is not shipped. The precision claim against
GPTTrace is not established on a third blind draw.

## The sets

**blind-3** ([blind3-build.txt](blind3-build.txt)):
- 41,702 files from 19 of TPB v1's sets: 23,720 generated, 17,982 real.
- No file overlaps the open split, blind-1 or blind-2 by path, CRC and
  size, or SHA-256.
- So-Fake-OOD shards: 00013, 00014, 00016, 00032, 00034 and 00035.
- **Dropped,** with fewer than 100 unused files in a class:
  - aigibench: dalle-3, flux1-dev, midjourney (no unused fakes left),
    progan;
  - classic: biggan, cyclegan, deepfake, stargan.

**FS-3** ([fs3-build.txt](fs3-build.txt)):
- 3,360 FaceForensics++ test face crops: 560 originals and 560 each of
  five manipulations.
- None is dropped as an earlier-evaluation or training duplicate.
- **Not fully independent of A25's selection:** 139 of its 140 source
  videos also appear in classic-deepfake's rows. A25's selection used
  open classic-deepfake recall as a floor. FS-3 is different frames and
  crops of mostly the same videos.

## How it was scored

- Each detector ran once on 2026-11-29:
  - v0.5.0: 02:23–02:29;
  - v0.6.0: 02:29–02:35;
  - GPTTrace: 02:35–03:44;
  - A25: 03:45–03:51, with the same research binary as RETRAIN-7's gates.
- **Unscored:** GPTTrace could not decode 3 So-Fake JPEGs (estimated
  decode memory over the research build's 512 MB limit). They are
  dropped from every comparison, as registered. Every other detector
  scored every file.
- **Two runner failures before any metric, fixed and disclosed:**
  1. The build step ran `build_blind3.py` with the system Python, which
     has no pyarrow. It stopped at the first So-Fake shard. It was moved
     to the shared env's Python, as blind-2 used, and resumed from its
     checkpoint (99817d25).
  2. GPTTrace's `batch` exits non-zero when a file in a chunk fails, and
     `set -e` stopped the runner after GPTTrace had written all 45,062
     rows. The runner now accepts xargs's exit 123 and an A25 non-zero
     exit. It was resumed, and only A25 ran. Nothing was scored twice.
- Full output is in [read.txt](read.txt) and [read.json](read.json).
  Scores are in [scores/](scores/).

## blind-3, pooled (41,699 files)

| Detector | Precision | Recall | Real flagged | Recall at 1% FPR |
|---|---|---|---|---|
| Tintype v0.5.0, default | 98.97 | 93.97 | 1.29% | 92.39 |
| Tintype v0.5.0 at t* (0.897199) | 99.27 | 91.16 | 0.88% | 92.39 |
| Tintype v0.6.0, default | 98.95 | 94.03 | 1.31% | 92.15 |
| GPTTrace flag-pec-v3 | 99.28 | 73.12 | 0.70% | 77.69 |
| land26 RETRAIN-7 A25 at 0.976620 | 99.05 | 94.08 | 1.19% | 92.15 |

## Bars

| Bar | Comparison | Precision [95%] | Recall [95%] | Result |
|---|---|---|---|---|
| A. A25's gate on blind-3 | A25 − v0.5.0 | +0.08 [+0.01, +0.16] | +0.11 [−0.08, +0.30] | **fail**: aigibench-imagen3 recall −2.44 [−4.44, −0.44] |
| B. A25's face-swap gate | A25 − v0.5.0 on FS-3 | +0.82 [−0.27, +2.01] | −1.36 [−2.00, −0.71] | **fail**: ffpp-Deepfakes recall −2.32 [−3.93, −0.89] |
| C. The precision claim | v0.5.0 at t* − GPTTrace | −0.01 [−0.17, +0.15] | +18.03 [+17.37, +18.68] | **fail**: precision level |

**Reported, no bar:**

| Comparison | Precision [95%] | Recall [95%] | Real flagged [95%] |
|---|---|---|---|
| v0.6.0 − GPTTrace | −0.33 [−0.50, −0.15] | +20.91 [+20.29, +21.53] | +0.62 [+0.41, +0.81] |
| A25 − GPTTrace | −0.23 [−0.39, −0.06] | +20.96 [+20.34, +21.59] | +0.50 [+0.30, +0.68] |
| A25 − v0.6.0 | +0.10 [+0.02, +0.17] | +0.05 [−0.13, +0.23] | −0.12 [−0.22, −0.03] |
| v0.6.0 − v0.5.0 | −0.02 [−0.03, −0.00] | +0.06 [+0.03, +0.10] | +0.02 [+0.01, +0.04] |

## A25 per set, against v0.5.0 (recall)

- **Below zero:**
  - aigibench-imagen3 **−2.44** [−4.44, −0.44], the bar's failure;
  - aigibench-stylegan3 −1.33;
  - sofake-ood −1.07;
  - classic-crn −1.06;
  - classic-stylegan −0.44.
- **Gains:**
  - aigibench-ip-adapter +3.89;
  - aigibench-stylegan-xl +3.33;
  - classic-stylegan2 +2.74.
- These are the same sets that moved on blind-2: imagen3 −1.70 there,
  and ip-adapter, stylegan-xl and stylegan2 up.

**FS-3, per manipulation:**
- Deepfakes −2.32, the bar's failure;
- FaceSwap −1.61;
- Face2Face −1.43;
- NeuralTextures −1.07;
- FaceShifter −0.36.

Every detector is weak on FS-3. v0.5.0 finds 15% at 8.2% real flagged,
and GPTTrace finds 0.18%.

## What it says

1. **A25 trades a little recall on a few sets for precision.**
   - Pooled, it is better than both releases on precision and false
     flags, with intervals clear of zero, and level on recall.
   - It loses 2.3–2.4 points on Imagen 3 and on FF++ Deepfakes, the
     bars' 2-point limit. RETRAIN-7's blind-2 gate failed the same way
     (classic-deepfake −2.75).
   - It is not shipped. The freeze recipe has now missed its gate on
     two blind draws: by 0.75 points on blind-2, and by 0.44 and 0.32
     points here.
2. **Against GPTTrace, Tintype finds far more AI images at a similar
   false-flag rate:**
   - at t*: 91.16% against 73.12% recall;
   - at 1% FPR: 92.39% against 77.69%.
   - Precision is level (−0.01). The "better on both" claim fails on its
     third blind read (blind-2: +0.12 [−0.004, +0.25]; v1 blind: +0.19
     [−0.02, +0.41]). The website keeps not claiming it, and t* is not
     re-fitted.
3. **Why precision is level, post hoc and descriptive only (not a
   claim):**
   - **One set drives it.** classic-crn's 1,800 "real" files are
     CNNDetection's renders from the video game GTA V. One was viewed:
     a 512×256 PNG street scene.
   - At t*, Tintype flags 4.83% of them (87 files), and GPTTrace none.
     That is 87 of Tintype's 158 false flags.
   - classic-crn is 10.0% of blind-3's real files, against 5.2% of the
     open split's, where t* was fitted. blind-3 takes up to 3 times each
     set's open count, CRN had enough to fill it, and many other sets
     ran short.
   - **Without classic-crn:** Tintype at t* has precision 99.64, recall
     90.70 and 0.44% real flagged; GPTTrace has 99.27, 77.43 and 0.77%.
   - Of the 17 sets with both classes, Tintype at t* flags fewer or
     equal real files than GPTTrace on 15. The other two are
     classic-crn and classic-gaugan (0.64% against 0.00%).
   - Dropping a set after a read is not allowed. This only says where
     the precision gap lives: computer-generated renders labelled real.
4. **v0.6.0's JPEG rule** gives +0.06 points of recall for +0.02 of
   false flags, as it did on blind-2.

blind-3 has now been read once. Any further read needs its own
registered protocol and counts as a second read.
