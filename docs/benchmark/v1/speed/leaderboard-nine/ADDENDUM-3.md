# Resuming after memory pressure on the M6

December 18, 2026. Recorded after the interruption and before the
recovery checks or further slow-group measurements.

The first round completed Tintype and Smaug. The operator stopped the
first SPAI sample pass after sustained memory pressure. The Mac had
32 GiB of unified memory, about 40 GB of swap in use and two consecutive
five-second system disk readings above 770 MB/s. The buffered output
had 494 complete records and no new write for over seven minutes.
That count is a lower bound on progress. It is not a time or an estimate
of speed. The system returned to normal pressure after stopping the
job. No other slow-group passes ran.

## Preserving the comparison

* Retain the two completed passes, including time, memory, order and
  load. Keep the private original intact and require its exact digest.
  Resume the [registered order](ADDENDUM-1.md) at round one, SPAI.
  Do not repeat any completed pass or use a partial time. If stopped
  again, retain every subsequent completed pass and report the stop.
* Keep the original [gate](ADDENDUM-2.md), room, sample, warm-up,
  runner, model files, device, precision, image order, loader threads
  and preprocessing. Keep the other detectors' launches unchanged.
  Reserve the whole Mac queue again. Record load, waits and memory.
* Limit SPAI to **100 consecutive paths per process**, the size that
  completed warm-up. Use the original score command on each slice.
  Spawn sequentially. Include the full wall time for constructing
  ordered lists, all twenty interpreter and model starts, decoding,
  inference, output and shutdown. Measure the largest scorer process
  footprint for each pass. Disclose the process limit on the website.
* For SPAI only, set PyTorch's MPS high and low allocator ratios to
  0.50 and 0.40 of Metal's recommended working set. Leave the default
  400-patch group and its existing [50-patch fallback](../../leaderboard-open/ADDENDUM-2.md)
  unchanged. Retain full resolution. No CPU fallback, new model,
  new threshold or replacement file. Check system pressure between
  processes. Stop on sustained warning or critical pressure. Include
  all these costs in the reported time.
* Before timing again, require the 48 original adapter decisions to
  agree with both the first Mac check and the archived PC results.
  Check all 100 SPAI warm-up decisions against the pre-interruption
  warm-up. Verify file order, coverage, finite values and no errors.
  No timing from those checks enters the comparison.
* After the first completed sample require agreement with all 494
  saved SPAI decisions. Require agreement on all 2,000 decisions
  across completed SPAI passes. Retain errors and failed checks. Do
  not publish a rate for SPAI on a mismatch or incomplete coverage.
  Continue with the other detectors if a detector cannot complete,
  reporting omissions. Keep all per-file and process details private.

A complete three-round result describes the implementation above.
It does not estimate how quickly a full set would have run in a
single SPAI process. The original Tintype row on the website stays
fixed. Only the Tintype passes from this group determine the matched
comparison with these detectors.
