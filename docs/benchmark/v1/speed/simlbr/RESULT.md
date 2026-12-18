# SimLBR and Tintype on the Apple M6

## Updated comparison after checking background activity

The [original report](#original-comparison-with-background-copies)
below used an interval with two background checkpoint copies.
One overlapped the first SimLBR timed pass. Their effect is unknown.
The first job had no refused starts and logged 13 waits before passes.
We retained those measurements and registered a
[complete replication](../IDLE-REPLICATION.md) before starting again.
This comparison uses the same settings, sample and alternating order.
The laptop training job stayed paused. The Speed tab uses the new
series alone. All values below the original report heading describe
the first series only.

## SimLBR

| Detector | Device | Rounds in ms/photo | Median | Photos/s | Scored | Errors | Peak MB | Comparison |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Tintype | Apple GPU | 1.669 / 1.684 / 1.669 | 1.669 | 599.16 | 2,000 | 0 | 2,047.1 | Control |
| SimLBR | Apple GPU | 47.240 / 48.137 / 47.749 | 47.749 | 20.94 | 2,000 | 0 | 3,947.2 | Tintype faster |

[All three rounds](isolated.tsv) include the measured load and GPU use before each pass.
The control median was 1.669 ms per photo, a change of +0.12%
from the original 1.667 ms. The original value stays in the Speed tab.

## Run conditions

The Apple M6 had 32 GiB of unified memory and ran macOS 27.2
(26B123). Each measurement job held all six CPU slots and the GPU
slot in the queue. Three paused jobs on this Mac could still use
memory. No other queued job ran on this Mac during measurement.
Training on the laptop stayed paused. We checked service events and
file transfers and found no checkpoint copies or bulk transfers.

| Group | Gate refusals | Start load | Start GPU | Network MB/s | Disk MB/s | GPU before passes | Waits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SimLBR | 1 | 2.09 | 0% | 0.05 | 0.21 | 0% | 11 |

The [start checks](../leaderboard-nine/ADDENDUM-2.md) ran before
measurement. Refusals count scheduled jobs that stopped before
measurement began. Separate checks for an idle machine are excluded.
Each wait was a 15-second delay before a warm-up or sample pass.
GPU use had to be below 30% before the pass started. The GPU range
covers the sample passes.

The scheduler continued to exchange status updates and small text
files with remote workers. The counts below cover recorded remote
output files during each job. The peak includes one minute on
either side. We checked for checkpoint transfers across both
boundaries. The logs cannot rule out unrelated desktop activity.

| Group | Outputs | Total bytes | Largest file, bytes | Peak bytes in 60 s |
| --- | ---: | ---: | ---: | ---: |
| SimLBR | 10 | 312,449 | 172,916 | 191,957 |

## Original comparison with background copies

On December 18, 2026, Tintype v0.6.0 processed **583.77 photos/s**
and SimLBR AIGC processed **20.54 photos/s** at their respective
median times. SimLBR took 28.42 times as long per input. The slowest
Tintype pass took 1.717 ms per input. The fastest SimLBR pass took
47.712 ms.

### Results

| Detector | Device | Rounds in ms/photo | Median | Photos/s | Scored | Errors | Peak MB | Comparison |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Tintype | Apple GPU | 1.679 / 1.717 / 1.713 | 1.713 | 583.77 | 2,000 | 0 | 2,059.6 | Control |
| SimLBR | Apple GPU | 47.712 / 49.340 / 48.687 | 48.687 | 20.54 | 2,000 | 0 | 3,939.8 | Tintype faster |

[All three rounds](simlbr.tsv) include the measured load and GPU use before each pass.
The control median was 1.713 ms per photo, a change of +2.76%
from the original 1.667 ms. The original value stays in the Speed tab.

### What the comparison covers

* [Protocol](PROTOCOL.md), [versions and adapter checks](SETTINGS.md)
  and [timing code](simlbr_gate.py). Both commands ran on the same
  Apple M6 with 32 GiB of unified memory and macOS 27.2 (26B123).
  Tintype used its released default engine. SimLBR used the published
  AIGC head and DINOv3 ViT-L/16 with float32 PyTorch on Metal. This
  compares those implementations. Different ports or devices could
  produce different rates.
* Each pass used the same 2,000 open benchmark entries on a RAM disk.
  There were 1,999 distinct file hashes. We checked all paths and
  hashes, plus the separate 100 warm-up files. Both detectors scored
  all 100 immediately before their respective timed passes. Detector
  order alternated by round. Decisions
  for each detector agreed across repeats. No accuracy score was
  calculated here.
* Time includes process startup, model loading, file decoding, transfer,
  inference, output and exit. Divide wall time by 2,000. Throughput is
  1,000 divided by the median of the three milliseconds-per-input values.
  Scored and errors are per pass. Peak MB is the largest main-process
  footprint across the three passes in decimal MB. It excludes separate
  workers and does not measure total device memory.

### Run conditions

[Start checks](../leaderboard-nine/ADDENDUM-2.md) delayed this run
until the machine was quiet. The timed job started at load 2.87 with
0% GPU use, 0.04 MB/s of network traffic and 0.82 MB/s of disk traffic.
It held all six CPU slots and the GPU slot. The paused jobs mp1-open-52,
ra24-sendgate and main24-start stayed frozen. They could retain memory.
There was no other active job on this Mac in the queue.

The display woke during the second round. The runner waited when the
GPU was busy before starting each subsequent pass. GPU use just before
the timed passes ranged from 0 to 19%, below the 30% limit during a
run. The table retains every pass, including the slower second round.
The final column of the TSV counts processes above 20% CPU at the
pre-pass sample. No timed pass failed or was repeated.
