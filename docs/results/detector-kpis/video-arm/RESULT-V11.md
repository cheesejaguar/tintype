# Result: V11, a 16-frame model as a third term. Guard bars hold; no gain on ViF-Bench

Registered in `PROTOCOL-V11.md` (d93e2049). Run as registered. Guard
bars in `gate-v11.txt` (`fused_metrics_v11.py`); the read script
`vif_read_v11.py` was committed (4e53e2c8) before ViF-Bench was scored
with V-M11; the read is `vif-read-v11.txt`.

## Training and constants

V-M11 trained on all 7,004 ViF-CoT clips; no clip was dropped by the
window rule. Constants: CCUT 7.5547, sa 1.4165, sb 3.6095, sc 4.7643,
fused cutoff −0.5154 (81 of 10,300 calibration clips above).

## Guard bars (all pass)

| Bar | Required | V11 | V6 |
|---|---|---|---|
| GenVideo average AP | ≥ 0.9197 | 0.9447 | 0.9300 |
| GenVideo authentic flagged | ≤ 157 of 10,000 | 80 | 155 |
| Sora found | ≥ 42 of 56 | 47 | 48 |
| ComGenVid found / authentic flagged | ≥ 267 of 298, 0 of 296 | 281, 0 | 283, 0 |

GenVideo: average recall 0.9304, F1 0.8813; overall precision 0.9902,
recall 0.9448. DeMamba-XCLIP-FT as published: average AP 0.9710.

## ViF-Bench, third read, not blind

Mean over the 19 generators; 165 authentic clips.

| Rule | Accuracy | Recall | F1 | Authentic flagged | Pooled AUROC |
|---|---|---|---|---|---|
| Skyra-RL, as published | 91.02 | | 90.27 | | |
| Shipped v0.3.0 | 76.48 | 56.58 | 65.49 | 6 | 0.8664 |
| Fused V-B6 (RESULT-V6) | 80.96 | 63.69 | 72.18 | 3 | 0.9192 |
| **Fused V11 (this)** | **80.74** | **62.70** | **71.30** | 2 | 0.9424 |
| V-M11 alone, own cutoff | 59.88 | 19.76 | 28.54 | 0 | 0.9184 |

**Reading: no gain.** At its registered cutoff the three-term rule is
0.22 accuracy points below the two-term rule of RESULT-V6 and 10.28
below the published best. It is "improved" against shipped (+4.26
accuracy), as V6 already was.

What did change is ranking: pooled AUROC 0.9424 against 0.9192, and
per-generator AUROC on the image-to-video generators rose (for
example HunyuanVideo-I2V 0.9031, Wan2.2-I2V-14B 0.8074,
Wan2.2-TI2V-5B-I 0.8085). Recall on those generators at the
calibrated cutoff stayed at 12 to 25%. The cutoff is set so that
0.79% of 10,300 calibration clips are flagged; ViF-Bench's authentic
clips sit far below it (2 of 165 flagged), so better separation does
not turn into found clips at this operating point.

## Speed

The registered comparison on the 500 GenVideo clips was **not made**:
V-B6 and V-M11 exist only as PyTorch models on the 5090, and the
shipped figure (0.264 s per file) was measured on the Mac. The only
figure available is V-M11's scoring rate on the 5090 with 12 decode
threads, 29 to 34 clips per second including decode, which is not
comparable.

## Limits

- Third read of a benchmark that has steered two earlier decisions.
- Clips with fewer than 9 frames are extended by repeating the last
  frame, not by reflection as the protocol says (`vwin.py`); none of
  the sets here reported an undecodable clip.
- V-M11 saw only ViF-CoT's seven generators; one seed.
