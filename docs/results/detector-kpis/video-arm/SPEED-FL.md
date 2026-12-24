# Same-machine speed: shipped Tintype and ForgeLens (2026-11-25)

Same 200 RA-Bench clips as [SPEED-RA.md](SPEED-RA.md) (seed 20261124,
drawn from the 17,375 with media), Mac CPU, files to scores, read from
the network volume, 20-clip warm-up before each run, runs alternated.
Script for ForgeLens: `speed_fl.py`. Raw output:
[speed-fl.txt](speed-fl.txt).

| Run | Seconds per clip | Load average at the time |
|---|---|---|
| Shipped Tintype v0.3.0, round 1 | 0.684 | 7.4 |
| ForgeLens, 2 torch threads | 1.909 | 4.8 to 5.6 |
| Shipped Tintype v0.3.0, round 2 | 0.670 | 5.6 |
| ForgeLens, 2 torch threads | 1.820 | 4.1 to 5.5 |
| ForgeLens, 8 torch threads | 1.743 | 5.9 to 6.7 |
| Shipped Tintype v0.3.0, round 3 | 0.662 | 7.9 |

**On this machine and these clips, shipped Tintype takes 0.66 to 0.68
s per clip and ForgeLens 1.74 to 1.91 s: Tintype is about 2.6 to 2.9
times faster**, with the accuracy of
[RESULT-RA-FORGELENS.md](RESULT-RA-FORGELENS.md) on the same
benchmark.

Limits. ForgeLens ran as its authors' PyTorch code in fp32 with eight
frames fetched by OpenCV seeks; Tintype is a compiled binary with its
own decoder, so this compares the two as they can be run today, not
the two networks under equal engineering. The Mac was not idle (load
4 to 8 on 12 cores, the same for both). The earlier 1.71 s for
shipped Tintype on these clips (SPEED-RA.md) was at load 13.6 and is
superseded by these three rounds. GPU speed was not compared.
