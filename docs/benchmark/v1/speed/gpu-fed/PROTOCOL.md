# Protocol: keep the GPU fed (registered before any timed run)

## Why

A profile of main fac5409d on TPB v1's speed sample (2,000 files, RAM
disk, the Apple M6 quiet) shows a pipeline the GPU sets the pace of:

- **The GPU is busy for 98% of the run.** With a per-run trace (an
  experiment build, not part of this change), the 85 network runs cover
  3,813 ms of a 3,895 ms span. Process start to the first run is about
  70 ms; the last run to exit about 30 ms.
- **But each run takes longer in the pipeline than on its own.** A run of
  64 views of the photo network takes 50.2 ms in the pipeline and 44.6 ms
  alone (`tintype profile --model-only`). The second network's runs of 16
  take 37.6 ms in the pipeline.
- **The cause is memory traffic.** The same 64-view run takes 67.0 ms beside
  two threads copying memory at about 105 GB/s, and 83.7 ms beside eight.
  CPU-only load (`yes`) slows it far less: 47.1 to 50.7 ms with ten
  processes. The network is bound by memory bandwidth, and the CPU side
  of the pipeline competes for it.
- **What the CPU side moves.** Per photo it decodes the file, clones the
  decoded photo for the second opinion, cuts out and converts all six
  views (11,470 views cut out for 3,704 scored), and builds a 64-bit
  integral image of the whole photo to rank its windows.
- **Smaller runs move less.** On their own, runs of 16 views of the photo
  network go through 1,497 views a second, against 1,464 for runs of 64,
  with the same logits bit for bit; at 384 pixels, runs of 9 go through 472
  a second against 449 for runs of 16.

## The change

Everything below changes when and how work is done, never what is
computed.

1. **The kept photo is shared, and later views are cut when a stage asks.**
   `batch`'s first stage hands each decoded photo to `KeptPhotos` without
   copying it (`keep_shared`). The first stage reads the same pixels; a
   photo it keeps that way costs it nothing more to keep, so its views are
   cut out only when early exit reaches them, or when the padding of a
   part-full run takes them (`Stages::cut_ahead`, side by side). The photo
   is dropped by the first stage before the second opinion is asked, so
   the second opinion takes it without a copy.
2. **GPU runs are handed over without waiting, on one command queue.**
   Every graph of the process runs on one Metal command queue, which takes
   runs one after another in the order they are handed over. The
   early-exit pipeline hands each batch to the GPU from its own thread and
   gets the logits back from Metal's completion handler; a batch split into
   several runs hands them all over at once. The two networks no longer take
   turns through a lock: the queue orders their runs.
3. **Smaller GPU runs.** In `batch`, the photo network's batches of 64
   views go to the GPU as four runs of 16 (`PHOTO_RUN_VIEWS`); the second
   network's batches become 63 photos, run 9 at a time
   (`SECOND_RUN_VIEWS`), and its 384-pixel network is compiled for runs of
   9 and the full batch. `serve` (second-network batches of 32) and
   `detect` with a few photos keep their run sizes.
4. **Window ranking from the corners only.** `rich_windows` ranks
   windows by sums of gradient energy read from an integral image of the
   whole photo, written and read as 64-bit sums, one per sample. A window's
   sum reads the integral image only at the window's corners, which lie on
   the half-crop grid; `corner_sums` computes the integral image there and
   nowhere else, in one pass that keeps two rows of luma.

**Why no output can change:**
- Every view is cut from the same decoded pixels, by the same code.
- A view's logit on the GPU engine does not depend on when its run runs,
  what runs beside it, or which batch size it is run in among the sizes
  kept: `gpu_runs` keeps a smaller compiled size only if it gives the full
  batch's logits bit for bit on this machine's GPU.
- The window ranking sums the same integers.
- Which views each photo looks at, in which order, with which checks, is
  unchanged.

## Disclosed before this registration

Informal interleaved timings on the speed sample, on the quiet M6, none of
them registered (scripts and logs outside the repository):

- **Decode workers (main, 4 rounds):** 12 workers (shipped) median 1.909 ms
  per image; 8 workers 1.934; 6 workers 1.892. Not separated.
- **Change 1 (4 rounds):** 1.917 / 1.876 / 1.886 at 12 / 8 / 6 workers.
- **Changes 1 and 2 (5 rounds):** main 1.902 (1.892–1.986), change 1
  alone 1.876 (1.872–1.883), changes 1 and 2 1.856 (1.851–1.865).
