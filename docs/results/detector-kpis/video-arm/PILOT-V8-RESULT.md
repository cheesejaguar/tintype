# Pilot result: a larger frame model on the ViF training set

Computed 2026-11-24 under [PILOT-V8.md](PILOT-V8.md), same held-out
pairs as [PILOT-V7-RESULT.md](PILOT-V7-RESULT.md). No ViF-Bench read.

## Reading

**Set aside.** The ViT-L arm is worse than the ViT-B arm on every
generator: mean AUROC on the three image-to-video generators 0.812
against 0.928, where 0.96 was the sign of worth.

| Generator | F (ViT-B from V-B4): AUROC / recall at 1% | L (ViT-L from public weights) |
|---|---|---|
| CogVideoX1.5-5B-I2V | 0.9670 / 61.5% | 0.8732 / 31.7% |
| HunyuanVideo-I2V | 0.9426 / 45.4% | 0.7786 / 14.3% |
| Wan2.2-TI2V-5B-I | 0.8743 / 33.3% | 0.7840 / 11.1% |
| CogVideoX1.5-5B-T | 0.9949 / 91.4% | 0.9805 / 71.1% |
| HunyuanVideo | 0.9923 / 87.5% | 0.9686 / 64.1% |
| Wan2.1-T2V-1.3B | 0.9885 / 83.2% | 0.9801 / 70.6% |
| Wan2.2-TI2V-5B-T | 0.9859 / 83.3% | 0.9787 / 69.4% |

## Limit of the comparison

The two arms differ in more than size: F started from V-B4, already
trained on 326,056 video frames, L from generic pretrained weights
with only the 44,583 pilot frames. So this shows that the earlier
video training matters more than model size on this little data, not
that a ViT-L given the same earlier training would lose. That test
would mean training a ViT-L on all video frames first (about three
times V-B4's training cost); not run.

## Where the video question stands

Three things are now ruled out for the image-to-video gap on this
benchmark: a cutoff change (best possible 87.67 against 91.02), one
adjacent-frame difference as input, and a larger frame model trained
only on the benchmark's set. Untested: a model reading many frames
jointly, and a ViT-L with the full earlier video training.
