# Nine more detectors on the Apple M6

Measured on December 18, 2026. The two groups below each have a
matched Tintype v0.6.0 control. The results cover 33 complete
passes, each with 2,000 inputs. Tintype’s slowest pass in each
group finished before the fastest pass of any other detector in
that group.

## Six detectors

| Detector | Device | Rounds in ms/photo | Median | Photos/s | Scored | Errors | Peak MB | Comparison |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Tintype | Apple GPU | 1.679 / 1.721 / 1.758 | 1.721 | 581.06 | 2,000 | 0 | 2,038.2 | Control |
| Detectra v3 | Core ML | 9.874 / 10.090 / 10.008 | 10.008 | 99.92 | 2,000 | 0 | 2,279.1 | Tintype faster |
| UniversalFakeDetect | Apple GPU | 46.082 / 46.282 / 46.349 | 46.282 | 21.61 | 2,000 | 0 | 6,077.2 | Tintype faster |
| RINE | Apple GPU | 46.657 / 46.576 / 47.048 | 46.657 | 21.43 | 2,000 | 0 | 6,488.0 | Tintype faster |
| FatFormer | Apple GPU | 68.474 / 68.816 / 68.507 | 68.507 | 14.60 | 2,000 | 0 | 7,028.7 | Tintype faster |
| CLIP-based detector | Apple GPU | 43.393 / 41.916 / 42.464 | 42.464 | 23.55 | 2,000 | 0 | 4,611.0 | Tintype faster |
| RAIW Source Classify | CPU | 66.630 / 72.617 / 72.127 | 72.127 | 13.86 | 2,000 | 0 | 2,631.4 | Tintype faster |

[All three rounds](fast.tsv) include the measured load and GPU use before each pass.
The control median was 1.721 ms per photo, a change of +3.24%
from the original 1.667 ms. The original value stays in the Speed tab.

## Smaug, SPAI and DMImageDetection

| Detector | Device | Rounds in ms/photo | Median | Photos/s | Scored | Errors | Peak MB | Comparison |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Tintype | Apple GPU | 1.743 / 3.118 / 3.413 | 3.118 | 320.72 | 2,000 | 0 | 1,945.5 | Control |
| Smaug | Apple GPU | 556.713 / 526.388 / 526.754 | 526.754 | 1.90 | 2,000 | 0 | 6,852.3 | Tintype faster |
| SPAI | Apple GPU | 714.628 / 690.095 / 690.802 | 690.802 | 1.45 | 2,000 | 0 | 16,612.0 | Tintype faster |
| DMImageDetection | GPU + CPU | 990.282 / 958.793 / 1108.946 | 990.282 | 1.01 | 2,000 | 0 | 39,510.5 | Tintype faster |

[All three rounds](slow.tsv) include the measured load and GPU use before each pass.
The control median was 3.118 ms per photo, a change of +87.04%
from the original 1.667 ms. The original value stays in the Speed tab.

## What was measured

The [protocol](PROTOCOL.md) split the work into two groups with
[independent controls](ADDENDUM-1.md). On December 18, 2026, each
group ran in three rotating orders. Every timed pass followed its
own 100-photo warm-up. All methods used the same 2,000 entries from
the open sample on a RAM disk. Those paths include 1,999 distinct
file hashes. They count as 2,000 inputs in each pass. There was no
new accuracy read.

* The released Tintype v0.6.0 used its native default engine.
  Detectra used ONNX Runtime with Core ML, including compilation
  on each launch. RAIW used its published CPU implementation.
  The remaining seven used PyTorch on Metal with CPU fallback
  disabled. DMImageDetection adds up tile averages on the CPU.
  [Settings](ADDENDUM-1.md) give the individual batch sizes.
  These comparisons apply to the tested implementations.
* In the [adapter check](check.txt) each detector agreed with all
  48 archived PC decisions. A verdict can match even when a raw
  score changes. The largest absolute logit difference for SPAI was
  1.31. The next largest across these detectors was 0.27 for
  FatFormer.
