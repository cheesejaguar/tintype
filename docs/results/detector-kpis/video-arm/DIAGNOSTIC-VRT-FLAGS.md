# Why the V11 candidate flagged 18 real clips on Video Reality Test

2026-11-24. **Post-hoc diagnostic on a set already read**
([RESULT-VRT.md](RESULT-VRT.md)). Nothing is fitted or chosen from it,
and no figure here is a result. Script
[vrt_flags_diag.py](vrt_flags_diag.py), same constants and fused rule
as `vrt_read.py`; full output in
[vrt-flags-diag.txt](vrt-flags-diag.txt). No RA-Bench file was opened.

The fused score is the mean of three terms, each a score minus its own
cutoff, divided by its scale: **a** the shipped v0.3.0 logit, **b**
the V-B6 frame model (mean over frames), **c** the V-M11 clip model.
A clip is flagged when the mean is above -0.5154.

## Which term carries the flags

The frame model (b), in all 18.

| | Flagged real clips (18) |
|---|---|
| Term b above its own cutoff | 18 |
| Term a above its own cutoff | 0 |
| Term c above its own cutoff | 1 (hard clip 34, +0.03) |
| Largest term is b | 18 |
| No longer flagged if b is left out | 15 |
| No longer flagged if a is left out | 0 |
| No longer flagged if c is left out | 2 |

For the flagged clips b/sb runs from +0.51 to +1.58, while a/sa is
-0.27 to -2.16 and c/sc mostly -0.13 to -0.65. The shipped logit and
the clip model both vote "real" on every one of them (bar clip 34's
c at +0.03); the frame model outvotes them. Mean terms, easy reals:
flagged a -1.22, b +1.05, c -0.34; unflagged a -2.04, b -1.32,
c -2.14. Per-clip terms are in the output file.

## What the flagged clips share

One clip format. Of the 16 flagged easy reals, 14 are 1332x720,
24 frames a second, H.264 High, QuickTime-branded (`qt  `) files of
about 3.5 to 4 Mbit/s; the other two are 1280x1100 with the same
frame rate and brand. Counted the other way:

| Easy real clips | Clips | Flagged |
|---|---|---|
| 1332x720, 24 fps, QuickTime brand | 18 | 14 |
| 1280x1100, 24 fps, QuickTime brand | 7 | 2 |
| 1440x720, 24 fps, QuickTime brand | 13 | 0 |
| 360x640, about 30 fps, `mp42`, Constrained Baseline | 9 | 0 |
| 1280x1180 | 1 | 0 |

So the flags sit in one group of similar files (most likely one
source or one export path; the release does not say), not across the
easy reals generally. The two flagged hard reals are ordinary for
that set (706x720, 60 fps, `isom`), like 31 unflagged ones.

Not explanations:

- **Padding by the window rule.** No real clip has fewer than 16
  frames. Clips under 96 frames: 4 of 18 flagged, 6 of 130
  unflagged, all easy; within the easy set that is 4 of 16 flagged
  against 6 of 32 unflagged, so no more common among the flagged.
- **Duration, codec, pixel format, audio.** Flagged and unflagged
  easy reals have the same median duration (4.7 s) and frame count
  (112); all are H.264 yuv420p with AAC audio.
- **Bitrate** is lower in the flagged group (median 3.7 against
  5.1 Mbit/s for unflagged easy reals), but that follows from the
  format group, and the hard reals, at 1.2 to 1.9 Mbit/s, are almost
  never flagged.

## Dropping one term

Same cutoff, mean of the two remaining terms. This is not a
registered rule and is not a proposal; it only shows where the flags
and the found clips come from on this set.

| Rule | Hard reals flagged (of 100) | Easy reals flagged (of 48) | Generated found (of 1,480) |
|---|---|---|---|
| All three terms (as read) | 2 | 16 | 1,008 (68.1%) |
| Without a (shipped logit) | 5 | 21 | 968 (65.4%) |
| Without b (frame model) | 1 | 2 | 937 (63.3%) |
| Without c (clip model) | 1 | 16 | 1,101 (74.4%) |
| a alone at its cutoff | 0 | 0 | 956 (64.6%) |
| b alone at its cutoff | 5 | 22 | 987 (66.7%) |
| c alone at its cutoff | 3 | 0 | 162 (10.9%) |

Leaving out the frame model removes 15 of the 18 flags and costs 71
found clips (68.1% to 63.3%), which is below the shipped logit alone
(64.6%, no real clip flagged). Leaving out the clip model keeps
17 of the 18 flags. On this set the frame model is the source of
nearly all the false flags and the clip model adds little either way.

## What this supports

The candidate's false flags here are the V-B6 frame model reacting to
one format of real clip, with the other two terms disagreeing. It
does not show why that format triggers it (resampling to 1332 wide,
the QuickTime export, the content of those clips are all possible),
and it is one group of 18 files in one dataset. Any change to the
fused rule or to V-B6 would need its own registered test on clips
not read here.
