# TPB v3 pilot: result

**Not run yet, as of 2026-12-23.** No image has been downloaded or
generated, nothing has been spent, and no gate has been measured.

## Why

PROTOCOL.md puts all media on the project's data volume, and says nothing is
fetched or generated while that volume is unavailable. The volume is mounted,
but reading from it hangs, and it is set aside until it has been checked.
Using another location needs a dated amendment and the user's yes.

## Gates

| Check | Pass | Result |
|---|---|---|
| Real or AI guessed from encoding data alone | AUROC 0.60 or less | Not measured |
| Long side and aspect ratio, real against AI | KS distance 0.10 or less each | Not measured |
| Real or AI guessed from content | AUROC 0.70 or less | Not measured |
| Refusals, per generator | Under 10% | Not measured |
| Actual cost per image | At most 2x the registered estimate | Not measured |

## What is ready

- **The plan:** [PILOT.md](PILOT.md), registered before any download or
  generation.
- **The code:**
  [pilot_tpb_v3.py](../../../scripts/benchmark/pilot_tpb_v3.py) and its GPU
  part. Its 21 tests pass, including a full run on made-up photos and a
  made-up image service. It has not been run on the real ones.
- **The four paid generators in the original plan** were on OpenRouter's live
  list on 2026-12-23, at the registered prices.

## Changed since registration

- **FLUX 3 Image Klein is made through OpenRouter** instead of locally,
  because its weights need a licence click-through. The user chose this on
  2026-12-23. PILOT.md has the dated note.

This file will be replaced by the measured result once the pilot has run.