- **Run sizes (2 rounds, on changes 1 and 2):** runs as before 1.874 and
  1.849; photo runs of 16 1.750 and 1.742; photo runs of 24 in batches of
  72 1.753 and 1.763; second-network runs of 9 in batches of 63 1.804 and
  1.832; both, 16 and 9, 1.698 and 1.699; 24 and 9, 1.738 and 1.725.
- **Window ranking alone:** `rich_windows` over the 2,000 decoded photos,
  single-threaded, two passes each: 350 and 347 ms before, 282 and 282 ms
  after, with the same windows picked.

- **The final code (4 rounds):** main 1.916 (1.903–1.938); changes 1–3
  1.698 (1.693–1.700); changes 1–4 1.682 (1.681–1.687).

Every one of these runs gave main's 2,000 rows byte for byte. Also before
this registration, single passes of builds of changes 1, 1–2 and 1–4 gave
main's speed-sample rows byte for byte, with `TINTYPE_STATS` counting
11,470 views cut out by main and about 4,000 by this branch.

## Binaries

- **B:** main at fac5409d, `cargo build --release`.
- **C:** this branch.
- Both run with v0.6.0's models
  (`/Users/aaron/Code/veracity-scratch/wt-main-3509325b/models`).

## Gates (all must hold)

1. **Tests:** `cargo test --release` passes, and so do the ignored GPU tests
   `second_beside`, `drain_fill`, `view_reuse` and `lazy_preparation`.
2. **The speed sample:** [parity_serve.py](parity_serve.py) `folder` on the
   2,000 files: `batch --json` byte-identical, `serve` results identical,
   each server agreeing with its binary's `batch` rows.
3. **All 24,961 open-split files:** [parity_serve.py](parity_serve.py)
   `staged`, from `data/fresh10` in chunks of 500, every SHA-256 checked
   against `docs/benchmark/v1/open.tsv.gz`: the same three checks per chunk.
4. **The mixed folder** of `../photo-chunk/`, 1,000 photos and 300 clips:
   [mixed_parity.py](mixed_parity.py), standard output byte-identical.
5. **`detect`:** `detect --json` byte-identical on 16 single photos: 8 in
   the second-opinion band and 8 outside it, the 4 largest and 4 at the
   median size of each group by B's speed-sample rows
   ([parity.py](parity.py), as `docs/decode-once/`).
6. **Other sets and profiles** ([parity.py](parity.py)): `batch --json`
   byte-identical on the speed sample, its warm-up set, the large cohort of
   `docs/decode-once/` (100 JPEGs of 3.7 to 20 MB, whose window ranking
   takes the side-by-side path), and the warm-up set with `--all-views`,
   `--fast`, `--strict`, `--sensitive` and `--precise`.

Any difference stops the timed run and is reported.

**Order.** Gates 1, 2, 4, 5 and 6 come first. The timed run follows in a
window when the GPU is free, and gate 3, the longest, after it. The timed
result counts only if every gate passes.

## Speed, as `../photo-chunk/PROTOCOL.md`

[speed_run.py](speed_run.py), which is `../photo-chunk/`'s with B, C and
BSF only, its own GPU cache per binary, and the GPU check below.

- **Machine:** the Apple M6. The research and photo-precision sessions
  are asked to hold their work. Before each timed pass the script waits
  until no `cargo`, `rustc` or other `tintype` process runs and the GPU's
  utilisation is under 30%; it records the 1-minute load, the processes
  above 20% CPU and the GPU utilisation with each pass.
- **Files:** TPB v1's speed sample and its 100-file warm-up, on the RAM
  disk `/Volumes/TPBRAM`.
- **Detectors:** B, C, and BSF: AIGIBench's released Setting-II checkpoint
  (`HorizonTEL/AIGIBench` at 6c423c5b, SHA-256 ce8ce061…) with its
  repository's loader and network (`detector_codes/BSF-main` at 70d5b75e),
  MPS FP32, batch 32, 8 forked workers, through
  `../photo-chunk/bsf_timer.py`. The RAM disk that held BSF's code,
  checkpoint and PyTorch venv for `../photo-chunk/` is gone, so they are
  set up again on `/Volumes/SPEEDRAM`, the checkpoint checked against its
  SHA-256 prefix, and the venv's PyTorch version recorded in the result.
- **Rounds:** each detector runs once on the warm-up, then once on the 2,000
  files, timed from process start to exit. Three rounds in rotated order:
  1-2-3, 2-3-1, 3-1-2. Each Tintype binary has its own GPU cache directory.
- **Ranking:** C is "faster" than another detector if each of its three
  rounds beats each of the other's; otherwise "not separated".
- **Wording:** if C is faster than BSF, "fastest of the detectors timed on
  this sample and machine". Nothing broader.
- **One timed run**, reported as it is.
