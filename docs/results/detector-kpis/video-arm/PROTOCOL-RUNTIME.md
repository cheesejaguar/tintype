# Protocol: V-S through the shipped runtime

Registered 2026-11-23, after [RESULT.md](RESULT.md) and before the V-S
weights were run through the Tintype binary on any clip.

## Why

V-S missed the development bars under the arm rule (one view, mean of
16 frames). The bars were set against the shipped binary, which scores
with six views, early exit and a second opinion. Under the arm rule the
shipped weights themselves miss the same bars by more (Sora 26 of 56),
so the rule, not only the weights, is part of the miss. V-S has the
shipped architecture and loads into the binary unchanged. This is a
second attempt at the same development bars, said openly; the sets are
development data either way and ViF-Bench is still unopened.

## What is run

`tintype batch --json --device cpu --video-weights <V-S>` with the
shipped `tintype-video.json` unchanged, on:

- the 950 calibration clips (authentic clips of `vdev`, `genvideo-val`,
  `comgenvid`, `wasitai`), also scored with the shipped weights;
- the GenVideo test set (18,587 files);
- the 594 ComGenVid clips of batch 4.

Cutoff for V-S: the output logit that as many calibration clips exceed
as the shipped binary's default decision flags among them (if that is
zero, the highest calibration logit). The spec's own threshold is not
used for V-S, because its calibration was fitted to the shipped
weights. Early exit and the second opinion stay as shipped; if the
second opinion or early exit makes the logit unusable for a cutoff
(for example a verdict that does not follow the logit), that is
reported and the attempt ends.

## Bars

The four of [PROTOCOL.md](PROTOCOL.md), unchanged: GenVideo average AP
at least 0.9197; GenVideo authentic flagged at most 157; Sora at least
42 of 56; ComGenVid part of batch 4 at least 267 of 298 generated found
with 0 of 296 authentic flagged.

If all hold, V-S through the runtime at that cutoff is the candidate
and the blind read of PROTOCOL.md happens once, with the candidate
scored by the binary instead of the arm rule. If not, the arm is
closed and ViF-Bench stays unopened for a later arm.
