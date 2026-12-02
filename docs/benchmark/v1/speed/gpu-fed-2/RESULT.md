# Result: `serve` faster than main and PR #70, every row unchanged; `batch` as PR #70, also with candidate C's spec

The protocol is [PROTOCOL.md](PROTOCOL.md), registered with the change in
9def5a59 (14:54 on 2026-12-01) before any gate or timed run. Each timed run
was its only one.

9def5a59 sat on PR #70's head, cf730210, on branch `perf/speed-lead-2`.
PR #70 then merged into main (588069d1), and the commits were carried onto
main at a06fcd34 on branch `perf/serve-fed` (the registered commit there is
236e5dd5). main's source, tests and Cargo files equal cf730210's byte for
byte (`git diff cf730210 a06fcd34 -- src tests Cargo.toml Cargo.lock` is
empty), and `git diff 9def5a59 236e5dd5` over the same paths is empty, so
the change is the registered code and C2's binary is the one gated and
timed.

- **B:** main at fac5409d (binary SHA-256 d193b58d…).
- **C1:** PR #70 at cf730210 (ae9f27ba…).
- **C2:** this branch at 9def5a59 (a17b36d6…).
- v0.6.0's models; candidate C's spec is `exp/default-precision`'s
  `models/tintype.json` (a5df663a…) with v0.6.0's weights, in
  `/Volumes/SPEEDRAM/models-candC`.

## Gates: all passed

| Gate | What | Result |
|---|---|---|
| 1 | `cargo test --release`, and the ignored GPU tests | 325 passed, 0 failed (14 ignored as usual); `second_beside`, `drain_fill` and `view_reuse` passed ([tests.txt](tests.txt)) |
| 2 | speed sample, 2,000 files: `batch` and `serve` | 0 rows differ, standard output byte-identical; 0 of 2,000 served results differ; every served result agrees with its binary's `batch` row ([parity_sample.txt](parity_sample.txt)) |
| 3 | all 24,961 open-split files, staged in 50 chunks of 500 from `data/fresh10`, every SHA-256 checked | B and C2 each wrote 24,961 rows; **0 rows differ**, every chunk's standard output byte-identical; **0 of 24,961 served results differ**; every served result agrees with its binary's `batch` row except two, the same two for both binaries and the same two as in `../gpu-fed/`: `sofake-ood` photos that `serve`'s 50-megapixel decode limit refuses. No copy was retried. Finished 17:10 ([parity_all.txt](parity_all.txt)) |
| 4 | mixed folder, 1,000 photos and 300 clips | standard output byte-identical ([parity_mixed.txt](parity_mixed.txt)) |
| 5 | `detect --json` on 16 single photos | all identical ([parity.txt](parity.txt)) |
| 6 | speed sample, warm-up, large cohort; warm-up with five profiles | all byte-identical ([parity.txt](parity.txt)) |
| 7 | gates 5 and 6 with candidate C's spec | all 24 outputs identical ([parity_candC.txt](parity_candC.txt), [detect-photos-candC.txt](detect-photos-candC.txt)) |

Gates 1, 2, 4, 5, 6 and 7 came before the timed runs, gate 3 after them, as
registered.

## Speed

The Apple M6, 14:58 to 15:12 on 2026-12-01, the speed sample on
`/Volumes/TPBRAM` ([speed.tsv](speed.tsv), [speed_run.log](speed_run.log),
[speed-serve.tsv](speed-serve.tsv), [serve_speed.log](serve_speed.log)). The
research and photo-precision sessions held their work. No other `tintype`,
`cargo` or `rustc` process ran during a timed pass, and the GPU's
utilisation before each pass was under 30% (0% for all but five passes,
which saw 11 to 22%). The machine was not otherwise quiet: the 1-minute load
was 2.9 to 8.9, and the processes above 20% CPU before passes included
`mediaanalysisd` (about 100%), `TGOnDeviceInferenceProviderService` (43 to
64%), another session's `python` (23 to 87%), `diskimagesiod` (70 to 98%),
WebKit, Mail and game launchers. The runs are reported as they are.

