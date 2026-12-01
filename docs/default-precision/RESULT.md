# Candidate: a default photo verdict at GPTTrace's precision (not released)

This is a research candidate. It needs joint clean cutoffs, a fresh blind
set and the user's yes before it can ship.

**Research record** (protocol, addendum, exploration and read scripts):
`docs/results/detector-kpis/default-precision/` in the research worktree
(branch `codex/detector-accuracy-latency`).
- Protocol a025f558; addendum 1 (before fold B was scored) 1da3d105; read
  c81b4e5e.
- The files here are copies of its read outputs.

## The change: `models/tintype.json` only, same weights

| Setting | v0.6.0 | Candidate |
|---|---|---|
| Views | fit, native, rich0–3 | fit, native, rich0–7 |
| Early exit, below margins after 1–5 views | 6, 3, 2, 1.5, 1 | the same |
| Early exit, above margins after 1–5 views | 6, 3, 2, 1.5, 1 | 12, 6, 4, 3, 2 |
| Photos undecided after 5 views | the 6th view | all 10 views |
| Second-opinion band (calibrated logit) | (−4, 4) | (−2, 2) |
| logit_bias | −0.8412322 | −0.96 |

These stay as they are:
- the fusion weight and threshold, logit_scale and the JPEG rule;
- the video, fast, sensitive and strict profiles.

## Evidence (TPB v1 open split, development data only)

**Method:** the candidate was chosen on fold A, half the open split by
sha1 of path. Fold B was then scored and read once.

| Fold B (6,785 AI, 5,738 real) | Precision | Recall | Real flagged |
|---|---|---|---|
| Candidate at 0.5 | 99.071 | 92.76 | 59 |
| v0.6.0 at 0.5 | 98.876 | 93.31 | 72 |
| v0.6.0 with its cutoff moved (fitted on fold A) | 99.233 | 91.57 | 48 |
| GPTTrace | 99.040 | 74.52 | 49 |

([foldB.json](foldB.json))

Paired 95% intervals, files resampled within set:
- precision against GPTTrace: +0.03 [−0.31, +0.37], a tie;
- recall against v0.6.0: −0.55 [−0.80, −0.31];
- recall against the cutoff move: +1.19 [+0.90, +1.50].
- At matched real-flagged counts on fold B, the candidate beats v0.6.0's
  pipeline by +0.5 to +1.1 recall in the 40–60 range ([matched.txt](matched.txt)).

**CLI parity:** `tintype batch --json` with this spec matches the
research replay on all 24,961 open-split files: verdicts, view counts and
second-network use ([parityA.txt](parityA.txt), [parityB.txt](parityB.txt)).

**Speed:** end-to-end `batch --json` on 2,000 fold-A files, RAM disk, three
rotated rounds. Median 2.137 ms per photo against v0.6.0's 2.154
([speed.tsv](speed.tsv)).
- The candidate makes about 0.8 more ViT runs per photo.
- It calls the second network on 9% of photos instead of 26%.

**Resize diagnostic:** squeeze-minus-png on 400 real photos is +1.00 to
+1.75 points, against v0.6.0's +2.25 to +2.75 ([resize_check.txt](resize_check.txt)).

## Joint clean cutoffs (research session, aggregates)

The joint cutoff stays at 0.5: no clean set binds. Authentic files flagged
at score > 0.5:

| Set | v0.6.0 | Candidate | Limit |
|---|---|---|---|
| dev10 (2,500) | 14 | 6 | 16 |
| Batch 10 (5,000) | 17 | 6 | 22 |
| Batch 12 (5,000) | 27 | 13 | 32 |
| Batch 14 (5,000) | 20 | 10 | 25 |
| Batch 13, hold-out (2,567) | 11 | 4 | passes +0.10 |

Over dev10 and batches 10, 12 and 14:
- 45 flags are v0.6.0's only (36 of them compressed JPEGs, q ≤ 95);
- 2 are the candidate's only;
- 33 are shared.

## Before this could ship

- **A registered read on a fresh blind set,** with the user's yes. TPB v1
  has no unused files.
- **`--precise` is refitted, but unread blind.** `PRECISE_CUTOFF` is now
  0.9540288 (f32), fitted on C's open-split scores by t₂'s rule: half
  GPTTrace's 90 false flags ([precise_fit.json](precise_fit.json)).
  - On the open split it flags 45 reals at 82.88 recall and 99.60
    precision. v0.6.0's t₂ (0.9899) gave 45 at 83.12.
  - `batch --precise` with this spec flags exactly 45 of the 11,486
    open-split reals.
  - The blind-3 and blind-4 results for t₂ don't carry over. A TPB v2
    read would test it.
- **README and site figures** describe v0.6.0.
- **CPU engine with Accelerate:** reuse of identical views stays on only
  where every run holds one view, and the candidate's last early-exit run
  holds five. Small photos still undecided after five views score all ten
  there. The GPU engine always reuses.

## Tests

- The tool tests whose expected output is written for v0.6.0's six views
  now read a frozen copy of the v0.6.0 spec (`tests/fixtures/tintype-v060.json`):
  refit-exit, replay-pool, view reuse, lazy preparation and the recorded
  fixture logits.
- The interpolate and work-counter tests read the view count from the
  shipped spec.
- `cargo test` passes, as do the ignored GPU tests, except
  `gpu_cache::compiled_networks_give_the_same_logits_from_the_cache_and_in_short_runs`.
  That one fails the same way with the v0.6.0 spec: two cache entries
  where it expects one.
