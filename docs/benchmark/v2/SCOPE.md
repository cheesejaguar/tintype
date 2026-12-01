# TPB v2: scope

Written 2026-12-01, to choose the sources of the next blind photo
benchmark. **Outcome:** the user approved the recommended sources, which
[ADDENDUM-1.md](ADDENDUM-1.md) fixes, and declined Part G's spend. TPB v1 has no unused files left after blind-4
([RESULT](../v1/tpb-blind4/RESULT.md)).

**How this was gathered:**
- **Sources read:** dataset cards, papers, repositories and Hugging Face,
  Zenodo, figshare and OpenRouter metadata.
- **Nothing downloaded, nothing spent.** No candidate image, archive or
  parquet file was downloaded. No gated terms were accepted.
- **Reserved sets not looked at:** OpenSDI, megalith-10m, Semi-Truths
  and Pico-Banana.
- **Blind files not opened:** no file on AGENTS.md's blind list.

Counts are from the cards and file listings on that day, before any
exclusion. The build will give the real numbers. The draft read and build
rules are in [PROTOCOL.md](PROTOCOL.md).

## Summary

1. **There is enough public data for a v2 draw, without spending.**
   - **Open-download sources:** about 14,000 real and 20,000 AI files in
     draw A. These are AIGCGuard, RRDataset, MLLM-Generated and CSAFE,
     with MediaEval and SID-Set as fill.
   - **The minimum is 8,000 per class.** The four core sources alone give
     about 8,600 real, which is too close to it.
   - **The three gated sources** would roughly double the draw.
2. **Public sets miss the newest generators**, in ways that matter for
   blindness:
   - **AIGCGuard and AIGI-26 are the best new sources.** Both appeared
     after GPTTrace flag-pec-v3's weights (2026-10-22).
   - **But neither lists these generators on its card:** GPT Image
     2.5/2.6, Nano Banana 2.1, Seedream 5.5, FLUX 3, Grok Imagine 2.0,
     MAI-Image 2.7, MiniMax H3 or Hy Image 3.5.
   - **Rapidata's benchmark holds them, but can't be used.** GPTTrace's
     card says it trained on "Rapidata 2024–26 generators".
3. **Covering those eight costs about $76** (300 images each, with
   content-matched real twins, as the optional Part G). All twelve current
   gaps cost about $120. Any of it needs a new yes: the earlier $50
   authorisation was for training data, and $2.89 of it is left.
