# Result: keeping the GPU fed makes `batch` 12% faster, with every row unchanged

The protocol is [PROTOCOL.md](PROTOCOL.md), registered with the change in
1b327398 (pushed 13:45 on 2026-12-01) before any gate or timed run. This was
the only registered timed run.

- **B:** main at fac5409d (binary SHA-256 d193b58d…).
- **C:** this branch at 1b327398 (binary SHA-256 ae9f27ba…).
- Both ran with v0.6.0's models
  (`/Users/aaron/Code/veracity-scratch/wt-main-3509325b/models`).

One gate script changed after registration: 8e479169 lets
[parity_serve.py](parity_serve.py) put its GPU caches under
`PARITY_CACHES` (here `/Volumes/SPEEDSTAGE/caches`), because
`/Volumes/TPBRAM` was nearly full. Nothing it checks changed.

## Gates: all passed

| Gate | What | Result |
|---|---|---|
| 1 | `cargo test --release`, and the ignored GPU tests | 325 passed, 0 failed (14 ignored as usual); `second_beside`, `drain_fill` and `view_reuse` passed ([tests.txt](tests.txt)) |
| 2 | speed sample, 2,000 files: `batch` and `serve` | 0 rows differ, standard output byte-identical; 0 of 2,000 served results differ; every served result agrees with its binary's `batch` row ([parity_sample.txt](parity_sample.txt)) |
| 3 | all 24,961 open-split files, staged in 50 chunks of 500 from `data/fresh10`, every SHA-256 checked | B and C each wrote 24,961 rows; **0 rows differ**, every chunk's standard output byte-identical; **0 of 24,961 served results differ**; every served result agrees with its binary's `batch` row except two, the same two for both binaries: `sofake-ood` photos that `serve`'s 50-megapixel decode limit refuses, as in `../drain-fill/RESULT.md`. No copy was retried ([parity_all.txt](parity_all.txt)) |
| 4 | mixed folder, 1,000 photos and 300 clips | standard output byte-identical ([parity_mixed.txt](parity_mixed.txt)) |
| 5 | `detect --json` on 16 single photos, 8 in the band | all 16 identical ([parity.txt](parity.txt), [detect-photos.txt](detect-photos.txt)) |
| 6 | `batch --json` on the speed sample, warm-up set and large cohort, and the warm-up set with `--all-views`, `--fast`, `--strict`, `--sensitive` and `--precise` | all byte-identical ([parity.txt](parity.txt)) |

Gates 1, 2, 4, 5 and 6 came before the timed run and gate 3 after it, as
registered.

## Speed

The Apple M6 Mac mini, 13:50 to 13:55 on 2026-12-01, the speed sample on
the RAM disk `/Volumes/TPBRAM` ([speed.tsv](speed.tsv),
[speed_run.log](speed_run.log)). The research and photo-precision sessions
were asked to hold their work. Before every timed pass the GPU's
utilisation was 0% and no other `tintype`, `cargo` or `rustc` process ran;
the 1-minute load was 1.6 to 5.3, and the only process above 20% CPU was
`ScreenTimeSettingsAgent` (48%) before C's second round.

Milliseconds per image, timed from process start to exit over 2,000 files:

| Detector | Round 1 | Round 2 | Round 3 | Median |
|---|---|---|---|---|
| Tintype main fac5409d (B) | 1.932 | 1.889 | 1.898 | 1.898 |
| **Tintype, the GPU kept fed (C)** | **1.672** | **1.678** | **1.657** | **1.672** |
| BSF (AIGIBench release) | 2.568 | 2.523 | 2.485 | 2.523 |

Ranked by the registered rule, where one detector is faster than another
only if each of its rounds beats each of the other's:
- **C is faster than B.** C's slowest round, 1.678, beats B's fastest, 1.889.
- **C is faster than BSF.** 1.678 beats 2.485.

C takes 0.23 ms less per image than main, 12% less, and 0.85 ms less than
BSF, 34% less: BSF takes 1.51 times as long. In the registered wording, C
is the **fastest of the detectors timed on this sample and machine**. At
C's median that is about 600 photos a second, against 527 for main and 396
for BSF.

BSF ran from a PyTorch 2.15.0 venv (torchvision 0.29.2) set up for this run
on `/Volumes/SPEEDRAM`, with the checkpoint matching its SHA-256 in full
(ce8ce061ae07f3906bde576f639ca2e2b4230f6d9ab27bcb28ab97bb4c40827a). Its
figure is its wall time over all 2,000 files, as before, although its loader
scored 1,984 of them. `../photo-chunk/RESULT.md` timed it at 2.42 to 2.46
ms per image with a different venv and a busier machine (load 3.2 to 6.9),
and main's predecessor at 2.25 to 2.26; both runs rank the same way.

## What made the difference

Informal, unregistered rounds before the registration (disclosed in
[PROTOCOL.md](PROTOCOL.md)) attribute the gain roughly as:

| Step | Median ms per image | Against main |
|---|---|---|
| main | 1.90 | |
| 1. shared kept photo, later views cut when asked | 1.876 | −1.4% |
| 2. runs handed over without waiting, one queue | 1.856 | −2.4% |
| 3. photo runs of 16, second-network runs of 9 | 1.698 | −11% |
| 4. window ranking from the corners | 1.682 | −12% |

The largest step is the run size. The networks are held up by memory
traffic, not arithmetic: a 64-view run of the photo network takes 44.6 ms
alone and 67 ms beside two threads copying memory. Runs of 16 and 9 keep
more of each run's activations in the GPU's caches, so they move less
through memory and are slowed less by what the CPU moves meanwhile; on their
own they are only 2–5% faster per view, inside `batch` 6–9%.

## Scope

- **Rows.** Every row is unchanged, so precision and recall are unchanged.
- **Where it applies.** Changes 1 and 3 are in `batch`'s photo pipeline
  (the default profile, with the second opinion beside early exit). Change
  2 applies to every GPU run of the process, `serve` and `detect`
  included; change 4 to every texture-ranked view. `serve` keeps its run
  sizes and was not timed. In gate 3, beside other work, its requests
  summed 185 s for C against 195 s for B over the 50 chunks; that is not a
  timed measurement.
- **Other machines.** The run sizes kept are those that give the full
  batch's logits bit for bit on the machine's GPU, checked when a network
  is compiled. On the M6, runs of 9 views and more agree with 64; a GPU
  where 9 or 16 disagree falls back to the next size up that agrees.
- **Memory.** Change 1 holds less than before: a photo kept for the second
  opinion is no longer copied, and later views are no longer cut out and
  converted ahead of time. One unregistered `/usr/bin/time -l` run each,
  during gate 3: peak resident 2.36 GB for B and 1.73 GB for C on the speed
  sample, 3.27 GB and 3.02 GB on the large cohort.
