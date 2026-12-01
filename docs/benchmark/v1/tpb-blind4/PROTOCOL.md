# Protocol: blind-4, a confirmation of `--precise` against GPTTrace

Registered 2026-11-30, before any file is listed or drawn. The user
said "scope it first". **Building and reading wait for the user's yes.**

## Why

**On blind-3's second read**
([tpb-strict-claim](../tpb-strict-claim/RESULT.md)), v0.6.0 at
t₂ = 0.9899039 beat GPTTrace:
- precision +0.31 [+0.16, +0.45];
- recall +8.89 [+8.16, +9.61].

**Its weakness:** the rule behind t₂ was chosen after blind-3's first
read had tied. A draw that has never been read tests t₂ cleanly.

**`--precise`:** this is t₂ as a profile (PR, `feat/precise-profile`).
Gate 3 there shows it flags exactly the files whose v0.6.0 score is
above t₂.

## What's left to draw (scope)

From [blind3-build.txt](../tpb-blind3/blind3-build.txt): its counts
only, no manifest opened. The cap is 3× the open split, which doesn't
bind on any of these.

| Source | Real | AI |
|---|---|---|
| classic-crn | 982 | 982 |
| classic-imle | – | 982 |
| classic-stylegan, classic-stylegan2 | – | 292, 465 |
| AIGIBench reals: infinite-id, instantid, ip-adapter, photomaker, r3gan, stylegan-xl, stylegan3, styleswim | 180–266 each, 1,799 in all | none left |
| So-Fake-OOD, the 7 unread shards (00017, 00019, 00023, 00026, 00028, 00029, 00031) | about 8,600 rows in all, REAL and FULL_SYNTHETIC; split not yet known | |

- **Dropped by blind-3's rule** (fewer than 100 unused in a class):
  classic-biggan reals (21), classic-stargan reals (20) and
  aigibench-progan reals (78).
- **Expected size:** about 14,000 files. The AI side has no AIGIBench
  images: every AIGIBench fake in TPB v1 has been drawn. So-Fake-OOD is
  about 60% of the draw.
- **Cost:** none. Sources are read remotely, as for blind-3: Hugging
  Face, and the CNNDetection/AIGIBench archives through `tpb.RemoteZip`.
  Files go to `/Volumes/veracity-data/data/tpb-blind4/`.

## Build (after the user's yes)

[build_blind3.py](../tpb-blind3/build_blind3.py)'s rules, with these
changes:
- **Excluded:** blind-3 is excluded as well (its members, CRC-32/size
  and SHA-256), alongside the open split, blind-1 and blind-2.
- **So-Fake-OOD:** every unread shard is taken (all 7), not three from
  each end.
- **Everything else as blind-3:**
  - the 100-file minimum;
  - training-duplicate and earlier-evaluation-duplicate drops;
  - REAL/FULL_SYNTHETIC rows only;
  - the manifest and build report are committed before scoring.

**What the build reads:** earlier blind manifests, for paths and hashes
only. No score file is opened.

## Detectors (each scores the whole draw once)

- **Tintype v0.6.0 `batch --json`,** with v0.6.0's models.
  - `--precise` is the bar row: flagged above t₂.
  - The default (0.5) is reported from the same scores.
- **GPTTrace flag-pec-v3:** flagged at σ(logit − 3.562) > 0.5, as in
  blind-3.
- Files a detector can't decode are dropped from every comparison and
  counted.

## The bar (fixed now)

Pooled over blind-4, `--precise` minus GPTTrace has paired 95%
intervals above zero for **both** precision and recall.
- TPB's `metrics()` and `bootstrap()`: 2,000 draws, seed 20261125,
  classes resampled separately.
- t₂ is not refitted.

**Reported, no bar:**
- per set: recall and real-flagged rate for both;
- v0.6.0 at 0.5 against GPTTrace;
- the pooled comparison without classic-crn.

**Score once, read once.** If it fails, `--precise` loses this
confirmation, and the README says so.

## What it cannot say

- Its mix differs from blind-3's: no AIGIBench fakes, and mostly
  So-Fake-OOD. It tests t₂ on TPB v1's remaining files, not blind-3's
  mix.
- It is TPB v1's last draw. After it, a further draw needs new sources.

## Addendum 1 (2026-12-01, the user's yes; before any file is listed or drawn)

**The scope table above was wrong about which sets stay.**
- It counted single leftover classes.
- But blind-3's builder, whose rules this protocol adopts, drops a
  **whole set** when any class it has in the open split has fewer than
  100 unused files.
- Under that rule, the AIGIBench sets (no AI images left) and
  classic-stylegan and classic-stylegan2 (no reals left) drop out
  entirely.

**Expected draw:** classic-crn (982 real, 982 AI), classic-imle (982 AI)
and the 7 So-Fake-OOD shards, about 11,500 files. The rule stays as
registered; it is not changed to keep single classes.

**How each detector runs:**
- **Tintype:** `batch --json --precise` from PR #66's build (8636dd59,
  `target-precise`), with v0.6.0's models.
  - Its scores equal v0.6.0's (that PR's gate 3).
  - Its verdicts are the bar row.
  - The default's verdicts are read from the same scores at 0.5.
- **GPTTrace:** the research build's `batch --json --gpttrace`, as for
  blind-3.

**Scripts:** [build_blind4.py](build_blind4.py),
[run_blind4.sh](run_blind4.sh) and [blind4_read.py](blind4_read.py).