### (a) `batch`, v0.6.0's models

Milliseconds per image, process start to exit over 2,000 files:

| Detector | Round 1 | Round 2 | Round 3 | Median |
|---|---|---|---|---|
| Tintype main fac5409d (B) | 2.340 | 2.066 | 1.982 | 2.066 |
| Tintype PR #70 (C1) | 1.735 | 1.834 | 1.724 | 1.735 |
| **Tintype this branch (C2)** | **1.916** | **1.727** | **1.727** | **1.727** |
| BSF (AIGIBench release) | 2.707 | 2.959 | 2.584 | 2.707 |

- **C2 is faster than B** (its slowest round, 1.916, beats B's fastest,
  1.982) **and than BSF** (1.916 beats 2.584): in the registered wording,
  the **fastest of the detectors timed on this sample and machine**.
- **C2 and C1 are not separated**, as expected: C2's `batch` is C1's.
- C1 is again faster than B (1.834 beats 1.982), as in `../gpu-fed/`.

### (b) `serve`, 2,000 photos in requests of 16

Milliseconds per photo, first request to last answer:

| Server | Round 1 | Round 2 | Round 3 | Round 4 | Round 5 | Median |
|---|---|---|---|---|---|---|
| main fac5409d (B) | 7.668 | 9.102 | 8.621 | 7.362 | 7.472 | 7.668 |
| PR #70 (C1) | 7.736 | 8.763 | 7.656 | 7.593 | 7.615 | 7.656 |
| **this branch (C2)** | **6.941** | **7.111** | **7.175** | **6.383** | **6.282** | **6.941** |

- **C2 is faster than B** (7.175 beats 7.362) **and than C1** (7.175 beats
  7.593). By the medians C2 takes 9.5% less time than main: 144 photos a
  second against 130.
- **C1 and B are not separated**: PR #70 neither sped up nor slowed `serve`.
- Every pass's 2,000 results equalled the first pass's.
- The informal rounds before registration, on a quieter machine, put C2
  at 18% less than main; this run's busy machine slowed every server and
  narrowed the gap.

### (c) `batch`, candidate C's spec

| Detector | Round 1 | Round 2 | Round 3 | Median |
|---|---|---|---|---|
| Tintype main fac5409d (B) | 2.103 | 2.070 | 2.258 | 2.103 |
| **Tintype this branch (C2)** | **1.808** | **1.847** | **2.014** | **1.847** |

- **C2 is faster than B** with candidate C's spec (2.014 beats 2.070), by
  12% at the medians. The candidate spec costs about 7% more than v0.6.0's
  on this branch (1.847 against 1.727), because its stricter early exits
  send 42% more views through the first network; its narrower band sends
  fewer photos to the second.

## Where the time goes now

- **`batch`:** the GPU runs at its own pace (a traced run waited for work
  29 ms of 3,286); a 16-view photo run takes the same in the pipeline as
  alone. What is left is the network itself, plus about 85 ms to the first
  run and 30 ms after the last. Warming the run sizes at load and loading
  the second network beside the first did not shorten it (disclosed in the
  protocol), so neither is in this change.
- **`detect` on one photo:** fixed per-process cost. About 30 ms creating
  the Metal device, then for each network a load of 7 to 9 ms and a first
  run of 25 to 64 ms (pipelines and weights set up), against 5 to 8 ms for
  the real runs. A process that keeps its networks, as `serve` does, is
  the way to lower it.
- **`serve`:** after this change a request is mostly its two decode
  workers and its chain of dependent stage runs.

## Scope

- Rows are unchanged, so precision and recall are unchanged.
- The change is in `serve` (both parts) and in which run sizes the second
  network is compiled for at batches of 16 to 35; `batch` and `detect` run
  as on PR #70.
