# Result: `serve` 4% faster with v0.6.0's model but 6% slower with candidate C's spec, every row unchanged

## Summary

- **v0.6.0's model:** the change makes `serve` 4% faster, and every round
  beat every round of main.
- **Candidate C's spec:** the change makes `serve` 6% slower, and every
  round of main beat every round of the change.
- **`batch`:** unchanged, and faster than BSF.
- **Outputs:** no row or served result changes.

## Protocol and binaries

The protocol is [PROTOCOL.md](PROTOCOL.md). It was registered with the
change in 41f5aae1 at 02:42 on 2026-12-02, before any gate or timed run.

One amendment came at 02:53, in 13b8ee82, before any timed pass. It
concerns gate 4: turbo serving varies in the last bits from run to run on
main itself (see below). Each timed run was its only one.

- **B:** main at 3efdfec6. The binary's SHA-256 is 0338ae31…. It was built
  from 949e8ca3, whose source, tests and Cargo files equal 3efdfec6's.
- **C:** this branch. The binary's SHA-256 is 10183fdb…, built from
  41f5aae1. Later commits change only files in this folder.
- **Models:** v0.6.0's. Candidate C's spec is `exp/default-precision`'s
  `models/tintype.json` (a5df663a…) with v0.6.0's weights.

## Gates

| Gate | What | Result |
|---|---|---|
| 1 | `cargo test --release`, and the ignored GPU tests | Passed: 329 tests, 0 failed. They include `second_beside`, `drain_fill`, `view_reuse` and the new `second_early` ([tests.txt](tests.txt)) |
| 2 | Speed sample, 2,000 files, `batch` and `serve`, v0.6.0's models | Passed. 0 rows differ, and the output is byte-identical. 0 served results differ, and every served result agrees with its binary's `batch` row ([parity_sample.txt](parity_sample.txt)) |
| 3 | Gate 2 with candidate C's spec | Passed, with the same counts: all 0 ([parity_candC.txt](parity_candC.txt)) |
| 4 | Turbo, as amended | Passed, with one disclosed exception in code this change does not reach; see below ([parity_turbo.txt](parity_turbo.txt), [parity_turbo_single.txt](parity_turbo_single.txt), [turbo_repeat.txt](turbo_repeat.txt), [turbo_batch_repeat.txt](turbo_batch_repeat.txt)) |
| 5 | Mixed folder of 1,000 photos and 300 clips, `batch` and `serve` | Passed. `batch` is byte-identical ([parity_mixed.txt](parity_mixed.txt)). 0 served results differ. The 600 serve-vs-batch disagreements are the 300 clips for each binary, as in `../serve-threads/` ([parity_mixed_serve.txt](parity_mixed_serve.txt)). A first attempt is not counted; see below |
| 6 | All 24,961 open-split files, 50 chunks of 500, SHA-256 checked | Passed. B and C each wrote 24,961 rows. 0 rows differ, and every chunk's output is byte-identical. 0 of 24,961 served results differ. Every served result agrees with its binary's `batch` row except two, the same two for both binaries and the same two as in `../serve-threads/`: `sofake-ood` photos that `serve`'s 50-megapixel decode limit refuses. Ran 03:15 to 03:23, after the timed runs; no chunk was retried ([parity_all.txt](parity_all.txt)) |

### Gate 4, turbo

A turbo request has no second network, so on this branch `serve` runs
main's code for it. Each point below is a criterion of the amended gate.

1. **`batch --turbo` byte-identical.**
   - It was byte-identical in the first run.
   - In the second run, the single-photo check, one row differed:
     `sofake-ood/…/0000697.jpg`. C's logit was −0.10381731, against
     −0.10381722 from B in that run. No verdict changed.
   - Four more runs, B, C, B and C, gave identical rows to one another,
     with −0.10381722 for that photo ([turbo_batch_repeat.txt](turbo_batch_repeat.txt)).
   - So one `batch --turbo` run in six gave a last-bit difference, in code
     that is main's on both binaries.
2. **Served turbo results with requests of one photo:** 0 of 2,000
   differ.
3. **Served turbo results with requests of 16:**
   - The first run had 2 differing, both in one request. They differed in
     the logit's last bits only (1.2851076 against 1.2851077, and
     0.6083722 against 0.6083720), with no verdict changed.
   - The investigation ([turbo_repeat.txt](turbo_repeat.txt)) found B's
     own passes differing from each other on 0 or 1 files, and C's on 1.
     The files that differ change from pass to pass.
4. **Serve against `batch --turbo`:** they disagree on every file, for
   both binaries, as on main in `../serve-threads/`. The commands format
   their rows differently, and some logits differ in the last bit.

**Finding about main.** Turbo serving is not deterministic, and
`batch --turbo` occasionally isn't either. On the CPU engine a view's sums
depend on which views share its run, so it depends on the order in which
the decode workers finish. The differences seen are in the last bits.

### Gate 5, the first attempt

The first attempt ran out of room on the RAM disk that holds the folder,
which was filled by my own informal runs' GPU caches. The folder was only
partly built (714 files), and B's `batch` wrote no rows. Its log is kept
as [parity_mixed_serve_diskfull.txt](parity_mixed_serve_diskfull.txt).
After freeing room, the gate was run from the start.

## Speed

The Apple M6 was used from 03:02 to 03:14 on 2026-12-02, with the speed
sample on `/Volumes/TPBRAM` ([speed-serve.tsv](speed-serve.tsv),
[speed-serve-candC.tsv](speed-serve-candC.tsv), [speed.tsv](speed.tsv) and
their logs).

