# Sourcing: where TPB v3's images can come from

Read on 2026-12-23 for [PROTOCOL.md](PROTOCOL.md), step 3. Dataset cards,
papers, licences, terms, prices and file listings only.

**No image was downloaded or looked at.** Every "usable" count is an
estimate from metadata, before near-duplicate checks. Expect some to fall.

## The answer

**100,000 is not reachable with the sources found.** The most v3.0 can
honestly hold is about 66,000 files from sources open to us now, or about
87,000 if every decision below is a yes.

| Generation budget | Open sources only | Every decision a yes |
|---|---|---|
| $0 | 58,000 | 76,000 |
| $140 | 64,500 | 82,000 |
| $600 | **66,000** | **87,000** |
| $960 | 66,000 | 87,000 |

- **Real photos set the limit, not money.** v3 needs 44,000 unique real
  images. We found about 24,200 from open sources and 36,400 with every
  yes.
- **$600 buys everything that can be bought.** That is about $330 for the
  open case and $560 for the other, each with 10% spare. $960 adds no files.
- **20,000 of each total are journey copies.** Unique images run from 38,000
  to 67,000.
- **At $0 the size is misleading.** Every newly made image would come from
  an open-weights model, not from what people use most.

How the totals are built is [at the end](#how-the-totals-are-built).

## How to read the tables

- **Open now:** the licence allows this use, the label passes PROTOCOL.md's
  table, and nothing has to be signed. Share-alike licences count as open.
- **With a yes:** adds sources that need one of the
  [decisions](#decisions-needed), mostly non-commercial, research-only or
  missing licences.
- **Caps:** no source was counted for more than about 30% of a photo cell
  where that could be avoided. The caps are judgement calls.
- **Overlap:** none of the sources counted is named in
  [DATA.md](../../DATA.md) or v2's [SCOPE.md](../v2/SCOPE.md) as training
  data. The training manifests themselves could not be read, because the
  data volume is unavailable. **Every source must pass PROTOCOL.md's overlap
  checks before use.** GPTTrace trained on Wikimedia Commons, so sources
  mirrored there are marked.

## Rules that removed images

Four registered rules cost the most:

1. **"A shared photographer is one group" makes CSAFE open-only.** Its
   readme does not name its photographers or say who used which phone, so no
   two of its photos can be shown to be independent. Pilot groups go to open,
   and the pilot uses this archive. About 4,650 phone photos exist, but only
   about 3,500 fit once open is held to 20%.
2. **Single-team sources fall into one split whole.** This applies to the
   invasive-plants set, PASCALRAW, RawNIND and any one-artist source. Counts
   hold, but the 20/50/30 shares will be uneven.
3. **The July 2022 date rule** removes PKU-PosterLayout, first published in
   March 2023. Crello's templates pass only if matched to its 2021 release.
4. **An uploader's word is not a label.** This removes two large AI sets,
   [winrisef](https://huggingface.co/datasets/winrisef/gpt-generated-image-collection)
   (20,416) and
   [JoyCN](https://huggingface.co/datasets/JoyCN/ai-generated-ecommerce-images)
   (6,031).

## Real grid (26,000)

| Cell | Target | Open now | With a yes | Gap after every yes |
|---|---|---|---|---|
| Phone originals, 2022 or later | 6,000 | 3,500 | 3,500 | **2,500** |
| Screenshots containing real photos | 3,000 | 3,000 | 3,000 | 0 |
| Heavy phone processing | 2,500 | 1,500 | 1,500 | **1,000** |
| News and events | 2,500 | 1,600 | 2,350 | 150 |
| Camera with RAW | 2,000 | 1,200 | 2,000 | 0 |
| Digital art and illustration | 2,000 | 1,900 | 2,000 | 0 |
| Memes and text overlays | 1,500 | 1,500 | 1,500 | 0 |
| Products, listings, property | 1,500 | 1,500 | 1,500 | 0 |
| Heavily edited by people | 1,500 | **0** | 1,500 | 0 |
| Scans, prints, documents | 1,300 | 600 | 1,300 | 0 |
| Posters, graphics, logos | 1,200 | 800 | 1,200 | 0 |
| Wrongly flagged by detectors | 1,000 | **0** | **0** | **1,000** |
| **Total** | **26,000** | **17,100** | **21,350** | **4,650** |

### Phone originals, 2022 or later

| Source | Licence and access | Usable | Label basis | Overlap risk and limits |
|---|---|---|---|---|
| [CSAFE](https://doi.org/10.25380/iastate.26932084.v1) `iPhone12.zip` | CC BY 4.0, open, download approved | ~4,000 exist; ~630 fit in open | Authors' own captures, June 2023 to May 2024 | Sister phones were used in v2 draw A. Night mode and Smart HDR were off |
| [Invasive plants](https://zenodo.org/records/23473624) | CC BY 4.0, open | ~1,000 of 7,269 | Authors' own captures, September 2026 | iPhone 17 Pro Max and Redmi Note 12; one subject type |
| [Panoramax, MapComplete instance](https://panoramax.mapcomplete.org) | CC BY-SA 4.0, open | ~1,800 of 98,983 | Capture data in the file | Samsung, Google, Xiaomi and others. **None of 32 files matched its recorded original size**, so the server changes files. Must be checked before the label counts |
| [Lhong 1919](https://doi.org/10.6084/m9.figshare.34943020.v1) | CC BY 4.0, open | 61 | Authors' own captures, January 2024 | Published after GPTTrace |

**Gap:** 2,500, mostly untouched Samsung and Google originals.

### Heavy phone processing

| Source | Licence and access | Usable | Label basis | Overlap risk and limits |
|---|---|---|---|---|
| Panoramax, MapComplete instance | As above | ~1,500, a weak estimate | As above | Zoom and low-light shots found by EXIF. Dark sky does not prove night mode ran |

**Gap:** 1,000, including **all portrait-mode photos**. The one labelled
source found, [PIQ23](https://corp.dxomark.com/data-base-piq23/), needs a
form naming an institution and its head of department.

### News and events

| Source | Licence and access | Usable | Label basis | Overlap risk and limits |
|---|---|---|---|---|
| [NASA library](https://images-api.nasa.gov), HQ and KSC, 2022–26 | Generally not copyrighted, open | 750 | Agency photographers | **Probably mirrored on Commons** |
| [LADI v2](https://huggingface.co/datasets/MITLL/LADI-v2-dataset) | CC BY 4.0, open | 750 | Civil Air Patrol flights, 2015–23 | Floods and storms from the air |
| [Mahakumbh Mela 2025](https://doi.org/10.17632/xmf482njn2.1) | CC BY 4.0, open | 100 | Authors' own captures | One event |
| [MEDIC](https://doi.org/10.5281/zenodo.6625120) | **Needs a yes:** CC BY-NC-SA 4.0 by its card (Zenodo says CC BY) | 750 | Published 2021 | Mostly Twitter images whose posters gave no licence |

**Gap:** 150 by count. By content it is much worse: **press photos,
protests, sport and politics are close to zero.**

### Camera with RAW originals

| Source | Licence and access | Usable | Label basis | Overlap risk and limits |
|---|---|---|---|---|
| [raw.pixls.us](https://raw.pixls.us) | 1,874 of 2,020 files CC0, open | 900 | RAW file | One per camera model |
| [RawNIND](https://doi.org/10.14428/DVN/DEQCIM) | CC BY-SA 4.0, open | 300 | RAW file | Its predecessor is on Commons |
| [PASCALRAW](https://purl.stanford.edu/hq050zr7488) | **Needs a yes:** CC BY-NC-SA 3.0 | 600 | RAW file | One camera, 2014–15 |
| [PPR10K](https://github.com/csjliang/PPR10K) | **Needs a yes:** non-commercial research | 600 | RAW file | Portraits |

**Gap:** none by count. Few of these cameras are from 2022 or later.

### Digital art and illustration

| Source | Licence and access | Usable | Label basis | Overlap risk and limits |
|---|---|---|---|---|
| [ESO](https://www.eso.org/public/images/archive/search/?adv=&type=Artwork), NOIRLab and ESA/Hubble artwork | CC BY 4.0, open | 500 | Observatory release before July 2022 | **High: many are on Commons.** Drop those |
| [OpenGameArt](https://opengameart.org) | Open licences, set per item | 850 | Posted before 2022 | Game assets, many small |
| [Hypersim](https://github.com/apple/ml-hypersim) | CC BY-SA 3.0, open | 450 | Artist-built scenes, published before 2022 | Rendered rooms |
| [Pepper&Carrot](https://www.peppercarrot.com) | CC BY 4.0, open | 100 | Named artist, dated | One artist |
| [Anita](https://github.com/zhenglinpan/AnitaDataset), [xkcd](https://xkcd.com/license.html) | **Needs a yes:** mostly non-commercial | 100 | Named makers | |

**Gap:** none by count, but only about 680 are ordinary illustration.

### Memes and text overlays

| Source | Licence and access | Usable | Label basis | Overlap risk and limits |
|---|---|---|---|---|
| [Memotion 7k](https://doi.org/10.5281/zenodo.3960165) | CC BY 4.0, open | 1,500 here, 1,500 in the user-mix | Released July 2020 | The depositor did not own the pictures. Nothing after 2020 |

**Gap:** none by count.

### Products, listings and property

| Source | Licence and access | Usable | Label basis | Overlap risk and limits |
|---|---|---|---|---|
| [GeoDE](https://huggingface.co/datasets/MLap/GeoDE) | CC BY 4.0, open | 450 of 61,940 | Commissioned photos, 2022 | Small files: median width 480 pixels in the mirror |
| [Open Food Facts](https://world.openfoodfacts.org) | CC BY-SA, open | 450 | Uploads before July 2022 only | Pack art |
| [Dollar Street](https://huggingface.co/datasets/iamshnoo/dollarstreet) | CC BY 4.0, open | 450 | Gapminder's photographers | Widely reused |
| [BDryFish](https://doi.org/10.57760/sciencedb.25907) | CC BY 4.0, open | 150 | Authors' own captures, 2025 | Market stalls |

**Gap:** none by count. True marketplace and estate-agent photos: none.

### Screenshots containing real photos

Rendered by us: 3,000 unused GeoDE photos inside our own page layouts, as in
the pilot. The AI class uses the same layouts. **Gap:** none by count. No
openly licensed set of screenshots taken by people was found.

### Heavily edited by people

| Source | Licence and access | Usable | Label basis | Overlap risk and limits |
|---|---|---|---|---|
| [GIER](https://sites.google.com/view/gierdataset) | **Needs a yes: no licence stated** | 2,000 | Published 2020 | Edits from Reddit and Zhopped requests |
| [RTM](https://github.com/DrLuo/RTM) | **Needs a yes:** "Non-commercial academic research purposes only" | 1,300 | Authors describe manual editing | Text edits only |

These 3,300 also fill the user-mix's "partly edited" row. **Gap:** all of it
without a yes. RealEdit and PS-Battles fit better, but they are lists of
Reddit links, which this protocol treats as social media scraping.

### Scans, prints and documents

| Source | Licence and access | Usable | Label basis | Overlap risk and limits |
|---|---|---|---|---|
| [DocLayNet](https://huggingface.co/datasets/docling-project/DocLayNet) | CDLA-Permissive-1.0 in the card's text (its tag says "other"), open | 300 | Published 2022; the exact date must be checked | Digital pages, not scans |
| [Digital Commonwealth](https://www.digitalcommonwealth.org), ephemera | Creative Commons items only; the exact licence is still to be read | 300 | Library record | Some may be on Commons |
| [Science Museum Group](https://collection.sciencemuseumgroup.org.uk), prints | **Needs a yes:** mostly CC BY-NC | 200 | Museum record | Rate limited |
| [RVL-CDIP](https://huggingface.co/datasets/aharley/rvl_cdip) | **Needs a yes:** licence is only "other" | 500 | Published 2015 | Real names may appear: use safer classes and screen |

**Gap:** none by count. Modern paper photographed on a phone is missing.

### Posters, graphics and logos

| Source | Licence and access | Usable | Label basis | Overlap risk and limits |
|---|---|---|---|---|
| Digital Commonwealth, posters | As above | 300 | Library record | As above |
| [Crello](https://huggingface.co/datasets/cyberagent/crello) | CDLA-Permissive-2.0, open | 500 | Only items matched to the 2021 release | Stock photos inside |
| Science Museum Group, posters | **Needs a yes:** mostly CC BY-NC | 500 | Museum record | Low |
| [Wellcome Collection](https://wellcomecollection.org), posters | **Needs a yes:** CC BY-NC | 180 | Library record | Low |

**Gap:** none by count. **Logos: none.** The V&A's posters are out, because
its API terms bar keeping copies for more than four weeks.

### Wrongly flagged by detectors

**None, and none can be sourced.** No public list exists, and choosing them
means running detectors, which would bias the set against those detectors.
**Recommendation:** drop the cell and report such images as a slice after
scoring.

## User-mix, real half (18,000)

| Content | Target | Open now | With a yes | Sources | Gap after every yes |
|---|---|---|---|---|---|
| People and portraits | 3,960 | 1,000 | 2,080 | Dollar Street 500, NASA crews 500; yes: PPR10K 1,080 | **1,880** |
| News, events, politics | 2,700 | 800 | 1,600 | NASA 800; yes: MEDIC 800 | **1,100** |
| Screenshots of posts or chats | 2,160 | 0 | 2,160 | yes: our own renders with invented names and text | 0 |
| Memes, posters, infographics | 1,800 | 1,500 | 1,780 | Memotion 1,500; yes: spare posters 280 | 20; infographics are 0 |
| Products, listings, damage | 1,800 | 1,800 | 1,800 | GeoDE, Open Food Facts and Dollar Street 1,300; LADI 500 | 0; insurance-type damage is ~0 |
| Art, illustration, 3D | 1,800 | 0 | 1,800 | yes: [Danbooru](https://huggingface.co/datasets/deepghs/danbooru2024-sfw) uploads before 2022 | 0, but anime only and with no licence from the artists |
| Partly edited | 1,800 | 0 | 1,800 | yes: GIER and RTM | 0 |
| Animals, nature, food | 1,440 | 1,440 | 1,440 | [iNaturalist](https://github.com/inaturalist/inaturalist-open-data) CC0 and CC BY uploads before July 2022; GeoDE | 0; some iNaturalist photos are on Commons |
| Documents (synthetic) | 540 | 540 | 540 | Our own templates, or [FATURA](https://zenodo.org/records/10371464) (CC BY 4.0) | 0 |
| **Total** | **18,000** | **7,080** | **15,000** | | **3,000** |

Licences and label bases are those in the tables above.

## User-mix, AI half (12,000)

"Collected" means the dataset's authors made the images and name the model,
or the generator's own log does.

| Content | Target | Collected, open | Collected, with a yes | Must be generated, at least |
|---|---|---|---|---|
| People and portraits | 2,640 | 2,640 | 2,640 | 0 |
| News, events, politics | 1,800 | 0 | 0 | **1,800** |
| Screenshots of posts or chats | 1,440 | 200 | 200 | **1,240** |
| Memes, posters, infographics | 1,200 | 644 | 800 | 400 |
| Products, listings, damage claims | 1,200 | 0 | 988 | 212 |
| Art, illustration, 3D | 1,200 | 1,200 | 1,200 | 0 |
| Partly edited | 1,200 | 1,200 | 1,200 | 0 |
| Animals, nature, food | 960 | 0 | 960 | 0 |
| Documents (synthetic) | 360 | 300 | 360 | 0 |
| **Total** | **12,000** | **6,184** | **8,348** | **3,652** |

**Main sources**

| Source | Licence and access | What it holds | Limits |
|---|---|---|---|
| [BAFIS](https://doi.org/10.5281/zenodo.14025070) | CC BY 4.0, open | 21,140 portraits from five 2024 models | Old models |
| [Synthetic identity faces](https://huggingface.co/datasets/willalexm/synthetic-identity-faces) | CC BY 4.0, open | 1,897 identities, Qwen-Image-2512 | Published after GPTTrace |
| [Zenodo 17969600](https://doi.org/10.5281/zenodo.17969600) | CC BY 4.0, open | 2,000 people, GPT Image 1 | |
| [SynCred-Bench](https://huggingface.co/datasets/thu-coai/SynCred-Bench) | Apache-2.0, open | 600 fake notices, chats and news screens, GPT Image 2 | |
| [TASTE](https://huggingface.co/datasets/purvanshi/TASTE) | MIT, open | 644 designs, four generators | |
| [Felix Midjourney archive](https://huggingface.co/datasets/wafflefan/felix-midjourney-archive) | CC0, open | 32,477 images with the creator's own export log | One creator, so one split |
| [GEditBench v2 outputs](https://huggingface.co/datasets/GEditBench-v2/GEditBench-v2-CandidatesGallery) | MIT, open | 16 editors, ~1,200 images each | The same ~1,200 inputs for every editor |
| [DaRo-MD](https://huggingface.co/datasets/ZeyuJiang1/DaRo-MD), [TextRich](https://huggingface.co/datasets/Shuyiww/TextRich) | **Need a yes: no licence stated** | Mostly GPT Image 2 | |
| [FraudBench](https://huggingface.co/datasets/TristanYan/FraudBench) | **Needs a yes:** CC BY-NC-SA 4.0 | 988 fake-damage scenes | |

**On the proposal's budgets:** 12,000 images at today's average price, about
$0.028, cost about **$330**. With the open generator grid at $215, that is
$545, so $600 does pay for all of them.

**The real half is the limit.** At 40% AI, the real images above support
only 4,720 AI images from open sources, or 10,000 with every yes. Of those,
about 3,100 and 2,900 must be generated.

**Collected images lag.** They are mostly GPT Image 2, Qwen and 2024 models.
About 1,300 of the people images should be made fresh with current models.

## Generator grid

### Corrections to the list

- **Shut down:** GPT Image 1.x and DALL-E 3
  ([OpenAI](https://developers.openai.com/api/docs/deprecations)), and
  Imagen 3/4
  ([Google](https://ai.google.dev/gemini-api/docs/deprecations)). Only
  existing public images can fill these 800.
- **Shutting down:** GPT Image 2, on **10 February 2027**. Make it first.
- **Testing barred, so left out under PROTOCOL.md:** Kling Image 4.0
  ([terms](https://kling.ai/docs/user-policy), 3.1(w)) and Adobe Firefly
  ([terms](https://www.adobe.com/legal/terms.html), 17(C)). The Adobe clause
  was read through a page summary, so its wording needs a direct check.
- **Terms not read:** Midjourney, xAI, Canva and Reve refused automated
  reading. A person must read them before use.
- **Two models under one name:** GPT Image 2.6 and 2.5 are each Flare and
  Sunburst; "Nano Banana 2 / Pro" is two models, and Pro costs twice as much.
- **Newer versions exist:** Ideogram 4.6 and Krea 3.

### The 28 named generators

Prices are per image at about 1 megapixel. Release dates marked † come from
press or a listing, not the provider.

| Generator | Target | Released | Route | Price | Terms on testing | Honest count |
|---|---|---|---|---|---|---|
| GPT Image 2.6 (Flare, Sunburst) | 600 | 2026-11-04 | OpenRouter | $0.032 | Benchmarking allowed | 600 |
| GPT Image 2.5 (Flare, Sunburst) | 600 | 2026-09-08 | OpenRouter | $0.010 | Benchmarking allowed | 600 |
| GPT Image 2 | 600 | 2026-04-21 | OpenRouter | $0.010 | Benchmarking allowed | 600 |
| Nano Banana 3 | 600 | 2026-12-08 | OpenRouter | $0.034 | No bar found | 600 |
| Nano Banana 2.1 | 600 | 2026-10-06 | OpenRouter | $0.034 | No bar found | 600 |
| Nano Banana 2 / Pro | 600 | 2026-05-28 | OpenRouter | $0.067 / $0.134 | No bar found | 600 |
| MAI-Image-2.7 | 600 | 2026-11-17† | OpenRouter | $0.029 | No bar found | 600 |
| Muse Image 2 | 600 | 2026-12-16† | OpenRouter | $0.010 | No bar found; bars benchmarks that promote a rival | 600 |
| Seedream 5.5 | 600 | October 2026 | OpenRouter | $0.020 | No bar found; bars removing labels | 600 |
| FLUX 3.1 Image | 600 | 2026-12-03 | OpenRouter | $0.0225 to 31 December, then $0.03 | No bar found; bars removing credentials | 600 |
| FLUX 3 Image Klein | 600 | 2026-10-15 | OpenRouter | $0.009 | As FLUX 3.1 | 600 |
| Hunyuan (Hy Image 3.5 preview) | 400 | 2026-09-22† | OpenRouter | ~$0.007, inferred | No bar found | 400 |
| Recraft V4.1 | 400 | 2026-05-14† | OpenRouter | $0.035 | No bar found; bars removing metadata | 400 |
| Krea 2 (medium) | 400 | 2026-05-12† | OpenRouter | $0.030 | No testing clause found | 400 |
| Qwen-Image-2.1 | 600 | 2026-09-21 | [Open weights](https://huggingface.co/Qwen/Qwen-Image-2.1) | $0 | Research or evaluation only | 600 |
| SDXL fine-tunes | 600 | 2023–25† | Open weights, each to be named | $0 | Read each licence | 600 |
| Z-Image-Turbo | 400 | 2025-11-25† | [Open weights](https://huggingface.co/Tongyi-MAI/Z-Image-Turbo), Apache-2.0 | $0 | None | 400 |
| FLUX.1 / FLUX.2 dev | 600 | 2024-07† / 2025-11† | Weights need a click. FLUX.1 images: BAFIS, [HPDv3](https://huggingface.co/datasets/MizzenAI/HPDv3) (MIT) | $0 | – | 600, FLUX.1 only |
| GPT Image 1.x / DALL-E 3 | 400 | Shut down | BAFIS, Zenodo 17969600 | $0 | – | 400, people only |
| Imagen 3/4 | 400 | Shut down | [UniGenBench](https://huggingface.co/datasets/CodeGoat24/UniGenBench-Eval-Images), no licence stated | $0 | – | 0; 400 with a yes |
| Ideogram 4.6 | 400 | 2026-11-19 | Own API, needs an account | $0.030 | No bar found | 0; 400 with a yes |
| MiniMax-H3-Image | 400 | 2026-11-10 | OpenRouter | $0.022 | Weights licence excludes the USA, EU, UK and South Korea; hosted use unclear | 0; 400 with a yes |
| Grok Imagine 2.0 | 600 | 2026-08-07† | OpenRouter | $0.040 | **Not read** | 0; 600 with a yes |
| Canva (Craft) | 400 | 2026-10-22 | Preview API, needs an account | $0.030 | **Not read** | 0; 400 with a yes |
| Reve 2.1 | 400 | 2026-07-09† | Resellers | $0.20–0.25† | **Not read** | 0; 400 with a yes |
| Midjourney V9 | 600 | 2026-12-09† | By hand, subscription | not priced | **Not read** | 0; 600 with a yes |
| Kling Image 4.0 | 400 | 2026-11-17† | – | – | **Barred** | 0 |
| Adobe Firefly | 400 | 2025-10-28† | – | – | **Barred** | 0 |
| **Total** | **14,400** | | | | | **10,400; 13,600 with a yes** |

**Redistribution:** OpenAI, Google, BytePlus, Black Forest Labs, Recraft and
Ideogram leave output with the user. Microsoft's page does not say. Several
bar anyone from training a rival model on the output, so a published set
needs a no-training licence.

### Generators to add

| Add | Why | Price |
|---|---|---|
| **Qwen Image 3 / 3 Pro** | Newest Qwen, no open weights | $0.03 / $0.04 |
| **Krea 3** (`krea/k3-edit`) | Replaces Krea 2 as the newest | $0.03 |
| **Muse Image** (first version) | In Meta's apps since July 2026† | $0.01 |
| MAI-Image-2.6 | Ninth on Arena's 16 December list | ~$0.04 |
| [Ming-Image-0.2-Design](https://huggingface.co/inclusionAI/Ming-Image-0.2-Design) | Best-ranked open weights found; MIT | $0 |

**Recommendation:** put Qwen Image 3 Pro and Krea 3 in place of Kling and
Firefly. The totals with every yes assume this.

### Edits, face swaps and legacy (6,600)

| Cell | Target | Source | Licence | Usable | Limits |
|---|---|---|---|---|---|
| AI edits | 3,600 | GEditBench v2 outputs; [code-as-pixels](https://huggingface.co/datasets/Hongyang-Du/code-as-pixels), the only Nano Banana 3 edits found | MIT | 3,600 | All share ~1,200 input pictures, so far fewer independent groups. A few inputs are AI-made: drop them |
| Face swaps | 1,200 | [ManipFace-XAI](https://doi.org/10.5281/zenodo.20456447), [DeepFakeFace](https://huggingface.co/datasets/OpenRL/DeepFakeFace) | CC BY 4.0; OpenRAIL | 1,200 | Older swap tools. Consent of the people shown is not stated |
| Legacy | 1,800 | HPDv3 (GLIDE, VQ-Diffusion, CogView2, SD 1.x), ManipFace-XAI (StyleGAN2) | MIT; CC BY 4.0 | 1,800 | HPDv3 is widely used in training |
| Reserve | 3,000 | Future generators | – | v3.1 | |

### Collected images break the prompt rule

PROTOCOL.md asks for 60% captions of real-grid photos and 40% user-style
prompts. Collected images follow their authors' prompts, so they have no
matched real photo. **Generate wherever a model still runs, and collect only
for retired models, edits, swaps and legacy.**

## Considered and left out

- **[MNW](https://github.com/microsoft/MNW)** (Microsoft, 250 images for each
  of about 99 folders) would cover many cells. Its notice bars commercial
  use, and its paper asks buyers not to test commercial tools on it.
  Tintype is a product, so none of it is counted.
- **[AIGI-26](https://huggingface.co/datasets/Kingsun250/AIGI-26)** needs
  approval by hand and allows research only.
- **DeepShield** may overlap a source held for v2 draw B, so it was not
  pursued.

## TPB v2 draw A, for the open split only

Read from the committed manifest; no file was opened.

| Files | Count | Passes the label rules? |
|---|---|---|
| CSAFE phones (iPhone 11, Note 10, S20, S21) | 4,348 | Yes |
| SID-Set real (Open Images) | 1,500 | Yes, dated before 2018 |
| MLLM-Generated AI (GPT Image 2, Nano Banana 2, FLUX.2, Qwen-Image-2.1) | 3,375 | Yes |
| SID-Set AI (FLUX.1) | 1,500 | Yes |
| AIGCGuard AI | 168–169 per model | Yes |
| AIGCGuard and MLLM-Generated real | – | No: source not stated |
| MediaEval, both classes | – | No: label comes from the posting account |
| RRDataset, both classes | – | No: no agency or generator named per file |

**It helps little.** Open is 20% of each cell:
- **AI:** about 800 files fit, all for generators we can make fresh anyway.
- **Phones:** none are needed, because CSAFE's iPhone 12 already fills open.
- **User-mix real:** 600 to 970 Open Images photos could fill open's people
  and news shortfall, if their content fits. **They are not in the totals.**

## Decisions needed

| # | Question | Images it affects | Recommendation |
|---|---|---|---|
| 1 | Are non-commercial and research-only licences acceptable for this benchmark? | ~6,200 real, ~1,000 AI | Yes for non-commercial Creative Commons sets, as in v1: publish the recipe, not the images. Ask the authors first for research-only sets (RTM, PPR10K) |
| 2 | Are sets with **no stated licence** acceptable? | 2,000 real (GIER), ~1,600 AI | No. Ask the authors |
| 3 | May post and chat screens be rendered by us and count as real? | 2,160 | Yes, with the same layouts for both classes, reported separately |
| 4 | Danbooru art, without the artists' licence? | 1,800 | No. Ask artists instead |
| 5 | Drop the "wrongly flagged" cell? | 1,000 | Yes |
| 6 | Replace Kling and Firefly with Qwen Image 3 Pro and Krea 3? | 800 | Yes |
| 7 | Will someone read the Midjourney, xAI, Canva and Reve terms? | 2,000 | Yes, xAI first |
| 8 | Commission our own phone photos? | ~3,500 | **Yes.** It is the only route found to portrait mode and untouched Samsung and Google originals |

## How the totals are built

| Part | Open, $0 | Open, $140 | Open, $600 | Every yes, $0 | Every yes, $140 | Every yes, $600 |
|---|---|---|---|---|---|---|
| Generator grid | 9,200 | 15,600 | 17,000 | 9,600 | 16,000 | 21,000 |
| Real grid | 17,100 | 17,100 | 17,100 | 21,350 | 21,350 | 21,350 |
| User-mix, real | 7,080 | 7,080 | 7,080 | 15,000 | 15,000 | 15,000 |
| User-mix, AI | 4,720 | 4,720 | 4,720 | 10,000 | 10,000 | 10,000 |
| Journeys | 20,000 | 20,000 | 20,000 | 20,000 | 20,000 | 20,000 |
| **Files** | **58,100** | **64,500** | **65,900** | **75,950** | **82,350** | **87,350** |

- **$0:** open weights (1,600), collected grid images (1,000, or 1,400 with a
  yes) and the edit, swap and legacy cells (6,600). Any new user-mix image
  comes from open weights. GPU time was not estimated.
- **$140:** adds eleven paid generators, 6,400 images for $128: every
  OpenRouter model in the table with a count, except Nano Banana 2/Pro,
  Recraft and Krea 2. The user-mix gets no paid images.
- **$600, open:** all fourteen paid generators, 7,800 images for $215, plus
  about 3,100 user-mix images for $86.
- **$600, every yes:** adds Grok, Canva, Reve, MiniMax, Ideogram, Qwen Image 3
  Pro and Krea 3 for about $175, Midjourney by hand, and about 4,200 user-mix
  images for $116.
- **Not included:** captions (about $0.0005 each), thinking tokens, retries
  and Midjourney's subscription.
- **Possible saving:** OpenRouter lists half-price batch versions of GPT
  Image 2.5 and 2.6 and Nano Banana 2.1 and 3, worth about $33. Not tested.
- **Every total assumes** the user-mix keeps its 40/60 ratio in each row, and
  the journeys keep 4,000 parents.