4. **What the user is asked:** see
   [Decisions and approvals](#decisions-and-approvals-for-the-user) at the
   end.

## What makes a source usable

**A source is ruled out if:**
1. **Tintype has trained, calibrated or scored on it.**
   - **Checked against:** every store manifest's dataset and generator
     columns (`data/store/*/manifest.tsv`, `land26store`, `or26store`),
     [DATA.md](../../DATA.md), `docs/manifests/`, the TPB v1 manifests,
     batches 7 to 9, `src/fetch.rs`'s pins, and `git log --all`.
   - **One find:** Tintype's `frontier` and `frontier-heldout` training
     stores (Thermostatic/frontier-synthetic-images-2026) look like a
     repackaged Qwen-Image-Bench.
     - Their 18 generator names, at 1,000 images each, match
       Qwen-Image-Bench's one for one.
     - This was compared by names and counts, not by file.
     - Qwen-Image-Bench is out either way.
2. **A compared detector trained or calibrated on it**
   ([below](#what-the-compared-detectors-trained-on)). The bar is against
   GPTTrace, so its card decides.
3. **It is reserved** as a blind or clean set.
4. **Its terms bar this use.** Unsplash's dataset terms, for example, bar
   publishing comparison results.

**Risks recorded, not disqualifying:**
- **Shared real pools.** Real photos from COCO, ImageNet, LAION, FFHQ,
  CelebA or LSUN may be re-encoded copies of Tintype's training reals.
  - Protocol rule 5 (perceptual hash) catches those.
  - Where a source's reals are wholly from such a pool, only its AI side
    is used.
- **Format confound.** Where real photos are JPEG and AI images PNG, the
  protocol scores that set's bar row on JPEG q90 copies of both classes.
- **Other detectors' training.** Use by detectors other than the compared
  ones is noted, but not used to rule a source out.

## Ranked candidates

"Draw A" is the protocol's first read: half of each set's eligible
files, at most 1,500 per set and class, and no source above 30% of a
class.

| # | Source | Licence and access | Size on the card (real / AI) | 2025–26 generators | Real side | Draw A, expected (real / AI) | Cost | Main risks |
|---|---|---|---|---|---|---|---|---|
| 1 | [AIGCGuard](https://huggingface.co/datasets/ernie-research/AIGCGuard) `@2d57f861`, 2026-11-11 | HF licence field "other", **no licence text**; open download | 3,100 / 124,000 (40 generators × 3,100, caption twins) | GPT Image 1.5 and 2, Nano Banana 2 (gemini-3.1-flash-image-preview), Seedream 4.0 and 5.0, FLUX.2 dev, Qwen-Image 2.0 and 2512, HunyuanImage 3.0, HiDream O1, GLM-Image, Z-Image, ERNIE Image, Ideogram 4, LongCat, OmniGen2, and others | 3,100 caption-matched reals; source not stated | ~1,550 / ~6,000 (30% cap; about 300 each for the 20 generators Addendum 1 picks) | $0; 177 GiB tar in 20 GB parts | Licence unstated. All AI files are PNG and 95% of reals JPEG; the card itself warns of this, so its bar row is format-controlled. Real source unknown. Only 3,100 reals |
| 2 | [AIGI-26](https://huggingface.co/datasets/Kingsun250/AIGI-26) `@56a5945c`, 2026-11-23 (arXiv 2611.30236) | **Gated (manual)**; "exclusively for scientific research", no commercial use | Test 120,270 / 120,270 planned; **test split not uploaded yet** (11,902 files listed) | GPT-Image-2, Qwen-Image-3.0, Seedream-4.0, Nano-Banana-Pro, Midjourney V7, HunyuanImage-3.0, Z-Image-Turbo, GLM-Image, FLUX.2 klein, HiDream-O1, Krea-2-Turbo, Lumina-2, Janus-Pro, SANA-1.5, and others | Paired reals per generator; source not stated | Up to ~1,500 per set and class, cut to 30% | $0; ~13 GB listed so far | Not usable until the test split is up and access is granted. Four of its groups (Seedream-4.5, GPT-Image-1.5, Imagen-4-Ultra, Nano-Banana-2) reuse T2I-CoReBench images, public since 2025-09, so drop them. Real source unknown |
| 3 | [RRDataset](https://zenodo.org/records/14963880), 2025-07 (ICCV 2025) | CC BY 4.0 on Zenodo; its news photos are third-party | 10k / 10k originals, plus transmitted and re-digitised copies of each | SD 3.5 Large and FLUX.1 (2024); also DALL-E 3, Midjourney, SD 1.x | Reuters, AP, BBC, UN and ICRC photos (6k); COCO, CC3M and Unsplash (4k, **dropped**) | ~3,000 / ~4,000 (originals only; StyleGAN, ProGAN and its Chameleon part dropped) | $0; 22.3 GB | Generators are 2024 and older. An NTIRE 2026 team trained on it, though no compared detector did. Its transmitted and re-digitised copies are a free robustness condition (reported, no bar) |
| 4 | [ITW-SM](https://huggingface.co/datasets/dkarageo/itw-sm) `@3060094f`, 2026-06-08 | **Gated (manual)**; non-commercial research, no redistribution | 5,000 / 5,000 (test only) | Not stated | Verified Facebook, Instagram, LinkedIn and X accounts | ~2,500 / ~2,500 | $0; 3.6–7 GB | Labels come from the posting account, so some label noise. Generators unknown. Both classes JPEG, so no format confound |
| 5 | [MLLM-Generated Image Detection](https://huggingface.co/datasets/zr-zhang/MLLM-Generated-Image-Detection-Dataset) `@651a325f`, 2026-07-20 (FLUX.2 and Qwen added 2026-10-06; arXiv 2608.01258) | apache-2.0 tag plus a research-only clause; open | ~9,000 / ~36,100 | GPT Image 2 (9,048), Nano Banana 2 (9,055), FLUX.2 (9,000), Qwen Image 2.1 (9,000) | ~9,000, source not stated | ~1,500 / ~6,000 | $0; 50.3 GB | **Severe format confound** (AI PNG ~1 MB, reals JPEG ~0.1 MB), so its bar row is format-controlled. Published before GPTTrace v3, though not on its card |
| 6 | CSAFE Multi-camera Smartphone Image Database, the five archives other than iPhone 14 ([doi](https://doi.org/10.25380/iastate.26932084.v1)) | CC BY 4.0; open (figshare) | ~41,000 real (about half flat-field shots, which are dropped); no AI | – | iPhone 11 Pro, iPhone 12 Pro, Galaxy Note10, S20, S21; Ames, Iowa, June 2023 to May 2024 | Part P: 4 archives, ~3,600 real (30% cap). Part G: the iPhone 12 Pro archive | $0; 112 GB (zips of 17.6–28.8 GB) | Real-only, so it pairs with AI-only sets and Part G. Published 2024-09, so later crawls may hold it. Tintype's frozen split uses the iPhone 14 archive only |
| 7 | [Chameleon](https://github.com/shilinyan99/AIDE) (AIDE, ICLR 2025), 2024-12 | **By email to the authors, with a EULA**; academic only | 14,863 / 11,170 | None from 2025–26 (Midjourney, DALL-E 3, SD with LoRAs, from ArtStation, Civitai and Liblib) | Unsplash | ~6,000 / ~5,500 (by its four categories) | $0 | Access is the user's request to send. NTIRE teams trained on it, though no compared detector did. Overlaps RRDataset's Chameleon part, which is why that part is dropped there |
| 8 | [AIGI-Now](https://huggingface.co/datasets/Gaffeyzz/AIGI-Now) `@484b511`, 2026-10-15 (arXiv 2512.06746) | Not stated; the card asks for access, but the API shows it ungated | ~1,000 per generator | Nano Banana, GPT-4o, Jimeng, Kling, MiniMax, FLUX Pro, FLUX Krea, **FLUX Kontext** (in no other set) | COCO (**dropped**: a training pool) | AI only, ~4,000 | $0; 12.8 GB | Licence unstated. The only public FLUX Kontext source |
| 9 | [MediaEval 2025 synthetic image detection](https://github.com/mever-team/mediaeval2025-sid), validation split | Validation zip open; the test split needs a signed agreement; licence not stated | 5,000 / 5,000 | None stated beyond Midjourney, DALL-E 3 and Firefly | "In the wild", source not stated | ~2,500 / ~2,500 | $0 | Licence unstated; older generators |
| 10 | [SID-Set](https://huggingface.co/datasets/saberzl/SID_Set) `@dc03ead`, **test split only** | CC BY 4.0; the test zip is on Google Drive | ~20k real / 20k fully synthetic in the test split | FLUX.1 only | Open Images V7 | ~1,500 / ~1,500 | $0; test zip size not stated | A research run trained an experimental edit network on its train split (`5e8c5f07`), so only the test split is clean. Same group as So-Fake, whose Set Tintype trains on. Overlap not confirmed |
| 11 | [TrueFake](https://github.com/MMLab-unitn/TrueFake-IJCNN25), FORLAB part only | Repository CC BY 4.0; data on Google Drive | 30k FORLAB camera reals / 320k AI | FLUX.1, SD 3 (2024) | FORLAB phone and DSLR (its FFHQ part is dropped) | ~1,500 per set | $0 | Old generators. Shared Facebook, X and Telegram copies would make a further condition |

**Recommendation:**
- **Addendum 1 takes ranks 1, 3, 5 and 6** (open download).
- **It adds 9 and 10 as fill.** Under the 30% source cap, the four core
  sources give only about 8,600 real files, too close to the 8,000
  minimum.
- **It adds 2, 4 and 7 if the user obtains access** (AIGI-26 only once its
  test split is up).
- **It keeps 8 and 11 in reserve,** for draw B.

Within AIGCGuard, Addendum 1 lists the generators taken. They are the
2025–26 photoreal ones, about 20.

## Expected size of draw A

These are rough figures: before every exclusion, after the 1,500 per set
and class cap and the 30% source cap.

| Scenario | Sources (rank) | Real | AI | Generators from 2025–26 with ≥300 files |
|---|---|---|---|---|
| Core open | AIGCGuard (1), RRDataset (3), MLLM-Generated (5), CSAFE's four archives (6) | ~8,600 | ~14,300 | 4 from MLLM-Generated. AIGCGuard's ~20 get about 210 each under the cap |
| + fill | + MediaEval validation (9), SID-Set test (10) | ~14,400 | ~20,000 | ~24 (AIGCGuard's 20 reach about 300 each) |
| + the gated three | + AIGI-26 (2), ITW-SM (4), Chameleon (7) | ~30,000 | ~40,000 | ~35 |
| + Part G (Tier A) | + 8 generators × 300, 1,500 CSAFE twins | +1,500 | +2,400 | +8, none seen by either detector |

The protocol's minimum is 8,000 per class. The core-open row is too close
to it to count on after exclusions, so the fill is recommended.
AIGCGuard, AIGI-26 and Part G are all newer than GPTTrace v3's weights,
so they are new to GPTTrace.

## Ruled out

| Source | Why |
|---|---|
| AIGIBench, CNNDetection, So-Fake-OOD and -Set, OpenFake (core, test, and the 2026-11 reddit and civitai supplements), the WasItAIGenerated frontier bench, AI Detector Arena, NTIRE 2026, WildAIGC, MIRAGE, AIGenImages2026, ARForensics, GenImage++, Synthbuster, RAISE-1k, HDR+, FloreView, CSAFE iPhone 14 | Already trained on or scored by Tintype |
| Qwen-Image-Bench | Matches Tintype's `frontier` training stores (see above) |
| The playbook runs' own blind sets (land26, or26; Imagen 3 is blocked) | The benchmark README says v2 collects these, but both have been read at least twice (baseline and retrain gates) and hold only 60 images per generator. They stay where they are |
| Community Forensics Eval (CompEval) | Tintype scores it (the playbook's regression gates). GPTTrace calibrated its cutoff on it |
| **Rapidata text-to-image human-feedback benchmark** (`@1b4c3166`, ~60 models × ~1,450, AI only) | **GPTTrace trained on "Rapidata 2024–26 generators"** and reports in-distribution recall on "Rapidata 2026 generators (48 models)". It is the widest current-generator source, but not blind for GPTTrace |
| DailyBench, RealChain | GPTTrace calibrated its cutoff on them |
| DRAGON, ELSA (D³), open-image-preferences, ShareGPT-4o-Image, DiffusionDB | GPTTrace trained on them |
| T2I-CoReBench images | AI only. Very widely downloaded (≈400k a month), and reused inside AIGI-26 and RealDeg-Bench. Later GPTTrace models list it as training data |
| GenImage, DRCT-2M, WildFake, ImagiNet, ArtiFact, AI-GenBench, Co-Spy-Bench, AIGI-Holmes, FakeClue, LOKI, Fake2M, DiffusionForensics | Reals from shared pools (ImageNet, COCO, LSUN, FFHQ, CelebA, LAION) and 2023–24 generators. Several are standard training sets for other detectors. AI-GenBench and FakeClue also contain sets Tintype already uses |
| B-Free's extended Synthbuster | Its reals are RAISE-1k, already used |
| WildFC | Gated, and its labels come from fact-checks at about 92% precision: too noisy for a precision bar. Same authors as AIGenImages2026, a Tintype judge |
| Deepfake-Eval-2024 | Gated for evaluation only until May 2027. Only 1,975 images, of mixed modality |
| WildRF, SynthWildX, TWIGMA | Labels come from hashtags or post tags, or tweets need rehydrating. WildRF is a source inside AIGIBench |
| Kaggle "AI vs. Human-Generated" (2025) | Its reals are Shutterstock photos, and the test labels aren't public |
| Defactify 4 test | Same COCO reals and five generators as the train split Tintype trained on |
| REALIS (arXiv 2609.32734) | Not released ("upon acceptance") |
| Unsplash Lite and Full | The dataset terms bar publishing comparison results |
| Wikimedia Commons, Flickr CC0 (megalith-small), PD12M as a real side | GPTTrace trained on all three |
| VISION, Forchheim | Community Forensics trained on them (as the frozen split found) |
| GPT-Image-2 Twitter, Goku prompt hubs, gpt-image-2 zq10k, BLIP3o × gpt-image-2.5 and similar | AI only, with attribution unverified. Some files were edited after generation, and some sets were made as training data |

## What the compared detectors trained on

| Detector | Training data | Calibration and threshold | What it means for v2 |
|---|---|---|---|
| **GPTTrace flag-pec-v3** (weights 2026-10-22; [ONNX card](https://huggingface.co/nakas/gpttrace-img-flag-pec-v3-onnx/blob/197d072c7ff2e41d53f5e23b57e16c9e0d9ba042/README.md)) | **Reals:** megalith (Flickr CC0), PD12M, Wikimedia Commons (including post-2022 phone photos). **AI:** VAE round-trips and local edits of those photos, Rapidata 2024–26 generators, DRAGON, ELSA, open-image-preferences, nano-banana, ShareGPT-4o-Image, DiffusionDB, Midjourney v6 recaps, Z-Image. 743k samples | The 3.562 offset flags 3% of real photos, averaged over the reals of AIGIBench, Community Forensics eval, MIRAGE, OpenFake, NTIRE 2026, DailyBench, RealChain and So-Fake-OOD | Avoid all of these as sources, and avoid Commons, Flickr CC0 and PD12M as real sides. Sources first published after 2026-10-22 are unseen by construction. That set is the protocol's GPTTrace-unseen subset |
| Community Forensics 384 | Its full set: 2.7M images from 4,782 generators. Reals from LAION, ImageNet, CelebA, COCO, LandscapesHQ, FFHQ, IMD2020, AFHQv2, VISION, Forchheim, MetFaces | Not stated | Reported only, no bar. Its eval set holds RAISE |
| SwinV2 (`haywoodsloan/ai-image-detector-deploy`) | `haywoodsloan/ai-images` (gated): scraped Reddit AI-art and photo subreddits, Pexels and the National Gallery of Art | A random test split | Reported only. Reddit and Pexels real sides are not blind for it |

**Caveats on the GPTTrace record:**
- **The pinned weight revision has no README.** The card above sits on the
  ONNX export, written 2026-11-01.
- **Its training dataset's history was squashed** on 2026-11-21, after
  licence-barred images were removed. The snapshot used for training
  can't be recovered.
- **Newer GPTTrace checkpoints add more sources:** `pec-v5c` (2026-11-16)
  and `v7` (2026-12-01), both without cards. Their mixes list OpenSDI,
  Co-Spy-Bench, DailyBench, T2I-CoReBench, SID-Set and TGIF among others.
  - The protocol pins v3.
  - Any switch to a newer GPTTrace needs a new contamination check.

## Current generators: Tintype's training and public sets

**In Tintype's training stores now** (generated rows by generator name,
summed over stores):
- **About 1,000 or more each:** GPT Image 1 (2,787), GPT Image 1.5
  (1,225), gpt-image-2 (1,645), Nano Banana (1,637), Nano Banana Pro
  (1,019), Nano Banana 2.0 (1,000), Imagen 4 (2,600+), Seedream
  4.0/4.5/5.0 (≈1,100 each), FLUX.2 pro and max (1,000 each), FLUX.2
  dev and klein (≈2,300), Qwen-Image variants (≈3,300, plus 2,000
  Qwen-Image-Edit edits), HunyuanImage 3.0
  (1,000), GLM-Image (1,000), Ideogram 3 (≈1,400), Z-Image Turbo
  (≈1,250).
- **Thin:** Nano Banana 2.1 (508), MAI-Image 2.7 (491), Recraft v3 (375),
  Midjourney 7 (254), Grok Imagine (53), FLUX Kontext (39).
- **None:** GPT Image 2.5/2.6, FLUX 3, Seedream 5.5, Qwen Image 3, Grok
  Imagine 2.0, MiniMax H3, Hy Image 3.5, Krea 2, Recraft V4.x, Muse.

Images of a generator Tintype has trained on are still blind if the files
are new, as in v1. But a v2 that only re-tests known generators says
little about the newest ones.

**The gaps.** These generators are available on OpenRouter and in no
usable public set: none of them is in AIGCGuard, AIGI-26 or
MLLM-Generated, and Rapidata is ruled out.

| Generator | On OpenRouter since | Also in |
|---|---|---|
| GPT Image 2.6 Sunburst (or 2.5) | 2026-11-04 (2.5: 2026-09-09) | Rapidata only (ruled out) |
| Nano Banana 2.1 | 2026-10-06 | Rapidata only |
| Seedream 5.5 | 2026-11-12 | Rapidata only |
| FLUX 3 Image | 2026-10-01 | Rapidata only |
| Grok Imagine Image 2.0 | 2026-08-11 | Rapidata only |
| MAI-Image 2.7 | 2026-11-17 | none |
| MiniMax H3 Image | 2026-11-10 | Rapidata only |
| Hy Image 3.5 (Tencent) | 2026-10-05 | none |
| Qwen Image 3 | 2026-08-05 | AIGI-26 (gated, not uploaded) |
| Krea 2 Large | 2026-07-20 | AIGI-26 Krea-2-Turbo (gated) |
| Recraft V4.1 | 2026-05-13 | Rapidata only |
| Meta Muse Image | 2026-08-26 | Rapidata only |

**No route at all:**
- **Midjourney V7 and V8:** there is no API. AIGI-26 has V7.
- **FLUX Kontext:** OpenRouter no longer lists it. AIGI-Now has it.
- **Imagen 4:** the Bifrost key returns 403 for Imagen models.

## Generation spend estimate (Part G, optional)

**Design:**
- **Real photos:** 300 CSAFE iPhone 12 Pro natural-scene photos, each
  captioned once. Every generator makes one t2i image per caption, at the
  closest aspect ratio.
- **Real side:** those 300 photos plus 1,200 more from the same archive
  (1,500 in all).
- **Every image is blind.** None trains anything.

**Prices:**
- **Measured:** land26's pilot on 2026-11-28 logged the actual per-request
  cost for Nano Banana 2.1, MAI-Image 2.7, gpt-image-2 and Gemini 3 Pro
  Image.
- **Estimated:** the others come from OpenRouter's public model list
  (pricing per image token), at about 4,100 tokens per megapixel. That rate
  reproduces published flat prices: $0.04 for Recraft V3 and for
  Seedream 4.5, and $0.03 for FLUX.2 pro.

| Generator | Per image | 300 images |
|---|---|---|
| GPT Image 2.6 Sunburst | ~$0.04 (assumed; gpt-image-2 measured $0.010 at the default quality, and high quality could be ~$0.13) | $12.00 |
| Nano Banana 2.1 | $0.036 (measured) | $10.80 |
| Seedream 5.5 | ~$0.020 | $6.00 |
| FLUX 3 Image | ~$0.041 | $12.30 |
| Grok Imagine Image 2.0 | ~$0.040 | $12.00 |
| MAI-Image 2.7 | $0.029 (measured) | $8.70 |
| MiniMax H3 Image | ~$0.016 | $4.80 |
| Hy Image 3.5 | ~$0.007 | $2.10 |
| Qwen Image 3 | ~$0.030 | $9.00 |
| Krea 2 Large (Medium: ~$0.030) | ~$0.060 | $18.00 |
| Recraft V4.1 | ~$0.035 | $10.50 |
| Meta Muse Image | ~$0.010 | $3.00 |
| Captions, 300 photos (`gemini-3.1-flash-lite`) | ~$0.00045 | $0.14 |

**Tiers.** Each total adds 10% for refusals and retries. land26 saw one
refusal in four for MAI.

| Tier | Generators | Total |
|---|---|---|
| **A: the gaps with no usable source** | The first eight rows | **≈ $76** |
| B: A, plus Qwen Image 3 and Krea 2 Large | Ten | ≈ $106 |
| C: every row | Twelve | ≈ $120 |
| At the playbook's 500 per generator instead of 300 | – | A ≈ $126, C ≈ $200 |

**What the estimate doesn't settle:**
- **Prices are estimates until a pilot.** The playbook's pilot (4 per
  generator here, as land26 did) sets the real figure before scaling.
  GPT Image 2.6's quality setting is the largest uncertainty.
- **Terms are checked per provider before its pilot.**
  - Nothing trains on Part G, so training bans (xAI, BFL, Recraft) don't
    apply.
  - A ban on testing would apply: Riverflow has one and is not used.
  - Krea, Tencent, MiniMax and Meta are unchecked.
- **Redistribution.** Part G files are published only after the read,
  where the provider allows it. Otherwise only hashes are published, and
  v2's Part G can't be rebuilt by others.
- **Route.** The route is OpenRouter, the same key as land26 and or26.
  Its current balance was not checked.

## Decisions and approvals for the user

1. **Approve the draft protocol**, or change it. It is registered only
   then. **The choices in it to confirm:**
   - **Draw size:** draw A is half of each set, with draw B kept for the
     next candidate.
   - **Minimum:** 8,000 per class.
   - **Format control:** format-confounded sets are scored on JPEG q90
     copies in the bar row.
   - **Comparator:** GPTTrace pinned at v3.
2. **Approve the source list (Addendum 1):** ranks 1, 3, 5 and 6, or a
   different set. AIGCGuard has no licence text. Using it means accepting
   that, or asking its authors first.
3. **Access requests only the user can make:**
   - AIGI-26 (manual approval; also wait for its test split);
   - ITW-SM (manual approval);
   - Chameleon (an email to the authors, with a EULA).

   Each is optional.
4. **Building draw A.** This reads the earlier blind manifests (blind-1 to
   blind-4 and FS-3), for paths and hashes only. It downloads about 375 GB
   to the share, without spending; the share has 2.6 TB free.
   - AIGCGuard: 190 GB, as a whole tar.
   - RRDataset: 22 GB.
   - MLLM-Generated: 50 GB.
   - CSAFE: five archives, 112 GB.
   - Plus the MediaEval and SID-Set test zips, whose sizes are not stated.
5. **Part G spend (optional):** about $76 for Tier A, up to about $120 for
   Tier C, after a pilot. It is new money: it is not covered by the
   earlier authorisation.
6. **The read,** once. It scores v0.6.0 (`--precise` and default) and
   candidate C (PR #69's spec, at 0.5 and at its own t₂-rule cutoff t_C)
   against GPTTrace. C's t_C and any other candidate are committed before
   draw A's build starts. One read then decides which spec it supports
   (PROTOCOL.md, "The bars").
7. **Merging** this PR, and later any README or website copy that cites a
   v2 bar.