- **Other sessions:** the photo-precision session held off its CPU and
  GPU jobs, and the research session had no Mac GPU work.
- **Checks:** before every timed pass, no `cargo` or `rustc` ran, no other
  `tintype` used the CPU, and the GPU's utilisation was 0%. Each pass first
  waited 15 to 30 s for the GPU reading to fall after the pass before, as
  in `../serve-threads/`.
- **Load:** the 1-minute load was 1.27 to 2.86.
- **Processes above 20% CPU before passes:** a Python process (24 to 85%),
  `corespotlightd` (113 to 336%), `mediaanalysisd`, `diskimagesiod`,
  `photolibraryd`, `linkd` and WebKit.

The runs are reported as they are.

### (a) `serve`, v0.6.0's models, 2,000 photos in requests of 16

Milliseconds per photo, from the first request to the last answer:

| Server | R1 | R2 | R3 | R4 | R5 | Median |
|---|---|---|---|---|---|---|
| main 3efdfec6 (B) | 4.325 | 4.271 | 4.214 | 4.268 | 4.231 | 4.268 |
| **this branch (C)** | **4.156** | **4.049** | **4.084** | **4.111** | **4.099** | **4.099** |

- **C is faster than B.** Its slowest round, 4.156, beats B's fastest,
  4.214. By the medians, C takes 4.0% less time: 244 photos a second
  against 234.
- That is below the 5 to 15% guessed before any measurement. It is in line
  with the 3 to 4% of the informal rounds disclosed in the protocol.
- Every pass's 2,000 results equalled the first pass's.

### (b) `serve`, candidate C's spec

| Server | R1 | R2 | R3 | Median |
|---|---|---|---|---|
| main 3efdfec6 (B) | 3.859 | 3.977 | 3.859 | 3.859 |
| this branch (C) | 4.077 | 4.099 | 4.054 | 4.077 |

- **C is not faster than B. It is slower.** Every round of B beat every
  round of C. By the medians, C takes 5.6% more time.

**Why.** The registered rule starts the second network once every photo
has finished or is past the second check. It assumes that a photo still
undecided there will end inside the band. That holds for v0.6.0's model.
It does not hold for candidate C's spec, which has a narrower band (−2 to
2, against −4 to 4) and ten views ([candidate C's `batch` rows on the
speed sample](#where-the-band-photos-finish-the-first-network)):

| | v0.6.0's spec | Candidate C's spec |
|---|---|---|
| Photos still undecided after the second check | 250 | 467 |
| …of which end inside the band | 249 | 172 (37%) |
| Photos inside the band, per request of 16 | 4.1 | 1.4 |
| Requests of 16 with no photo inside the band, of 125 | 16 | 60 |
| …with an early run all the same | 0 | 37 |

- With candidate C's spec, the change asks about many photos that end
  outside the band.
- In the speed sample's 125 requests, no photo ends inside the band in
  60. Main runs no second network for those. In 37 of them (30% of all
  requests), photos are still undecided after the second check, so the
  change runs a padded second-network run of about 20 ms on the GPU's one
  queue, holding the first network up. With v0.6.0's model this never
  happens: in its 16 such requests, no photo is undecided by then.
- In 12 requests with candidate C's spec, and 13 with v0.6.0's, more than
  9 photos are asked about. The run is then larger than the smallest one,
  which can cost more than main's run for the photos inside the band.

### (c) `batch`, v0.6.0's models

Milliseconds per image, from process start to exit over 2,000 files:

| Detector | R1 | R2 | R3 | Median |
|---|---|---|---|---|
| Tintype main 3efdfec6 (B) | 1.684 | 1.665 | 1.672 | 1.672 |
| Tintype this branch (C) | 1.682 | 1.669 | 1.689 | 1.682 |
| BSF (AIGIBench release) | 2.522 | 2.496 | 2.533 | 2.522 |

- **C and B are not separated**, as expected: C's `batch` is B's code.
- **C is faster than BSF.** Its slowest round, 1.689, beats BSF's fastest,
  2.496. In the registered wording, it is the fastest of the detectors
  timed on this sample and machine. Main is equally fast.

## Where the band photos finish the first network

Counts from `batch` rows on the speed sample:

| Finishes at check (views) | 1 | 2 | 3 | 4 | 5 | 6 or 10 |
|---|---|---|---|---|---|---|
| v0.6.0, inside the band | 0 | 267 | 102 | 48 | 32 | 67 |
| v0.6.0, outside | 1,275 | 208 | 1 | 0 | 0 | 0 |
| candidate C, inside the band | 0 | 0 | 20 | 19 | 29 | 104 |
| candidate C, outside | 616 | 917 | 199 | 62 | 24 | 10 |

## What this means

- **With v0.6.0's model,** the change takes 4% off a `serve` request and
  changes no output.
- **With candidate C's spec,** it costs 6%.
- If candidate C's spec, or another schedule like it, may become the
  default, this change should not be merged as it is.

**A rule that cannot cost more.** This is an idea, not tested or
registered. Start the second network early only when both of these hold:

- a photo has already finished inside the band, so that a run is certain;
- every photo that may still be asked about fits in the second network's
  smallest run, so that no larger run is needed.

Otherwise, wait as main does. With v0.6.0's model, that would start at the
same point as the registered rule for most requests. With candidate C's
spec, it would never add a run. It would need its own registration and
timing.

## Scope

- Only `serve` changes, and only for requests on the GPU with early exit
  and a second opinion. Turbo requests, hosts without a GPU and `batch`
  keep main's path.
- Rows and results are unchanged, so precision and recall are unchanged.
