# Diagnostic: what in a messenger copy costs the video default its recall

Registered 2026-11-26, before any variant below was made or scored.
**This is a descriptive diagnostic on development data. Nothing is fitted
and there are no bars.**

## Why

[BENCHMARK.md](../../../BENCHMARK.md) reports the Frontier 2026-10 video
set (`vstore/wasitai`, development data, 101 AI clips from twelve
commercial models and 100 real clips).
- On the originals, the old video checkpoint found 0.762 of the AI clips.
- On the messenger copies of the same clips (`videos_social/messenger`)
  it found 0.158, and WaveRep 0.059.

Ordinary platform copies are where video detection is used. No read
separates the two things a messenger does:
- **downscaling:** the long side goes from 1,176–1,280 to 848 px;
- **compression:** from about 15 Mbit/s to 0.2–0.5 Mbit/s.

## Read

Shipped Tintype v0.4.0, `tintype batch --json`, at its own video cutoff.
For each variant below:
- recall on the 101 AI clips;
- real flagged on the 100 real clips;
- the paired mean change in logit, by class, against the originals.

| Variant | Made from | What it isolates |
|---|---|---|
| `orig` | the originals | baseline |
| `messenger` | the dataset's messenger copies | the real platform |
| `s848_crf18` | originals; long side 848 (Lanczos), libx264 crf 18 | downscaling only |
| `full_crf30` | originals; native size, libx264 crf 30 | compression only, moderate |
| `full_crf36` | originals; native size, libx264 crf 36 | compression only, heavy |
| `s848_crf30` | originals; long side 848, libx264 crf 30 | messenger-like |
| `s848_crf36` | originals; long side 848, libx264 crf 36 | heavier than messenger |
| `s480_crf28` | originals; long side 480, libx264 crf 28 | small-screen copy |
| `s848_hevc30` | originals; long side 848, libx265 crf 30 | codec family |
| `s848_vp9_40` | originals; long side 848, libvpx-vp9 crf 40, b:v 0 | codec family |
| `s848_av1_40` | originals; long side 848, libsvtav1 crf 40 | codec family |

All variants use:
- yuv420p, the source frame rate, no audio;
- the `-preset medium` default for x264 and x265, `-row-mt 1` for VP9 and
  preset 8 for SVT-AV1;
- even dimensions.

For each variant the mean video bit rate is reported, so the messenger
copies can be placed on the ladder.

Variants are written to the Mac's scratch space, one variant at a time,
scored, then deleted. Only the scores are kept.

## Use

- If downscaling alone explains most of the drop, the next arm is
  multi-scale video training views.
- If compression does, the next arm is low-bitrate re-encode
  augmentation.

Either way the next arm gets its own protocol. This file only
describes what happens.

## Limits

- 201 clips, one dataset, one messenger.
- The video default early-exits, so some clips are judged on 2 to 8
  frames.
- The set has been read before, for development.

## Result (read once, 2026-11-26)

Run on the Mac with the v0.4.0 binary. Read-out in
`vcodec/vcodec-read.txt`, per-clip rows in `vcodec/*.jsonl.gz`, bit
rates in `vcodec/*.probe.tsv`.

| Variant | Mean kbit/s | Recall (of 101 AI) | Real flagged (of 100) | Mean logit change, AI | Mean logit change, real |
|---|---|---|---|---|---|
| orig | 6,975 | 76.2 | 0 | | |
| **messenger** (the dataset's copies) | 378 | **15.8** | 0 | −2.94 | +0.47 |
| s848_crf18 (downscale only) | 2,524 | 64.4 | 2 | −0.67 | +0.25 |
| full_crf30 (H.264 compression only) | 1,262 | **12.9** | 0 | −3.41 | −0.56 |
| full_crf36 | 616 | 5.9 | 0 | −4.44 | −0.76 |
| s848_crf30 (messenger-like) | 491 | 15.8 | 0 | −3.27 | −0.07 |
| s848_crf36 | 233 | 6.9 | 0 | −4.18 | −0.24 |
| s480_crf28 | 254 | 27.7 | 2 | −2.80 | +0.11 |
| s848_hevc30 | 477 | 39.6 | 2 | −2.03 | +0.31 |
| s848_av1_40 | 655 | 63.4 | 4 | −0.57 | +0.82 |
| s848_vp9_40 | 717 | not scored | | | |

**Findings:**
- **H.264 compression causes almost all of the drop.** Compressing the
  native-size originals to crf 30 (about 1.3 Mbit/s) cuts recall from
  76.2 to 12.9. Downscaling to 848 px at high quality costs 12 points.
  `s848_crf30` reproduces the messenger copies exactly (15.8, 0 real
  flagged).
- **The cost depends on the codec, not just the bit rate.** At a similar
  or lower bit rate, HEVC keeps 39.6 and AV1 keeps 63.4. So the default
  is losing the trace to H.264's blocking and quantisation
  specifically, more than to the loss of detail.
- **Real flags hardly move.** At most 4 of 100 real clips are flagged in
  any variant, and none under the H.264 compression variants. Under
  compression the real clips' logits fall too.
- **Ranking survives better than the cutoff does.** AUROC is 0.950 on
  the originals. Under H.264 it is still 0.905 at full size with crf 30,
  0.870 at 848 px with crf 30, and 0.851 on the messenger copies.
- **A lower cutoff recovers only part of the loss.** This is post hoc,
  on this read set: a cutoff set at the highest real logit in each
  variant, so no real clip is flagged, gives
  - 39.6% recall at full size with crf 30;
  - 31.7% at 848 px with crf 30;
  - 21.8% on the messenger copies;
  - 16.8% at 848 px with crf 36.

  So a bit-rate-aware cutoff would help somewhat. Most of the loss is
  in separation, not calibration. These figures are post hoc and are
  not to be used as a cutoff.
- **The v0.4.0 binary cannot decode VP9.** All 201 VP9 MP4 files
  failed. A spot check of VP9 and VP8 in WebM also failed in this build
  ("no video track"). VP8 support exists in a later local build
  (`ivy-vp8`); VP9 is not covered. This is a coverage gap for
  YouTube-style downloads. It is noted here and not fixed.

**What follows:** the registered branch for compression, a low-bit-rate
re-encode augmentation arm for the video frame network.
- Its training clips are re-encoded with H.264 at crf 28 to 38, with
  random downscales.
- It needs its own protocol and a set not read here for its judge.
- This set's messenger copies and ladder are now read, so they are
  development only.
- The WasItAI image side and its social copies are not touched.
