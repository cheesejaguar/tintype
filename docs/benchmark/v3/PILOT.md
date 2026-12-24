# TPB v3 pilot: 600 photos and their AI twins

**Registered by the commit that adds this file**, with
[PROTOCOL.md](PROTOCOL.md). At that commit nothing in the pilot had been
downloaded or generated.

**Question:** can we make real and AI images that differ in what they are,
and not in how they were saved, sized or chosen, at the price we expect?

No detector scores a pilot file.

## Photos

| | |
|---|---|
| Source | CSAFE Multi-camera Smartphone Image Database, figshare 26932084 v1, `iPhone12.zip`, CC BY 4.0 |
| Size | 26,715,207,404 bytes |
| Published MD5 | `867f20d52f359dbf693e49b8c1f1b48b`; our own SHA-256 is recorded beside it |

- **The MD5 is checked before the archive is listed.** A mismatch stops the
  pilot.
- **Eligible:** image files under a `natural/` folder that decode in full
  and are not marked corrupt. The flat-field `blank/` shots are skipped.
- **Overlap:** v2's draw A used other phones from the same collection. The
  same places may appear in both. Pilot groups go to **open** only.

### Scenes

The archive has no scene labels that we know of. If its listing or readme
turns out to name scenes, those names are used. Otherwise a scene is every
photo joined by either link:

1. **Time:** consecutive shots from one phone, each within 10 seconds of the
   one before and within 120 seconds of the run's first shot.
2. **Look:** perceptual hashes 6 bits or fewer apart, on any phone.

Links chain. This can still split one place into two scenes when someone
returns to it later, so intervals may be slightly too narrow.

### Picking

1. Scenes are put in the order of `sha256("tpb-v3-pilot-scene:" + scene)`,
   and photos inside a scene in the order of
   `sha256("tpb-v3-pilot-photo:" + name)`.
2. Photos are taken one per scene, round after round. A near-duplicate of a
   photo already taken from its scene waits until all others are used.
3. The first 600 are dealt to the six generators in turn, 100 each. A
   generator that already has a scene is passed over while another with room
   does not have it.
4. **A refused photo leaves both classes.** The next unused photo in order
   replaces it, preferring a scene that generator does not have.

## Prompts

- Each photo is captioned **once** by `google/gemini-3.1-flash-lite` with
  [caption_prompt.txt](../../generators/imagen-3/caption_prompt.txt). The
  photo is sent upright, in sRGB, with a long side of 1,536 pixels.
- **The reply is the prompt, unedited.** Only spaces and line breaks around
  it are removed. A photo that gets no caption is replaced like a refusal,
  but is not counted against the generator.

## Generators

| Generator | Route | Settings | Size | Estimate per image |
|---|---|---|---|---|
| GPT Image 2.6 Flare | `openai/gpt-image-2.6-flare` | quality `medium` | 1152×864, asked for in pixels | $0.033 |
| Nano Banana 3 | `google/gemini-nano-banana-3`, Google AI Studio only | resolution `1K` | 1152×864, from Google's table | $0.036 |
| Seedream 5.5 | `bytedance-seed/seedream-5-5` | resolution `1K` | 1152×864, from ByteDance's table | $0.020 |
| MAI-Image-2.7 | `microsoft/mai-image-2.7` | web grounding off | About 1 megapixel; not published | $0.030 |
| SDXL 1.0 base | Local, revision `46216598`, fp16 weights | 50 steps, guidance 5.0, no refiner | 1152×864 | none |
| FLUX 3 Image Klein, distilled | **Waiting**, see below | 16 steps, its own prompt upsampler on | 1152×864 | $0.009 if hosted |

- **Sizes are for landscape;** portrait is turned. Images are asked for at
  4:3 or 3:4, the shape of the photos.
- **Paid routes** are OpenRouter's image endpoint, one image per request.
  The exact fields are in [pilot-generators.json](pilot-generators.json),
  which this registration includes.
- **Where the estimates come from:** OpenRouter's listed prices on
  2026-12-24 (UTC); token counts from OpenAI's and Google's pages, plus an
  allowance for the prompt and thinking; and, for MAI-Image-2.7, the $0.029
  measured in an earlier run. With captions, 400 paid images should cost
  about **$13**.
