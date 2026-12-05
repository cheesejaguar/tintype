# Protocol: video arm V6, V-B continued on the ViF training set

Registered 2026-11-24, after [VIF-RESULT.md](VIF-RESULT.md) and before
any ViF-CoT-4K clip was used for training.

## Why

The ViF-Bench read showed where Tintype's video models fail: clips
generated from a real first frame (recall 10 to 23% on four
image-to-video generators). The published rows on that benchmark are
for detectors retrained on the benchmark's training set, ViF-CoT-4K;
Tintype had none of it. This arm follows the benchmark's own protocol:
add ViF-CoT-4K to training, test on ViF-Bench.

**ViF-Bench is no longer blind.** It was read once on 2026-11-24, and
that read is why this arm exists. A result here is a second read under
the benchmark's protocol, to be reported as such, never as a blind
result. A blind confirmation would need another set.

## Training

ViF-CoT-4K `source_videos.zip`: 3,502 generated clips (CogVideoX 1.5
text and image, HunyuanVideo text and image, Wan2.1-T2V-1.3B,
Wan2.2-TI2V-5B text and image) and their 3,502 paired authentic clips
(Kinetics-400 and Panda-70M). No file name is shared with ViF-Bench
(checked: 0 of 3,502). Eight evenly spaced frames per clip, PNG, short
side at most 320; a pair is one group.

**V-B6**: V-B4's weights continued on the 326,056 frames of arm V plus
the ViF-CoT-4K frames, `--epochs 2 --size 224 --batch 64 --lr 2e-5
--p-dist 0.3 --seed 1`. One run, no other setting.

## Rule

As PROTOCOL-V5, with V-B6 in place of V-B4 and its constants refitted
the same mechanical way: `b` = V-B6 clip score (mean logit of 16
frames, one view) minus the clip score exactly 8 of the 950 old
calibration clips exceed; `sa`, `sb` over the 10,300 calibration
clips; cutoff = the fused value exceeded by as many calibration clips
as the shipped default flags (81).

## Guard bars (development)

The four of PROTOCOL.md on GenVideo and the ComGenVid part of batch 4,
unchanged. If any fails, there is no ViF-Bench read for this arm and
that is the result.

## Read

If the guard bars hold: ViF-Bench scored once with the fused V-B6
rule, metric definition of VIF-READ-PLAN.md, script `vif_read.py` with
only the constants and the score file changed. Reported beside the
first read. Readings as in PROTOCOL.md: ahead of the published best
(accuracy at least 91.02 and F1 at least 90.27), ahead of DeMamba as
published (accuracy above 64.29 and F1 above 73.00), improved (at
least 2.0 accuracy points above shipped), otherwise no gain. Also
reported: V-B6 alone at its own cutoff, so the cost of the fusion is
visible.

Known limits, written now: the generators of ViF-CoT-4K are seven of
ViF-Bench's nineteen, so for those the read is in-distribution, as it
is for the published rows; the authentic sources (Kinetics-400,
Panda-70M) are shared between the two sets; 165 authentic test clips.
