# Protocol: TPB v3, collecting the images

**Registered by the commit that adds this file.** At that commit no v3
image had been downloaded or generated, and no file had been scored.

- **What this registers:** what v3 is made of, what counts as a source,
  how files are labelled, processed, grouped and split, and the checks each
  stage must pass.
- **What it does not register:** scoring. No detector scores a v3 file
  until an addendum fixes the detectors, metrics and bars, and the user
  approves it.
- **This stage** ends with [SOURCING.md](SOURCING.md) and the pilot in
  [PILOT.md](PILOT.md). Collecting the rest needs a new yes.

**Known before registration:**
- TPB v2's committed documents, manifest and draw A result;
- OpenRouter's public model list and prices;
- figshare's file list for CSAFE (names, sizes, checksums);
- Hugging Face model metadata (revision, licence, gating);
- some dataset cards and provider terms, whose reading for SOURCING.md had
  begun.

## Why v3

- **v1 is old.** Only 8% of the AI images in its `open` split come from
  2025–26 generators.
- **File format gave the label away in v2.** In draw A, format alone
  separated real from AI in all 46 sets. Under format control, Tintype's
  recall fell from 86% to 68%
  ([result](../v2/read-a/RESULT.md)).
- **Neither version looks like what people check.** v3 adds screenshots,
  reposts, memes, listings and edited pictures.

## Composition

These are targets. SOURCING.md tests whether each can be met. A cell that
cannot be met with sources that pass the rules below is frozen smaller, and
the shortfall is reported. It is never filled with files that fail a rule.

| Cohort | AI | Real | Target | In v3.0 |
|---|---|---|---|---|
| Generator grid | 24,000 | – | 24,000 | 21,000 |
| Real grid | – | 26,000 | 26,000 | 26,000 |
| User-mix | 12,000 | 18,000 | 30,000 | 30,000 |
| Journeys: 4,000 grid parents × 5 | 10,000 | 10,000 | 20,000 | 20,000 |
| **Total** | **46,000** | **54,000** | **100,000** | **97,000** |

