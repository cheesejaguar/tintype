# Result: Tintype main is faster than seven of eight published detectors; against BSF it is not separated

## Summary

| Detector | R1 | R2 | R3 | **Median ms per image** | Images per second | × Tintype's time | Registered call |
|---|---|---|---|---|---|---|---|
| **Tintype main (v0.6.0 default)** | 2.713 | 1.667 | 1.666 | **1.667** | 600 | 1.0 | |
| BSF | 2.576 | 2.464 | 2.491 | 2.491 | 401 | 1.49 | not separated |
| Community Forensics 384 | 3.064 | 2.923 | 2.926 | 2.926 | 342 | 1.76 | Tintype faster |
| ResNet-50 baseline (AIGIBench) | 4.341 | 4.344 | 4.328 | 4.341 | 230 | 2.60 | Tintype faster |
| NPR | 4.423 | 4.339 | 4.381 | 4.381 | 228 | 2.63 | Tintype faster |
| DFFreq | 5.420 | 5.300 | 5.294 | 5.300 | 189 | 3.18 | Tintype faster |
| SwinV2 detector | 13.353 | 13.042 | 12.936 | 13.042 | 77 | 7.8 | Tintype faster |
| FreqNet | 24.287 | 24.338 | 24.327 | 24.327 | 41 | 14.6 | Tintype faster |
| GPTTrace flag-pec-v3 | 61.097 | 61.224 | 61.210 | 61.210 | 16 | 36.7 | Tintype faster |

- **Tintype is faster than seven of the eight** under the registered rule:
  each of its three rounds beat each round of theirs. Against GPTTrace,
  it is about 37 times faster per image.
- **Against BSF, it is not separated.**
  - Tintype's first round took 2.713 ms per image, against 1.667 and
    1.666 in rounds 2 and 3. That round is slower than BSF's three rounds
    (2.464 to 2.576); rounds 2 and 3 beat all of them.
  - By the medians, Tintype takes 33% less time than BSF. But the rule
    asks for every round, so this run does not rank them.
- **So this run does not earn the wording** "fastest of the detectors
  timed on this sample and machine". The cause of the slow first round is
  not established (see below).

## Protocol and binaries

The protocol is [PROTOCOL.md](PROTOCOL.md), registered in 9a789750 at
06:20 on 2026-12-05, before any timing. The run is
[speed_run.py](speed_run.py) `timed`, run once, with no amendment. The raw
output is [speed.tsv](speed.tsv), and the script's log
[speed_run.log](speed_run.log).

- **Tintype main:** 1962dc97, binary SHA-256 3b5638f8…, v0.6.0's models.
- **The eight others:** the builds, weights and code pinned in the
  protocol. Every hash was checked before the run.

## Conditions

- **When:** the Apple M6, 06:40 to 07:08 on 2026-12-05.
- **Other sessions:** the research, research-fork, photo-precision and
  PE-Core sessions each agreed to hold Mac GPU and heavy CPU work from
  06:40 to 07:30.
- **Before every timed pass:**
  - no `cargo`, `rustc` or other running `tintype`;
  - the GPU's utilisation 0%;
  - the 1-minute load 0.94 to 2.60.
- **Processes above 20% CPU before a pass:** `signpost_reporter` (about
  99%) before five passes of rounds 2 and 3, and WebKit before two.
  Nothing was above 20% before Tintype's first round.
- **What was scored:**
  - Tintype, GPTTrace, Community Forensics and SwinV2: 2,000 rows each in
    every pass, and no errors.
  - BSF, DFFreq and FreqNet: 1,984 files each, as the protocol expected.
    Their loaders drop the last partial batch.
  - NPR and the ResNet-50 baseline: 1,999 files each. The protocol said
    2,000, and this was not investigated further.
  - Every time is divided by 2,000.

## Tintype's first round

Tintype's first timed pass, the run's first at 06:40, took 5.43 s. Its
second and third took 3.33 s each. What was checked:

- **Not the GPU cache.** Every package of Tintype's cache was written at
  06:16, by the untimed function check, before the run.
- **Not a cold cache.** In an informal diagnostic after the run, not
  counted ([diag.txt](diag.txt)):
  - with a new cache and a warm-up first, a pass took 1.668 ms per
    image;
  - without the warm-up, the first pass took 2.110, because it writes the
    cache;
  - with the run's own cache, a pass took 1.671.
- **Not something visible before the pass.** The GPU read 0%, and no
  process was above 20% CPU, right before it.
- **Possibly other GPU work during the pass.** At 07:08:38 and 07:09:03,
  after the run, with no process of this run alive, the GPU read 98%. The
  quiet check reads the GPU only before a pass, so brief work by another
  process during one would not be seen. This is a possibility, not an
  observation of that pass.

Tintype main's other timed `batch` passes on this sample agree with rounds
2 and 3:
- 1.665 to 1.689 ms per image in round 4's six `batch` passes
  ([`../serve-second-early/`](../serve-second-early/RESULT.md)), of main and
  of #75's branch, whose `batch` code is main's;
- 1.668 to 1.689 in the diagnostic.

**Against BSF in round 4's registered run,** Tintype main (B, 1.665 to
1.684) and the round-4 branch were each faster in every round than BSF
(2.496 to 2.533).

## Against the earlier runs

| Detector | Earlier median, ms per image | This run |
|---|---|---|
| Tintype | 2.57 (v0.4.0, 2026-11-26) | 1.667 (main) |
| BSF | 2.38 (2026-11-26); 2.522 (round 4, 2026-12-02) | 2.491 |
| Community Forensics 384 | 3.04 | 2.926 |
| ResNet-50 baseline | 4.26 | 4.341 |
| NPR | 4.31 | 4.381 |
| DFFreq | 5.24 | 5.300 |
| SwinV2 detector | 13.52 | 13.042 |
| FreqNet | 28.78 | 24.327 |
| GPTTrace flag-pec-v3 | 61.25 | 61.210 |

- **The other detectors' times are within about 5% of their earlier
  figures.** FreqNet is the exception: it takes 15% less time. The venv
  now has PyTorch 2.15.0; the AIGIBench runs of 2026-11-26 used 2.8.
- **Tintype's is 35% lower,** from the speed changes of PRs #55 to #75.

## Not in this run

On 2026-11-26, DDA took 142.86 ms per image and DGS-Net 72.05, against
2.55 for Tintype v0.4.0, on the same sample and machine. They were not
re-timed here (see the protocol), so they are not ranked against today's
Tintype.

## What this means

- **Tintype main is faster than every published detector timed here,
  except BSF,** by 1.8 to 37 times at the medians.
- **BSF is the only one close.**
  - Here, the rule does not separate the two, because of one slow
    Tintype round with no established cause.
  - In round 4's registered run, Tintype main was faster than BSF in every
    round.
- **To settle it,** a new registered run could record GPU use during each
  pass, not only before it. That would show whether another process
  overlapped a pass. That needs its own registration, and is not done
  here.

## Scope

- One machine and one sample: nothing about other hardware or image sizes.
- Speed only. BSF's published mean recall on AIGIBench is 65.6, against
  80.4 for Tintype's default (`DDA-SPEED-RESULT.md`, addendum 4), but no
  accuracy is measured here.
- GPTTrace, Community Forensics and SwinV2 ran through Tintype's engine,
  which is faster than their released pipelines. That favours them.
- The data that must stay blind was not used.
