# Protocol: `serve` decodes on every thread (registered before any timed run)

## Why

After PR #71 (main e38661af), a `serve` request is held up by its decoding.
The inference worker scores one request at a time, and each request decoded
its photos on two workers, so ten of the M6's twelve processors sat idle
while it did. `batch` decodes on every processor. The two workers date from
the server's first commit (79dd8416), which gives no reason for them.

Informal rounds on the speed sample before this registration, served in
requests of 16, between 17:46 and 17:50 on 2026-12-01 (D's training paused
for them):

- **Three rounds, main against a first build of this change:** main 8.574,
  6.405, 6.190 ms per photo; the change 4.756, 4.725, 4.649. Every pass's
  results equalled the first pass's.
- **Where a request's time went** (`Server-Timing`, summed over 125
  requests and divided by them; decode and views are summed over workers):
  - main: total 96.1 ms; decode 61.2, views 22.7, network 50.8.
  - the change: total 69.1 ms; decode 69.8, views 25.4, network 49.4.

  A request is now mostly its chain of network runs.

## The change

`serve` passes each request's photos to `score_staged_frames` and
`score_stream`, and the photos in the band to the second network's
`score_stream`, with as many decode workers as the server has inference
threads (`rayon::current_num_threads()`, which `RAYON_NUM_THREADS` sets),
and no more than the photos there are. This applies only to a network on
the GPU.

A network on the CPU engine keeps two workers. That covers turbo requests
and hosts without a GPU.

**Disclosed:** the first build gave every network all the threads. Turbo
requests (`?mode=turbo`, the eight-bit CPU engine) then changed one result
in 320 by one step in the last bit of its logit (−3.6121488 against
−3.6121485), with no verdict changed. The CPU engine's sums depend on how
views are grouped into runs, and the number of workers changes that
grouping. Both binaries gave the same results run after run. Keeping two
workers on the CPU engine gave 0 differences in 320. GPU runs give the same
logits however views are grouped: `gpu_runs` keeps only run sizes that give
the full batch's logits bit for bit.

**Why no output can change:** decoding is the same per photo, and each
photo's result depends only on its own pixels. On the GPU, the runs give
the same logits whichever photos share them. The CPU engine runs exactly as
on main.

## Binaries

- **B:** main at e38661af. The binary is SHA-256 a17b36d6…, built from
  9def5a59. Its source, tests and Cargo files equal e38661af's byte for
  byte: `git diff 9def5a59 e38661af -- src tests Cargo.toml Cargo.lock
  build.rs` is empty.
- **C:** this branch, built from this commit.
- v0.6.0's models. Candidate C's spec is `exp/default-precision`'s
  `models/tintype.json` (SHA-256 a5df663a…) with v0.6.0's weights, in
  `/Volumes/SPEEDRAM/models-candC`.

## Gates (all must hold)

Every gate compares B against C.

1. **Tests:** `cargo test --release` passes, and so do the ignored GPU
   tests `second_beside`, `drain_fill` and `view_reuse`.
2. **The speed sample, v0.6.0's models:** [parity_serve.py](parity_serve.py)
   `folder` on `/Volumes/TPBRAM/sample`. It must show:
   - `batch` rows identical and standard output byte-identical;
   - every served result identical;
   - each server agreeing with its own binary's `batch` rows.
3. **The speed sample, candidate C's spec:** gate 2 again, with
   `PARITY_MODELS=/Volumes/SPEEDRAM/models-candC`.
4. **The speed sample, turbo:** gate 2 again, with
   `PARITY_QUERY=mode=turbo` and `PARITY_BATCH_ARGS=--turbo`. `batch
   --turbo` must be byte-identical and every served turbo result
   identical. Where a server's turbo results disagree with its binary's
   `batch --turbo` rows, they must disagree on the same files for both
   binaries. The count is reported.
5. **The mixed folder, 1,000 photos and 300 clips:**
   - [mixed_parity.py](mixed_parity.py) builds it and checks that `batch`
     is byte-identical.
   - [parity_serve.py](parity_serve.py) `folder` on it must then show
     `batch` identical and every served result identical, with `TMPDIR` on
     the RAM disk.
   - Disagreements between `serve` and `batch` are reported. They must be
     on the same files for both binaries.
6. **All 24,961 open-split files:** [parity_serve.py](parity_serve.py)
   `staged`, in chunks of 500, with every SHA-256 checked, as in
   `../gpu-fed-2/`. It must show:
   - `batch` and served results identical;
   - each server's disagreements with its own `batch` rows on the same
     files for both binaries.

Gates 1 to 5 come before the timed runs. Gate 6 may run before or after
them, but never during a timed pass. Its chunks resume where they stopped.
The timed results count only if every gate passes.

## Speed

The research and photo-precision sessions are asked before the timed runs,
and the photo-precision session pauses D's training for them. Each script
waits before every timed pass until:

- no `cargo` or `rustc` process runs;
- no other `tintype` process runs;
- the GPU's utilisation is under 30%.

It records the 1-minute load, the processes above 20% CPU and the GPU's
utilisation. The speed sample (2,000 files) and its warm-up are on
`/Volumes/TPBRAM`.

**Amendment before any timed pass (18:24 on 2026-12-01).** The first
start, at 18:12, waited ten minutes without timing anything: the scripts
counted D's training as "another `tintype` process". That process is a
`tintype` which the photo-precision session had stopped (state `T`) for
the timed run. A stopped process does not run, so the scripts now count
only `tintype` processes that are not stopped. The GPU check and every
other condition are unchanged. That first start's logs are overwritten:
they held only waiting lines.

- **(a) `serve`, v0.6.0's models:** [serve_speed.py](serve_speed.py), B and
  C, five rounds in alternating order. Each server starts once and scores
  the warm-up. Each round, each server scores the 2,000 files over HTTP in
  requests of 16, timed from the first request to the last answer.
- **(b) `serve`, candidate C's spec:** [serve_speed.py](serve_speed.py)
  with `PARITY_MODELS=/Volumes/SPEEDRAM/models-candC`, B and C, three
  rounds alternating.
- **(c) `batch`, v0.6.0's models:** [speed_run.py](speed_run.py), B, C and
  BSF (as in `../gpu-fed/`). Each runs once on the warm-up and is then timed
  from process start to exit on the 2,000 files, in three rounds of
  rotated order 1-2-3, 2-3-1, 3-1-2. C's `batch` is B's code, so C is
  expected not to be separated from B.

**Ranking**, C against each other detector: "faster" if each of its rounds
beats each of the other's; otherwise "not separated". **Wording:** if C is
faster than BSF in (c), "fastest of the detectors timed on this sample and
machine"; nothing broader. **One timed run of each**, reported as it is.

## Scope

Only `serve` changes, and only for networks on the GPU. Rows and results
are unchanged, so precision and recall are unchanged. The CPU engine is not
timed.
