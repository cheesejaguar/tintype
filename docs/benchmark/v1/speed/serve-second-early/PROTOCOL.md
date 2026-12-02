# Protocol: `serve` starts the second network early (registered before any gate or timed run)

## Why

After PR #72 (main 3efdfec6), a `serve` request of 16 photos takes about
67 ms. Informal passes on the speed sample at 01:20 on 2026-12-02, with the
GPU otherwise idle, measured the second opinion's share:

| Models | ms per photo | Request total | Network |
|---|---|---|---|
| v0.6.0's models | 4.26 to 4.46 | 66.4 to 69.6 ms | 46.9 to 48.9 ms |
| without the second network | 2.65 to 2.78 | 40.7 to 42.7 ms | 26.8 to 27.1 ms |

So the second opinion costs about 25 ms of a request, 38%.

On main, `serve` starts the second network only once every photo of the
request has finished the first network's early exit. But the photos it is
asked about are mostly known sooner. Where the speed sample's photos finish
the first network (`batch` rows, v0.6.0's models):

| Finishes at check (views) | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| Inside the second opinion's band | 0 | 267 | 102 | 48 | 32 | 67 |
| Outside it | 1,275 | 208 | 1 | 0 | 0 | 0 |

Of the 250 photos still undecided after two checks, 249 end inside the
band.

## The change

For a request on the GPU with early exit and a second opinion, `serve` now
uses `Detector::score_staged_with_early_second`:

- A photo that finishes inside the band is sent to the second network at
  once, and its view is prepared while the first network goes on.
- Once every photo has either finished or is still undecided after the
  schedule's first two checks (`SECOND_FROM_STAGE` = 2), every photo still
  undecided is sent too. The second network then runs once, on the GPU's
  one command queue, while the first network finishes the undecided photos.
- A photo that ends outside the band has its second score thrown away.
- The second network takes each photo from `KeptPhotos` without copying
  it, or decodes it again if it was not kept, as on main.

Everything else is unchanged:

- Turbo requests and hosts without a GPU take main's path.
- So do requests without early exit or without a second opinion.
- `batch` is unchanged. Its code path gains only an argument it leaves
  empty.

**Why no output can change.**

- The first network runs as on main. The new code only watches which
  photos are left.
- Every photo inside the band is sent to the second network, with the same
  pixels and the same view. A photo finishing inside the band before the
  second check is sent when it finishes. Every later one is still undecided
  then, so it is sent with the rest.
- On the GPU a view's logit does not depend on what it is run with
  (`gpu_runs` keeps only run sizes that give the full batch's logits bit
  for bit), so its second logit is the same.
- The blend, the JPEG rule and the response are unchanged.
- A new GPU test, `second_early`, checks all of this bit for bit against
  running the two stages one after the other:
  - three requests of 16 photos, one with an unreadable file, and four of
    one photo;
  - the shipped band, a band that asks about every photo and one that asks
    about none;
  - starting at stages 0, 1, 2, 3, 99 and never;
  - one and four threads.

## What informal runs showed before this registration (disclosed)

- **Before any measurement of the change,** I guessed 5 to 15% less time
  per photo in `serve`.
- **Informal rounds, 02:14 to 02:17,** main against four variants:
  - Start after stage 2, as registered: 4.097 to 4.192 ms per photo,
    against main's 4.284 to 4.459.
  - Start after stage 1: 4.243 to 4.314.
  - Either rule with the second network on a command queue of its own:
    4.201 to 4.429. A queue of its own did not help.
- **Informal rounds, 02:35 to 02:39:**
  - Requests of 16: main 4.152 to 4.255, registered rule 4.007 to 4.171.
  - Two rules that also start early when the photos left fit in the second
    network's smallest run: 3.996 to 4.186.
  - Requests of 1: main 19.806 to 19.817, the registered rule 19.815 to
    19.997.
- **Every informal pass's results equalled main's.**
- **Expectation:** about 3 to 4% less time per photo in `serve`. The rule
  below may well not separate the two. If it does not, the result is
  reported as null.

## Binaries

- **B:** main at 3efdfec6. The binary
  `/Users/aaron/Code/veracity-scratch/target-speedlead3/release/tintype`,
  SHA-256 0338ae3181ec6c87…, was built from 949e8ca3. Its source, tests and
  Cargo files equal 3efdfec6's byte for byte: `git diff 949e8ca3 3efdfec6 --
  src tests Cargo.toml Cargo.lock build.rs` is empty.
- **C:** this branch, built from this commit into
  `/Users/aaron/Code/veracity-scratch/target-speedlead4`.
- **Models:** v0.6.0's. Candidate C's spec is `exp/default-precision`'s
  `models/tintype.json` (SHA-256 a5df663a…) with v0.6.0's weights, in
  `/Volumes/SPEEDRAM/models-candC`.

## Gates (all must hold)

Every gate compares B against C, with the scripts in this folder. They are
copied from `../serve-threads/`, unchanged but for their names and the
quiet check (see Speed).

1. **Tests:** `cargo test --release` passes. So do the ignored GPU tests
   `second_beside`, `drain_fill`, `view_reuse` and the new `second_early`.
2. **The speed sample, v0.6.0's models:** [parity_serve.py](parity_serve.py)
   `folder` on `/Volumes/TPBRAM/sample`. It must show:
   - `batch` rows identical and standard output byte-identical;
   - every served result identical;
   - each server agreeing with its own binary's `batch` rows.
3. **The speed sample, candidate C's spec:** gate 2 again, with
   `PARITY_MODELS=/Volumes/SPEEDRAM/models-candC`.
4. **The speed sample, turbo:** gate 2 again, with
   `PARITY_QUERY=mode=turbo` and `PARITY_BATCH_ARGS=--turbo`:
   - `batch --turbo` must be byte-identical;
   - every served turbo result must be identical;
   - where a server's turbo results disagree with its binary's
     `batch --turbo` rows, they must disagree on the same files for both
     binaries. The count is reported.
5. **The mixed folder, 1,000 photos and 300 clips:**
   - [mixed_parity.py](mixed_parity.py) builds it and checks that `batch`
     is byte-identical.
   - [parity_serve.py](parity_serve.py) `folder` on it, with `TMPDIR` on a
     RAM disk with room, must show `batch` identical and every served
     result identical.
   - Disagreements between `serve` and `batch` must be on the same files
     for both binaries.
6. **All 24,961 open-split files:** [parity_serve.py](parity_serve.py)
   `staged`, in chunks of 500, every SHA-256 checked, as in
   `../serve-threads/`. It must show:
   - `batch` and served results identical;
   - each server's disagreements with its own `batch` rows on the same
     files for both binaries.

**Amendment to gate 4, before any timed pass (02:56 on 2026-12-02).**

- **What happened.** Gate 4's first run ([parity_turbo.txt](parity_turbo.txt))
  had `batch --turbo` byte-identical. But 2 of 2,000 served turbo results
  differed between B and C. Both were in one request, and both differed in
  the last bits of the logit only (1.2851076 against 1.2851077, and
  0.6083722 against 0.6083720), with no verdict changed.
- **Why it can't be the change.** A turbo request has no second network
  (`Job::execute` drops it), so on this branch `serve` takes main's path.
- **What main does by itself.** The investigation
  [turbo_repeat.py](turbo_repeat.py) ([turbo_repeat.txt](turbo_repeat.txt))
  ran B as two servers and C as a third, each scoring the speed sample in
  turbo twice.
  - B's passes differed from each other on 0 or 1 files, the same way.
  - C's passes differed from each other on 1 file.
  - The files that differ change from pass to pass.
  - So turbo serving is not deterministic on main. On the CPU engine a
    view's sums depend on which views share its run. In a request, that
    follows the order in which the two decode workers finish.
- **Why the gate changes.** As written, gate 4 cannot hold even for B
  against itself. It now reads:
  1. `batch --turbo` byte-identical. This held in the first run.
  2. Every served turbo result identical, with requests of one photo, so
     that no photo shares a run with another's views. That makes the
     comparison deterministic. The run is [parity_serve.py](parity_serve.py)
     `folder` with `PARITY_PER_REQUEST=1`, a setting added to
     [serve_client.py](serve_client.py) for this.
  3. With requests of 16, the differing served results are reported, as in
     the first run and the investigation. Each must differ in the logit's
     last bits only, with no verdict changed.
  4. Disagreements between `serve` and `batch --turbo` are on the same
     files for both binaries, as before.
- **Disclosure.** Round 3's disclosed finding may owe something to the same
  effect: a first build there, which gave turbo every thread, changed 1
  turbo result in 320.

Gates 1 to 5 come before the timed runs. Gate 6 may run before or after
them, but never during a timed pass, and its chunks resume where they
stopped. The timed results count only if every gate passes.

## Speed

The research and photo-precision sessions are asked before the timed runs.
Each script waits before every timed pass until:

- no `cargo` or `rustc` process runs;
- no other `tintype` process runs. That means a process not stopped (state
  `T`) and using at least 1% of a processor in `ps`, besides the script's
  own servers. Another session's idle servers and paused jobs do not count.
- the GPU's utilisation is under 30%.

The scripts record the 1-minute load, the processes above 20% CPU and the
GPU's utilisation. The speed sample (2,000 files) and its warm-up are on
`/Volumes/TPBRAM`.

- **(a) `serve`, v0.6.0's models:** [serve_speed.py](serve_speed.py), B and
  C, five rounds in alternating order.
  - Each server starts once and scores the warm-up.
  - Each round, each server scores the 2,000 files over HTTP in requests of
    16, timed from the first request to the last answer.
  - Every pass's results must equal the first pass's.
- **(b) `serve`, candidate C's spec:** [serve_speed.py](serve_speed.py)
  with `PARITY_MODELS=/Volumes/SPEEDRAM/models-candC`, B and C, three
  rounds alternating.
- **(c) `batch`, v0.6.0's models:** [speed_run.py](speed_run.py), B, C and
  BSF (as in `../gpu-fed/`).
  - Each runs once on the warm-up.
  - Each is then timed from process start to exit on the 2,000 files, in
    three rounds of rotated order 1-2-3, 2-3-1, 3-1-2.
  - C's `batch` is B's code, so C is expected not to be separated from B.

**Ranking**, C against each other detector: "faster" if each of its rounds
beats each of the other's; otherwise "not separated".

**Wording:** if C is faster than BSF in (c), it is the "fastest of the
detectors timed on this sample and machine"; nothing broader.

**One timed run of each**, reported as it is. If (a) does not separate C
from B, the change is reported as a null result for `serve`.

## Scope

- Only `serve` changes, and only for requests on the GPU with early exit
  and a second opinion.
- Rows and results are unchanged, so precision and recall are unchanged.
- The CPU engine is not timed.