- **Seedream's visible watermark:** OpenRouter offers no switch and says it
  is off by default. ByteDance's own interface has it on by default. The
  first four images settle it.
- **SDXL reads only the first 77 tokens** of a prompt per text encoder, so
  the end of a long caption is lost. This is recorded, not worked around.

- **Settings are fixed here.** One request makes one image. A request is
  repeated only if the connection or the service failed (up to 3 times),
  never because of how the image looks.
- **Refusal:** the service understood the request and returned no image.
  Every refusal is kept with its reply and the first sentence of its
  caption as its subject.
- **First four:** each paid generator makes 4 images, and we look at them
  and at the bill. The generator stops there if the files are not images,
  the shape is wrong, a watermark is visible, or the cost is over the gate.
  The prompts and settings are not changed to fix it.
- **Records:** `meta.jsonl` holds what the playbook lists: photo, source and
  licence, both hashes, prompt, caption model, model requested and reported,
  provider, settings, seed where there is one, size, signed metadata, cost
  and date.

### FLUX 3 Image Klein waits

Its weights are behind an "Agree" click on Hugging Face, which accepts the
FLUX Kommunity License and shares contact details. That is the user's to
accept. The user can instead choose the same model on OpenRouter
(`black-forest-labs/flux-3-image-klein`, resolution `1K`, $0.009). Until
the user picks one, **the pilot runs without it**:
- its 100 photos stay assigned to it and are not given to another generator;
- the gates are read on the other five, **500 images per class**, with
  intervals about ±0.035 instead of ±0.03;
- if it is approved **before the gates are first read**, a dated note here
  names the route, and the gates use all 600. After that it is reported on
  its own.

