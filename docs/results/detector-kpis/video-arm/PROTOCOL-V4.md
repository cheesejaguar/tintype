# Protocol: video arm V4, the shipped decision fused with V-B4

Registered 2026-11-23, after [RESULT-V3.md](RESULT-V3.md) and before
any fused score was computed.

## Why

V-B4 alone gains on Sora and WildScrape and loses on the older
generators; the shipped pipeline is the reverse. Their errors differ,
so an average of the two may hold both. Tintype already ships a
second-opinion design for photos. Nothing is retrained. This is a
fifth attempt at the same development bars, said openly; ViF-Bench is
still unopened and remains the only blind test.

## Fused score

For a clip, with `a` = the shipped binary's output logit minus its
threshold (1.6208) and `b` = V-B4's clip score (mean logit of 16
frames, one view) minus 4.8872:

    fused = 0.5 * a / sa + 0.5 * b / sb

where `sa` and `sb` are the standard deviations of `a` and `b` over
the 950 calibration clips. A file with no V-B4 score (not decodable to
frames) uses `a / sa` alone; a file with no shipped logit uses
`b / sb` alone. Cutoff: the fused value that exactly 8 of the 950
calibration clips exceed (the shipped default flags 8 of them). The
weights 0.5 / 0.5 and this cutoff are the only ones tried.

Inputs, all already on disk: shipped binary output for the calibration
clips (`runtime/shipped_calib.jsonl`), GenVideo
(`tintype-v0.3.0-cpu.jsonl`) and ComGenVid (`shipped.jsonl`); V-B4
frame scores (`varm_vb4_*.tsv`). Clips are matched by file name.

## Bars

The four of PROTOCOL.md, unchanged: GenVideo average AP at least
0.9197; GenVideo authentic flagged at most 157 of 10,000; Sora at
least 42 of 56; ComGenVid at least 267 of 298 generated found with 0
of 296 authentic flagged.

If all hold, the fused rule at this cutoff is the candidate and the
blind ViF-Bench read of PROTOCOL.md happens once: shipped binary and
V-B4 both run on every ViF clip, fused with `sa`, `sb` and the cutoff
fixed here. If not, the arm is closed and ViF-Bench stays unopened.

Cost, stated now: the fused rule runs a ViT-B on 16 frames of every
clip on top of the shipped pipeline, so it is slower than shipped;
speed is measured with the read.
