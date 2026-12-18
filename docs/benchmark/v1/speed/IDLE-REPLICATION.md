# Replicating the M6 timing groups affected by checkpoint traffic

December 18, 2026. Registered after inspecting the first measurements
and before any measurement in this new series.

## Why a separate series

The queue held every Mac slot and all three original starts passed
the [idle gate](leaderboard-nine/ADDENDUM-2.md). The job list missed
a background service that copied training checkpoints from a laptop
to external storage through the Mac. After comparing the service log
with the timed passes we found these overlaps.

| Original measurement | Copies during the job | Timed passes with a copy |
| --- | ---: | --- |
| SimLBR group | 2 | SimLBR round 1 |
| Six detectors | 8 | UniversalFakeDetect round 1, FatFormer and RAIW rounds 1–3, RINE round 3 |
| First two completed passes of the Smaug group and its interrupted SPAI pass | 14 | Smaug round 1 among the completed passes |

These are intervals of activity. They do not measure the effect on
any detector. Do not subtract any time. Keep all recorded passes
including all controls, all per-round figures, the interruption
and the original SimLBR report. Publish the initial measurements as
observations with this limitation. Do not certify them as isolated
measurements or combine them with new timings.

## Fixed scope and reporting rule

Replicate **all three affected groups in full**, including every
unaffected detector and control within each. Use exactly one new
series per group. Publish the new series for each group that passes,
regardless of the direction or size of the change. Report the old
and new figures together. No picking the fastest time, mixing passes
or selecting detectors. Withhold a group on a failed check. Report
any additional interruption and keep all completed passes. A refused
start before timing adds no observation. Do not take another series
on the basis of a result.

Use the existing Apple M6, released Tintype v0.6.0, RAM sample of
2,000 open paths and separate 100-file warm-up, file order, models,
devices and environments. There are 1,999 unique file hashes in
the timed input. No new media or accuracy measurements. Leave the
original nine timings from December 5 unchanged. Jura and the memory
supplement have not yet started timing and keep their own protocols.

* [SimLBR](simlbr/PROTOCOL.md) uses its unchanged runner and the
  original alternating order. Verify its decision checks.
* [Six detectors](leaderboard-nine/PROTOCOL.md) use the unchanged
  fast runner in the original [rotations](leaderboard-nine/ADDENDUM-1.md).
* [Smaug, SPAI and DMImageDetection](leaderboard-nine/PROTOCOL.md)
  start a complete separate three-round comparison with Tintype.
  Preserve the original two observations separately. Do not run the
  planned continuation combining those observations with new ones.
  Use the tested [SPAI procedure](leaderboard-nine/ADDENDUM-3.md),
  including all 20 model starts in every full SPAI pass. Require the
  original 48, 100 and 494 reference checks and exact repeated
  decisions. Keep the same limits and stop for memory pressure.

## Checks

Pause the source of checkpoint traffic and confirm that no job on
that worker can start a new copy. Keep the original process, network,
disk, queue, load and GPU gates. Run each block on its own with all
six CPU slots and the GPU reserved for it. Check the service event log
and the output transfer records over the entire interval after each
run, including the surrounding seconds for a transfer in progress.
Reject a block if checkpoint transfers, bulk output copies, backups,
other active local jobs or failed coverage checks overlap it. Identify
any ordinary small status and receipt traffic in the report. Maintain
the same controls through Jura and the memory supplement.

Keep the same before-pass checks, ordered tables, complete coverage,
failure counts and peak process footprint in decimal MB. Report
each of three wall times divided by 2,000, the median in ms per
input and 1,000 divided by that median in photos per second. Report
a faster result only if all three passes beat all three of the
matched control's passes. Disclose control drift above 10% from
1.667 ms on the page. Publish aggregate data only.
