# Scouting a blind confirmation set for video (image-to-video clips)

2026-11-24. Read-only web research, done for the video arm by the side
session; nothing was downloaded or scored. ViF-Bench has been read
twice and is no longer blind. Wanted: a public set, not ViF-CoT /
ViF-Bench / GenVideo / ComGenVid (nor DaVODi, AIGVDBench,
GenBuster-200K, the Rapidata sets), with image-to-video clips from
recent generators, authentic clips, and published detector figures.

How far to trust this file: the candidates were found and read by a
research agent through a summarising page fetcher (arXiv HTML, GitHub
READMEs, Hugging Face cards). I checked only what the Hugging Face API
shows for the hosted sets: that they exist, their gating, licence tag
and total size. **Every figure from a paper table below is "as
extracted" and must be re-read from the paper before it is quoted or
used as a bar.** No single set meets every requirement.

## Candidates

| Set | Access (API-checked where marked) | Size, clips | Image-to-video generators | Authentic clips | Published figures (as extracted) | Main drawback |
|---|---|---|---|---|---|---|
| **DF26** (arXiv 2609.07369; `DF26/DF26`) | Gated, automatic approval; evaluation-only licence: no training or tuning on it, no redistribution (API: gated auto, licence "other", 3.6 GB) | 2,691 clips: 271 real, 2,420 generated; 1280 x 720, about 5 s | Wan 2.2, HunyuanVideo 1.5, LTX 2.3 (each I2V and T2V); Kling 3.0, Veo 3.1, Wan 2.6, Grok Imagine (card says I2V, paper text says T2V: check `metadata/generators.csv`) | From OpenVid-1M, TalkingCelebs, MAVOS-DD; paired, the I2V clip starts from a real clip's frame | Zero-shot AUROC: CaDet 78.5, Effort 70.4, GenD-PE 69.7, TimeSformer 67.0, DeMamba 61.4 (DF26 paper and arXiv 2611.21114) | People speaking to camera only; 271 real clips; reals from OpenVid-1M may overlap training reals |
| **Video Reality Test / VideoASMR-Bench** (arXiv 2512.13281; `kolerk/Video_Reality_Test`) | Open, MIT (API: not gated, MIT, 4.3 GB) | Public release about 149 real and 1,300 generated; the paper's counts are larger and inconsistent | Wan 2.2, OpenSora-V2, HunyuanVideo, Sora 2, Veo 3.1-fast in I2V modes | YouTube ASMR clips; paired by first frame | Vision-language models only: Gemini-3-Pro about 70 to 76% accuracy; no classical detector AUROC found | ASMR close-ups only; small real set; no detector baselines |
| **RA-Bench** (arXiv 2608.14391) | No download found; release described as planned | 17,886 clips: 1,830 real, 16,056 generated | All I2V from the real first frame: Wan 2.2, LTX, Runway, Kling, Seedance 2.0, Hailuo and others | Crisis and news footage; strictly paired | Seven detectors at mean AUC 44 to 57%; TPR at 5% FPR 3 to 8% | Not obtainable yet; would be the best fit if released |
| **CCDF** (arXiv 2610.07939) | Request form, research use; real clips must be rebuilt from three other datasets | 1,840 clips: 460 real, 1,380 generated | Grok Imagine, Veo 3.1, Sora 2, from an AI-generated first frame | Surveillance footage; same scene, not same frame | Zero-shot AUC: WaveRep 0.882, Community Forensics 0.789; on a re-encoded copy the best is 0.718 | Surveillance only; manual approval; reals not included |
| **SynthForensics** (arXiv 2602.04939; `SynthForensics/SynthForensics`) | Gated click-through, CC BY-NC 4.0 (API: gated auto, 292 GB) | 20,445 generated clips in four compressions; reals are FF++ and DFD, obtained separately | Wan 2.1, CogVideoX 5B, SkyReels-V2, MAGI-1, LTX 2.3 and others | FaceForensics++ / DFD sources; paired | Zero-shot AUC: DFD-FCG 86.6, GenConViT 83.6; general video detectors 49 to 59 | People and faces only; far larger than the 30 GB free on the share; reals come separately |

Not eligible: the WasItAIGenerated Frontier 2026-10 benchmark fits on
paper (twelve recent generators, open) but this arm has already used
its clips (PROTOCOL-V5, the frame-size check), and its image-to-video
split is undocumented.

Rejected after reading: Magic Videos / 15Model-140K (text-to-video
only as described); AEGIS (older I2V generators); VidGuard-R1 140k (a
true first-frame I2V set with HunyuanVideo-I2V and CogVideoX-5B, but no
release link found; worth a second look); MVAD (test split still
uploading); GenBuster++ (same family as GenBuster-200K); FORGE (to be
released on acceptance); GenVidBench (old generators).

## Recommendation

1. **DF26** first. It is the only set obtainable today that has recent
   image-to-video clips with paired real clips in the download and
   published zero-shot AUROCs for general video detectors to stand
   beside. Its licence is evaluation-only, which is what a blind read
   needs. It fits in 3.6 GB. Before registering: accept the gate
   (the user's Hugging Face account, since approval is tied to a named
   researcher), resolve which commercial clips are I2V from the
   metadata, check the real clips against the training reals, and
   re-read the baseline table from the papers. Expect a narrow test:
   people speaking, 271 real clips.
2. **Video Reality Test** second, as a different domain with open
   access, knowing the only published comparison points are
   vision-language models.

If the RA-Bench authors release it, it replaces both.

## Sources

DF26: arxiv.org/html/2609.07369v1, huggingface.co/datasets/DF26/DF26
(and its LICENSE.md), arxiv.org/html/2611.21114v1. Video Reality Test:
arxiv.org/abs/2512.13281, github.com/video-reality-test/video-reality-test,
huggingface.co/datasets/kolerk/Video_Reality_Test. RA-Bench:
arxiv.org/abs/2608.14391. CCDF: arxiv.org/html/2610.07939v1.
SynthForensics: arxiv.org/html/2602.04939v2,
huggingface.co/datasets/SynthForensics/SynthForensics. Frontier:
github.com/wasitaigenerated/ai-video-detection-benchmark. Others:
arxiv.org 2604.04634, 2508.10771, 2510.02282, 2512.00336, 2507.14632,
2610.23906, 2501.11340.

## Correction (2026-11-24, later the same day)

RA-Bench does have a download: `liangshuo0111/RA-Bench` on Hugging
Face, open, 93.8 GB, 25,575 mp4 files, no licence tag and no README
(checked through the API). The row above saying no download was found
is wrong. That makes it the best fit for a blind confirmation set here:
general scenes, nine image-to-video generators from the real first
frame, real anchors included. See [I2V-TRAIN-SCOUT.md](I2V-TRAIN-SCOUT.md)
for the conflict with using it as training data.
