# Addendum 1: draw A's sources and build details

**Registered 2026-12-01, with [PROTOCOL.md](PROTOCOL.md).** This fixes
what the protocol leaves to Addendum 1: the source list, the AIGCGuard
generators, the groups, where rule 5 applies, the source cap, and the
encoder for format-controlled copies. Nothing here has been listed or
fetched yet.

## What the user approved

The user answered on 2026-12-01, relayed by the research session with
their words quoted:
- **"Approve and build draw A (Recommended)".** The option read: "Register
  the protocol (with candidate C added), merge #68, then download and build
  draw A. Scoring and reading still wait for your yes."
- **"No spend".** Part G is not funded, so it is not made for this read.

What this means:
- **Approved:** the protocol with candidate C, the recommended source list
  below, and building draw A. Building reads the earlier blind manifests
  for paths and hashes only.
- **Not approved yet:** scoring and reading draw A. Each needs a new yes.
- **AIGCGuard has no licence text.** It is used under this approval, for
  evaluation only. Its files are not redistributed.

## Order of work

1. This protocol is merged to main. The research session merges it, not
   the build session.
2. **Fetching.** Whole archives are downloaded and checked against their
   published checksums. Fetching an archive as a whole is not listing it.
3. **t_C is committed** (PROTOCOL.md, "Candidate C").
4. **The build starts.** The builder lists members only now. It applies
   rules 1 to 6, splits, picks and copies.
5. **Before any score,** the manifest, build report, format audit and
   SOURCES.md are committed.
6. **Stop.** Scoring waits for the user's yes.

## Sources of draw A

