# Protocol: video arm V11, a 16-frame model as a third term

Registered after `PILOT-V10-RESULT.md` and before any full-build
window is extracted, any model trained or any clip scored.

## Why

On held-out ViF-CoT image-to-video clips a 16-frame video transformer
summed with the frame model reached mean AUROC 0.9546 against 0.9268
for the frame model alone. This build adds that model to the fused
rule and tests it under the same guard bars as every earlier arm.

**ViF-Bench is not blind** (read on 2026-11-24, twice). A read here is
a third read under the benchmark's protocol and is reported as such.

## Windows

`vwin.py`, one rule for every clip of every set: decode the first 96
frames at most, short side scaled to 256, centre crop 224×224. With
`n` frames decoded, two windows of 16 consecutive frames start at
`min(n // 4, max(0, n - 16))` and `min(6 * n // 10, max(0, n - 16))`.
A clip with fewer than 16 frames is extended by reflection. For the
256-pixel ViF clips of 40 frames or more this is the pilot's input
(over the first 96 frames); no clip is dropped for being short.

## Training

**V-M11**: `MCG-NJU/videomae-base-finetuned-kinetics`, one logit, on
all 7,004 ViF-CoT-4K clips (the pilot's held-out fifth included, as
V-B6 was trained), settings of `PILOT-V10.md` unchanged: 8 epochs,
batch 8, AdamW lr 2e-5 cosine, weight decay 0.05, one of the two
windows at random, horizontal flip, seed 1. One run.

Known limit, written now: consecutive frames are not available for
the other training sources of arm V (only sampled frames were kept),
so V-M11 sees only the seven ViF-CoT generators and Kinetics/Panda
authentic clips.

## Rule

`a` = shipped logit − 1.6208; `b` = V-B6 clip score − 4.9235 (as
RESULT-V6); `c` = V-M11 clip score (mean logit of the two windows)
minus the score exactly 8 of the 950 old calibration clips exceed.
`fused = (a/sa + b/sb + c/sc) / 3`, each scale the standard deviation
of that term over the 10,300 calibration clips; a clip missing a term
takes the mean of the terms it has. Generated when `fused` exceeds
the value 81 calibration clips exceed (as many as the shipped default
flags). No constant is tuned on GenVideo, ComGenVid or ViF-Bench.

## Gate before any ViF-Bench scoring

The four guard bars of PROTOCOL.md for this rule: GenVideo average AP
at least 0.9197; GenVideo authentic flagged at most 157 of 10,000;
Sora found at least 42 of 56; ComGenVid found at least 267 of 298
with 0 of 296 authentic flagged. If any fails, ViF-Bench clips are
not scored with V-M11 and that is the result.

## Read

If the gate holds: ViF-Bench scored once with V-M11, `vif_read_v6.py`
with the rule above; reported beside the earlier reads, with V-M11
alone at its own cutoff. Readings as PROTOCOL-V6 (ahead of the
published best needs accuracy at least 91.02 and F1 at least 90.27).
Speed: seconds per clip for shipped plus V-B6 plus V-M11 on the 500
GenVideo clips of SPEED-PROTOCOL.md, beside the shipped figure.