**v3.0 is frozen at 97,000 files.** A version never changes once frozen
([README](../README.md#versions)), so the 3,000 images kept for future
generators cannot be part of it. They go into v3.1 and later.

### Generator grid (24,000)

- **600 each (9,600):** GPT Image 2.6, GPT Image 2.5, GPT Image 2,
  Nano Banana 3, Nano Banana 2.1, Nano Banana 2/Pro, Midjourney V8/V9 (by
  hand only, no automation), Grok Imagine 2.0, MAI-Image-2.7, Muse Image 2,
  Seedream 5.5, FLUX 3.1, FLUX 3 Klein, Qwen-Image-2.1, SDXL fine-tunes,
  FLUX.1/FLUX.2 dev.
- **400 each (4,800):** Kling Image 4.0, Hunyuan Image 3.x, Recraft V4.1,
  Reve 2.1, Canva, Adobe Firefly, Ideogram, Krea 2, MiniMax H3,
  Z-Image-Turbo, GPT Image 1.x/DALL-E 3, Imagen 3/4.
- **Other (9,600):** AI edits 3,600; face swaps 1,200; legacy GANs and
  early diffusion 1,800; reserve 3,000 (v3.1 and later).
- **Prompts:** 60% are captions of real-grid photos, 40% are written the
  way users write.

SOURCING.md checks this list against what is on offer. A change to it is a
dated amendment here.

### Real grid (26,000)

| Type | Count |
|---|---|
| Phone originals, 2022 or later, several brands | 6,000 |
| Screenshots containing real photos | 3,000 |
| Phone photos with heavy default processing (night, zoom, portrait) | 2,500 |
| News and events | 2,500 |
| DSLR or mirrorless with RAW originals | 2,000 |
| Human digital art and illustration | 2,000 |
| Memes and text overlays | 1,500 |
| Products, listings and property | 1,500 |
| Heavily edited by people, no generative tools | 1,500 |
| Scans, prints and documents (no real personal documents) | 1,300 |
| Posters, graphics and logos | 1,200 |
| Real images that other detectors wrongly flag | 1,000 |

### User-mix (30,000; each row 40% AI, 60% real)

| Content | Share | AI | Real |
|---|---|---|---|
| People and portraits | 22% | 2,640 | 3,960 |
| News, events and politics | 15% | 1,800 | 2,700 |
| Screenshots of posts or chats | 12% | 1,440 | 2,160 |
| Memes, posters and infographics | 10% | 1,200 | 1,800 |
| Products, listings and damage claims | 10% | 1,200 | 1,800 |
| Art, illustration and 3D | 10% | 1,200 | 1,800 |
| Partly edited images | 10% | 1,200 | 1,800 |
| Animals, nature, food and viral curiosities | 8% | 960 | 1,440 |
| Documents and receipts (synthetic only) | 3% | 360 | 540 |

These shares are judgement calls: Tintype keeps no record of what people
upload.

### Journeys (20,000)

- 4,000 parents × 5 journeys, from 2,000 AI and 2,000 real parents.
- **400 parents go through real platforms**, in a later stage that needs
  its own approval. **3,600 are simulated.**
- Parents come from the grids' unedited files.
- A journey copy keeps its parent's label and group.

### File conditions (80,000 unique images, 77,000 of them in v3.0)

The same mix applies to both classes.

| Condition | Share |
|---|---|
| Social re-encode | 40% |
| Stripped original | 20% |
| Screenshot | 15% |
| WebP | 10% |
| Crop or resize, then JPEG | 10% |
| Photo of a screen or print | 3% |
| HEIC/AVIF | 2% |

**"Stripped original" follows the equal-processing rule below.** Removing
only the metadata would leave AI files as PNG and photos as JPEG, which is
what gave v2's labels away. A stripped original is therefore one resize and
one high-quality encode, the same for both classes (PILOT.md's *clean*
version). The untouched originals are kept, but they are not the scored
files.

## Labels

A file enters v3 only with a label basis from this table, recorded per
file.

| Class | Accepted basis |
|---|---|
| AI | We generated it, with the request logged |
| AI | The dataset's authors generated it and name the model |
| AI | The generator's own signed metadata or generation log names it |
| Real | The source's authors or institution captured it and say so |
| Real | A dated archive published it before 1 July 2022 |
| Real | A camera original whose RAW file or intact capture data comes with it |
| Human-made (art, memes, graphics) | A dated archive published it before 1 July 2022, or a museum or publisher record names the maker |

**Not accepted:** hashtags, a poster's claim, a file's look, or any
detector's verdict.

## Sources

**Ruled out:**
1. **Everything v2's [SCOPE.md](../v2/SCOPE.md) rules out**, by its table
   or its rules: sources that Tintype or a compared detector trained,
   calibrated or was scored on, reserved sets, and terms that bar this use.
   That includes Wikimedia Commons, the playbook's default photo pool:
   GPTTrace trained on it.
2. **The data on AGENTS.md's blind list.** It is never opened or listed.
   Where overlap matters, its builder code is read instead.
3. **TPB v2 draw B.** It is never listed, built or reassigned.
4. **Social media scraping, and any source behind terms or an account the
   user has not accepted personally.**

**TPB v2 draw A** is spent. It may fill part of v3's **open** split only,
if SOURCING.md finds that its files pass the other rules.

**Named sources only.** SOURCING.md names the archive, its revision or DOI,
its licence and its access route. A description such as "pre-2022 archive"
is not a source.

**Providers' terms** are recorded per generator before it is used. A
provider that bars testing a detector on its outputs is left out. Files
whose redistribution is barred are published as a recipe and a hash.

## Use

- **Nothing collected for v3 is ever used for training, calibration,
  threshold fitting, checkpoint choice or prompt tuning**, in any split.
- **No real personal documents.** Documents and receipts are synthetic in
  both classes: the real-class ones are rendered by ordinary software from
  invented details.

## Files

- **Media** goes under `/Volumes/veracity-data/data/tpb-v3/`. Media is
  never committed. If that volume is unavailable, nothing is fetched or
  generated. Any other location needs a dated amendment and the user's yes.
  - **Amendment, 2026-12-23: the pilot only.** The user approved keeping the
    pilot's files on the GPU machine's data drive, in `A:\tpb-v3\pilot\`, a
    folder used for nothing else. No v3 image had been downloaded or
    generated when this was written. Later stages still use the data volume
    unless they are amended too.
- **Originals** are kept exactly as delivered, in `src/` (archives) and
  `orig/` (files). Processed copies go into `versions/`, separately.
- **Keys** are never printed, logged or committed.

## Equal processing

Encoding must not reveal the label, and neither must the processing that
hides the encoding. If only the photos were resized, that would leave a
trace that no file-header check can see.

1. **Same operations, same order, both classes.** Every scored file is made
   from its delivered original by **one resize**, to a target smaller than
   both originals, then **one encode**.
2. **Matched pairs** (a photo and its AI twin) share one target size, one
   crop shape and one set of encoder settings.
3. **Unpaired files** fill slots. A slot fixes the target size, shape and
   encoder settings, and each cell's slots are the same for both classes. A
   file may fill a slot only if its original is larger than the target.
4. **Cropping** to the target shape happens inside the resize, as its
   source box. It is not a second operation.
5. **Before the resize**, both classes are decoded, turned upright by their
   EXIF orientation, and converted to sRGB if they carry a colour profile.
6. **After it**, the encoder writes no metadata.

**What remains:** a 12-megapixel photo is shrunk more than a 1-megapixel AI
image. The operation is the same and the factor is not, so a difference in
fine detail may remain that these checks do not measure. Results must say
so.

## Groups

A **group** is every file connected by any of these:
- a photo, its AI twins and all their processed copies;
- a shared prompt;
- a shared photographer;
- a shared LoRA;
- near-duplicates: a 64-bit DCT perceptual hash (`phash` in
  [build_tpb_v2.py](../../../scripts/benchmark/build_tpb_v2.py)) that
  differs by 6 bits or fewer.

Links chain: if A is linked to B and B to C, all three are one group. The
`group_id` is the alphabetically first original id in the group, fixed
before the split is computed. A file added later that would join two groups
in different splits is dropped.

## Splits

`u = int(sha256("tpb-v3-split:" + group_id).hexdigest()[:8], 16) / 2**32`

| Split | Rule | Expected share |
|---|---|---|
| open | `u < 0.2` | 20% |
| blind-A | `0.2 <= u < 0.7` | 50% |
| blind-B | otherwise | 30% |

- **Pilot groups always go to open**, whatever their hash.
- **Draw A files** may only be in open, whatever their hash.
- **blind-B goes to an outside custodian**, who is not chosen yet.
- **When v3.0 is frozen**, both blind splits are added to AGENTS.md's blind
  list.

## The headline and the edit track

**AI-edited pictures are a separate track and never count in the headline
number.** The track holds:
- the grid's AI edits (3,600) and face swaps (1,200);
- the user-mix row "partly edited images", AI (1,200) and real (1,800). The
  real half is edited without generative tools and is the track's control.

| v3.0 | AI | Real | Files |
|---|---|---|---|
| Unique files outside the edit track | 27,000 | 42,200 | 69,200 |
| Journey copies | 10,000 | 10,000 | 20,000 |
| Edit track | 6,000 | 1,800 | 7,800 |
| **Total** | **43,000** | **54,000** | **97,000** |

## Overlap checks

Before a file is accepted, v2's rules 1 to 5
([v2 PROTOCOL.md](../v2/PROTOCOL.md), "Unused files") are applied against
every training and evaluation manifest that may be read: path, CRC-32 and
size, SHA-256, exact training duplicate, and perceptual near-duplicate.

## Checks on every cohort

The pilot's gates (PILOT.md) are the starting point. Each later stage
registers its own gates before it collects anything, and says what it
changed and why. **A gate that fails is reported.** Neither the gate nor
the prompts are adjusted and rerun.

## Differences from the new generator playbook

The [playbook](../../NEW_GENERATOR_PLAYBOOK.md) applies except here, where
this protocol wins:

| Playbook | v3 |
|---|---|
| Real pool: Wikimedia Commons | Ruled out; the pilot uses CSAFE's iPhone 12 archive |
| Generation through Bifrost | OpenRouter, or local open weights |
| A training portion and a blind set | No training portion; open, blind-A and blind-B |
| 20% blind, salted per generator | The split rule above, with one salt |
| Pilot of 50 per generator | 4, then 100 |
| Blind manifest under `docs/generators/<slug>/` | Manifests under `docs/benchmark/v3/` |
| Steps 1 and 4: score a probe, retrain, gate | Not part of this work |

## Not settled here

An addendum must settle each of these before the step that depends on it:

1. **Whether journey copies count in the headline**, or are reported only
   against their parents. Before any scoring.
2. **How "real images that other detectors wrongly flag" are chosen.**
   Picking them needs detector runs, which are not approved. Images picked
   for being hard would also distort a pooled false-positive rate. Before
   that cell is collected.
3. **The outside custodian for blind-B.** Before v3.0 is frozen.
4. **Detectors, metrics and bars.** Before any scoring.
