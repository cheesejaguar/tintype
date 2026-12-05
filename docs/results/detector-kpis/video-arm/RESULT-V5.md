# Result: video arm V5, the fused rule with a wider authentic calibration set

Computed 2026-11-24 under [PROTOCOL-V5.md](PROTOCOL-V5.md) with
[fused_metrics_v5.py](fused_metrics_v5.py).

## Reading

**All four development bars hold. The fused rule at the cutoff below
is the candidate, fixed here before ViF-Bench is downloaded.** The
blind read follows, once.

## The candidate, fixed

For a clip: `a` = shipped binary output logit − 1.6208; `b` = V-B4
mean logit of 16 frames (one view) − 4.8872;
`fused = 0.5 * a / 1.4165 + 0.5 * b / 3.8180`; generated when
`fused > −0.3493`. A file one system cannot score uses the other's
term alone, as PROTOCOL-V4 says.

## Calibration

10,300 authentic clips: the 950 old ones plus 9,350 of `vcal2` (all
eight sources fetched with no failed file; 2,174 EPIC clips under 2 s
dropped as registered; 87 NExT-QA files the binary could not decode
dropped). The shipped default flags 81 of them (0.79%), so the cutoff
is the fused value 81 of them exceed.

| Source | Clips | Shipped flags | Fused flags |
|---|---|---|---|
| Old 950 (Kinetics-400, MSR-VTT, MSVD, Frontier) | 950 | 8 | 6 |
| LSVQ (Flickr, Internet Archive) | 3,203 | 28 | 23 |
| TikTok before 2022 | 1,500 | 20 | 28 |
| EPIC-Kitchens clips, 2 s or more | 826 | 0 | 0 |
| HMDB51 | 1,354 | 7 | 3 |
| Charades | 500 | 0 | 0 |
| YouTube-UGC 360P/480P | 354 | 2 | 4 |
| NExT-QA | 413 | 0 | 0 |
| KoNViD-1k | 1,200 | 16 | 17 |
| **All** | 10,300 | 81 | 81 |

## Bars

| Bar | Needed | Fused, V5 cutoff | Shipped v0.3.0 |
|---|---|---|---|
| 1. GenVideo average AP | at least 0.9197 | 0.9292, pass | 0.8897 |
| 2. GenVideo authentic flagged | at most 157 of 10,000 | 144, pass | 157 |
| 3. GenVideo Sora found | at least 42 of 56 | 47, pass | 36 |
| 4. ComGenVid generated found | at least 267 of 298 | 280, pass | 270 |
| 4. ComGenVid authentic flagged | 0 of 296 | 0, pass | 0 |

GenVideo per subset at this cutoff (recall / F1 / AP): Sora 0.8393 /
0.3806 / 0.5840; MorphStudio 0.9943 / 0.9039 / 0.9942; Gen2 0.9986 /
0.9497 / 0.9995; HotShot 0.9143 / 0.8625 / 0.9528; Lavie 0.9714 /
0.9366 / 0.9907; Show-1 0.9529 / 0.8829 / 0.9676; MoonValley 1.0000 /
0.8968 / 0.9995; Crafter 0.9986 / 0.9503 / 0.9995; ModelScope 0.9829 /
0.8982 / 0.9876; WildScrape 0.7087 / 0.7604 / 0.8165. Average recall
0.9361, F1 0.8422, AP 0.9292 (shipped 0.9016, 0.8186, 0.8897;
DeMamba-XCLIP-FT as published 0.9392, 0.9020, 0.9710). Overall
precision 0.9826, recall 0.9497.

Development data, not a blind result: these sets were read five times
before under this arm, and the fused weights were chosen after seeing
V-B4 alone. Still behind DeMamba-XCLIP-FT on GenVideo average AP and
F1.

## Slip to record

On the 5090 the frame extraction for `vcal2` was first started beside
the FLUX edit job and both ran out of memory at 22:52; they were
restarted one after the other. No score was produced by the failed
run.