* Time includes startup, loading, decoding, scoring, output and exit.
  Divide the full time by 2,000. Photos/s is 1,000 divided by the
  median in ms per input. Scored and errors are counts per pass.
  The faster detector must beat every round of its matched control
  in every round. Small differences between groups may reflect
  changes in system load. In the Smaug group the last two Tintype passes
  took 3.118 and 3.413 ms per photo, up from 1.743 in round one.
  Both immediately followed DMImageDetection. System swap had been
  in use. These observations do not establish the cause. We retained
  all three runs. The median was 87.04% higher than 1.667 ms, so the
  matched rate for this group is 320.72 photos/s. Using 599.88 photos/s
  from the original table would exaggerate the speed advantage here.
* Peak MB is the highest recorded main-process footprint across
  all three passes, in decimal MB. It excludes separate workers.
  It cannot establish the total RAM required to run a detector.
  DMImageDetection’s first pass alone reached about 39.5 GB, above
  the Mac’s 32 GiB of physical memory. System swap was in use during
  the pass. A process footprint need not all be resident at once.
  This is a result under memory pressure on this particular machine.
  The last column of each TSV counts processes over 20% CPU
  at the pre-pass check.

## The interrupted SPAI pass

The initial Smaug group attempt that passed the start checks completed
Tintype and Smaug in round one. We stopped the first SPAI sample pass
under sustained memory pressure. About 40 GB of swap was in use.
There were 494 complete records in its buffered output. We kept
both completed times and used no partial time or estimate.

The [recovery procedure](ADDENDUM-3.md) kept the weights, image
order, full resolution, loader, batch size and device fixed.
Only SPAI used 20 consecutive processes of 100 inputs each per
sample pass, with lower PyTorch memory limits. Its time includes
all 20 launches and model loads. Peak memory uses the largest
individual process. The [adapter](mac_score.py) can still retry a
photo on the GPU using groups of 50 patches in place of 400 if the
larger groups exceed memory. The earlier interrupted sample logged
one such retry. The bounded runner discarded the adapter’s standard
output, so a count of these retries in the complete passes is
unavailable. Time includes any retries. This rate describes that
exact procedure.

Before the replication we checked all 48 adapter decisions against both
the previous Mac run and the PC. All matched. One Mac logit changed
by about 0.00000024. The 100 warm-up results matched exactly.

### SPAI decision and score checks

The six comparisons use the outputs already written during timing.
Rows align by input path in the original order. Original refers to
the first 494 saved results from the interrupted attempt. R1, R2
and R3 are the three complete passes. A positive decision required
a score strictly above 0.5. Differences are absolute. The logit
column uses the runner’s inverse sigmoid with the numerator and
denominator each bounded below by 10⁻¹².

| Passes | Inputs | Different decisions | Different scores | Score changes over 0.1 | Max score change | Max raw change | Max logit change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original and R1 | 494 | 0 | 5 | 2 | 0.482418 | 206.305 | 27.5607 |
| Original and R2 | 494 | 0 | 5 | 2 | 0.482418 | 206.305 | 27.5607 |
| Original and R3 | 494 | 0 | 5 | 2 | 0.482418 | 206.305 | 27.5607 |
| R1 and R2 | 2,000 | 0 | 0 | 0 | 0 | 0 | 0 |
| R1 and R3 | 2,000 | 0 | 0 | 0 | 0 | 0 | 0 |
| R2 and R3 | 2,000 | 0 | 0 | 0 | 0 | 0 | 0 |

All complete runs produced identical scores and decisions. Compared
with the interrupted attempt, five scores moved, including two by
more than 0.1. The same 494 decisions were preserved at this cutoff.
The cause of the score changes is unknown. This comparison cannot
establish equivalent accuracy at other cutoffs.

## Run conditions

The Apple M6 had 32 GiB of unified memory and ran macOS 27.2
(26B123). Each measurement job held all six CPU slots and the GPU
slot in the queue. Three paused jobs on this Mac could still use
memory. No other queued job ran on this Mac during measurement.
Training on the laptop stayed paused. We checked service events and
file transfers and found no checkpoint copies or bulk transfers.

