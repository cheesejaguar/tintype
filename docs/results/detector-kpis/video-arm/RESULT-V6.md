# Result: video arm V6, V-B continued on the ViF training set

Computed 2026-11-24 under [PROTOCOL-V6.md](PROTOCOL-V6.md) with
[fused_metrics_v6.py](fused_metrics_v6.py) and
[vif_read_v6.py](vif_read_v6.py); full output in
[vif-read-v6.txt](vif-read-v6.txt).

## Reading

**Improved, not state of the art.** The guard bars hold. On ViF-Bench
the fused V-B6 rule reaches mean accuracy 80.96, recall 63.69, F1
72.18 over the 19 generators, against 79.46 / 60.14 / 69.37 for the
first candidate and 76.48 / 56.58 / 65.49 for shipped v0.3.0. It is
4.48 accuracy points above shipped ("improved"), above DeMamba's
published accuracy (64.29) but below its F1 (73.00), and far from
Skyra-RL (91.02 / 88.35 / 90.27).

**This is a second, non-blind read** under the benchmark's own
protocol (train on ViF-CoT-4K, test on ViF-Bench). The benchmark was
read once before and that read chose this arm.

Training on the benchmark's training set did not fix the failure it
was meant to fix. Clips made from a real first frame are still mostly
missed, including two generators that were in the training set:

| Generator (image-to-video) | Shipped | First candidate | Fused V-B6 | In ViF-CoT-4K |
|---|---|---|---|---|
| HunyuanVideo-I2V | 12.73 | 9.70 | 17.58 | yes |
| Wan2.2-TI2V-5B-I | 13.33 | 16.36 | 20.00 | yes |
| Wan2.2-I2V-14B | 10.91 | 13.94 | 16.97 | no |
| SkyReels-V2-I2V-14B-540P | 17.68 | 22.56 | 23.78 | no |

(recall, %). V-B6 alone ranks these clips better than it decides them
(AUROC 0.82 to 0.89 on the four, against 0.62 to 0.78 for shipped):
the scores moved, but not past a cutoff set to flag under 1% of
authentic clips. Sora 2 (32.00) and Gen4-Turbo (33.88) also stay low.

## Constants, refitted as registered

`b` = V-B6 mean logit of 16 frames − 4.9235 (8 of the 950 old
calibration clips above); `sa` 1.4165, `sb` 3.6095 over the 10,300
calibration clips; generated when
`0.5 * a / 1.4165 + 0.5 * b / 3.6095 > −0.4176` (81 calibration clips
above, as many as shipped flags).

## Guard bars (development)

| Bar | Needed | Fused V-B6 | Fused V-B4 (V5) |
|---|---|---|---|
| 1. GenVideo average AP | at least 0.9197 | 0.9300, pass | 0.9292 |
| 2. GenVideo authentic flagged | at most 157 of 10,000 | 155, pass | 144 |
| 3. GenVideo Sora found | at least 42 of 56 | 48, pass | 47 |
| 4. ComGenVid generated found | at least 267 of 298 | 283, pass | 280 |
| 4. ComGenVid authentic flagged | 0 of 296 | 0, pass | 0 |

GenVideo average recall 0.9396, F1 0.8372, AP 0.9300; still behind
DeMamba-XCLIP-FT as published (0.9392, 0.9020, 0.9710) on F1 and AP.

## ViF-Bench, second read

| System | Mean accuracy | Mean recall | Mean F1 | Authentic flagged | Pooled AUROC |
|---|---|---|---|---|---|
| Shipped v0.3.0 | 76.48 | 56.58 | 65.49 | 6 of 165 | 0.8664 |
| First candidate (fused V-B4, blind read) | 79.46 | 60.14 | 69.37 | 2 of 165 | 0.8923 |
| Fused V-B6 | 80.96 | 63.69 | 72.18 | 3 of 165 | 0.9192 |
| V-B6 alone, own cutoff | 77.96 | 56.54 | 66.27 | 1 of 165 | 0.9438 |
| DeMamba, as published | 64.29 | 96.66 | 73.00 | | |
| Skyra-RL, as published | 91.02 | 88.35 | 90.27 | | |

V-B6 alone ranks better than the fused rule (pooled AUROC 0.9438
against 0.9192) but finds less at its cutoff; the fusion costs ranking
and buys recall at the fixed operating point. Without the Kinetics-400
pairs the fused rule gives 80.71 / 62.90 / 71.51.

## Limits

Not blind. Seven of the nineteen generators are in the training set,
as for the published rows. 165 authentic clips, so the authentic
counts are coarse. The published systems sit at a much higher
false-alarm point (DeMamba's recall of 96.66 with accuracy 64.29
implies most authentic clips flagged); Tintype's cutoff is held to the
shipped false-alarm rate, which is why recall is low here. No speed
measurement for V-B6: it is the same network as V-B4, so the cost in
[VIF-RESULT.md](VIF-RESULT.md) applies. One vif score line (a single
frame's logit) was printed while checking file formats before the
guard bars were computed; nothing was decided from it.
