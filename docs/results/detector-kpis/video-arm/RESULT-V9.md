# Result: V-L9 (ViT-Large video frame model) fails its gate

Registered in `PROTOCOL-V9.md` (daabf157). Training ran as registered
on the 5090 (4 epochs, 46,328 steps, about 219 images/s). Numbers are
in `gate-v9.txt`, produced by `held_auroc_v9.py` and
`fused_metrics_v9.py`.

**Both gate conditions fail. ViF-Bench frames were not scored with
V-L9 and no ViF-Bench read or speed measurement was made.**

## Gate 1: held-out ViF-CoT pairs (fail)

Mean AUROC over the three image-to-video generators: **0.8613**
against a bar of 0.948 (ViT-Base pilot arm F: 0.928).

| Generator | Held-out clips | AUROC | Recall at 1% authentic flagged |
|---|---|---|---|
| CogVideoX1.5-5B-I2V | 104 | 0.9283 | 41.3% |
| HunyuanVideo-I2V | 119 | 0.8103 | 13.4% |
| Wan2.2-TI2V-5B-I | 45 | 0.8453 | 13.3% |
| CogVideoX1.5-5B-T | 128 | 0.9835 | 65.6% |
| HunyuanVideo | 128 | 0.9742 | 56.2% |
| Wan2.1-T2V-1.3B | 119 | 0.9821 | 66.4% |
| Wan2.2-TI2V-5B-T | 72 | 0.9760 | 68.1% |

715 held-out authentic clips.

## Gate 2: guard bars for the fused rule with V-L9 (one of four fails)

Refitted constants: BCUT 5.3000, sa 1.4165, sb 3.4964, cutoff −0.4897.

| Bar | Required | V-L9 fused | |
|---|---|---|---|
| GenVideo average AP | ≥ 0.9197 | 0.9306 | pass |
| GenVideo authentic flagged | ≤ 157 of 10,000 | 174 | **fail** |
| Sora found | ≥ 42 of 56 | 45 | pass |
| ComGenVid found / authentic flagged | ≥ 267 of 298, 0 of 296 | 280, 0 | pass |

## Reading

A ViT-Large frame model from public weights, given the same video
training as the ViT-Base arm plus the ViF-CoT training pairs, is worse
than the ViT-Base on held-out image-to-video clips (0.861 against
0.928) and no better on GenVideo (AP 0.9306 against 0.9300 for V-B6,
with more authentic clips flagged). Together with `PILOT-V8-RESULT.md`
this sets the larger frame backbone aside. The fused V-B6 rule of
`RESULT-V6.md` remains the best video candidate; it is below the
published ViF-Bench figures.

## Limits

- One seed, one learning rate; the ViT-Base arm started from V-B4,
  which had earlier rounds of video training and of schedule choice
  that V-L9 did not.
- The held-out fifth has 45 to 119 clips per image-to-video generator.
