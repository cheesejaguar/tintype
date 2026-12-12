# Data

Every set is public and is fetched from its original host by a named plan:

```bash
tintype data list            # the plans
tintype data train-images    # run one
tintype data confirm3 --dry-run
```

The plans live in [src/plans.rs](../src/plans.rs); that file is the exact
recipe (repositories, shards, sampling rules). A plan downloads, cuts archives
down to the selection, and writes a `manifest.tsv` per store
(`path  label  generator  dataset`, label 1 = AI-generated). Image bytes are
never re-encoded on the way in.

A manifest may carry five more columns after those four, which say how its
items are related:

| Column | Name | Meaning |
|---|---|---|
| 5 | `parent_id` | The item a file was derived from. An original carries its own id and every processed copy carries the original's |
| 6 | `scene_id` | The prompt or scene that sibling items share |
| 7 | `source_id` | The collection, camera or platform it came from |
| 8 | `generator_family` | The family of its generator |
| 9 | `transform` | The processing applied to it, e.g. `jpeg-q70` |

An empty column or `-` means none, and columns after the ninth are kept as
they are. Every command that rewrites a manifest keeps these columns. The
plans below write four-column manifests, which load exactly as before.
`tintype split-groups` uses the columns to divide manifests into fit,
calibrate and test sets without separating related items, and
`tintype verify-split` fails if any group crosses; see
[the frozen evaluation runbook](runbooks/frozen-eval.md).

