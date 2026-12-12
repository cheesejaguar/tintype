# Protocol: training the video default on self-generated image-to-video clips (Wan2.2-TI2V-5B)

Registered 2026-11-26, after the pilot
([PILOT-I2V-SELFGEN.md](PILOT-I2V-SELFGEN.md), 65a833d7) and before:
- any photo for this run was downloaded;
- any blind assignment was computed;
- any clip at a new setting was generated;
- anything was trained or scored.

The main session approved the run (pilot in the middle band). It follows
the steps of `docs/NEW_GENERATOR_PLAYBOOK.md` (2076b9c0). Nothing below
is a result.

## Why

Image-to-video recall is the largest video gap:
- Tintype finds 11 to 34% of ViF-Bench's image-to-video generators;
- Skyra-RL finds 53 to 98% of them ([RESULT-VIF-SKYRA.md](RESULT-VIF-SKYRA.md)).

The arm's only image-to-video training clips are ViF-CoT-4K's, about
1,500. Shipped v0.4.0 flags 55.0% (42.5 to 66.9) of the 60 Wan2.2-TI2V-5B
pilot clips, so 45% of this generator's clips still pass.

## Sources and licences

| Part | Source | Terms | Use |
|---|---|---|---|
| Generator | `Wan-AI/Wan2.2-TI2V-5B-Diffusers` | Apache-2.0 (checked through the Hugging Face API) | train and blind clips |
| First frames | Wikimedia Commons Quality images, the `wikimedia-qi` pool of the Imagen 3 run (`pool.jsonl`, 3,059 rows) | CC0, public domain, CC BY or CC BY-SA, recorded per file | **train-split rows only** |
| Real videos | `zengxianyu/open-sora-pexels-subset` | Apache-2.0 tag (Pexels stock clips); already in the shipped training data (shards 0 to 8) | shards not used before |

No new dataset, account or terms acceptance is needed.
- Generated clips are used for training and are not redistributed. The
  recipe (page ids, seeds, settings) is shipped instead.
- The Wikimedia photos keep their author and licence per file.

## First frames and the blind split

**Pool rows.** Only the pool rows with `split == "train"` and no
`excluded` reason are used: 2,367 photos.
- The pool's 642 blind rows (Imagen 3's blind set) are never downloaded,
  generated from, or read.
- The 60 pilot photos are not in this pool. The pilot clips are read, so
  they may join training (below) but never the blind set.

**Download.** Each photo is downloaded through Wikimedia's 2,048 px
rendition to the 5090's `X:\tintype-i2v\wiki\`. The share has about
2.6 GB free, so nothing large goes there. SHA-256 and a 64-bit dHash
are recorded per file.

**Overlap.** Every downloaded photo and every generated clip is checked by
SHA-256 against every training and evaluation manifest this session may
read. For blind sets it may not read, the check is by their builder code:
none draws from Wikimedia Commons, or from Pexels shards 9 and up. Hits
are dropped and counted.

**Video blind assignment**, by source photo. A photo is video-blind if:

    int(sha256("i2v-wan-blind-v1:" + pageid)[:8], 16) / 2**32 < 0.2

Before any clip is generated, near-duplicates are grouped: same artist
with dates within one day, or dHash Hamming distance at most 6. A group
is blind only if every member is blind-assigned; otherwise the whole
group goes to training.

The blind manifest (`blind-photos.frozen.tsv.gz`: page id, SHA-256)
is committed before the first clip is generated. Blind clips and their
scores are never used for:
- training;
- calibration or cutoffs;
- early-exit schedules;
- checkpoint selection;
- prompt or setting choices.

**Sizes.**
- Training: 1,000 train-assigned photos, in sha256-of-pageid order,
  plus the 60 pilot clips.
- Blind: 300 blind-assigned photos, in the same order.
- If fewer photos are available, all of them are used.

## Generation

The pilot settings are kept:
- 704x1280 or 1280x704 by the photo's orientation;
- first frame Lanczos-resized to that size;
- 121 frames at 24 fps;
- guidance 5.0, seed = row index;
- the same generic prompt;
- H.264 at crf 18, yuv420p.

