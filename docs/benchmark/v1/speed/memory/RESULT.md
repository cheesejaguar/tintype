# Peak memory for the original nine Apple M6 entries

Measured on December 18, 2026. All 27 passes matched the original
coverage checks. This supplement adds only the memory figures.

## Measurements

| Detector | Scored | Round 1 MB | Round 2 MB | Round 3 MB | Peak MB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Tintype | 2,000 | 2081.4 | 2094.5 | 2061.0 | 2,094.5 |
| GPTTrace | 2,000 | 814.9 | 815.1 | 814.7 | 815.1 |
| Community Forensics | 2,000 | 1713.8 | 1723.7 | 1744.5 | 1,744.5 |
| SwinV2 | 2,000 | 2308.5 | 2337.2 | 2315.1 | 2,337.2 |
| BSF | 1,984 | 1464.7 | 1467.4 | 1467.7 | 1,467.7 |
| NPR | 1,999 | 1445.4 | 1446.5 | 1446.9 | 1,446.9 |
| DFFreq | 1,984 | 2603.8 | 2654.8 | 2603.8 | 2,654.8 |
| FreqNet | 1,984 | 9564.4 | 9569.1 | 9563.7 | 9,569.1 |
| ResNet-50 | 1,999 | 1447.6 | 1451.2 | 1446.7 | 1,451.2 |

[All three rounds](memory.tsv) include the load and GPU use before each pass.

## What the numbers mean

We measured the largest footprint reported by macOS for each detector’s
main process. One MB is 1,000,000 bytes. Each row uses the highest of
the three measurements. Separate workers and their allocations are
excluded. A process peak cannot tell you how much memory the whole
application or machine will need.

The original [speed comparison](../more-detectors/RESULT.md) did
not capture this figure. The [memory protocol](PROTOCOL.md) kept the
original settings and recorded only memory, leaving every original
time and speed ranking unchanged. Each round used the same 2,000
open sample paths on a RAM disk after a separate 100-path warm-up.
The order rotated by three places between rounds. Counts refer to
photos actually scored per pass. We retained the original loaders,
including any files those loaders skipped. The measurement required
the original output counts and, for the five AIGIBench commands,
the original positive counts. It measured no new accuracy results.

The [asset checks](ASSETS.md) covered 21,168 inventory entries and
verified the identities of the archived runners and weights. GPTTrace
read the same model from external storage this time. Its original
weights had been staged on a RAM disk. Tintype used the archived
binary on the external SSD. The input photos remained on the RAM disk
in both comparisons.

## Run conditions

The Apple M6 had 32 GiB of unified memory and ran macOS 27.2
(26B123). Each measurement job held all six CPU slots and the GPU
slot in the queue. Three paused jobs on this Mac could still use
memory. No other queued job ran on this Mac during measurement.
Training on the laptop stayed paused. We checked service events and
file transfers and found no checkpoint copies or bulk transfers.

| Group | Gate refusals | Start load | Start GPU | Network MB/s | Disk MB/s | GPU before passes | Waits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Memory | 9 | 2.65 | 0% | 0.03 | 0.46 | 0–1% | 49 |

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
| Memory | 1 | 4,961 | 4,961 | 4,961 |
