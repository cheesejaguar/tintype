# Protocol: video arm V9, a ViT-L frame model with the full video training

Registered 2026-11-24, before training. Follows
[PILOT-V8-RESULT.md](PILOT-V8-RESULT.md), whose untested case this is.

## Training

**V-L9**: `vit_large_patch14_reg4_dinov2` from public pretrained
weights, on the 326,056 frames of arm V plus the training four fifths
of ViF-CoT-4K (the split of PILOT-V7; 44,583 frames),
`--size 224 --epochs 4 --batch 32 --lr 1e-5 --p-dist 0.3 --seed 1`.
One run. The held-out fifth of ViF-CoT-4K stays out, so there is a
gate that is not the benchmark.

## Gate before any ViF-Bench read (both needed)

1. Held-out ViF-CoT pairs: mean AUROC over the three image-to-video
   generators at least 0.948 (arm F of PILOT-V7, a ViT-B with the same
   kind of training, reached 0.928).
2. The four guard bars of PROTOCOL.md on GenVideo and ComGenVid, for
   the fused rule of PROTOCOL-V5 with V-L9 in place of V-B4 and
   constants refitted the same mechanical way (clip cutoff: 8 of the
   950 old calibration clips above; `sa`, `sb` and the fused cutoff on
   the 10,300 calibration clips, 81 above).

ViF-Bench frames are not scored with V-L9 unless both hold. If either
fails, that is the result.

## Read, if the gate holds

ViF-Bench once, fused V-L9 rule and V-L9 alone, as PROTOCOL-V6:
a third, non-blind read under the benchmark's protocol. Readings as
PROTOCOL-V6. Speed is then measured: seconds per clip for the fused
rule with V-L9 against shipped on the same 500 GenVideo clips of
SPEED-PROTOCOL.md, same machine, one run each.

## Limits, written now

Third read of ViF-Bench. A ViT-L costs about three times a ViT-B per
frame. The fused rule keeps the shipped false-alarm point, and the
pilot diagnostic says a cutoff at that point costs recall on this
benchmark whatever the model.