`scripts/group-manifest.py` writes a grouped copy of a four-column
manifest, filling the family and source columns from the name maps in
[docs/groups](groups) and the parent, scene and transform columns from a
side table. It never changes the manifest it reads: the copy is a new file
(`manifest.grouped.tsv` beside it), so the manifests pinned under
[Frozen evaluation sets](#frozen-evaluation-sets) stay byte for byte what
they are. See [the source and family runbook](runbooks/source-family-matching.md).

Two scripts write these columns. `scripts/stress-photo.py` renders
paired per-operation evaluation suites (resizing, JPEG, blur, noise,
sharpening, reposts, and files registered after a real upload round trip),
with `parent_id` on every original and copy and the recipe as `transform`.
`scripts/build-codec-store.py` registers training copies made offline by
a learned codec or an enhancement tool, the same share of every generator
and real source in both classes, with the parent's label. No such store
exists yet, and no codec has been downloaded: the licence of each
implementation is checked and recorded here and in
[NOTICE.md](../NOTICE.md) first. See
[the processing-chains runbook](runbooks/processing-chains.md).

### Contributed photos

Photos that visitors of the website's checker agreed to contribute, with what
they say those photos are. This is the one source that is not public and not
fetched by a plan: it lives in the checker's private bucket and reaches the
data share by a sync that deletes what the bucket no longer holds. A crop its
contributor removed, or one older than 24 months, must not be trained on, so
sync again before every use and keep no second copy.
`scripts/contributions-manifest.py` writes the store's `manifest.tsv`
(generator `contributed:<tool>` or `real:contributed`, dataset
`contributed`) from the answers of contributors who could know. Licence: the
checker's terms of use, a permission to store, train and test that ends when
the crop is deleted; not redistributable. Training data only, and only after
its crops have been compared against the frozen evaluation sets. See
[CONTRIBUTIONS.md](CONTRIBUTIONS.md).

### Partial-edit stores

A store of partially edited images (or clips) is a manifest with these
columns plus a side file `edits.tsv` in the same directory. `parent_id` is
the authentic original, `transform` names the edit and its size
(`generated-paste-hard-area0.05`, `inpaint-<model>-area0.12`,
`generated-splice-2s`) and the controls (`parent`, `resave`,
`self-paste-…`, `authentic-paste-…`, `reencode`, `authentic-splice-…`).
In such a store the label column means "contains generated pixels", not
"wholly generated", and the generator of an edited item is
`partial:<donor generator>`. It is an evaluation target of its own: keep
these manifests out of `train`, `calibrate` and `finalize`.

`edits.tsv` for images, tab-separated, `#` lines ignored, paths relative to
the file:

`path  mask  kind  generated  x  y  w  h  area  donor  donor_generator`

Only the first four columns are required. `mask` is an 8-bit greyscale
image the size of the item (0 = untouched, 255 = replaced, in between = the
blend weight) or `-`; `kind` is the edit without its size; `generated` is 1
when the replaced pixels came from a generator. For clips
(`scripts/build-splice-clips.py`) the columns are

`path  kind  generated  start_s  end_s  duration_s  donor  donor_generator  parent_cuts`

`tintype paste-edits` writes such a store from images on disk, and
[the partial-edit runbook](runbooks/partial-edits.md) says what an external
inpainting pipeline has to emit.

## What is pinned

A plan reads every repository at a fixed commit and checks every file it
downloads against a recorded SHA-256 where one exists. A file already on disk
is reused only if its SHA-256 matches; one that does not is downloaded again,
and a download that does not match is discarded with an error.
`tintype data <plan> --check` resolves a plan without downloading anything
and compares whatever of it is already on disk with those digests.

| Source | Revision | SHA-256 per file |
|---|---|---|
| 28 Hugging Face datasets ([the table](../src/fetch.rs), `HF_REVISIONS`) | pinned to a commit | yes for every file stored through LFS (all the data files): the digest Hugging Face lists at that commit. Small files kept in git itself (such as the frontier benchmark's `metadata.csv`) are pinned by the commit and checked by size only |
| AIGIBench and CNNDetection archives that a plan samples by HTTP range requests | pinned to a commit | no: only the chosen members are fetched, so the archive as a whole is never hashed; each member is checked against its zip CRC-32 |
| GenVideo-Val and GenVideo-100K (ModelScope) | pinned to a commit | yes, the digest ModelScope lists |
| Community Forensics 224 / 384 and SwinV2 reference weights (Hugging Face) | pinned to a commit | yes, the LFS digest |
| WaveRep reference weights (GRIP server) | **not pinnable**: one unversioned URL | yes: the digest of the copy the reported numbers used; a different file is refused |
| RAISE-1k originals (GRIP server, `benchmarks` plan) | **not pinned**: one unversioned URL | **no**: the server publishes none and the copy used was deleted after extraction. On 2026-11-11 the server reported 1,646,333,296 bytes, last modified 2025-12-28 |

**Whether the pins are what was downloaded.** The plans read `main` (and
ModelScope's `master`) when the data was fetched, between 2026-11-10 and
2026-11-11 (US Pacific time), going by when each store was created. The pins
were added on 2026-11-11: each is the commit at the head of the branch that
day. Every one of those head commits is older than the first download (the
newest, OpenFake's, is dated 2026-11-05; ModelScope's are from 2024 and
2025). So unless an upstream history was rewritten in between, the pinned
commits are the revisions that were downloaded. This rests on those dates,
not on hashes: most downloads (parquet shards, archives) were deleted once
their images were extracted. Where the downloaded files are still on disk,
`--check` confirms it by hash: all 18,813 such files match the pinned
digests (VidGuard-R1 8,853, the frontier benchmark 3,378, this-person-does-not-exist
3,000, ComGenVid 1,850, Rapidata 1,492, Sunain gameplay 240), as do the
four reference weights. None differ.

Pinning does not undo the differences described under the phases below: the
stores deleted between phases, and the clips the current video decoder cannot
open.

## Training

Three phases, each starting from the previous weights.

### Phase 1 (14,000 steps from the Community Forensics 224 px checkpoint)

| Plan | Store | Source | Real | AI |
|---|---|---|---|---|
| `train-images` | `openfake`, `openfake2` | [OpenFake](https://huggingface.co/datasets/ComplexDataLab/OpenFake) `core/train`, 9 shards | 24.0 k (LAION, Pexels) | 17.8 k, ~75 generators |
| | `openfake-reddit` | OpenFake `supplement/reddit/2026-11`, shards 0–4 | 3.0 k | 15.8 k posted to Reddit |
| | `frontier` | [frontier-synthetic-images-2026](https://huggingface.co/datasets/Thermostatic/frontier-synthetic-images-2026), 25 files | – | 18.1 k |
| | `nano-banana` | [bitmind/nano-banana](https://huggingface.co/datasets/bitmind/nano-banana), shards 0–4 | – | 1.5 k |
| | `defactify` | [Defactify](https://huggingface.co/datasets/Rajarshi-Roy-research/Defactify_Image_Dataset) train split | 7.0 k (COCO) | 35.0 k, 5 generators |
| | `commfor-small` | [Community Forensics (Small)](https://huggingface.co/datasets/OwensLab/CommunityForensics-Small), 20 shards | 23.9 k (COCO, FFHQ, LHQ) | 35.9 k, 223 generators |
| `train-video` | `vidguard` | [VidGuard-R1 sampled 10k](https://huggingface.co/datasets/kyoungjunpark/VidGuard-R1-sampled-video-10k) | 3.9 k ActivityNet | 2.5 k HunyuanVideo, 2.5 k CogVideoX |
| | `genbuster` | [GenBuster-200K-mini](https://huggingface.co/datasets/l8cv/GenBuster-200K-mini) | 4.8 k OpenVid | 5.0 k: EasyAnimate, CogVideoX, LTX-Video, HunyuanVideo |
| | `genvideo100k` | [GenVideo-100K](https://modelscope.cn/datasets/cccnju/GenVideo-100K) | – | 10 k OpenSora, 10 k ZeroScope |
| | `aigvd` | [AIGVDBench](https://huggingface.co/datasets/AIGVDBench/AIGVDBench) | – | 1 k each: Pika, Vidu, Luma, SVD, AnimateDiff, Pyramid-Flow |
| | `k400`, `pexels` | [Kinetics-400](https://huggingface.co/datasets/kiyoonkim/kinetics-400-targz) `val/part_0–1`; [Pexels subset](https://huggingface.co/datasets/zengxianyu/open-sora-pexels-subset) shard 0 | 2.1 k clips | – |

Six generators were kept out of phases 1 and 2 so that they would be unseen
in So-Fake-OOD: GPT-Image-1.5, gpt-image-2, Recraft v3, Seedream 3, Ideogram
(v2) and FLUX.1 pro. The benchmark report has the per-generator table from
that stage.

### Phase 2 (7,000 steps; plan `phase2`)

| Store | Source | Real | AI |
|---|---|---|---|
| `openfake-test-reals` | OpenFake `core/test` shards 1–2, real rows only | 7.1 k (ImageNet, DOCCI) | – |
| `k400b`, `pexelsb` | Kinetics-400 `val/part_2–3`; Pexels shards 1–4 | 2.3 k clips | – |
| `aigvd2` | AIGVDBench | – | 1 k Open-Sora, 1 k CogVideoX 1.5, 700 HunyuanVideo, 500 Wan, 500 Kling |

plus the messenger-style augmentation (long side capped at 960–1700 px, then
JPEG quality 55–90) on a quarter of the samples.

### Phase 3 (7,000 steps; plan `phase3`) – the released weights

| Store | Source | Real | AI |
|---|---|---|---|
| `frontier-heldout` | frontier-synthetic-images-2026: the six held-out generators and Recraft v2 | – | 3.3 k |
| `sofake-set` | [So-Fake-Set](https://huggingface.co/datasets/saberzl/So-Fake-Set) train shards 0, 200, …, 2200; real and fully synthetic rows | 3.0 k social-media | 4.3 k, ~30 generators |

Phase 3 ran with two of the original six `core/train` shards in the `openfake`
store; the other four had been deleted to free disk between phases. The
`train-images` plan fetches all six.

### Phases 4 and 5 (7,000 + 4,000 steps; plans `phase4`, `phase5`) – the released video weights

Video gets its own checkpoint, continued from the phase-3 weights on every
video store above, the three phase-2/3 image stores still on disk
(`openfake-test-reals`, `sofake-set`, `frontier-heldout`), and:

| Plan | Store | Source | Real | AI |
|---|---|---|---|---|
| `phase4` | `aigvd3` | AIGVDBench | – | 1.1 k Sora, 0.9 k Gen-2, 0.9 k Jimeng, 0.8 k VideoCrafter, 0.6 k LTX-Video, 0.6 k EasyAnimate |
| | `k400c` | Kinetics-400 `train/part_0–1`, first 1,000 clips each | 2.0 k | – |
| | `ucf101` | [UCF101](https://huggingface.co/datasets/quchenyuan/UCF101-ZIP), evenly spaced | 1.5 k (320×240) | – |
| `phase5` | `rapidata` | Rapidata text-to-video preference sets ([Marey](https://huggingface.co/datasets/Rapidata/text-2-video-human-preferences-moonvalley-marey), [Veo 3.1](https://huggingface.co/datasets/Rapidata/text-2-video-human-preferences-veo3.1)) | – | 1.5 k: Sora, Veo 2 / 3 / 3.1, Gen-3 Alpha, Kling 2.1, Seedance 1 Pro, Luma Ray 2, Pika, Pika 2.2, Mochi 1, Marey, HunyuanVideo, Wan |
| | `aigvd4` | AIGVDBench | – | 0.95 k Gen-3, 0.8 k RepVideo |
| | `animation` | [Sakugabooru 2025](https://huggingface.co/datasets/trojblue/sakugabooru2025), shards 4, 10, 102, 103 | 1.05 k hand-drawn animation clips | – |
| | `cartoons` | [Human-Animal-Cartoon](https://huggingface.co/datasets/hdong51/Human-Animal-Cartoon), cartoon videos | 1.1 k | – |
| | `gameplay` | [Sunain gameplay](https://huggingface.co/datasets/Sunain-Labs/sunain-gameplay), 20 clips of each of 12 games | 240 | – |

The AIGVDBench clips that earlier confirmation batches were scored on are
removed from these selections (247 and 54 files). Animation, cartoons and
gameplay are there because real footage that did not come from a camera was
what the phase-3 model most often mistook for generated video.

**What the current build cannot reproduce exactly.** The released video
weights were trained while the tool could still hand a file to `ffmpeg`.
Since then every external call has been removed and video is read only by
the system decoder, which opens neither AVI nor WebM. So the `phase4` plan no
longer fetches UCF101 (1,500 AVI clips) and `phase5` takes only the MP4 clips
of Sakugabooru (846 of the 1,053): 1,707 of the roughly 67,000 training clips.
The H.264 re-encoding augmentation also changed encoder, from x264 to the
system's. HEVC files tagged `hev1`, which the system decoder refuses as they
are (all of GenBuster, some AIGVDBench clips), are read through a temporary
copy with the tag corrected. The pure-Rust reader has since learned WebM
with VP8 and VP9, but the plans are unchanged, so the training sets are still
the ones described here.

### Phase 6 (8,000 steps; plan `phase6`) – the released photo weights

Continued from the phase-3 weights on every store of phases 1–3 (the
`train-images` plan fetched again, all nine OpenFake shards this time) and:

| Store | Source | Real | AI |
|---|---|---|---|
| `commfor-small2` | Community Forensics (Small), 25 more shards | 29.0 k | 44.9 k, about 830 generators (BigGAN, GigaGAN, StyleSwin, StyleGAN3, Gansformer among them) |
| `tiny-genimage` | [Tiny-GenImage](https://huggingface.co/datasets/TheKernel01/Tiny-GenImage) train split | 14.0 k ImageNet | 14.0 k, 2.0 k each: ADM, BigGAN, GLIDE, VQDM, Wukong, SD 1.5, Midjourney |
| `stylegan3` | [StyleGAN3 1024 px](https://huggingface.co/datasets/34data/StyleGAN3_1024x1024_images) | – | 2.0 k |
| `tpdne` | [this-person-does-not-exist-10k](https://huggingface.co/datasets/javi22/this-person-does-not-exist-10k), evenly spaced | – | 3.0 k StyleGAN2 faces |
| `ip-adapter` | IP-Adapter FaceID sets on [SD 1.5 / SDXL](https://huggingface.co/datasets/34data/ip-adapter-faceid) and [SD 3.5](https://huggingface.co/datasets/34data/sd35-ip-adapter-faceid) | – | 3.0 k each |
| `celeba-hq` | [CelebA-HQ](https://huggingface.co/datasets/mattymchen/celeba-hq), three train shards | 7.5 k faces | – |

These collections share source photos (ImageNet, COCO) with evaluation sets:
916 training files that were byte-identical to an evaluation file were removed
before training, after which none of 314,282 training files matched any of
75,844 evaluation files.

Sampling: both classes equally often; within a class a source is drawn with
weight `count^0.5`. Three percent of every store, chosen by path hash, is held
out for validation and calibration. What that rule gives each store and each
generator family is measured under
[What the training files are, and how often they are drawn](#what-the-training-files-are-and-how-often-they-are-drawn).

### Phase 7 (8,000 steps) – the released photo weights

Continued from the phase-6 weights (`--lr 2e-5 --warmup 300 --seed 1`, batch
32, the released augmentation) on every store of phase 6 and:

| Store | Source | Real | AI |
|---|---|---|---|
| `openfake3` | OpenFake (CC BY-NC 4.0): sub-shard `00001` of sixteen training groups, none read by an earlier phase | – | about 64 k |
| `bgreal` | BG-REAL training split, 1,192 source groups: untouched photos and their plain re-encodes as real, two generated-background families as AI. Reconstruction controls are left out | 2.4 k | 2.4 k |

422,612 training images after the three-percent hold-out. The retraining
protocol, its arms and the choice of this one ("arm B") are recorded in the
research notes of the retraining round; **the data plan that fetches these
two stores is not in this repository yet**, so the weights cannot be
reproduced from `tintype data` alone.

**Calibration differs from `finalize`.** The evaluation-development images
that `finalize` scores (`dev`, `benchmarks`, batches 1 to 5: 47,798 of the
53,935 phase-6 calibration photos) were no longer on disk. The four photo
profiles were instead fitted with `tintype calibrate`, at the usual targets
(default 1.5%, strict and fast 0.5%, sensitive 5%, balanced over real
sources of at least 100 items), on 34,477 photos: the three-percent
validation split of all 18 training stores (11,425) and blind batch 7
(23,052). Batch 7 is therefore calibration data for these weights and no
longer a test of them. The early-exit schedule is the standard one,
checked with `refit-exit` on the same photos (default profile: 1.41% of
real photos flagged per source against 1.45% with every view).

The photo weights' own video profile (used only when the video checkpoint
is absent) was fitted at the usual 1% target on the 3,838 of the 5,644
phase-6 calibration clips still on disk.

**The photo second opinion** is stored as the band
`-4, 4, 4.3, 0.94`: a photo whose calibrated first-stage logit is between
-4 and 4 gets the verdict
`4.3 × calibrated logit + Community Forensics logit > 0.94`; outside the
band the first stage decides alone and the second network is not run. The
weight is the research blend (raw logit + 0.3 × second logit) restated in
calibrated logits; the threshold is the 1% false-positive point of batch 7.
The band was first stored as `-1000, 1000` (every photo blended). At ±4 the
verdict is the same on all 53,259 photos of batches 8 and 9 (0 differences,
scored with both), because a first-stage logit beyond ±4 outweighs any
second logit seen there (largest magnitude 18.1), and about a quarter of
photos reach the second network (25.4% and 26.2%). The reported score of a
photo outside the band is the first stage's, not the blended one.
`detect`, `batch` and `serve` apply it by default with the bundled
`models/commfor-384.safetensors`.

## How the evaluation was staged

Each stage's sets were scored only after the decisions listed before it were
frozen.

1. **Phase-1 model** → scored on the *benchmark* sets (plan `benchmarks`).
   Findings: threshold too strict, weak on social-media copies, video false
   positives on flat scenes.
2. Decisions: phase-2 training, texture-ranked crops, source-balanced
   calibration. → **Phase-2 model** scored on *confirmation batch 1*
   (`confirm1`) at a 1% photo target. Finding: image precision level with
   Community Forensics.
3. Decision: photo target 0.5%. → same model scored on *confirmation batch 2*
   (`confirm2`).
4. Decisions: phase-3 training (stop holding out the six generators, add
   So-Fake-Set), in-process video decoding, a third "sensitive" operating
   point, and a threshold rule written down in advance (reproduced in the
   benchmark report). → **Phase-3 model** scored once on *confirmation
   batch 3* (`confirm3`). These are the numbers to trust for the released
   weights.

5. Findings on video: the phase-3 weights were level with WaveRep rather
   than ahead (higher recall, lower precision), and the real clips they
   flagged were mostly cartoons, 3D animation and motion graphics. Decisions:
   a dedicated video checkpoint (phases 4 and 5), the video target lowered to
   0.5%, an optional second-opinion stage, and a second written protocol.
   → **Video checkpoint** scored once on *confirmation batch 4* (`confirm4`).
   These are the numbers to trust for the released video weights.
6. Findings on photos: at the 0.5% default the model was more precise than
   the SwinV2 detector but found fewer AI images, and on the CPU the six
   views made it slower than Community Forensics in the same engine.
   Decisions, with the weights unchanged: the default threshold moved to the
   target at which Tintype is ahead of both reference detectors on the most
   development sets (1.5%; the 0.5% point stays as `--strict`), and early
   exit over the views. → scored once on *confirmation batch 5* (`confirm5`).
   These are the numbers to trust for the default photo profile with the
   phase-3 weights.
7. Finding on batch 5: on GAN-era and identity-adapter sets Community
   Forensics found more of the AI images. Decision: phase-6 training, with
   thresholds and early exit set by the same rules. → **Phase-6 photo
   weights** scored once on *confirmation batch 6* (`confirm6`), with the
   phase-3 weights alongside. These are the numbers to trust for the released
   photo weights. Batches 3 and 5 are development data for them.

For the phase-3 model every set before batch 3 is development data: it was
seen while deciding, and its real items are in the calibration set. For the
video checkpoint the same holds for every video set before batch 4, batch 3
included.

## Evaluation sets

### Plan `dev`

| Set | Use |
|---|---|
| OpenFake `core/test` shard 0, minus the held-out generators | Sanity checks, calibration |
| 400 Kinetics-400 `test/part_0` clips + 400 SEINE clips (AIGVDBench) | Video sanity checks, calibration |

### Plan `benchmarks`

| Set | Source | Real | AI |
|---|---|---|---|
| So-Fake-OOD | [saberzl/So-Fake-OOD](https://huggingface.co/datasets/saberzl/So-Fake-OOD) shards 0, 12, 24, 36; `REAL` and `FULL_SYNTHETIC` rows | 2,075 Reddit / Tumblr / Bluesky | 2,912, 15 commercial generators |
| Synthbuster+ | [synthbuster-plus](https://huggingface.co/datasets/marco-willi/synthbuster-plus) test + validation; reals are the full [RAISE-1k](https://www.grip.unina.it/download/prog/B-Free/extended_synthbuster/) | 1,000 | 4,679, 13 generators |
| AIGIBench CommunityAI | [AIGIBench](https://huggingface.co/datasets/HorizonTEL/AIGIBench) `test/CommunityAI.zip` | 6,000 | 6,000 |
| Frontier 2026-10 images | [WasItAIGenerated benchmark](https://huggingface.co/datasets/wasitaigeneratedcom/frontier-image-video-bench-2026-10), public split | 484 | 261, 19 generators; plus copies labelled WhatsApp, Instagram and re-shared, which are scripted re-saves, not app copies ([note](DEV_RESULTS.md#how-the-shared-copies-were-made)) |
| Frontier 2026-10 video | same | 100 | 101, 12 video models |
| ComGenVid | [OmerXYZ/comgenvid](https://huggingface.co/datasets/OmerXYZ/comgenvid), files 1–150 per class | 150 MSVD | 150 Sora, 150 Veo 3 |
| GenVideo-Val | [GenVideo](https://modelscope.cn/datasets/cccnju/Gen-Video), evenly spaced subset | 300 MSR-VTT | 485, 10 generators |

### Plan `confirm1`

| Set | Source | Real | AI |
|---|---|---|---|
| So-Fake-OOD, batch 1 | shards 6, 18 | 953 | 1,507 |
| AIGIBench SocialRF | `test/SocialRF.zip` | 3,000 | 3,000 |
| Synthbuster+, new images | `train` shards 0–4 (no real images in them) | – | 1,725: DALL·E 2, DALL·E 3, Firefly |
| AIGVDBench commercial | 150 evenly spaced clips each of Gen-2, Sora, Jimeng; Kinetics-400 `test/part_1` | 200 | 450 |
| ComGenVid, batch 1 | files 151–250 (AI), 151–350 (real) | 200 | 100 Sora, 100 Veo 3 |
| Frontier video, messenger copies | `videos_social/messenger` | 100 | 101 |
| GenVideo-Val, batch 1 | evenly spaced clips not used before | 300 | 456 |

### Plan `confirm2`

| Set | Source | Real | AI |
|---|---|---|---|
| So-Fake-OOD, batch 2 | shards 9, 27 | 980 | 1,531 |
| AIGIBench Midjourney, FLUX.1-dev | 1,500 evenly spaced files per class from each archive | 1,500 each | 1,500 each |

### Plan `confirm3`

| Set | Source | Real | AI |
|---|---|---|---|
| So-Fake-OOD, batch 3 | shards 3, 21, 39 | 1,542 | 2,172 |
| AIGIBench DALL·E 3, SD3, SDXL, Imagen 3 | 1,000 evenly spaced files per class from each archive | 1,000 each | 1,000 each |
| AIGVDBench, batch 2 | 100 evenly spaced clips each of Gen-3, CausVid, RepVideo, IPOC; Kinetics-400 `test/part_2` | 200 | 400 |
| ComGenVid, batch 2 | files 351–450 (AI), 351–550 (real) | 200 | 100 Sora, 100 Veo 3 |
| GenVideo-Val, batch 2 | evenly spaced clips not used before (no Sora clips were left) | 200 | 270, 9 generators |

AIGIBench pairs SD3 and SDXL with the same 1,000 real photos; pooled tables
count them once.

### Plan `confirm4` (video only)

| Set | Source | Real | AI |
|---|---|---|---|
| AIGVDBench, batch 3 | 150 evenly spaced AccVideo clips; 100 each of Gen-3, CausVid, RepVideo, IPOC, half a step away from batch 2's; Kinetics-400 `test/part_3` | 300 | 496 after removing 54 clips that are in the training selection (50 Gen-3, 4 RepVideo) |
| ComGenVid, batch 3 | files 451–600 (AI), 551–850 (real) | 300 | 150 Sora, 150 Veo 3 |
| GenVideo-Val, batch 3 | evenly spaced clips not used before | 300 | 360, 9 generators |

### Plan `confirm5` (photos only)

| Set | Source | Real | AI |
|---|---|---|---|
| So-Fake-OOD, batch 4 | shards 15, 30, 42 | 1,479 | 2,279 |
| AIGIBench, the twelve test archives not used before, minus the five face-swap ones | 400 evenly spaced files per class from each of GLIDE, BLIP, IP-Adapter, InstantID, Infinite-ID, PhotoMaker, ProGAN, R3GAN, StyleGAN3, StyleGAN-XL, StyleSwim, WFIR | 4,799 | 4,800 |

The AIGIBench files were read out of the remote archives by HTTP range
requests, without downloading the archives. No real photo is shared between
these twelve sets.

### Plan `confirm6` (photos only)

| Set | Source | Real | AI |
|---|---|---|---|
| So-Fake-OOD, batch 5 | shards 1, 33, 45 | 1,361 | 2,040 |
| AIGIBench, second sample | 400 files per class from each of the twelve archives of batch 5, half a step away from that batch's files | 4,555 | 4,795 |
| Classic GAN test set | [CNNDetection](https://huggingface.co/datasets/sywang/CNNDetection) `CNN_synth_testset.zip`: 300 evenly spaced files per class of StyleGAN, StyleGAN2, BigGAN, CycleGAN, GauGAN, StarGAN | 1,780 | 1,793 |

Files identical to anything trained on or scored earlier, or to a file in an
earlier set of this batch, were dropped (291 in all, mostly real photos that
AIGIBench archives share).

### Plan `confirm7` (photos only)

Fetched after the photo second opinion was fixed in writing
([PREREGISTRATION.md](PREREGISTRATION.md)). 23,052 photos in 30 sets.

| Set | Source | Real | AI |
|---|---|---|---|
| So-Fake-OOD, batch 7 | shards 4, 20, 37 | 1,525 | 2,217 |
| AIGIBench, third sample | 400 files per class from what batches 5 and 6 left of each of their twelve archives (WFIR had 200 per class left) | 4,367 | 4,595 |
| AIGIBench, commercial generators | 400 per class from what batches 2 and 3 left of the Midjourney, FLUX.1-dev, DALL-E 3, SD3, SDXL and Imagen 3 archives | 1,801 | 2,394 |
| Classic test set, second sample | 300 per class from what batch 6 left of StyleGAN, StyleGAN2, BigGAN, CycleGAN, GauGAN, StarGAN | 1,774 | 1,800 |
| Classic test set, new families | up to 300 per class of CRN, IMLE, SAN, SITD and the FaceForensics++ deepfakes | 1,280 | 1,299 |

899 files identical to one trained on or scored earlier, or to an earlier
set of this batch, were dropped – among them all 400 real photos drawn for
SDXL, which that archive shares with others, so that set is AI only.

## Overlap checks

`tintype overlap` compares files byte for byte.

- No file in any benchmark or confirmation set is identical to a training
  file. Where a plan found a duplicate it dropped the file from the later set
  (So-Fake-OOD repeats a few files across shards) or from training (one
  So-Fake-Set photo that is also an AIGIBench real).
- Batch 3 was fetched after several training stores had been deleted. Its
  images were checked against a saved list of those stores' file hashes: no
  matches among 11,730 files.

## What the training files are, and how often they are drawn

Diagnostics of the local training stores, measured on 2026-11-13 and
2026-11-14 (Apple M6, 12 cores, 32 GB, CPU only; commands, commit and full
tables in [docs/results/data-audit](results/data-audit/README.md) and
[the source and family runbook](runbooks/source-family-matching.md)). They
describe the stores as they are on that machine: `tiny-genimage` and
`stylegan3` were no longer on disk and are missing from the file audit.

**How often each family is drawn.** `tintype sampling-shares` on the 25
phase-6 manifests reproduces the training log's first line (356,038
training items, 16 real sources, 1,222 generators, 11,025 held out) and
gives the share of the draws of each class:

| Of the AI draws | Share |
|---|---|
| Latent diffusion (1,116 generator names) | 72.38% |
| Closed commercial services | 8.12% |
| Not attributable (`reddit-wild`, the anonymised Defactify generators) | 5.34% |
| GANs | 5.33% |
| Open video models | 5.09% |
| VQ tokenizers and autoregressive models | 1.65% |
| Pixel-space diffusion | 1.31% |
| Hybrid autoregressive and diffusion | 0.57% |
| Face swaps (`OpenForensics_fake`) | 0.19% |

The two Community Forensics stores together are 66.3% of AI draws: they
hold about 1,040 small generators, and `count^0.5` lifts every one of
them. `reddit-wild` (15.8 k images) is 1.14% of AI draws, while
`real:openfake-reddit` (3.0 k) is 4.25% of real draws. The families are
those of the starter map in
[docs/groups/generator-families.tsv](groups/generator-families.tsv), which
states what each assignment rests on and is a proposal to be corrected.

**What the files are.** `scripts/audit-manifests.py` read the header of
284,304 files of the sixteen phase-6 photo stores (no pixels):

| Store | Class | JPEG | PNG | JPEG quality p50 | Megapixels p50 | Both sides multiples of 64 |
|---|---|---|---|---|---|---|
| commfor-small | real | 87.5% | 12.5% | 75 | 0.31 | 6.4% |
| commfor-small | AI | 17.3% | 82.7% | 75 | 0.07 | 100.0% |
| commfor-small2 | real | 29.8% | 70.2% | 75 | 1.05 | 58.6% |
| commfor-small2 | AI | 0.0% | 100.0% | – | 0.26 | 100.0% |
| defactify | real | 100.0% | 0.0% | 75 | 0.27 | 2.1% |
| defactify | AI | 100.0% | 0.0% | 75 | 0.59 | 60.0% |
| openfake | real | 99.0% | 0.7% | 95 | 1.92 | 7.1% |
| openfake | AI | 34.5% | 63.0% | 75 | 1.01 | 84.1% |
| openfake-reddit | real | 97.9% | 2.1% | 75 | 11.84 | 7.1% |
| openfake-reddit | AI | 95.1% | 4.9% | 95 | 1.56 | 3.4% |
| sofake-set | real | 66.9% | 33.1% | 91 | 0.26 | 41.9% |
| sofake-set | AI | 10.2% | 89.8% | 75 | 0.59 | 98.8% |

In most stores that hold both classes the real items are mostly JPEG and
the generated ones mostly PNG; where the format matches (`openfake-reddit`,
`defactify`) the classes differ in JPEG quality or size instead. The
single-class stores, the per-family tables and the remaining columns
(chroma subsampling, EXIF, ICC, PNG text chunks) are in the full tables.

**Whether the header alone gives the label away.**
`scripts/metadata-probe.py` fits a logistic regression on those header
columns only. Inside every training store that holds both classes it
separates real from generated with AUROC 0.977 to 1.000; pooled over the
fourteen stores read, 0.973 [0.938, 0.993] over files, 0.726 [0.551,
0.968] with real sources and generators held out whole, and 0.781 [0.613,
0.970] with each store scored by a model fitted on the others (95%
intervals from a bootstrap over sources and generators). The picture's
dimensions carry most of it (exact size alone 0.957, container format
alone 0.659). Without the size columns the probe reaches 0.616 to 0.980
inside a store and is at chance across stores (0.555 [0.368, 0.773]): the
encoding differences are real in each store and point different ways in
different stores. This measures what the files offer a detector, not what
the released weights learned from them; the network sees 224-pixel crops
after an augmentation that hides part of both cues.

## Proposed labelling policy

**A proposal for the maintainer to confirm; no manifest, plan or model
follows it yet.** The label says whether the picture's content was
generated. How a file was processed is recorded beside the label, in the
`transform` and `generator_family` columns, and never folded into it, so
that every case below is a named slice that can be reported by itself,
weighted, or held out whole.

| Case | Proposed label | `generator_family` | `transform` |
|---|---|---|---|
| Fully generated image | 1 | the decoder family | empty, or the processing applied |
| Authentic photo, in-device processing (HDR, night mode, portrait blur) | 0 | empty | empty |
| Authentic photo through a standard or learned codec (JPEG, WebP, AVIF, JPEG AI) | 0 | empty | `codec-<name>` |
| Authentic photo, platform repost | 0 | empty | `repost-<...>` |
| Authentic photo, AI-upscaled or AI-denoised with the content kept | 0 | `enhancement-upsampler`, `enhancement-restoration` | `sr-x2`, `denoise-<name>` |
| Authentic photo round-tripped through a generator's autoencoder or tokenizer | 1, as its own slice | `reconstruction-<decoder>` | `recon-<decoder>` |
| Authentic photo with a generated region | not used for this label | `partial-edit` | `inpaint-<name>` |
| Face swap or reenactment | not used for this label | `other` | – |

The reasons, from research notes 03, 04 and 09: a codec is a file format
(JPEG AI is one to come), and 110 of the 155 authentic NTIRE images the
shipped model flagged had been through JPEG AI, Cheng2020 or WMForger
([EVIDENCE.md](EVIDENCE.md)); the notes cite a study in which learned
super-resolution of pristine frames raised detectors' false-positive rates
several-fold, so calling enhanced photos generated would train that
failure in; and a round
trip through a generator's decoder is the one content-preserving operation
that is useful as a positive, because it carries the decoder's trace on
content the model also sees untouched. That last row is the open point:
a round trip through a VAE and a learned codec are the same kind of
operation, and the proposal separates them by what the component is for.
Reconstructions are therefore always their own slice and are never counted
inside "recall on generated images".

**Controlled reconstructions (planned, none made).** Same-content
reconstructions of authentic training photos through each final-decoder
family (4- and 16-channel VAEs, VQ tokenizers, learned upsamplers), saved
in the source's format, size and JPEG quality, beside independent recent
diffusion, autoregressive and hybrid outputs. Each reconstruction row
keeps the `parent_id` and `scene_id` of the authentic photo it was made
from. The licence of every autoencoder, tokenizer and upsampler is checked
and recorded here and in [NOTICE.md](../NOTICE.md) before it is
downloaded; none has been. The steps and the manifest layout are in
[the runbook](runbooks/source-family-matching.md#5-controlled-reconstructions-and-the-labelling-policy).

## Frozen evaluation sets

[docs/manifests](manifests) records every evaluation suite as it was scored:
the SHA-256, size, label, generator and path of each file, and the SHA-256
of each manifest. They were written from the data on the machine that
produced the reported numbers.

| Suite | Record | Files | Size of the files |
|---|---|---|---|
| `benchmarks` | [benchmarks.frozen.tsv.gz](manifests/benchmarks.frozen.tsv.gz) | 27,078 | 29.3 GB |
| `confirm1` | [confirm1.frozen.tsv.gz](manifests/confirm1.frozen.tsv.gz) | 12,192 | 36.5 GB |
| `confirm2` | [confirm2.frozen.tsv.gz](manifests/confirm2.frozen.tsv.gz) | 8,511 | 10.5 GB |
| `confirm3` | [confirm3.frozen.tsv.gz](manifests/confirm3.frozen.tsv.gz) | 13,183 | 18.4 GB |
| `confirm4` | [confirm4.frozen.tsv.gz](manifests/confirm4.frozen.tsv.gz) | 2,056 | 6.5 GB |
| `confirm5` | [confirm5.frozen.tsv.gz](manifests/confirm5.frozen.tsv.gz) | 13,357 | 11.5 GB |
| `confirm6` | [confirm6.frozen.tsv.gz](manifests/confirm6.frozen.tsv.gz) | 16,324 | 11.3 GB |
| `confirm7` | [confirm7.frozen.tsv.gz](manifests/confirm7.frozen.tsv.gz) | 23,052 | 23.9 GB |

To check a set you fetched, run this from the directory that holds `data/`:

```bash
tintype verify-set docs/manifests/confirm7.frozen.tsv.gz
```

It lists every file that is missing or has other bytes, and every manifest
row that was added, dropped or relabelled, and fails if there is any. A
plan's output can differ from the record if an upstream file was removed or
replaced (the pins guard against the second) or if the RAISE-1k archive
changed.

A record of manifests that carry grouping columns (see the top of this
page) is written as format 2, which adds those five columns to every row,
so that `verify-split` can check a split from the records alone and
`verify-set` reports a row whose group changed. Records of four-column
manifests are format 1 as before, byte for byte, and both formats are read.

The training stores and the `dev` sets are not recorded: several training
stores were deleted between phases (see above), so a record would describe
data that was not all there at once. To record any set, including your own:

```bash
tintype freeze-set --suite confirm7 --out confirm7.frozen.tsv.gz
tintype freeze-set --manifest data/store/openfake/manifest.tsv --out openfake.frozen.tsv
```

### The frozen independent split

Built on 2026-11-14 for [the frozen evaluation runbook](runbooks/frozen-eval.md)
from sources no training store, calibration set or earlier suite uses.
It is evaluation data only: nothing from these sources may enter a
training manifest while the split is in use. No file is redistributed
here; the records hold hashes, sizes, labels and grouping columns.

| Set | Record | Files | Size of the files |
|---|---|---|---|
| `fit` | [frozen-eval-fit.frozen.tsv.gz](manifests/frozen-eval-fit.frozen.tsv.gz) | 3,759 | 8.9 GB |
| `calibrate` | [frozen-eval-calibrate.frozen.tsv.gz](manifests/frozen-eval-calibrate.frozen.tsv.gz) | 12,457 | 40.8 GB |
| `test` | [frozen-eval-test.frozen.tsv.gz](manifests/frozen-eval-test.frozen.tsv.gz) | 19,326 | 53.0 GB |

| Source | What is used | Licence, as stated at the source on 2026-11-14 | Pin |
|---|---|---|---|
| [HDR+ burst photography dataset](https://hdrplusdata.org/dataset.html) (Hasinoff et al., SIGGRAPH Asia 2016) | 3,640 `final.jpg` results | CC BY-SA 4.0 | Bucket `hdrplusdata`, folder `20171106/results_20171023`; each file checked against the MD5 the bucket lists |
| [FloreView](https://lesc.dinfo.unifi.it/FloreView/) (Baracchi, Shullani, Iuliani, Piva, IEEE Access 2023) | 4,806 natural-scene JPEGs | CC BY-SA 4.0; the authors ask to be cited | Unversioned directory, no checksums published; the frozen records are the pin |
| [CSAFE Multi-camera Smartphone Image Database](https://doi.org/10.25380/iastate.26932084.v1) (McGuire, Renfro, Reinders, Ommen, Carriquiry, Iowa State University, 2024) | 3,996 natural-scene JPEGs of `iPhone14.zip` | CC BY 4.0 | Version 1; archive MD5 `dfc01c89b14356141f53d253b72e946c` |
| [ARForensics](https://huggingface.co/datasets/Yanran21/ARForensics) | 10,500 generated images of its test archives (1,500 per generator); its ImageNet photos are not used | MIT | Commit `828c2ee260361574f1c7f24ea50a1698128d6baf`, SHA-256 of each archive as listed |
| [GenImage++](https://huggingface.co/datasets/Lunahera/genimagepp) | 3,000 generated images of three archives | CC BY-NC 4.0 | Commit `4160fbc103730771d3641139d3b995a3c2dbc719`, SHA-256 of each archive as listed |

The processed copies (9,600 files) are rendered here from those originals
by FFmpeg. The share-alike and non-commercial terms above apply to the
images, which are not distributed; this page is not legal advice on what
they mean for other uses.

## Released model files

| File | Bytes | SHA-256 |
|---|---|---|
| models/tintype.safetensors | 86,678,036 | 1187032f067cba5543743109bf3cb0f0f6c10666d5f715715bfff5aec16c62d3 |
| models/tintype.json | 3,516 | d9eab690fc19204811e65db8e6de55902c05bd2d98ffc64b731263d4fd78fe04 |
| models/tintype-video.safetensors | 86,678,036 | 77010f7cd733b23a73f269e275dd9c974f266b32e3c38e0e4d4a12e1723c4881 |
| models/tintype-video.json | 2,161 | 673e9040d941125691bfb80cbcf130e8efe2fdbf26a08f0b947450c4abca4e9c |
| models/commfor-384.safetensors | 87,262,324 | b89f36275f3bf5e2b040eee36597a8f19db051bff9a473a9cf7b2466284fb387 |

`tintype verify-models` checks a checkout against these values, which are also
in [src/integrity.rs](../src/integrity.rs); the `models` test fails if the files,
the source or this table disagree. The `.json` specs hold the thresholds and
calibration, so a recalibration changes them as surely as retraining changes
the weights.

## Continuous integration

[.github/workflows/ci.yml](../.github/workflows/ci.yml) builds and runs
`cargo test --release` on macOS on Apple Silicon (once with the default
build and once with `--features portable-cpu`) and on Linux. The tests
include runs of the built binary (`detect` in text and JSON form, on a
readable and an unreadable file) and a complete-model inference fixture: a
picture generated in the test goes through decoding, the photo model's views
and the released weights on the CPU engine, and its six logits must match
the recorded ones to within 0.05. The GPU engine, training and evaluation
are not exercised: hosted runners have no GPU that the Apple GPU engine can use.

## Known caveats

- AIGIBench CommunityAI stores every real image as JPEG and every AI image as
  PNG. A detector could exploit that; all systems face the same files. It is
  not the only set: from the manifests' file extensions alone, the classes
  of 13 of the 30 sets of confirmation batch 7 separate with AUROC 0.84 or
  more, and on the Frontier 2026-10 originals the file header separates
  them completely
  ([the audit](runbooks/source-family-matching.md#evaluation-sets)).
- Generator *families* overlap between training and evaluation. The released
  weights have seen most image generators that appear in the evaluation sets,
  in the form of other images from other collections. The phase-3 weights had
  seen none of the video generators in batches 1–3 (Gen-2, Gen-3, Sora,
  Jimeng, Veo 3, CausVid, RepVideo, IPOC, the GenVideo-Val generators). The
  video checkpoint has seen Sora, Veo 3, Gen-2, Gen-3, Jimeng, RepVideo and
  VideoCrafter through other clips; AccVideo, CausVid, IPOC and most
  GenVideo-Val generators remain unseen. The baselines predate many of these
  generators: the comparison measures the systems as they exist today, not
  architectures on equal data.
- The video checkpoint's calibration and the second-opinion band were fitted
  on real clips from MSR-VTT, MSVD and Kinetics-400, the same sources batch 4
  draws its (different) real clips from.
- So-Fake-Set (training, phase 3) and So-Fake-OOD (evaluation) come from the
  same project. The authors designed OOD as the held-out test for models
  trained on Set, with disjoint generators; the social-media photos share
  platforms.
- Licences: OpenFake, Community Forensics (Small), So-Fake and GenVideo are
  non-commercial; see [models/LICENSE.md](../models/LICENSE.md). Sakugabooru,
  Human-Animal-Cartoon, Kinetics, UCF101 and the gameplay set are clips of
  third-party footage gathered by their curators; they are used here only as
  examples of real video and are not redistributed.

## Edit check

`--edit-check <weights>` (opt-in, `detect` and `batch`, Apple GPU only) runs a
second network trained to find locally edited photographs: a DINOv2 ViT-B/14
with registers at 224 px, one logit, on the shorter side resized to 224 px
with Pillow's bicubic filter and centre-cropped. A photo is flagged when the
usual decision flags it or this logit is above 3.2845, a cutoff frozen on
development data before the blind reads below. The weights are not part of
this repository or of a release; the flag takes the path of a file converted
from the research checkpoint.

`--edit-views 3` scores three squares of the same resize, both ends of the
longer side and the centre, and compares the highest of the three logits
with 3.5492 (frozen the same way before its own blind read). On a
1024 x 577 photo the centre square covers 56% of the width, so an edit near
either end is never shown to the single view. On a further fresh OpenSDI
draw (5,000 + 5,000, research blind batch 14), with a research arm as the
base decision, three views found 38.7% of locally edited images against
33.7% for one view (+5.0 points, 95% interval 4.0 to 6.0) and flagged 1.24%
of authentic photos against 0.88%; with the shipped default as the base
decision the pair found 39.7% and flagged 1.48%. The edit model then runs
three times per photo: alone, in half precision on the Apple GPU, 52 to 71
photos per second against 193 to 198 for one view. In development reads
three views gave no gain on Semi-Truths or MagicBrush edits. It is an
option, not the default.

**Re-saved photos are flagged more often.** The authentic-flagged rates in
this section are for photos as stored in the test sets. On 2,500 authentic
photos from a development draw, the edit model alone was above its cutoff
on 0.72% as stored and on 1.32%, 1.72%, 1.76% and 1.84% after one JPEG
re-save at quality 95, 90, 85 and 75 (one view); with three views, 1.16% as
stored and 1.60%, 2.28%, 2.64% and 2.68%. So a photo that has been through
an upload or an export is roughly twice as likely to be flagged by the edit
check as the tables here suggest. (Pillow re-save at full size, photos
already read in development; not a blind result.)

What was measured, with the rule applied to the default decision:

| Blind batch | Rule | Precision | Recall | Authentic flagged | Locally edited found |
|---|---|---|---|---|---|
| Fresh OpenSDI draw, 5,000 + 5,000 | default | 99.18% | 50.74% | 0.42% | 8.0% |
| | default or edit check | 98.41% | 65.54% | 1.06% | 37.2% |
| Semi-Truths-Evalset, 5,000 + 5,550 | default | 99.38% | 75.21% | 0.52% | |
| | arm L2 fused, without and with the edit check | 99.52% / 99.50% | 74.49% / 74.77% | 0.40% / 0.42% | |
| MagicBrush, 2,567 COCO + 5,041 DALL·E 2 edits | default | 99.06% | 23.05% | 0.43% | |
| | default or edit check | 98.35% | 23.61% | 0.78% | |

Limits. The gain is on edits made with the Stable Diffusion family OpenSDI
uses; on Semi-Truths the edit model adds 0.3 points, and Flux.1 edits are
found 11 to 14% of the time. On MagicBrush (DALL·E 2 edits, a third source
the model had not seen) it adds 0.6 points of recall for 0.35 points more
authentic photos flagged, and every detector measured finds under a quarter
of the edits. So the gain is confirmed on OpenSDI-style edits only. Authentic photos flagged rise by about 0.6
points on the OpenSDI draw. The Semi-Truths rows were read with a research
arm, not the shipped default, as the base decision. The check runs a second
ViT-B on every photo. In the runtime, `tintype batch --json` over the 10,000
photos of the OpenSDI draw on one Apple GPU, three alternating rounds: 74,
75 and 73 photos per second without the flag, 31, 32 and 32 with it (another
job shared the machine, so both are lower bounds; the ratio is the result).
Against the research scorer's full-precision scores, 27 of 10,000 edit
decisions differ: the runtime runs half precision and decodes JPEG with its
own decoder (PNG scores agree to 0.004 logit on average, JPEG to 0.08).
It is off unless asked for.

## Face check

`--face-check <weights> --face-finder-model <yunet.onnx>` (opt-in, `detect`
and `batch`, photos only, off by default) looks for manipulated faces such
as face swaps. For each photo that the usual decision (and the edit check,
if it is on) has not flagged, it finds the largest face with YuNet on a copy
of the photo with a long side of 640 px, cuts a square around that face from
the photo at full size, and scores the square with a face model: a DINOv2
ViT-B/14 with registers at 224 px, one logit. The photo is flagged when that
logit is above 6.328. The score and logit of the usual decision are not
changed; the check is reported beside them (see [API.md](API.md)). Photos
with no face found, or with a face square under 32 px, are left as they
were. Videos are not checked. It runs on the CPU engine and on the Apple
GPU engine, whichever the run uses; the face finder always runs on the CPU.

Neither file is part of this repository or of a release.

- **The face model's weights are not distributed.** They are research
  weights trained on FaceForensics++, Celeb-DF v2 and WildDeepfake; whether
  and under what licence they can be distributed is undecided. Whoever uses
  the flag supplies the file.
- **The face finder** is `face_detection_yunet_2023mar.onnx` from the
  [OpenCV Zoo](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet)
  (MIT). Tintype reads that file with its own code; it does not need OpenCV
  or an ONNX runtime.

What was measured. **None of this is a blind whole-photo test.** The cutoff
and the rule for the square were chosen on development data, and
confirmation batch 9 had been read before.

| Confirmation batch 9, without OpenFake (not blind) | Precision | Recall | Authentic flagged | Face-swap frames found, of 450 |
|---|---|---|---|---|
| default | 98.96% | 93.34% | 1.15% | 124 |
| default or face check | 98.87% | 94.70% | 1.27% | 305 |

Nearly all of the gain is on the face-swap frames: the face check alone
finds 245 of the 450, and the default or the face check 305, against 124
for the default alone. On other kinds of generated photo it adds little.

The one blind figure is for the face model on face crops, not for the check
on whole photos: on a separate blind set of DFDC face crops, at the same
cutoff, the model flagged 0.12% of real faces and found about 12% of
manipulated ones. So on face manipulations unlike those it was trained on
it finds few.

Limits. There is no blind test of the check on whole photos, so the table
above is the upper end of what to expect. It flags more authentic photos
(1.27% against 1.15% on batch 9). It costs speed: every photo not already
flagged is decoded a second time and searched for a face, and each face
found goes through a second ViT-B. On a loaded machine the stage alone ran
at roughly 70 to 85% of the default's rate; there is no figure from a quiet
machine yet. It looks at the largest face only. `serve` does not offer it.
It is off unless asked for, and without the two flags nothing is loaded and
the output is what it was.

The experimental `tintype face-stage` and `tintype yunet-boxes` subcommands
remain for measuring the stage against its PyTorch reference (and, on
macOS, against Apple Vision as the face finder). They are research tools.
