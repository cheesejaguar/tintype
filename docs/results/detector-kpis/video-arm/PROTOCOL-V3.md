# Protocol: V-B4 at a cutoff matched to the shipped false-flag count

Registered 2026-11-23, after [RESULT-V2.md](RESULT-V2.md) and before
V-B4's scores were evaluated at any cutoff other than the arm rule's.

## Why

V-B4 (DINOv2 base, four epochs) ranks best of the arms: GenVideo
average AP 0.9253, which clears bar 1. It missed bars 3 and 4 at the
arm rule's cutoff, the value 4 of 950 calibration clips exceed, where
it flags 22 of 10,000 GenVideo authentic clips against the 157 the bar
allows. The shipped binary's own default decision flags 8 of the same
950 calibration clips. PROTOCOL-RUNTIME.md already used that count for
V-S. This applies the same rule to V-B4. It is a fourth attempt at the
same development bars, said openly; nothing is retrained, the
development sets are not blind, and ViF-Bench is still unopened.

## What is computed

From the V-B4 frame scores already on disk
(`varm_vb4_{calib,genvideo,confirm4-comgenvid}.tsv`), clip score = mean
logit of 16 frames, one view. Cutoff: the clip score that exactly 8 of
the 950 calibration clips exceed. No other cutoff is tried.

## Bars

The four of PROTOCOL.md, unchanged: GenVideo average AP at least
0.9197; GenVideo authentic flagged at most 157 of 10,000; Sora at
least 42 of 56; ComGenVid at least 267 of 298 generated found with 0
of 296 authentic flagged.

If all hold, V-B4 at this cutoff is the candidate and the blind
ViF-Bench read of PROTOCOL.md happens once, the candidate scored by
the arm rule (16 evenly spaced frames, short side 256, centre 224).
If not, V-B4 is closed and ViF-Bench stays unopened.

A candidate here is not a shippable change by itself: V-B4 is a ViT-B
that the runtime does not load today, and its speed would be measured
with the read as PROTOCOL.md says.