> **Note, 2026-12-23: the user chose the hosted route.** No pilot file
> existed and no gate had been read. FLUX 3 Image Klein is made through
> `black-forest-labs/flux-3-image-klein` on OpenRouter: resolution `1K`, 4:3
> or 3:4, PNG, one image per request, and a seed drawn from the photo's name.
> The estimate is the registered $0.009.
> - **The gates use all six generators, 600 images per class.** Six hundred
>   images, five of the six generators paid, should cost about **$14** with
>   captions.
> - **What is not known in advance:** the pixel size, and the steps and
>   prompt upsampling, which the provider sets. The first four images settle
>   the size.
> - **Labels:** Black Forest Labs bars removing content credentials
>   ([terms](https://bfl.ai/legal/developer-terms-of-service), 6(i)). The
>   Seedream rule below applies to FLUX too: if its first four files carry a
>   label, it stops there and the user decides.
> - This replaces FLUX's row in the table above. Nothing else changes.

### AI labels inside the files

The three versions carry no metadata, so making them also drops any AI label
stored in a file's metadata. Some terms speak to that:
- **ByteDance (BytePlus)** bars deleting or concealing AI labels in its
  output "in any manner"
  ([policy](https://docs.byteplus.com/en/docs/legal/docs-acceptable-use-policy)).
  If Seedream's first four files carry such a label, Seedream stops there and
  the user decides.
- **Microsoft** bars detecting content credentials in order to remove them
  ([code of conduct](https://learn.microsoft.com/en-us/legal/ai-code-of-conduct)).
  The versions are ordinary saved copies, made the same way for photos.

> **Note, 2026-12-24: the user chose to include both.** The first four files
> from Seedream 5.5 and from FLUX 3 Image Klein each carry a signed label
> saying they are AI-made, so both stopped as registered. Told what the two
> companies' terms say, the user decided to continue with both. No gate had
> been read, and no version of either generator's files had been made.
> - Both go on to 100 images, and the gates use **all six generators, 600
>   images per class**.
> - Their originals keep their labels. Their three versions stay in the
>   pilot's private folder and are not published or shown as real photos.

For every generator, the original is kept with its label, `meta.jsonl`
records which labels it carried, and no version without a label is published
or shown as a real photo.

### Money

- **Cap: $40** for everything, captions included. Every request reserves its
  highest possible cost first, and is not sent if that could pass the cap, or
  the key's own remaining limit less $0.50 where that is lower.
- A request whose cost is not reported, or that times out, counts at its
  highest possible cost.

## Three versions of every image

Both classes go through the same code, from the delivered original: decode,
turn upright, convert to sRGB, **one Lanczos resize** with the crop inside
it, **one encode**. Each pair shares every drawn value. Values are drawn
from a hash of the photo's name.

| Version | Size (landscape; portrait is turned) | Encoding |
|---|---|---|
| **Clean** | One of 1024×768, 960×720, 896×672, 832×624, 768×576 | JPEG quality 90, 4:2:0, no metadata |
| **Social** | 1080×810, or 95% of the smaller original if that is not smaller than both | JPEG quality 61–92, each equally likely, 4:2:0, no metadata |
| **Screenshot** | Picture 756×567 or 756×1008, inside an 828×1792 capture | PNG, no metadata |

- **Every target is smaller than both originals.** A drawn size that is not
  is passed over for the next one. A pair that cannot meet this is reported
  and left out.
- **Screenshot:** a feed layout of our own, 414×896 points at 2×. The
  picture is resized once beforehand and shown at its exact size, so the
  browser does not resample it. Names, text, colours and light or dark mode
  are drawn per pair, so both classes get the same page. Captures are saved
  as PNG because that is how phones save them.

## Gates

Checked for each version, on all pairs together:

| Check | Pass |
|---|---|
| Real or AI guessed from encoding data alone | AUROC ≤ 0.60 |
| Long side, real against AI | KS distance ≤ 0.10 |
| Aspect ratio, real against AI | KS distance ≤ 0.10 |
| Real or AI guessed from content | AUROC ≤ 0.70 (provisional) |
| Refusals, per generator | under 10% of requests that got an answer |
| Cost per delivered image, per paid generator | at most 2× the estimate above |

**A gate that fails is reported.** Neither the gate nor the prompts are
changed and rerun. The number that decides is the estimate itself; its
interval is printed beside it.

**Some of these should pass by construction.** Pairs share size, shape and
encoder settings, so the encoding and KS checks test the code more than the
images. The content check is the one that can surprise us.

### How each is measured

- **Folds:** 5, by `sha256("tpb-v3-pilot-fold:" + scene)`. A scene is never
  in both the training and the scored part. AUROC compares only files scored
  by the same fold's model.
- **Intervals:** 95%, from 2,000 resamplings of whole scenes, seed 20261223.
- **Encoding:** the model in
  [metadata-probe.py](../../../scripts/metadata-probe.py) on its `encoding`
  columns without `bytes_per_pixel`, which also reflects what is in the
  picture. The full `header` result is printed beside it, with no gate.
- **Content:** each version is shrunk to a 64-pixel long side and embedded by
  `google/siglip-base-patch16-224` at revision `7fd15f06`, frozen. A logistic
  regression is trained on the embeddings; its penalty is chosen from 5
  values inside each training part. Per-generator figures are printed with no
  gate.
- **Captions:** both classes' clean versions are captioned by the model and
  instruction above, and a logistic regression on word and word-pair counts
  (TF-IDF) guesses the class. No gate. The two content checks **disagree** if
  one is above 0.70 and the other is not, or if their intervals do not
  overlap. If they disagree, the result says so.

### Limits

- A thumbnail embedding may pick up AI rendering style as well as subject, so
  a failure does not prove that the subjects differ.
- A 12-megapixel photo is shrunk more than a 1-megapixel AI image. No check
  here measures the trace that may leave.
- One phone model, one collection and five or six generators. This tests the
  method, not v3's coverage.

## Where it runs

- Files go under `/Volumes/veracity-data/data/tpb-v3/pilot/`. **On the day of
  registration that volume cannot be read**, so nothing starts until it can,
  or until the user approves another place in a dated amendment.
  - **Amendment, 2026-12-23:** the user approved the GPU machine's data drive
    instead. Everything the pilot downloads or makes goes under
    `A:\tpb-v3\pilot\`, and every stage runs on that machine. The volume
    still cannot be read, and no pilot file existed when this was written.
    Steps, settings, order and gates are unchanged.
- Local generators run on the GPU machine in an environment of their own,
  only while no other job is running there.
- Code: [pilot_tpb_v3.py](../../../scripts/benchmark/pilot_tpb_v3.py) with
  settings in `pilot-generators.json`; tests on generated pictures in
  [test_pilot_tpb_v3.py](../../../scripts/benchmark/test_pilot_tpb_v3.py).

The result goes to `PILOT-RESULT.md`, including failures and anything that
had to change.
