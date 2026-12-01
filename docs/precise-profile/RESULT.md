# Result: `--precise` (2026-11-30)

Gates as registered in [PROTOCOL.md](PROTOCOL.md) (199b2ae6). Run with
[run_gates.sh](run_gates.sh) and checked with
[check_gates.py](check_gates.py). Output: [gates.txt](gates.txt).

**Builds:**
- **Main:** 7d678015's source (the `claim/t2-blind3` tree changes no
  source file).
- **This branch.**
- Both are release builds on the same toolchain, and both ran with
  v0.6.0's models.

## Gate 1, tests: **pass**

`cargo test --release` passes. The new test
`a_precise_row_is_flagged_above_t2_only` checks three things:
- the constant equals t2.json's value as f32;
- a row at exactly t₂ isn't flagged, and the next f32 up is;
- a 0.9 row is flagged by default and not under `--precise`.

The pinned default-row tests are unchanged and pass.

## Gate 2, the default is unchanged: **pass**

On TPB v1's 2,000-file speed sample (RAM disk), `batch --json` without
`--precise` writes 2,000 rows, byte-identical between main and this
branch.

## Gate 3, `--precise` matches the read's rule: **pass**

On the open split's 24,961 batch-9 files, scored once with `--precise`:
- **Scores:** every row's score equals v0.6.0's committed open-split
  score (0 differ).
- **Verdicts:** `ai-generated` exactly when the score is above t₂ (0
  differ).
- **Fields:** every row says `"profile": "precise"` and `"cutoff"` t₂.
- **Real files flagged:** 45 of 11,486, as t2.json records.

## Gate 4, speed: reported only

One round each on the speed sample: main 8.42 s, this branch 7.74 s.
- These are single rounds, not the matched protocol, so the gap is not a
  speed claim.
- The two processes a `pgrep -f tintype` check found before the run were
  the research session's SSH loop to the 5090, not jobs on the Mac GPU.
- `--precise` adds no computation.
