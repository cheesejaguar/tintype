# Contributed photos

The website's checker can keep the photos visitors agree to contribute, with
what they say those photos are, as training data. This document is the plan
for that: what is collected, on what consent, where it is stored, how it is
deleted, what it costs, and what must be decided before it is turned on.

It is off until the checker is started with `--contributions`. The code is in
[src/contribute.rs](../src/contribute.rs); the page is
[site/index.html](../site/index.html) with [site/site.js](../site/site.js);
the public statement is [site/privacy.html](../site/privacy.html).

## Before turning contributions on

These are decisions for the maintainer, not facts this repository can settle.
Do not start the checker with `--contributions` until each is closed.

| # | Open item | Why it matters |
|---|---|---|
| 1 | **Name the controller and a private contact address.** The privacy notice says "the Tintype maintainers" and points to GitHub issues, which are public. | GDPR Article 13 asks for the controller's identity and contact details. A person asking for deletion should not have to post in public |
| 2 | **Legal review of the consent text and the privacy notice.** | They were written by an engineer, not a lawyer. The text is `#consent-text` in `site/index.html` |
| 3 | **People in photos who are not the contributor.** The consent text asks contributors not to send photos showing other people who have not agreed. Their consent is not the contributor's to give. | Decide whether that instruction is enough, or whether crops showing faces should be detected and dropped (`src/face.rs` has a face detector) |
| 4 | **Transfers to the United States.** The server and the bucket are in `us-central1`. | For EU and UK contributors this is a transfer to a third country. Decide the mechanism (Google's commitments as processor, explicit consent, or an EU bucket and server) and say so in the notice |
| 5 | **Unlawful uploads.** Storing user uploads creates duties the stateless checker did not have, including reporting duties for child sexual abuse material in the US. | Decide who reviews crops before training, and what happens when one must be reported or removed |
| 6 | **Minimum age.** The text says 18. | Confirm, or lower it to the age of digital consent that applies |
| 7 | **Retention.** 24 months, chosen by the maintainer on 2026-12-02. | Confirm it is still the period wanted when the notice goes live |
| 8 | **The promise not to publish.** The text says crops are not published or passed on. | This rules out releasing the contributed set as a public dataset. Changing it later needs a new consent version, and covers only later contributions |
| 9 | **Cost of storing, measured.** The daily cap is costed for scoring only. | Measure the added time per contributed photo on Cloud Run ([HOSTING.md](HOSTING.md)) and adjust the cap or the budget |
| 10 | **A record of processing and, if needed, a data protection impact assessment.** | Article 30 and Article 35. Photos of people at scale may call for the assessment |

## What a visitor sees

```mermaid
flowchart TD
    A[Chooses or drops a photo] --> B{Server collecting,<br>and not yet asked?}
    B -- no --> D
    B -- yes --> C[Question in the frame:<br>keep a crop to help train Tintype?]
    C -- Yes, keep a crop --> D[Photo sent<br>with consent version]
    C -- No, just check it --> E[Photo sent<br>without consent]
    D --> F[Score, verdict, error rates]
    E --> F
    F --> G{Crop kept?}
    G -- yes --> H[Says so, with its deletion date<br>and Remove it]
    G -- no --> I[Says it was not kept]
    H --> J[What is this picture, really?]
    I --> J
    J -- answer, crop kept --> K[Answer saved with the crop]
    J -- answer, crop not kept --> L[Keep a crop and send my answer:<br>consent for this one photo]
    L --> K
```

1. **The question is asked once, before the first photo is sent**, inside the
   frame, with the photo already in it. Two buttons of equal weight: "Yes,
   keep a crop" and "No, just check it". Either one starts the check. Nothing
   is pre-selected, and declining costs nothing.
2. **The answer is remembered in the browser** (local storage) with the
   version of the text it answered. A line under the frame states it and
   changes it with one click: "Stop contributing" or "Ask me again".
   Starting always goes back through the full question.
3. **Every result says whether the photo was kept**, and a kept one has
   "Remove it" beside its deletion date.
4. **The feedback questions follow every result**: what the picture is
   (AI-generated, a real photo, a real photo edited with AI, I don't know),
   how the visitor knows (I made or took it, its source says so, it's my
   guess), and for a generated picture which tool made it.
5. **A visitor who declined can still send one photo with their answer.**
   The form then says, before the button, that sending keeps a crop of this
   photo, how large and for how long, and the button reads "Keep a crop and
   send my answer". That is consent for that one photo; it does not change
   the remembered answer.
6. **"Crops kept from this browser"**, lower on the page, lists every kept
   crop with a Remove button, and "Remove all".

If the server is not collecting, the page never asks, shows no feedback form,
and says photos are not kept.

## Consent

- **Legal basis:** consent, GDPR Article 6(1)(a). The checker works the same
  without it, so the consent is freely given; it is asked apart from the
  terms of use; the text says what is kept, why, for how long and how to
  withdraw.
- **The record of consent:** each stored record carries the version of the
  text agreed to (`consent`) and the day.
- **Versions:** `CONSENT_VERSION` in `src/contribute.rs` and `data-consent`
  on `#demo` in `site/index.html` must be equal (a test checks). The server
  keeps a photo only when the request carries its own version, so a cached
  copy of an older page cannot contribute under a text the server has moved
  on from. Change both whenever the text changes what a visitor agrees to;
  every visitor is then asked again.
- **Withdrawal:** removing crops and "Stop contributing", each one click.

## What is stored

For each contributed photo, three small files under
`<dir>/YYYY/MM/DD/`, named by a random id:

| File | Contents |
|---|---|
| `<id>.png` | A centred crop of the photo's pixels at their original resolution, at most 768 pixels a side, with its corner on a multiple of 16 so a JPEG's block grid stays where it was. Re-encoded as PNG: the original file, and every byte of its metadata, is gone |
| `<id>.json` | The day (UTC), the consent version, the Tintype version, the format, dimensions and estimated JPEG quality of the original, the crop's position, the score, verdict and logits, and a SHA-256 hash of the removal key |
| `<id>.feedback.json` | Written when the contributor answers: `label` (`ai`, `real`, `edited`, `unsure`), `basis` (`own`, `source`, `guess`), `generator` (a key from a fixed list) and, for `other`, a tool name of at most 60 plain characters |

Why a crop and not a small copy of the whole photo: the detector reads
224-pixel crops at native resolution, and what it learns from is destroyed by
downscaling. A 768-pixel crop holds several such views and room for
augmentation, and it is also less of the picture than a thumbnail would be.
One crop of the site's sample image (768 by 660) came to 829 kB.

### De-identification

- No network address, user agent, file name, account or cookie is stored, and
  none exists to store: the limiter's keyed hash of the address lives in
  memory only and never reaches the store.
- The record names the day, not the time. (The storage system records when
  each file was written; that time is not copied or used.)
- The id and the removal key are random, 128 bits each, unrelated to the
  caller or the photo. The store holds a hash of the key, never the key.
- Free text is limited to a tool name of plain characters.
- **What remains:** the picture. A crop can show a face, a home, a document.
  Every crop is therefore treated as personal data: private bucket, no
  publication, deletion on request, a fixed retention period.

### Retention and deletion

- **24 months** (`RETENTION_DAYS`, 730 days) from the contribution's day.
  The server deletes older day directories when it starts and every six
  hours it runs. The bucket's lifecycle rule
  ([deploy/contributions-lifecycle.json](../deploy/contributions-lifecycle.json))
  deletes any object more than 730 days old, in case the server is not
  running that day.
- **On request:** `POST /v1/contributions/{id}/delete` with the key removes
  the crop, the record and the feedback at once.
- **A key that never arrives:** if a request is cancelled before its
  response is built, the server deletes the crop it has just written, since
  nobody would hold its key. A response lost on the network after that
  leaves a crop without a key holder; it stays until its 24 months pass.
- **Copies:** the bucket is the only place contributions live. A working
  copy for training is a sync that deletes what the bucket no longer has
  (below), made just before use and not kept beside older copies.
- **Models:** a model trained while a crop was held is not retrained when it
  is deleted. The privacy notice and the terms say so.

## Storage and cost

One private Cloud Storage bucket in the checker's region, mounted into the
Cloud Run service as a volume. The server writes each file once, whole,
through the mount; it needs no storage client and no credentials of its own.
Set-up commands are in [HOSTING.md](HOSTING.md#4a-contributions).

- Uniform bucket-level access, public access prevention enforced.
- The checker's service account is the only writer. Maintainers read through
  their own accounts.
- No versioning and no soft delete, so a removed crop is gone.
- Standard storage for 30 days, then Nearline: crops are written once and
  read rarely.

What it costs, with the us-central1 list prices of 2026-12 ($0.020 per GB a
month Standard, $0.010 Nearline; check the
[price list](https://cloud.google.com/storage/pricing)) and 1 MB a crop:

| Contributions a day | Stored after 24 months | Storage a month then |
|---|---|---|
| 100 | 73 GB | about $1 |
| 1,000 | 730 GB | about $7 |
| 10,000 | 7.3 TB | about $75 |

Writes cost $0.005 per 1,000 objects, three objects a contribution. Reading
the whole set out to train costs Nearline's retrieval fee, $0.01 per GB.
Compute is the larger cost: see [HOSTING.md](HOSTING.md#the-daily-capacity-and-the-budget).

## From the bucket to training

Contributed crops are training data, never evaluation data. They follow the
rules in [DATA.md](DATA.md) and [AGENTS.md](../AGENTS.md):

1. **Sync, deleting what is gone**, to the data share:
   `gcloud storage rsync --recursive --delete-unmatched-destination-objects gs://$BUCKET /Volumes/veracity-data/contributions`.
   Sync again before every training run: a crop removed by its contributor
   must not be trained on afterwards.
2. **Write the manifest**: `scripts/contributions-manifest.py
   /Volumes/veracity-data/contributions`. It gives a row only to crops whose
   contributor said what they are and could know it (`own` or `source`). A
   guess is not a label, and the detector's own verdict is never one.
3. **Check for leaks into evaluation.** Visitors can upload images that are
   in a frozen evaluation set. Before training on a contributed manifest,
   compare its crops against the frozen sets and drop any match.
4. **Record the licence**: contributed under the checker's
   [terms of use](../site/terms.html), a permission to store and to train and
   test Tintype, ending when the crop is deleted. Not redistributable.
5. **Labels are claims.** Anyone can say anything about a photo. Treat the
   set as noisy, look at a sample before each use, and keep it apart from
   sets whose labels come from their source.

## Abuse

- A contribution costs one photo of the caller's allowance, so the rate
  limits bound how much one network can store: 200 photos a day.
- Feedback and deletion requests have their own limit per network and need
  the contribution's key.
- Ids are validated before they touch the file system; an id names one path
  and nothing else.
- Deliberately wrong labels are possible. See "Labels are claims".
