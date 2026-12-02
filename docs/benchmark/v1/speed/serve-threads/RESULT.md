# Result: `serve` 25% faster with every row unchanged; `batch` as main and faster than BSF

The protocol is [PROTOCOL.md](PROTOCOL.md), registered with the change in
949e8ca3 (17:56 on 2026-12-01), before any gate or timed run. One
amendment, ed195113, came before any pass was timed: a stopped `tintype`
process does not count as running. Each timed run was its only one.

- **B:** main at e38661af. The binary's SHA-256 is a17b36d6…, built from
  9def5a59, whose source, tests and Cargo files equal e38661af's.
- **C:** this branch. The binary's SHA-256 is 0338ae31…, built from
  949e8ca3's source. Later commits change only files in this folder.
- v0.6.0's models. Candidate C's spec is `exp/default-precision`'s
  `models/tintype.json` (a5df663a…) with v0.6.0's weights, in
  `/Volumes/SPEEDRAM/models-candC`.

## Gates

| Gate | What | Result |
|---|---|---|
| 1 | `cargo test --release`, and the ignored GPU tests | Passed: 328 tests, 0 failed, including `second_beside`, `drain_fill` and `view_reuse` ([tests.txt](tests.txt)) |
| 2 | Speed sample, 2,000 files, `batch` and `serve`, v0.6.0's models | Passed. 0 rows differ, and the output is byte-identical. 0 served results differ. Every served result agrees with its binary's `batch` row ([parity_sample.txt](parity_sample.txt)) |
| 3 | Gate 2 with candidate C's spec | Passed. 0 rows differ, the output is byte-identical, and 0 served results differ. Serve agrees with batch throughout ([parity_candC.txt](parity_candC.txt)) |
| 4 | Gate 2 in turbo (`?mode=turbo`, `batch --turbo`) | Passed. `batch --turbo` is byte-identical, and 0 served turbo results differ. Each server disagrees with its own `batch --turbo` on all 2,000 files, the same for both binaries; see below ([parity_turbo.txt](parity_turbo.txt)) |
| 5 | Mixed folder of 1,000 photos and 300 clips, `batch` and `serve` | Passed on the rerun. `batch` is byte-identical ([parity_mixed.txt](parity_mixed.txt)). The first `serve` run had 9 transient clip errors on C; the rerun gave 0 differing results. See below ([parity_mixed_serve.txt](parity_mixed_serve.txt), [parity_mixed_serve_rerun.txt](parity_mixed_serve_rerun.txt)) |
| 6 | All 24,961 open-split files, 50 chunks of 500, SHA-256 checked | Passed. B and C each wrote 24,961 rows. 0 rows differ, and every chunk's output is byte-identical. 0 of 24,961 served results differ. Every served result agrees with its binary's `batch` row except two, the same two for both binaries and the same two as in `../gpu-fed-2/`: `sofake-ood` photos that `serve`'s 50-megapixel decode limit refuses. Ran 18:35 to 21:09, alongside D's training and then its scoring. No chunk was retried ([parity_all.txt](parity_all.txt)) |

**Gate 4, turbo through `serve` against `batch --turbo`.** The commands
format their rows differently, on main as on this branch:

- `batch --turbo` writes `"second_opinion": false`, and `serve` leaves the
  field out.
- Some logits differ in the last bit between the two commands. For
  example, `11159.jpg` gives −3.0122521 in `batch` and −3.0122523 in
  `serve`. B and C give identical rows and identical served results, so
  every such difference is the same for both binaries.

Before registration, a first build also gave turbo requests every thread.
That changed one turbo result in 320 by one step in the last bit of its
logit. That is why the CPU engine keeps two workers. PROTOCOL.md describes
it.

**Gate 5's first `serve` run.** 9 clips that B scored came back from C as
`unreadable_media`. They were the folder's last and largest clips, 3.12 to
3.22 MB each. Every photo result was identical. The failure did not
reproduce:

- The same 9 clips, sent again to both servers, gave identical logits,
  equal to B's in the gate. That held with `TMPDIR` on the same RAM disk and
  on another one.
