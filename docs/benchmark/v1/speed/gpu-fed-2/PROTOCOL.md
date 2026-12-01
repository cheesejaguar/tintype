# Protocol: keep the GPU fed, round 2 (registered before any timed run)

## Why

A profile of PR #70's branch (cf730210), on the Apple M6 with TPB v1's
speed sample, finds:

- **`batch` runs at the GPU's own pace.** In a traced run (an experiment
  build, not part of this change) the GPU waited for work for 29 ms of a
  3,286 ms span. A 16-view run of the photo network took a median of
  10.6 ms in the pipeline, against 10.7 ms on its own. What is left is at
  the ends:
  - process start to the first run, 84 ms;
  - the first run of each network, which costs far more than the rest
    (54 ms for the first 16-view photo run, against about 11 ms): Metal
    and MPSGraph set up the network's pipelines and weights then;
  - the second network, loaded only after the photo network.
- **`serve` is held up by the second network's runs and by two decode
  workers.**
  - A request holds 16 photos. About 4 of them go to the second opinion,
    and they run as one padded run of 16 at 384 pixels (36 ms on its own),
    where one run of 9 takes 19 ms.
  - Its two decode workers cut out and convert all six views of each photo
    (one photo at a time keeps its pixels), and each photo is copied for the
    second opinion.
  - Informal rounds before this registration: main 7.121, PR #70 6.972 ms
    per photo.
- **`detect` on one photo is fixed cost.** On a 0.17 MB PNG in the band,
  traced: about 30 ms creating the Metal device before anything is loaded,
  then 9 ms to load the photo network and 40 to 64 ms for its first run on
  zeros (the warm-up), 8 ms for the real run, then 7 ms to load the second
  network, 25 to 41 ms for its first run and 5 ms for the real run.
  Specialising an executable explicitly before caching it does not carry
  over to the next process (tried; the first run costs the same).
  - Loading the second network beside the first, before knowing it is
    needed, brought photos in the band from 103 to 95 ms and photos outside
    it from 82 to 85 ms (informal medians, 3 rounds over the 16 photos of
    `../gpu-fed/detect-photos.txt`), about even overall, so it is not part of
    this change. `detect` is unchanged here.

## The change

Both parts are in `serve`; `batch` and `detect` run as on PR #70.

1. **`serve` shares each kept photo and cuts later views when a stage
   asks,** as `batch` does since PR #70: early exit takes each photo as
   `KeptPhotos::keep_shared` hands it over (`score_staged_frames`), so its
   two decode workers no longer cut out all six views of each photo, and no
   photo is copied for the second opinion.
2. **The second network runs 9 views at a time in batches of 16 to 35**,
   which `serve`'s batches of 32 are; it is compiled for runs of 9, 16 and
   32 there. Batches of 36 and more (`batch`) keep PR #70's runs of 9;
   smaller ones (`detect` with a few photos) keep running whole.

**Why no output can change:** the same photos, views, pixels and logits;
only when views are cut out and which run sizes the second network is run
in. The run sizes kept are those `gpu_runs` checks give the full batch's
logits bit for bit.

## Disclosed before this registration

Informal timings, none registered, all with every row or result equal to
main's:

- **`serve`, 2,000 photos in requests of 16:** main 7.121, 6.916 and
  7.254 ms per photo; PR #70 6.972, 6.906 and 7.071; this change with the
  two parts below 5.714, 5.913 and 5.731 (3 rounds), and, 2 rounds of
  the build registered here, main 6.959 and 6.838 against 5.722 and 5.669.
- **Tried for `batch` and dropped:** loading the second network beside the
  photo network, and a first run of each network's run size on zeros at
  load. Over 4 rounds `batch` took 1.746 ms per photo (median) against
  PR #70's 1.783, and with candidate C's spec 1.831 against 1.841: not
  separated, with the GPU busy 13 to 24% before some passes. The
  original code's reason not to warm larger jobs held up: a warm-up holds
  the first real run, and with it the pipeline, until it is done.
- **Tried for `detect` and dropped:** loading the second network beside the
  photo network when a few photos are scored (above).
- **`batch` traced** on the speed sample with v0.6.0's spec: 3.40 s; with
  candidate C's spec: 3.99 s (4,541 first-stage views against 3,188, 180
  photos to the second opinion against 516).

## Binaries

- **B:** main at fac5409d (binary SHA-256 d193b58d…), as in `../gpu-fed/`.
- **C1:** PR #70 at cf730210 (ae9f27ba…).
- **C2:** this branch.
- v0.6.0's models; for (c) and gate 7, candidate C's spec:
  `exp/default-precision`'s `models/tintype.json` (SHA-256 a5df663a…) with
  v0.6.0's weights.

## Gates (all must hold)

1. **Tests:** `cargo test --release` passes, and so do the ignored GPU
   tests `second_beside`, `drain_fill` and `view_reuse`.
2. **The speed sample:** [parity_serve.py](parity_serve.py) `folder`, B
   against C2: `batch` byte-identical, `serve` results identical, each
   server agreeing with its binary's `batch` rows.
3. **All 24,961 open-split files:** [parity_serve.py](parity_serve.py)
   `staged` in chunks of 500, SHA-256 checked, B against C2.
4. **The mixed folder:** [mixed_parity.py](mixed_parity.py), B against C2.
5. **`detect`:** [parity.py](parity.py) on its 16 photos, B against C2.
6. **Other sets and profiles:** [parity.py](parity.py): the speed sample,
   warm-up, large cohort, and the warm-up with `--all-views`, `--fast`,
   `--strict`, `--sensitive` and `--precise`, B against C2.
7. **Candidate C's spec:** gates 5 and 6 again with
   `PARITY_MODELS=/Volumes/SPEEDRAM/models-candC`.

Gates 1, 2, 4, 5, 6 and 7 come before the timed runs, gate 3 after them.
The timed results count only if every gate passes.

## Speed

The research and photo-precision sessions are told before the timed runs.
Each script waits before every timed pass until no `cargo`, `rustc` or
other `tintype` process runs and the GPU's utilisation is under 30%, and
records the 1-minute load, the processes above 20% CPU and the GPU's
utilisation. The speed sample and its warm-up are on `/Volumes/TPBRAM`.

- **(a) `batch`, v0.6.0's models:** [speed_run.py](speed_run.py), B, C1, C2
  and BSF (as in `../gpu-fed/`), each once on the warm-up and then timed
  from process start to exit on the 2,000 files, in three rounds of
  rotated order 1-2-3-4, 2-3-4-1, 3-4-1-2. C2's `batch` runs as C1's, so
  (a) repeats `../gpu-fed/`'s comparison on today's machine.
- **(b) `serve`:** [serve_speed.py](serve_speed.py), B, C1 and C2, five
  rounds, the order rotating. Each server starts once and scores the
  warm-up; each round, each scores the 2,000 files over HTTP in requests
  of 16, timed from the first request to the last answer.
- **(c) `batch`, candidate C's spec:** [speed_run.py](speed_run.py), B and C2,
  three rounds, alternating.

**Ranking**, each C against each other detector: "faster" if each of its
rounds beats each of the other's; otherwise "not separated". **Wording:** if
C2 is faster than BSF in (a), "fastest of the detectors timed on this
sample and machine"; nothing broader. **One timed run of each**, reported
as it is.
