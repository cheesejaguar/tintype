# Protocol: `--precise`, the default pipeline at t₂

Registered 2026-11-30, before any code for it is built or run. The user
chose "Add a named profile" for the t₂ result.

## Why

**The result:** on blind-3's second read
([tpb-strict-claim](../benchmark/v1/tpb-strict-claim/RESULT.md),
PR #65), v0.6.0 beat GPTTrace on both precision and recall when it
flagged final scores above t₂ = 0.9899039268493652 instead of 0.5:
- precision +0.31 [+0.16, +0.45];
- recall +8.89 [+8.16, +9.61].

**The problem:** no command sets that cutoff today, so users can only
apply it to the score by hand.

## The change

**`detect --precise` and `batch --precise`:**
- They run the default pipeline unchanged on photos: the same views,
  early exit, Community Forensics second opinion, JPEG rule, scores and
  logits.
- **One thing changes:** a photo is flagged when its final score is above
  t₂ (f32 0.98990393) instead of above 0.5.
- **The row:** it says `"profile": "precise"` and carries
  `"cutoff": 0.98990393`.
- **Unchanged:** the score and every other field.

**Conflicts and scope:**
- `--precise` conflicts with `--fast`, `--sensitive` and `--strict`.
- As with those, a clip in a `--precise` run is refused: run videos
  separately.
- The model's stored review band, fitted around 0.5, isn't applied
  under `--precise`. A band the user gives on the command line still
  is.
- The opt-in face check looks at photos not flagged under the active
  cutoff, as today.
- **Without `--precise`, nothing changes,** and no row gains a field.
- `serve` and `demo` are unchanged.

## Gates (all must pass, before any PR is opened for merge)

1. **Tests:** `cargo test` passes, including new tests:
   - the cutoff constant equals t2.json's value as f32;
   - a `--precise` row at exactly t₂ is not flagged, and one just above
     it is;
   - a default row's JSON is unchanged.
2. **The default is unchanged:**
   - `batch --json` without `--precise` is byte-identical to main
     7d678015's output;
   - on TPB v1's 2,000-file speed sample;
   - built from each tree, with the same models.
3. **Precise matches the read's rule,** on TPB v1's open split: all
   24,961 batch-9 files in `data/fresh10`, evaluation-only, scored once
   by this build with `--precise`.
   - Every row's score equals the committed v0.6.0 open-split score in
     [tpb-strict-claim/scores/v060-open.jsonl.gz](../benchmark/v1/tpb-strict-claim/scores/v060-open.jsonl.gz).
   - Its verdict is `ai-generated` exactly when that score is above t₂.
   - **Expected:** 45 of the 11,486 real files flagged, as t2.json
     records.
4. **Speed:** no new computation, so no timing run. Gate 2's run must not
   be slower than main's by more than its round-to-round spread. That is
   reported, not a bar.

**What it cannot do:** it adds no accuracy evidence. Its accuracy
figures are the blind-3 read's, and the README cites them with that
read's caveats.
