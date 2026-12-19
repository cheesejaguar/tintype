# Protocol: video arm V5, the fused rule with a wider authentic calibration set

Registered 2026-11-23, after [RESULT-V4.md](RESULT-V4.md) and before
any of the new calibration clips was downloaded or scored.

## Why

The fused rule of PROTOCOL-V4 (shipped decision averaged with V-B4)
ranks best of everything tried (GenVideo average AP 0.9308) and missed
only on authentic footage: a cutoff that 8 of the 950 calibration
clips exceed let through 2.0% of GenVideo's authentic clips. The 950
clips (Kinetics-400, MSR-VTT, MSVD, Frontier) are too few and too
alike. This arm changes only the calibration set. Nothing is
retrained. It is a sixth attempt at the same development bars, said
openly; ViF-Bench is still unopened.

## New calibration clips (`vcal2`), authentic only

Fixed draws, by sorted file name unless stated; a source that cannot
be fetched is dropped and that is recorded, not replaced.

| Source | What | Taken |
|---|---|---|
| `teowu/LSVQ-videos` | Flickr and Internet Archive user video, 2020 set | archives `yfcc-batch1`, `yfcc-batch2`, `ia-batch1`, `ia-batch2`, every clip |
| `Shofo/shofo-tiktok-general-small` | TikTok phone video | first 1,500 files whose ID dates the post before 2022-01-01 (ID >> 32 is the post time) |
| `lightly-ai/epic-kitchens-100-clips` | head-mounted kitchen video, 2017–2020 | first 3,000 files; those of 2 s or more are kept |
| `divm/hmdb51` | film and old web clips, 2011 set | every 5th file, about 1,350 |
| `jinyoungkim/Charades` | home activities, 2016 | first 500 |
| `shuoxing/yt_ugc_public` | YouTube user video, 2019 set | every 360P and 480P file except Gaming, Animation and LyricVideo |
| `VLM2Vec/nextqa-rawvideo` | Flickr home video | first 500 |
| `shuoxing/KoNViD_1k_videos` | Flickr user video, 2017 set | all 1,200 |

None of these is a training source of the shipped video model or of
V-B4, and none is GenVideo, ComGenVid or ViF-Bench footage. Mixkit and
the VISION phone set were considered and left out (Mixkit's freedom
from generated clips could not be verified; VISION sits on the server
that is throttling another download). Licences are research-use or
Creative Commons; the clips are used for calibration only and not
redistributed.

Every clip is scored whole by the shipped binary (`batch --json
--device cpu`) and by V-B4 (16 evenly spaced frames, short side 256,
centre 224, mean logit). Clips either system cannot decode are
dropped and counted.

## Rule

Calibration set: the 950 old clips plus `vcal2`. With `a` and `b` as
in PROTOCOL-V4 (shipped logit minus 1.6208; V-B4 clip score minus
4.8872), `sa` and `sb` are their standard deviations over this
calibration set, and `fused = 0.5 * a / sa + 0.5 * b / sb`. Cutoff:
the fused value exceeded by exactly as many calibration clips as the
shipped binary's default decision flags among them. Reported beside
it, per source: clips flagged by shipped and by the fused rule.

## Bars

The four of PROTOCOL.md, unchanged, on GenVideo and the ComGenVid part
of batch 4. If all hold, the fused rule at this cutoff is the
candidate and the blind ViF-Bench read happens once, as PROTOCOL-V4
says. If not, the arm is closed, ViF-Bench stays unopened, and the
fused rule is not tried at any further cutoff on these sets.
