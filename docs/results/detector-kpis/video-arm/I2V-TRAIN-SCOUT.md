# Scouting training data for image-to-video detection

2026-11-24. Read-only web research for the video arm by the side
session; nothing was downloaded. The arm's only image-to-video training
clips are ViF-CoT-4K's roughly 1,500, and recall at the calibrated
cutoff on ViF-Bench image-to-video clips stays at 12 to 25%. Wanted:
full video files from recent image-to-video generators, ideally paired
with the real source clip or first frame, usable for training, and
disjoint from the reserved test sets (ViF-Bench, GenVideo-Val,
ComGenVid, DF26). Downloads would go to the 5090's X: drive (336 GB
free).

How far to trust this file: candidates were found and read by a
research agent. Existence, gating, licence tag, file count and total
size of the five main repositories were checked by me through the
Hugging Face API and match. Per-folder sizes are the agent's API
readings. Clip counts, resolutions and everything from a paper are
"as extracted" and unverified. **No candidate states plainly that
training is allowed; each has a licence caveat.**

## Candidates

| Source | Access and licence (API-checked) | Size | Image-to-video generators | Authentic side | Fits 336 GB | Caveat |
|---|---|---|---|---|---|---|
| **RA-Bench** `liangshuo0111/RA-Bench` (arXiv 2608.14391) | Open; no licence tag, no README | 93.8 GB, 25,575 mp4 | All first-frame I2V, about 1,800 clips each: Wan 2.2 I2V A14B, Wan 2.2 Lightning, LTX 2.3, HY-OmniWeaving, HappyHorse 1.0, Runway Gen-4.5, Kling v3, Seedance 2.0, Hailuo 2.3 | Real anchor clips included (about 22 GB; 1,319 of 1,830 anchors as media), self-collected crisis and news footage | Yes | No licence stated; published as a benchmark with no training split; some real footage is agency or YouTube material |
| **VBench-I2V sampled videos** `Vchitect/VBench-I2V_sampled_video` | Open; no licence tag, no README | 425.7 GB, 80,035 mp4 | All I2V, 5,590 clips a folder: Wan 2.2 I2V A14B (5 GB and 100 GB variants), Wan 2.2 TI2V 5B (107 GB), HunyuanVideo-I2V (11.6 GB), LTX-2 (31 GB), Runway Gen-4 (32 GB), CogVideoX-5B (4 GB), DynamiCrafter (18 GB), VideoCrafter (4.5 GB), I2VGen-XL (19.5 GB), SVD-XT (0.8 GB) and others | None as video; the conditioning images are Pexels and Pixabay stock photos held on a separate Google Drive | Selected folders only | No licence stated; five near-duplicate clips per image, so split by image |
| **SynthForensics** `SynthForensics/SynthForensics` (arXiv 2602.04939) | Gated click-through; CC BY-NC 4.0; ships train/val/test lists | 291.7 GB; I2V raw 21.7 GB, I2V CRF 23 5.2 GB, conditioning frames 1.9 GB | 9,541 I2V clips: Wan 2.1, CogVideoX 5B, SkyReels-V2, MAGI-1, LTX 2.3, daVinci-MagiHuman, Helios | Paired with 1,363 FaceForensics++ / DFD videos, which are not in the download; the real conditioning frame is | Subsets, about 29 GB | Faces and people only; non-commercial; the gate needs the user's account; the four compression variants are the same clips |
| **VidGuard-R1 10k sample** `kyoungjunpark/VidGuard-R1-sampled-video-10k` | Open; no licence tag, no card | 13.5 GB, 18,549 mp4 | HunyuanVideo-I2V from the real first frame; CogVideoX-5B (mode not confirmed) | Real clips from InternVid and ActivityNet included | Yes | No licence stated; README and file counts disagree (5,000 or 10,000 generated); check InternVid and ActivityNet against the test sets' real pools |
| **TIP-I2V** `WenhaoWang/TIP-I2V` (arXiv 2411.04709) | Open; CC BY-NC 4.0 | 2,537 GB in tar archives; the evaluation videos are 23.3 GB | Pika, SVD, Open-Sora, I2VGen-XL, CogVideoX-5B | None; prompts are frames from scraped Pika videos | Evaluation part only | 2023 to 2024 generators; Pika watermark; low priority |

Minor: Rapidata's image-to-video preference sets (Apache-2.0 or
CC BY 4.0, a few GB, no real pairs; one is GIFs).

Rejected: AEGIS-Full (375 GB, reuses TIP-I2V), VidGuard's full 140k
(not released), CoCoVideo-26K (by signed licence, reals from
OpenVid-1M like DF26's), MVAD (card warns of copyright problems),
GenVidBench (old generators), VideoUFO and VidProM (text-to-video),
scraped Kling dumps (mode unlabelled), and the uncarded `34data/*`
dumps, some of which re-upload GenVideo and would leak a test set.

## Download plan for 336 GB, in order

1. RA-Bench `media/main`, about 87 GB: the only source with Kling v3,
   Gen-4.5, Seedance 2.0 and Hailuo image-to-video next to real anchors.
2. SynthForensics I2V raw, CRF 23 and frames, about 29 GB.
3. VBench-I2V selected folders, about 107 GB: Wan 2.2 A14B (small
   variant), HunyuanVideo-I2V, LTX-2, Gen-4, CogVideoX-5B,
   DynamiCrafter, VideoCrafter; plus the stock-image suite for real
   first frames.
4. VidGuard-R1 10k, 13.5 GB.
5. TIP-I2V evaluation videos, 23 GB, for older generators.

About 267 GB in all. Not covered by any public paired set found: Sora 2,
Veo 3.x, Luma, Pika 2.x and Wan 2.5 / 2.6 image-to-video.

## Two conflicts to settle before downloading

- **RA-Bench cannot be both.** [BLIND-SET-SCOUT.md](BLIND-SET-SCOUT.md)
  said RA-Bench had no download and would be the best blind test set if
  released. It is on Hugging Face (found in this second pass). It is
  the strongest candidate for either use, and using it for training
  spends the best general-scene blind set there is. One way through:
  split by source video before anything is read, and register the
  held-out anchors as the blind set.
- **DF26 shares generators, not clips,** with RA-Bench and VBench-I2V
  (Wan 2.2 A14B, LTX 2.3). Training on those generators makes a DF26
  read "seen generator, unseen clips" for them; say so in its protocol.

Licences: RA-Bench, VBench-I2V and VidGuard state none. Whether to
train research-only models on them is the user's call, as it was for
DF40.

## Sources

huggingface.co/datasets/liangshuo0111/RA-Bench, arxiv.org/abs/2608.14391;
huggingface.co/datasets/Vchitect/VBench-I2V_sampled_video,
github.com/Vchitect/VBench (vbench2_beta_i2v);
huggingface.co/datasets/SynthForensics/SynthForensics,
arxiv.org/abs/2602.04939;
huggingface.co/datasets/kyoungjunpark/VidGuard-R1-sampled-video-10k,
arxiv.org/abs/2510.02282; huggingface.co/datasets/WenhaoWang/TIP-I2V,
arxiv.org/abs/2411.04709; Rapidata image-to-video sets on Hugging Face.
