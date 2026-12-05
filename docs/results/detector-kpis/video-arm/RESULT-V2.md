# Result: video arm V2, the same data trained four epochs

Trained and scored 2026-11-23 under [PROTOCOL-V2.md](PROTOCOL-V2.md).

## Reading

**No arm qualifies. No blind read; ViF-Bench was not downloaded.
Longer training on this data is not tried again.** Four epochs did not
help the small model (it is no better than one epoch, and through the
binary it is level with the shipped weights on average AP). The larger
model ranks best of everything tried (average AP 0.9253) but misses the
Sora and ComGenVid bars at its registered cutoff.

## Bars

| Bar | Needed | V-S4, arm rule | V-S4, shipped binary | V-B4, arm rule |
|---|---|---|---|---|
| 1. GenVideo average AP | at least 0.9197 | 0.9145, fail | 0.8899, fail | 0.9253, pass |
| 2. GenVideo authentic flagged | at most 157 of 10,000 | 59, pass | 132, pass | 22, pass |
| 3. GenVideo Sora found | at least 42 of 56 | 40, fail | 34, fail | 35, fail |
| 4. ComGenVid generated found | at least 267 of 298 | 254, fail | 269, pass | 248, fail |
| 4. same, authentic flagged | 0 of 296 | 0 | 0 | 0 |
| Cutoff | | 4.4786 | 3.9016 | 7.4836 |
| GenVideo average recall | | 0.8640 | 0.8808 | 0.7973 |

V-S4 had average AP of at least 0.9100 under the arm rule, so the
binary run was made as registered.

## Per subset AP

| Subset | Shipped binary | V-S (1 epoch), binary | V-S4, binary | V-B4, arm rule |
|---|---|---|---|---|
| Sora | 0.3132 | 0.4669 | 0.3874 | 0.6860 |
| MorphStudio | 0.9887 | 0.9922 | 0.9871 | 0.9686 |
| Gen2 | 0.9975 | 0.9970 | 0.9962 | 0.9971 |
| HotShot | 0.9251 | 0.9350 | 0.9148 | 0.9218 |
| Lavie | 0.9842 | 0.9839 | 0.9790 | 0.9681 |
| Show-1 | 0.9464 | 0.9236 | 0.9305 | 0.9434 |
| MoonValley | 0.9986 | 0.9991 | 0.9982 | 0.9927 |
| Crafter | 0.9990 | 0.9986 | 0.9971 | 0.9885 |
| ModelScope | 0.9746 | 0.9684 | 0.9665 | 0.9566 |
| WildScrape | 0.7692 | 0.7527 | 0.7423 | 0.8298 |
| **Average** | 0.8897 | 0.9017 | 0.8899 | 0.9253 |

## What this says

- More passes over the same frames do not move the small model; its
  one-epoch version stays the better of the two.
- The larger backbone, once trained long enough, ranks better where the
  gap is (Sora +0.37 AP, WildScrape +0.06 over shipped), under one view
  and with no multi-view runtime. Its miss is at the operating point:
  the registered cutoff (exceeded by 4 of 950 calibration clips) leaves
  it at 22 of 10,000 authentic flagged, far inside the 157 allowed, and
  at average recall 0.80. A cutoff matched to the shipped false-flag
  count was not registered and is not reported here.
- The gap to DeMamba-XCLIP-FT (average AP 0.9710) remains.

## Files

Frame scores `/Volumes/veracity-data/data/varm-eval/scores/varm_{vs4,vb4}_*.tsv`;
binary output `/Volumes/veracity-data/data/varm-eval/runtime/vs4_*.jsonl`;
weights `A:\tintype-train\runs\varm_vs4.pt`, `varm_vb4.pt` on the 5090.
