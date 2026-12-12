# Result: V-S through the shipped runtime

Scored 2026-11-23 under [PROTOCOL-RUNTIME.md](PROTOCOL-RUNTIME.md).

## Reading

**The arm is closed. No blind read; ViF-Bench was not downloaded.**
Through the shipped binary V-S passes two of the four bars and misses
the other two: GenVideo average AP 0.9017 (needed 0.9197) and Sora 41
of 56 (needed 42).

## Bars

Cutoff 3.2099: the shipped binary's default decision flags 8 of the 950
calibration clips, and 8 of them exceed that V-S logit.

| Bar | Needed | V-S through the binary | Shipped v0.3.0 |
|---|---|---|---|
| 1. GenVideo average AP | at least 0.9197 | 0.9017, fail | 0.8897 |
| 2. GenVideo authentic flagged | at most 157 of 10,000 | 114, pass | 157 |
| 3. GenVideo Sora found | at least 42 of 56 | 41, fail | 36 |
| 4. Batch 4 ComGenVid, generated found | at least 267 of 298 | 267, pass | 270 |
| 4. same, authentic flagged | 0 of 296 | 0, pass | 0 |

## GenVideo per subset (V-S through the binary, cutoff 3.2099)

| Subset | n | Found | Recall | F1 | AP | Shipped recall | Shipped AP |
|---|---|---|---|---|---|---|---|
| Sora | 56 | 41 | 0.7321 | 0.3886 | 0.4669 | 0.6429 | 0.3132 |
| MorphStudio | 700 | 693 | 0.9900 | 0.9197 | 0.9922 | 0.9886 | 0.9887 |
| Gen2 | 1,380 | 1,370 | 0.9928 | 0.9567 | 0.9970 | 0.9971 | 0.9975 |
| HotShot | 700 | 613 | 0.8757 | 0.8591 | 0.9350 | 0.8900 | 0.9251 |
| Lavie | 1,400 | 1,328 | 0.9486 | 0.9346 | 0.9839 | 0.9671 | 0.9842 |
| Show-1 | 700 | 601 | 0.8586 | 0.8495 | 0.9236 | 0.9143 | 0.9464 |
| MoonValley | 626 | 626 | 1.0000 | 0.9165 | 0.9991 | 1.0000 | 0.9986 |
| Crafter | 1,398 | 1,390 | 0.9943 | 0.9580 | 0.9986 | 0.9993 | 0.9990 |
| ModelScope | 700 | 660 | 0.9429 | 0.8955 | 0.9684 | 0.9714 | 0.9746 |
| WildScrape | 927 | 586 | 0.6321 | 0.7203 | 0.7527 | 0.6451 | 0.7692 |
| **Average** | | | **0.8967** | **0.8399** | **0.9017** | 0.9016 | 0.8897 |

V-S flags fewer authentic clips (114 against 157) at slightly lower
average recall (0.8967 against 0.9016), so average F1 rises from 0.8186
to 0.8399. The AP gain is almost all Sora (+0.15); Show-1 and
WildScrape AP fall. The gap to DeMamba-XCLIP-FT (average AP 0.9710,
recall 0.9392) stays.

## Notes on the scoring

- 285 WildScrape files are stills to Tintype and were scored by the
  photo model, which the video weights do not change; their logits are
  compared with the same cutoff here.
- The verdict follows the logit on every calibration and ComGenVid
  clip. On GenVideo 20 rows have a verdict that does not follow the
  logit and 126 used the second opinion (stills); the bars use the
  logit against the cutoff, not the verdict.
- Early exit still uses the spec's threshold (1.6208), so a clip can
  stop on frames decisive for that threshold and not for 3.2099.

## What this leaves

One epoch of continued training on Veo 3, GraftSet, Kling, Seedance 2
and more Pexels moves Sora and the authentic-flagged count but not the
average. A later arm would need a different change (Show-1 and
WildScrape regress here), its own protocol, and can still use ViF-Bench
as its blind set.

## Files

`/Volumes/veracity-data/data/varm-eval/runtime/{shipped_calib,vs_calib,vs_comgenvid,vs_genvideo}.jsonl`;
weights `/Volumes/veracity-data/data/varm-eval/models/varm_vs.safetensors`.
[runtime_metrics.py](runtime_metrics.py) prints every V-S number above.
