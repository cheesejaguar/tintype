# RA-Bench speed sample (2026-11-25)

The speed step of [PROTOCOL-RA.md](PROTOCOL-RA.md): 200 RA-Bench clips
drawn at random (seed 20261124) from the 17,375 with media, Mac CPU,
files to scores, read from the network volume, after a 20-clip
warm-up. Raw output: [speed-ra.txt](speed-ra.txt). One run.

| | Seconds per clip |
|---|---|
| Shipped Tintype v0.3.0 (one batch call) | 1.712 |
| V-B6 added: 16 frames, ViT-Base | 4.644 |
| V-M11 added: two 16-frame windows, VideoMAE-Base | 1.191 |
| V11 candidate, all three | about 7.55 |
| V6, shipped plus V-B6 | about 6.36 |

**Not a clean measurement.** The user chose to run it while the Mac
was in use: load average 13.6 when the shipped run started and 30.5
when the added models started (12 cores; a game, another session's
scoring and this session's own copy were running). On the 500
GenVideo clips under lighter load the same three figures were 0.264,
2.241 and 0.866 (SPEED-V11.md). RA-Bench clips are also larger
(anchors mostly 1920x1080, median 324 frames), so part of the
difference is the clips, not the load; the two are not separated.

What it does show: the order. On the same clips and machine the added
models make the detector about 4 times slower than the shipped
detector alone, as before. The RA-Bench paper reports no speed, so
there is no published figure to compare with. ForgeLens's time on the
5090's GPU is reported with its run and is not comparable with these.
