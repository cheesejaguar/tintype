# Protocol: video arm V2, the same data trained longer

Registered 2026-11-23, after [RESULT.md](RESULT.md) and
[RESULT-RUNTIME.md](RESULT-RUNTIME.md), before any V2 training.

## Why

Arm V trained one epoch (5,094 steps). The training loss was still
near 0.1 at the end for both arms, and V-B started from general
pretraining with no detector training at all. One epoch may simply be
too little. This arm changes only the training length. It is a third
attempt at the same development bars, said openly; the development
sets are not blind and ViF-Bench is still unopened.

## Arms

Same data (`varm-train.rel.tsv`, 326,056 frames), same trainer and
settings as arm V except `--epochs 4`:

- **V-S4**: shipped video weights continued, ViT-S/16, ImageNet
  normalisation.
- **V-B4**: `vit_base_patch14_reg4_dinov2` from its public pretraining.

No other setting is tried. If a run fails for a technical reason it is
rerun unchanged.

## Bars and candidate

The four bars of [PROTOCOL.md](PROTOCOL.md), unchanged, under the arm
rule (mean logit of 16 frames, one view, cutoff from the 950
calibration clips), with bar 4 as scored there (ComGenVid part: at
least 267 of 298 found, 0 of 296 authentic flagged).

- V-B4 qualifies if it meets all four under the arm rule; it cannot
  run in the shipped binary.
- V-S4 qualifies if it meets all four under the arm rule, or all four
  through the shipped binary with the cutoff rule of
  [PROTOCOL-RUNTIME.md](PROTOCOL-RUNTIME.md). The binary is run for
  V-S4 only if it misses under the arm rule with GenVideo average AP of
  at least 0.9100; below that the binary run is skipped.

Candidate: the qualifying arm with the higher GenVideo average AP
(each under the rule it qualified by). Then the blind read of
PROTOCOL.md, once, unchanged. If none qualifies, ViF-Bench stays
unopened and longer training on this data is not tried again.