| # | Source | Pin | Licence as stated on 2026-12-01 | Fetched |
|---|---|---|---|---|
| 1 | [AIGCGuard](https://huggingface.co/datasets/ernie-research/AIGCGuard) | `ernie-research/AIGCGuard@2d57f86190a017bae3a5f495f2d7cf25d8837039` | Licence field "other", no licence text | `AIGCGuard.tar.part_00` to `_08` (189,625,221,120 bytes in all), each checked against the repository's `SHA256SUMS`; the joined tar against `002b66c1b762fde2f77d19dc5f053ff62fe086627c92a1f1d0ef123c8d42a4f8`, as the card gives it |
| 2 | [RRDataset](https://zenodo.org/records/14963880) | Zenodo record 14963880, version "ICCV2025 Accepted paper", published 2025-07-23 | CC BY 4.0 | `RRDataset_test.tar.gz`, 20,117,869,400 bytes, MD5 `13c3ff3d61986170cc0c8cf76a35cd4b` |
| 3 | [MLLM-Generated Image Detection](https://huggingface.co/datasets/zr-zhang/MLLM-Generated-Image-Detection-Dataset) | `zr-zhang/MLLM-Generated-Image-Detection-Dataset@651a325f0ece2744c21d6c68280d2aaac227177b` | apache-2.0 tag, plus "solely for research on AI-generated content detection" and related academic purposes | The whole repository at the pin, each file checked against its LFS SHA-256 (about 50 GB) |
| 4 | [CSAFE Multi-camera Smartphone Image Database](https://doi.org/10.25380/iastate.26932084.v1) | figshare 26932084, version 1 | CC BY 4.0 | `iPhone11.zip` (20,552,133,876 bytes, MD5 `13850196f7dd463e695668becf9069e9`), `note10.zip` (28,830,456,375, `32f11abba10f71496733df643c8f8b35`), `s20.zip` (18,619,734,674, `516be5aa13aee9f13b991b9154058fe3`), `s21.zip` (17,588,803,163, `5c5f79e3e508a5cbf7a19e75846091d8`) |
| 5 | [MediaEval 2025 Task A validation](https://github.com/mever-team/mediaeval2025-sid) | Repository `mever-team/mediaeval2025-sid@ad98b8c4`; the zip as served on 2026-12-01 (3,553,693,205 bytes, ETag `68555a02-d3d10e15`), pinned by the SHA-256 recorded at download | Not stated | `itw-sm-sid-val.zip` from `artifacts.mever.iti.gr` |
| 6 | [SID-Set](https://huggingface.co/datasets/saberzl/SID_Set), test split only | `test.zip`, Google Drive file `1_ivsEV5e14efuv93tJgXjWOondYnEC2G`, linked from `hzlsaber/SIDA@6b1c3aa9`; pinned by the SHA-256 recorded at download | CC BY 4.0 (card at `dc03ead5`) | `test.zip` |

- **Download size:** about 350 GB, plus SID-Set's test zip, whose size is
  not stated.
- **Where:** archives go under `/Volumes/veracity-data/data/tpb-v2/src/`,
  as fetched. Draw A's chosen files are copied byte for byte to
  `/Volumes/veracity-data/data/tpb-v2/A/<path>`.
- **Pinned at download:** SHA-256 of each fetched archive goes into
  SOURCES.md before the builder lists anything.
- **If a source can't be fetched** without signing in or accepting terms,
  it is dropped from draw A and the drop is reported. This mainly concerns
  SID-Set's zip on Google Drive.

### Sets, groups and labels

**AIGCGuard**
- **Sets:**
  - `aigcguard-real`: `AIGCGuard/real/`, real.
  - One AI set per generator, `aigcguard-<g>`:
    `AIGCGuard/fake_original/<g>/`, for the 20 generators below.
- **Group:** `aigcguard:<data_id>`, the file stem. A real photo and its
  twins share it.
- **The 20 generators:** dedicated text-to-image models and image
  products from 2025–26. Unified multimodal research models and models
  from before 2025 are left out.
  - `gpt-image-1.5`, `gpt-image-2`, `gemini-3.1-flash-image-preview`;
  - `doubao-seedream-4-0-250828`, `doubao-seedream-5-0-260128`;
  - `flux.2-dev`, `flux.2-dev-turbo`, `srpo`;
  - `qwen-image-2.0`, `qwen-image-2512`, `hunyuan-image-3.0`;
  - `hidream-o1`, `glm-image`, `z-image`, `z-image-turbo`;
  - `ernie-image`, `ernie-image-turbo`, `ideogram-4-fp8`,
    `longcat-image`, `fibo`.

**RRDataset**
- **Only `original/` is used.** `transfer/` and `redigital/` are not used
  in this read.
- **Sets:** `rrdataset-real` (`original/real_images/`) and `rrdataset-ai`
  (`original/ai_images/`).
- **Real photos,** if member names or a metadata file in the archive name
  their source:
  - only the news photos are kept (Reuters, AP, BBC, UN, ICRC);
  - COCO, CC3M and Unsplash photos are dropped.
  - If nothing names the source, every real photo is kept, under rule 5.
- **AI images,** if member names or a metadata file name the generator:
  - StyleGAN, ProGAN and the Chameleon part are dropped;
  - each remaining generator becomes its own set, `rrdataset-<g>`.
  - If nothing names the generator, `rrdataset-ai` is kept whole.
- **Group:** `rrdataset:<member>`. A file is its own group unless the
  archive pairs files, and then the pair is the group.

**MLLM-Generated**
- **Sets:** one per folder `images/<G>/<category>`:
  - AI: 4 generators × 3 categories (Hybrid, Structure and Texture
    Images);
  - real: the 3 categories of `images/Real/`.
- **Group:** `mllm:<category>/<stem>`, shared across `Real` and the
  generators.

**CSAFE**
- **Members:** only those under a `natural/` folder. The flat-field
  `blank/` shots are dropped.
- **Sets:** `csafe-iphone11`, `csafe-note10`, `csafe-s20` and `csafe-s21`.
  All are real only.
- **Group:** `csafe:<device folder>`, for example `csafe:iPhone11_3`.
  Shots of one scene by one phone stay in one draw.
- **Not fetched:** `iPhone12.zip` (kept for a later Part G) and
  `iPhone14.zip` (in the frozen split).

**MediaEval**
- **Sets:** `mediaeval-real` (`0_real/`) and `mediaeval-ai` (`1_fake/`).
- **Group:** `mediaeval:<member>`.
- **Probably ITW-SM's data.** The zip is named `itw-sm-sid-val`, and
  ITW-SM comes from the same group (CERTH's MeVer). ITW-SM's gated card
  says non-commercial research use and no redistribution. Draw A follows
  those terms: TPB publishes paths and hashes, not files.
  - If ITW-SM is added later, its files are checked against draw A by
    SHA-256 like any earlier manifest.

**SID-Set test**
- **Classes:** only real and fully synthetic, as the archive's folders or
  label file mark them. Tampered images are dropped.
- **Sets:** `sidset-real` and `sidset-synthetic`.
- **Dropped whole** if the archive does not separate the three classes.
- **Group:** `sidset:<member>`.

**Generator column:** the source's own folder or label name. Real files
get `real:<set>`.

## Not in draw A

- **AIGI-26, ITW-SM and Chameleon.** No access has been requested. They
  can be added only by a later addendum, to draw B, after the user obtains
  access personally.
- **AIGI-Now and TrueFake:** kept in reserve for draw B.
- **Part G:** not funded.

## Rule 5: where it applies, and how

**Applied to the real class of:** AIGCGuard, RRDataset, MLLM-Generated,
MediaEval and SID-Set. Their real photos come from sources that are
unstated or shared (Open Images, COCO, the web).

**Not applied to:**
- CSAFE, whose photos are the project's own captures;
- any AI class, since generated images are new files. Rules 3 and 4 catch
  exact copies.

**The hash:**
- **Decode:** Pillow decodes the first frame. For JPEG, it uses
  `draft("L", (128, 128))`.
- **Downscale:** convert to `L`, then resize to 32 × 32 with Lanczos.
- **Bits:** a 2-D DCT-II, keeping the top-left 8 × 8 coefficients. A bit
  is 1 where its coefficient is above the median of the 64. This is
  imagehash's `phash`, with the JPEG draft step added for speed. Both
  sides use the same code.
- **Near-duplicate:** a Hamming distance of 6 or less, the playbook's
  grouping threshold.

**Compared against:**
- **Training stores:** every real-labelled row (label `0`) of
  `data/store/*/manifest.tsv`, `land26store` and `or26store`. That is
  about 396,000 rows over 39 manifests today.
  - Stores of the excluded sources (OpenSDI, megalith-10m, Semi-Truths,
    Pico-Banana) are skipped by name, not opened.
- **Evaluation files:** the real files of rule 1's evaluation manifests
  that are on the share: TPB v1 `open` and its blind draws, `fresh8` to
  `fresh10`, and the frozen split.
  - The build report counts those it could not reach. Rules 1 to 3 still
    cover them.
- **Search:** the 64 bits are split into 7 chunks, which must hold any
  match within 6 bits. Each chunk is looked up exactly, and every
  candidate is checked in full.

## The 30% source cap

The cap is applied per class, after the 1,500 cap and the 100-file drop.
1. Find the source with the most files in the class. If it holds 30% of
   the class or less, stop.
2. Its target is `floor(3/7 × the other sources' files in that class)`.
3. Split the target across its sets in proportion to their sizes, with
   largest remainders.
4. Re-pick each of those sets from its eligible draw-A files with the new
   `n`, by v1's `pick`.
5. Go back to step 1.

A set cut below 100 files by the cap is kept, not dropped. The cap is not
a reason to drop a set.

## Format-controlled copies

These are made for every file of draw A, in both classes, including files
already in JPEG. The protocol scores the whole draw in both conditions.
Format-flagged sets enter the bar as these copies; the rest are reported
this way.
- **Decode:** Pillow, first frame. Apply `ImageOps.exif_transpose`.
- **Colour:** if the file embeds an ICC profile, convert to sRGB with
  `ImageCms`, perceptual intent. Then `convert("RGB")`.
- **Save:** JPEG, `quality=90`, `subsampling=2` (4:2:0), not optimised,
  not progressive.
  - The pixel size stays the same.
  - No EXIF, ICC, comment or other metadata is written.
- **Versions:** Pillow's and libjpeg's versions go into the build report.
- **Where:** `/Volumes/veracity-data/data/tpb-v2/A-fc/<path>`.
  - Each copy's SHA-256 is in a second manifest,
    `blind-a-fc.tsv.gz`, committed with draw A's.