| Group | Gate refusals | Start load | Start GPU | Network MB/s | Disk MB/s | GPU before passes | Waits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Detectra group | 1 | 1.82 | 0% | 0.04 | 0.38 | 0% | 35 |
| Smaug group | 11 | 1.81 | 0% | 0.04 | 0.90 | 0–24% | 21 |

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
| Detectra group | 11 | 190,116 | 112,957 | 122,273 |
| Smaug group | 26 | 2,766,391 | 898,775 | 913,142 |

## Original measurements with checkpoint traffic

The scheduler reserved the Mac for each measurement, but a service
copied training checkpoints from another computer. The
[replication plan](../IDLE-REPLICATION.md) set the reporting rule
after we found this and before we repeated the affected comparisons.
Both groups were run again from the beginning, including all controls.
The Speed tab uses the complete series above. The observations below
remain separate. The log intervals cannot establish how much the
copies changed any time.

Eight copies overlapped the six-detector job. They overlapped timed
passes for UniversalFakeDetect in round one, FatFormer and RAIW in
all three rounds, and RINE in round three. The job passed its start
checks at load 2.30, 0% GPU, 0.03 MB/s network and 0.49 MB/s disk,
after eight refused starts. It logged 35 waits before passes.
The GPU reading before each timed pass was 0%.

Fourteen copies overlapped the interrupted Smaug job. Of the two
completed passes, only Smaug’s overlapped copies. The job passed at
load 1.93, 0% GPU, 0.05 MB/s network and 0.70 MB/s disk after two
refused starts. It logged five waits. Both timed passes began at
0% GPU. [Round one](observed/slow-partial.tsv) recorded 1.706 ms per
photo for Tintype and 532.959 for Smaug. Both scored all 2,000 with
no errors. Two individual passes cannot establish a median.

The service audit initially flagged an unfamiliar 65-byte output
during the new Smaug group. Its contents were the SHA-256 checksum
of the accompanying 231,624-byte remote result followed by a newline.
Both files matched the recorded hashes and are included in the
transfer figures above.

One launch of the new Detectra group ended before the idle check.
The job lacked the scheduler database location. No warm-up or timed
pass began. We restored the same three path settings used for the
original group and kept the registered runner, sample and method
order. This setup failure is separate from the idle refusals above.

### Six detectors with checkpoint traffic

| Detector | Device | Rounds in ms/photo | Median | Photos/s | Scored | Errors | Peak MB | Comparison |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Tintype | Apple GPU | 2.766 / 1.678 / 1.700 | 1.700 | 588.24 | 2,000 | 0 | 2,073.6 | Control |
| Detectra v3 | Core ML | 9.839 / 10.027 / 9.981 | 9.981 | 100.19 | 2,000 | 0 | 2,276.7 | Tintype faster |
| UniversalFakeDetect | Apple GPU | 46.267 / 46.656 / 46.353 | 46.353 | 21.57 | 2,000 | 0 | 6,080.0 | Tintype faster |
| RINE | Apple GPU | 47.111 / 46.945 / 48.307 | 47.111 | 21.23 | 2,000 | 0 | 6,484.1 | Tintype faster |
| FatFormer | Apple GPU | 68.923 / 69.216 / 68.684 | 68.923 | 14.51 | 2,000 | 0 | 7,029.6 | Tintype faster |
| CLIP-based detector | Apple GPU | 41.627 / 42.125 / 42.585 | 42.125 | 23.74 | 2,000 | 0 | 4,600.0 | Tintype faster |
| RAIW Source Classify | CPU | 69.090 / 70.834 / 67.137 | 69.090 | 14.47 | 2,000 | 0 | 2,642.5 | Tintype faster |

[All three rounds](observed/fast.tsv) include the measured load and GPU use before each pass.
The control median was 1.700 ms per photo, a change of +1.98%
from the original 1.667 ms. The original value stays in the Speed tab.