- The full rerun, with `TMPDIR` on a RAM disk with room, gave 0 differing
  results.

The cause is not established. Two conditions held during the first run:

- the RAM disk holding `TMPDIR` and the GPU caches ended 97% full, with
  122 MB free;
- the system video decoder was shared with D's training, which was
  decoding video.

Neither involves this change. `serve` scores a request's clips before
decoding any of its photos, through code that this change doesn't touch.

## Speed

The Apple M6 was used from 18:24 to 18:35 on 2026-12-01, with the speed
sample on `/Volumes/TPBRAM` ([speed-serve.tsv](speed-serve.tsv),
[speed-serve-candC.tsv](speed-serve-candC.tsv), [speed.tsv](speed.tsv) and
their logs).

- **Other sessions:** the photo-precision session had stopped D's training
  for the run, and the research session had no Mac GPU work.
- **Checks:** before every timed pass, no other `tintype`, `cargo` or
  `rustc` process ran, and the GPU's utilisation was 0%.
- **Load:** the 1-minute load was 1.84 to 4.68.
- **Processes above 20% CPU before passes:** `corespotlightd` (up to
  335%), `diskimagesiod` (90 to 99%), `mediaanalysisd` (98 to 110%), WebKit,
  and a Python process (28 to 45%).

The runs are reported as they are.

### (a) `serve`, v0.6.0's models, 2,000 photos in requests of 16

Milliseconds per photo, from the first request to the last answer:

| Server | R1 | R2 | R3 | R4 | R5 | Median |
|---|---|---|---|---|---|---|
| main e38661af (B) | 5.943 | 5.895 | 5.847 | 5.886 | 5.846 | 5.886 |
| **this branch (C)** | **4.440** | **4.409** | **4.447** | **4.383** | **4.385** | **4.409** |

- **C is faster than B:** its slowest round, 4.447, beats B's fastest,
  5.846. By the medians, C takes 25% less time: 227 photos a second
  against 170.
- Every pass's 2,000 results equalled the first pass's.
- B's 5.886 is lower than the same binary's 6.941 in `../gpu-fed-2/`,
  where it was C2. That machine was busier, and D's training was not then
  paused.

### (b) `serve`, candidate C's spec

| Server | R1 | R2 | R3 | Median |
|---|---|---|---|---|
| main e38661af (B) | 5.450 | 5.475 | 5.368 | 5.450 |
| **this branch (C)** | **3.955** | **3.993** | **4.031** | **3.993** |

- **C is faster than B:** its slowest round, 4.031, beats B's fastest,
  5.368. By the medians, C takes 27% less time.

### (c) `batch`, v0.6.0's models

Milliseconds per image, from process start to exit over 2,000 files:

| Detector | R1 | R2 | R3 | Median |
|---|---|---|---|---|
| Tintype main e38661af (B) | 1.729 | 1.730 | 1.704 | 1.729 |
| Tintype this branch (C) | 1.743 | 2.024 | 1.697 | 1.743 |
| BSF (AIGIBench release) | 2.816 | 2.764 | 2.870 | 2.816 |

- **C and B are not separated**, as expected: C's `batch` is B's code.
- **C is faster than BSF:** its slowest round, 2.024, beats BSF's fastest,
  2.764. In the registered wording, that makes it the fastest of the
  detectors timed on this sample and machine. Main is equally fast, and
  this run does not separate the two.

## Where the time goes now

These figures are informal, from `Server-Timing` before registration
(PROTOCOL.md).

- **`serve`:** a request of 16 photos now takes about 69 ms, of which
  about 49 ms are the chain of network runs. Its decoding is spread over
  twelve threads. What is left is the early-exit stages running one after
  another on a few photos each. It also includes the second network's
  padded run of 9 views for the roughly 4 photos in the band. A run
  shorter than 9 views changes the logits on the M6, so it cannot be made
  shorter.
- **`batch`:** unchanged since `../gpu-fed-2/`. The GPU runs at its own
  pace.

## Scope

- Only `serve` changes, and only for networks on the GPU. Turbo requests
  and hosts without a GPU keep two decode workers, as on main.
- Rows and results are unchanged, so precision and recall are unchanged.
