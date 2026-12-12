# Speed of the V11 candidate on the Mac's CPU

The measurement registered in `PROTOCOL-V11.md` and first skipped
(`RESULT-V11.md`). Script `speed_v11.py`, output `speed-v11.txt`.
Same 500 GenVideo clips and 20-file warm-up as
`../video-genvideo/SPEED-RESULT.md`, files to scores, one clip at a
time, read from the network volume.

| | Seconds per clip |
|---|---|
| Shipped Tintype v0.3.0 (measured 2026-11-23) | 0.264 |
| V-B6 added: 16 frames, ViT-Base | 2.241 |
| V-M11 added: two 16-frame windows, VideoMAE-Base | 0.866 |
| **V11 candidate, all three** | **about 3.37** |
| DeMamba checkpoint (measured 2026-11-23) | 0.60 |

**The V11 candidate is about 13 times slower than shipped Tintype and
about 5.6 times slower than the DeMamba checkpoint on this machine.**
It is not ahead on speed.

Limits, all of which make the added models look slower than a real
implementation would be: they ran as unoptimised PyTorch with 2 CPU
threads (PyTorch's choice on this run), fp32; V-B6's frames come from
16 separate `ffmpeg` seeks per clip; the Mac was shared with another
session's GPU training and a blind read (load average 4.8 at the
start, 6.1 at the end, and V-B6's running mean rose from 1.41 to 2.24
s over the run). The shipped figure was measured the day before under
lighter load. One run. A fair product figure needs the models inside
Tintype's runtime; that has not been built.
