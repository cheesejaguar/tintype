# Protocol: release parity for v0.6.0

Registered before any file is scored. This is a gate, not a timing. Nothing here is timed.

## Why

Every change since v0.5.0 that touched scoring left every row unchanged under its own registered gates, apart from the JPEG rule's intended shift (#62).
- The last of them was #75, gated as `serve-second-early`, gate 6.
- After #75 was gated, #74 updated four dependencies: `url`, `form_urlencoded`, `parquet` and `curve25519-dalek`. No row gate was run for it.

The release candidate's source differs from #75's gated source only in `Cargo.toml` and `Cargo.lock`. That covers #74 and the version number.

## Binaries

- **B:** the release candidate, `release/v0.6.0` at 2ac779a7 (`tintype 0.6.0`). It is built with `cargo build --release --locked` into this worktree's `target/release/tintype`.
- **C:** #75's gated binary, `/Users/aaron/Code/veracity-scratch/target-speedlead4/release/tintype`, built from `perf/serve-second-early`.
  - The names follow the GPU cache folders on `/Volumes/SPEEDCACHE/c`. C's are already compiled there.
  - The gate's comparison is symmetric.

Both run with `models/` of main, whose weights and specs are the release's.

## Gate

Run [../serve-second-early/parity_serve.py](../serve-second-early/parity_serve.py), unchanged, in `staged` mode:
- **Files:** all 24,961 files of [../../open.tsv.gz](../../open.tsv.gz), staged from `/Volumes/veracity-data/data/fresh10` to `/Volumes/SPEEDRAM/stage-rel`.
- **Chunks:** 250 files each, every SHA-256 checked. The chunk size is set by `PARITY_CHUNK=250`, for the RAM disk's room.
- **GPU caches:** under `PARITY_CACHES=/Volumes/SPEEDCACHE/c`.

**Pass** if all three hold:
- 0 `batch` rows differ, and every chunk's standard output is byte-identical;
- 0 of 24,961 served results differ;
- the disagreements between each server and its own binary's `batch` rows fall on the same files for both binaries.

**If it fails,** v0.6.0 isn't tagged until the difference is explained.

**Output:** `parity_all.txt` in this folder.
