# Is it the file format? V-B6 on the flagged Video Reality Test real clips

2026-11-25. **Post-hoc diagnostic on a set already read; nothing is
fitted and no figure here is a result.** Follows
[DIAGNOSTIC-VRT-FLAGS.md](DIAGNOSTIC-VRT-FLAGS.md), which found the
V11 candidate's 18 flagged real clips all carried by the V-B6 frame
term and mostly of one format (1332x720, 24 fps, QuickTime brand),
and left open why. Script [vrt_format_diag.py](vrt_format_diag.py),
output [vrt-format-diag.txt](vrt-format-diag.txt) (its last section
is hand notes, marked as such). Run by a separate agent on the Mac
CPU; no RA-Bench file was opened.

## Answer

Not the format. No re-encode, container change, rescale or crop moved
any of the 18 flagged clips under V-B6's cutoff. The high scores
follow one scene series: a studio shoot (black background, a person
in black cutting one item on a board) that happens to have been
exported mostly at 1332x720.

## Test

The 18 flagged real clips and 18 unflagged easy reals (first 18 by
sorted path), each re-made five ways, frames extracted as in
`extract_eval_frames.py`, scored with `varm_vb6.pt`. b/sb is the
frame-model term (above 0 means over its own cutoff).

Check of the pipeline first: re-extracting and scoring the originals
reproduces the stored per-clip b/sb to within 0.050 (mean 0.004).
A few frames differ more; the largest was traced to a one-frame seek
difference.

| Group | Variant | Mean b/sb | Clips above 0 | Mean change | Per-clip change |
|---|---|---|---|---|---|
| Flagged (18) | original | +1.041 | 18 | | |
| | re-encoded, libx264 crf 17, mp4 | +1.056 | 18 | +0.015 | -0.02 to +0.08 |
| | container change only | +1.041 | 18 | 0 | 0 |
| | scaled to 1280x720 | +0.999 | 18 | -0.042 | -0.69 to +0.26 |
| | scaled to 854x480 | +1.060 | 18 | +0.019 | -0.61 to +0.37 |
| Unflagged (18) | original | -1.161 | 5 | | |
| | re-encoded | -1.193 | 5 | -0.032 | -0.34 to +0.07 |
| | container change only | -1.161 | 5 | 0 | 0 |
| | scaled to 1280x720 | -1.030 | 5 | +0.130 | -0.34 to +0.81 |
| | scaled to 854x480 | -1.000 | 5 | +0.161 | -0.35 to +0.96 |

- The large drops under scaling come only from squashing the four
  1280x1100 and 706x720 clips to 16:9. For the fourteen 1332x720
  clips, scaling raises b/sb slightly (+0.06 and +0.11).
- Cropping five 1332x720 clips to 1280x720 without scaling: +1.35
  against +1.27, all five still above 0. So the 1332 width itself is
  not it.
- Metadata: every QuickTime-brand easy real, flagged or not, has the
  same tags (Core Media handlers, same time base, nearly all created
  within three hours on one day). Nothing separates the groups.

## Content

By eye, the flagged clips are one studio series; unflagged 1440x720
clips are different scenes (bread, chocolate, noodles). Both groups
are soft upscales of a compressed source with thin dark borders, no
overlays. Counting all 48 easy reals in the original read, the frame
term is above its cutoff in 19 of 20 wide clips of that studio
(including the one exported at 1440x720), 3 of 8 tighter framings of
the same studio, 1 of 11 other 1440x720 clips and 0 of 9 at 360x640.
(The scene tally is by eye, not from a label.)

## What this supports

Container, encoder and resizing are ruled out as the cause for these
clips; the frame model responds to that studio footage itself. It
does not show which property does it: the clean dark-background look,
processing applied before the files were made, or resemblance to the
generated clips made from the same kind of scene. It is 36 clips from
one dataset. The format sensitivity seen on RA-Bench
([DIAGNOSTIC-RA-FORMAT.md](DIAGNOSTIC-RA-FORMAT.md)) is therefore a
separate matter; this case is a content false alarm.