Generation runs on the 5090 after face3j (FACE-JPEG.md) has finished.
Output goes to `X:\tintype-i2v\clips-train\` and `clips-blind\`.

**Steps: the speed parity pilot.** At 40 steps a clip takes about 580 s,
so 1,300 clips would take about 8.7 days. A parity pilot comes first:
- **Clips:** 60 at 20 steps from the first 60 train-assigned photos.
  These later count toward the 1,000 training clips.
- **Rule, fixed now.** 20 steps is used for the whole run only if all of
  the following hold:
  1. Shipped v0.4.0 (`tintype batch --json`, as for the pilot) flags a
     share of the 60 that lies within the 40-step pilot's Wilson
     interval, 42.5 to 66.9%.
  2. Every clip has 121 frames at 24 fps and the pilot's resolution.
  3. In a contact sheet of 8 evenly spaced frames from each of 12 clips
     (one in five, in order), the 20-step clips show no artefacts that
     the 40-step pilot clips do not show. That means no frozen or
     near-static motion, no melting faces or objects, and no added
     blur, set beside the first 12 pilot clips. The finding is written
     down before the flag share is read.
- Otherwise the whole run uses 40 steps, and the 20-step clips are
  discarded.
- 480p is not tried: it would change the resolution that the parity
  rule compares.

**Real videos.** These are Pexels clips from shards not used before:
- **Training:** shards 9 to 13 of `open-sora-pexels-subset`, the first
  1,060 clips in tar order.
- **Blind:** shards 40 and 41, the first 300 clips.
- Frames are taken exactly as for the generated clips.

Content does not match across classes: photo-derived scenes against
stock footage. This is a known limit, set out under Limits.

## Training (5090, after generation)

**V-S-I2V.** The recipe of [PROTOCOL.md](PROTOCOL.md) arm V-S, with
`train_vit.py` and the same settings:
- it continues the shipped v0.4.0 video frame network;
- it trains on all of the shipped video training stores, plus two new
  stores: `wani2v` (label 1, the 1,060 training clips) and `pexelsd`
  (label 0, 1,060 clips);
- 4 frames per clip at 1/8, 3/8, 5/8 and 7/8 of the duration;
- frames are stored with the short side at most 320, and all frames of a
  clip stay in one store.

One run, seed 1. The cutoff is set by the rule the shipped video default
uses (`finalize-video`), on its own calibration clips.

## Gates, read once and in order

1. **Guard bars** (PROTOCOL.md, unchanged), on development sets that have
   been read before:
   - GenVideo average AP at least 0.9197;
   - GenVideo authentic flagged at most 157 of 10,000;
   - Sora found at least 42 of 56;
   - ComGenVid found at least 267 of 298, with 0 of 296 authentic
     flagged.

   If any bar fails, the run stops here and that is the result.
2. **Wan blind set**, read once (300 generated, 300 Pexels blind):
   - Wan recall is at least 15 points above the shipped v0.4.0 default
     on the same clips;
   - Pexels blind real flagged is at most 0.5 point above the shipped
     default's.

   The wording uses "real flagged" and recall at each system's own
   cutoff.
3. **Regression and comparison** (step 4 of the playbook):
   - ViF-Bench, all 19 generators. This is a fourth read, so it is not
     blind, and it is reported as such. ViF-Bench's Wan 2.2 I2V A14B row
     is "related generator".
   - Also reported: image-to-video recall per generator, authentic
     flagged of 165, accuracy and F1.
   - The Skyra-RL comparison as registered in PROTOCOL-VIF-SKYRA.md: a
     paired bootstrap with 2,000 draws, and both intervals on one side of
     zero to call it separated.
   - The Video Reality Test real clips and DF26 as in their protocols, if
     they can be run. Not running one is reported, not hidden.
4. **Speed:** the same network, so unchanged by construction. It is
   timed with `tintype batch` on the 60 pilot clips.

**Passing** means gates 1 and 2 hold, and ViF-Bench authentic flagged is
at most 2 above the shipped default's. A passing arm goes to the main
session as a candidate; nothing ships from this file.

## Limits

- One open generator and one generic prompt. Commercial image-to-video
  generators (Kling, Veo, Sora, Seedance, Hailuo) are not covered.
- Content is not matched: photos against Pexels stock video.
- One seed, one run.
- The pilot clips were read before training.
- Wan2.2-TI2V-5B shares a family with ViF-Bench's and DF26's Wan 2.2
  rows, so gains there are partly "seen family".

## Frozen split (2026-11-26, before any clip of this run was generated)

All 2,367 train-row photos were fetched to `X:\tintype-i2v\wiki\`. None
failed; one request was rate-limited and succeeded on retry.

**Overlap:** none of the 2,367 is in TPB v1, blind or open, by SHA-256.
The photo training stores' manifests carry no SHA-256 column, so
against them the check is by source: none draws from Wikimedia Commons.
The same holds for the video test sets.

**Split:**
- 454 photos are blind-assigned.
- Grouping leaves 906 groups.
- It moves 322 blind-assigned photos into training: many photographers
  upload a series on one day.
- That leaves **132 blind photos** and 2,235 training photos.

The registered rule ("if fewer photos are available, all of them are
used") applies, so the blind set is **132 clips**, not 300. It is not
re-drawn.

Files in `i2v-wan/`:
- `blind-photos.frozen.tsv.gz`: the blind manifest;
- `train-photos.tsv`: training photos in generation order;
- `freeze.txt`;
- the scripts.

The Pexels blind real set stays at 300 clips.

## Amendment (2026-11-26, after the freeze and before any blind clip is generated)

The main session pointed out that "Blind: 300 blind-assigned photos" and
the frozen count of 132 do not match. That needs a stated resolution.
What had been seen when this was written:
- the counts in `freeze.txt`;
- nothing else. The 20-step parity pilot had started on training rows
  0–59 only; none of its clips was scored or looked at.

**Resolution: two clips per blind photo, 264 blind clips.**
- Each of the 132 blind photos gets two clips, with seeds `row` and
  `row + 10000` and all other settings as for training.
- No training photo moves into the blind set.

**Wan blind bar, restated:**
- recall on the 264 clips at least 15 points above the shipped v0.4.0
  default's on the same clips;
- the 95% interval of the recall difference is reported. It comes from a
  paired bootstrap clustered by source photo: 2,000 resamples of the
  132 photos, both clips of a photo resampled together.

**Real bar, unchanged:** Pexels blind real flagged at most 0.5 point
above the shipped default's, on 300 clips.

**Power:** 132 independent photos make the interval wider than 300 photos
would. If the two clips of a photo behave alike, the difference has a
standard error of roughly 3 to 4 points. So a +15-point point estimate
is clearly separated from zero, and one near the bar is not separated
from +10.

Generation cost: 264 blind clips instead of 300 at the chosen step
count.

## Amendment 2 (2026-11-26): a codec-augmented second arm, registered before any blind clip, training or arm score

What had been seen when this was written:
- the counts in the freeze;
- DIAGNOSTIC-VIDEO-CODEC (51cc16fd, 2ebc73f3). Shipped v0.4.0 loses most
  of its recall on the development set's messenger copies, and H.264
  compression is the cause.

No clip of this run had been scored. Arm V-S-I2V is unchanged.

**Arm V-S-I2V-C.** As V-S-I2V, plus a codec copy of every training clip
whose source video is on the 5090:
- **Re-encode:** libx264, crf drawn uniformly from 28 to 38; long side
  drawn uniformly from 480 to 1,280 px (never upscaled), Lanczos;
  yuv420p; no audio.
  - Draws are seeded by `sha256("vcodec-v1:" + clip path)`.
  - These settings come from the diagnostic's ladder. They are not tuned
    on any set.
- **Frames:** the same 4 frames per clip, at the same positions and with
  the same storage as the original.
- **Same split:** a clip's copy goes on the same side of every split as
  the original.
- **Label:** the copy has the clip's label.
- **Coverage:** a store whose source clips are not on the 5090 (only
  frames kept) gets no copies. The count of clips with and without copies
  is reported per store.
- **Weight:** all codec-copy frames together are about 30% of each
  class's draws, checked before training. The rest is unchanged.

Its cutoff is set the same way as V-S-I2V's (`finalize-video` rule, on
its calibration clips).

**Compressed blind sets, fixed now and never read before:**
- the 264 Wan blind clips;
- the 300 Pexels blind real clips;
- each re-encoded once as the diagnostic's `s848_crf30` (long side 848,
  libx264 crf 30), and once as `full_crf30` (native size, crf 30).

**Gates for V-S-I2V-C, read once, in order:**
1. The guard bars, as for V-S-I2V.
2. The Wan blind bar and the real bar on the original blind clips, as
   for V-S-I2V.
3. **Compression bar:**
   - on `s848_crf30` Wan blind, recall at least 15 points above shipped
     v0.4.0's on the same clips, with the photo-clustered bootstrap;
   - on `s848_crf30` Pexels blind, real flagged at most 0.5 point above
     shipped v0.4.0's.
   - `full_crf30` is reported beside it, with no bar.

**Also reported, both arms, descriptive only:** the WasItAI messenger
copies and the diagnostic ladder. These are read, so they are
development data only.

**Choice between arms, fixed now:**
- If both pass their gates, V-S-I2V-C goes forward when its compressed
  Wan recall is higher and its original Wan blind recall is within 2
  points of V-S-I2V's.
- Otherwise the arm with the higher original Wan blind recall goes
  forward.
- Either goes to the main session; nothing ships from this file.

**Speed:** the same network, so unchanged by construction.

**Cost:** the re-encodes and frame extraction run on CPU on the 5090
alongside generation, at low priority. They need about one extra
training epoch's worth of frames.

## Amendment 3 (2026-11-26, after the parity pilot, before any blind clip or Pexels clip existed)

The parity pilot passed all three checks
([i2v-wan/parity20/FINDING.md](i2v-wan/parity20/FINDING.md)), so the
rule allows 20 steps. But 20 steps took a median of 640 s per clip,
against 579 s at 40 steps. The step count does not set the cost on the
5090, and 20 steps would save nothing.

**Change:**
- Every remaining clip uses **40 steps**, which is the pilot's setting and
  its quality at the same cost. That covers training rows 60 to 999 and
  all 264 blind clips.
- The 60 clips at 20 steps stay in the training portion, as the passed
  rule allows.
- Nothing else changes.

**Order:**
1. The 264 blind clips: 132 photos × seed offsets 0 and 10000.
2. Then training rows 60 to 999.

The blind clips come first so the measurement is ready whatever happens
to the schedule. At about 580 s per clip, that is about 43 hours for the
blind clips and about 6 days for the training clips.

## Amendment 4 (2026-12-05, after all clips were generated, before any training, frame extraction or score of this run)

What had been seen when this was written:
- the clip counts: 1,000 training clips; 264 blind clips, counted only;
- arm V's development result ([RESULT.md](RESULT.md), 2026-11-23). It
  was known before this protocol was registered;
- nothing of this run: no frame of a new clip extracted, nothing
  trained, nothing scored. No Pexels clip for this run downloaded.

**The problem.** Gate 1 copies PROTOCOL.md's four development bars
"unchanged". Those were *improvement* bars for arm V:
- GenVideo average AP: shipped plus 0.03;
- Sora: 42 of 56, against the shipped 36;
- ComGenVid: 267 of 298.

They are not guards. The shipped video weights do not meet them under
the arm rule: 0.8910 AP, 56 authentic flagged, Sora 26 of 56, ComGenVid
212 of 298 (RESULT.md, "Shipped weights, same rule"). The shipped binary
does not meet them either: 0.8897 AP and Sora 36 of 56. Arm V-S added
about 17,000 clips from five sources and still missed bars 1, 3 and 4.

As written, this run would have to beat arm V-S on GenVideo and Sora
with 2,120 clips of one image-to-video generator. If it failed, it
would stop before the Wan blind read, which is the measurement this
protocol exists for. So the outcome would be close to fixed before
training.

**Change: gate 1 becomes a no-regression guard.** It is measured
against the shipped video weights under the same arm rule: one view,
mean logit of 16 evenly spaced frames, and a cutoff that exactly
floor(0.5%) of the 950 calibration authentic clips exceed. Both arms
must hold all of these:
1. GenVideo average AP at least **0.8860**: the shipped weights' 0.8910
   minus 0.005;
2. GenVideo authentic flagged at most **157** of 10,000 (unchanged);
3. GenVideo Sora found at least **26** of 56 (shipped weights: 26);
4. ComGenVid part of batch 4: at least **212** of 298 generated found
   (shipped weights: 212), and **0** of 296 authentic flagged.

If any fails, that arm stops at gate 1, as before.

**Original bars still reported.** The four bars as first registered
(0.9197, 157, 42, 267 and 0) are still computed and reported for each
arm, labelled "as first registered". They no longer stop the run.

**Scoring path for the arms.** The arm rule above is used, the same
rule PROTOCOL.md defines and `finalize-video`'s cutoff rule. Gate 2's
comparison is unchanged: each arm at its own arm-rule cutoff, against
shipped v0.4.0's default decision (`tintype batch --json`) on the same
clips.

**Pexels shards.** "Shards 9 to 13" and "shards 40 and 41" mean the
same tar series that `pexelsc` used for its shards 5 to 8. The series is
read from `pexelsc`'s own record before any download; if no record
exists, it is `5000_0`.

Nothing else changes.

## Amendment 5 (2026-12-05, before any Pexels clip for this run was downloaded, and before any frame, training or score)

What had been seen: the 5090 inventory only. Nothing of this run had
been extracted, trained or scored. The facts this amendment rests on:
- **`pexelsc` used series `5000_0`.** Its shards 5–8 hold 71, 76, 75 and
  68 clips, about 72 per shard of 1 GB.
- **Shards 9–13 are too small.** "The first 1,060 clips of shards 9 to
  13" cannot exist: those five shards hold about 360 clips. Shards 40–41
  hold about 145, not 300.
- **The shipped stores keep frames only.** None of the 17 shipped video
  stores has its source clips on the 5090, so amendment 2's coverage rule
  gives them no codec copies. Only `wani2v` and `pexelsd` get them.

**Pexels, restated.** The counts are kept and the shard ranges are
extended in order:
- **Training:** series `5000_0`, shards 9, 10, 11 and so on, in shard
  order and then tar order. Take the first 1,060 `.mp4` clips. Never go
  past shard 39.
- **Blind:** shards 40, 41 and so on, in the same order. Take the first
  300 `.mp4` clips.
- **Overlap:** a clip whose file name appears in `pexels`, `pexelsb` or
  `pexelsc` is dropped and replaced by the next one. So is a clip whose
  SHA-256 matches a `pexelsc` source. Drops are counted.

**Codec draws, exactly.** Each training clip of `wani2v` and `pexelsd`
gets one copy:
- **Seed:** `h = sha256("vcodec-v1:" + p)` as hex, where `p` is the clip's
  store-relative path, for example `wani2v/0000_<pageid>.mp4`.
- **crf:** `28 + int(h[0:8], 16) % 11`, so 28–38.
- **Long side:** `480 + int(h[8:16], 16) % 801`, so 480–1,280 px, capped at
  the source's own long side (never upscaled).
- **Encode:** Lanczos, even dimensions, libx264, yuv420p, no audio.

**Codec weight, exactly.** Training is one pass over the manifest, so a
class's draws follow its row count.
- **Rule:** the codec-copy frame rows of each class are repeated r times,
  with `r = round(0.3 * N / (0.7 * C))`. N is that class's other frame
  rows and C its codec-copy frame rows.
- **Reporting:** the achieved codec share per class is reported before
  training. It must be 0.30 ± 0.02.
- **Effect:** the copies are drawn about r times each. That is a known
  consequence of the registered 30% with only about 1,060 sources per
  class.

**Compressed blind sets.** These are built with ffmpeg only, exactly as
`vcodec/run_vcodec.sh` makes them:
- `s848_crf30`: long side 848, Lanczos, libx264 crf 30.
- `full_crf30`: native size, even dimensions, libx264 crf 30.

Both are yuv420p with no audio.

Nothing else changes.
