# Result: V-B4 at the shipped false-flag count

Computed 2026-11-23 under [PROTOCOL-V3.md](PROTOCOL-V3.md), from the
V-B4 frame scores already on disk.

## Reading

**V-B4 does not qualify: it misses one condition. No blind read;
ViF-Bench was not downloaded. V-B4 is closed as registered.** At the
matched cutoff it clears the three GenVideo bars and finds enough
ComGenVid generated clips, but flags 2 of the 296 ComGenVid authentic
clips where the bar allows none.

## Bars

Cutoff 4.8872 (8 of 950 calibration clips exceed it).

| Bar | Needed | V-B4 | Shipped v0.3.0 |
|---|---|---|---|
| 1. GenVideo average AP | at least 0.9197 | 0.9253, pass | 0.8897 |
| 2. GenVideo authentic flagged | at most 157 of 10,000 | 94, pass | 157 |
| 3. GenVideo Sora found | at least 42 of 56 | 47, pass | 36 |
| 4. ComGenVid generated found | at least 267 of 298 | 272, pass | 270 |
| 4. ComGenVid authentic flagged | 0 of 296 | 2, fail | 0 |

GenVideo at this cutoff: average recall 0.8969 (shipped 0.9016),
WildScrape 660 of 925 (shipped 598 of 927), Show-1 626 of 700, HotShot
590, Lavie 1,261, MorphStudio 648, ModelScope 639.

## What this says

One frame model, one view, no second opinion, gets more Sora and
WildScrape clips than the shipped pipeline with fewer GenVideo
authentic clips flagged, and loses recall on the older generators
(MorphStudio, Lavie, ModelScope, HotShot), so average recall is level.
It is the strongest lead of the arm, and it failed the bar that guards
authentic footage from a second source. The bars are not loosened
after the fact. A later arm could start from V-B4 (more authentic
footage in training, or V-B4 as the second opinion to the shipped
model), under its own protocol, with ViF-Bench still unread.

The gap to DeMamba-XCLIP-FT on GenVideo (average AP 0.9710, recall
0.9392) remains either way.
