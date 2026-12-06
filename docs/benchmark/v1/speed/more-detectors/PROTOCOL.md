# Protocol: Tintype main against eight published detectors, one matched run (registered before any timing)

## Why

The user asked for a wider speed comparison: Tintype against GPTTrace and
other published detectors, on the same speed sample, on the Mac.

- **The latest matched runs** (`../gpu-fed/` to `../serve-second-early/`)
  compared Tintype main with one published detector only: BSF.
- **The wider comparisons** are older, and they timed Tintype v0.4.0,
  before the speed changes of PRs #55 to #75:
  - [../RESULT.md](../RESULT.md) (2026-11-26): GPTTrace, Community
    Forensics and SwinV2;
  - the AIGIBench speed runs of the same day (branch
    `codex/detector-accuracy-latency`,
    `docs/results/detector-kpis/aigibench-full/DDA-SPEED-RESULT.md`): BSF,
    NPR, DFFreq, FreqNet, the ResNet-50 baseline, DDA and DGS-Net.

This run times today's Tintype and eight published detectors in one
matched run: the same files, machine, storage and rules.

## Detectors

| # | Detector | How it runs | Pinned by |
|---|---|---|---|
| 1 | **Tintype main** | `tintype batch --json <folder>`, shipped default (photo second opinion on), v0.6.0's models | main at 1962dc97, built for this run: binary SHA-256 3b5638f8…. Its `batch` code is v0.6.0's (ac38f1e4): later commits change only `serve`, the demo and photo contributions, and add the `getrandom` crate for them. Models as on main (`tintype.safetensors` 1187032f…, the same files as round 4's) |
| 2 | **GPTTrace flag-pec-v3** | the research build's native Metal port: `tintype batch --json --gpttrace <weights>`, the model card's two views | the build of `../PROTOCOL.md` and TPB v2 (binary SHA-256 dc1cd035…). Weights `nakas/gpttrace-img-flag-pec-v3` at e5e2423e, `model.safetensors`, SHA-256 a0adec67… (the pinned file), CC BY-SA 4.0 |
| 3 | **Community Forensics 384** | Tintype v0.4.0's validated Rust port: `tintype score --reference commfor`, 32-bit, batch 64 | the v0.4.0 build of `../PROTOCOL.md` (`release-040`, binary SHA-256 d5322de2…). Official weights `OwensLab/commfor-model-384` (b89f3627…) |
| 4 | **SwinV2 detector** | the same port: `tintype score --reference swinv2` | the same build. Weights `haywoodsloan/ai-image-detector-deploy` (3a4439d4…) |
| 5 | **BSF** | AIGIBench's released Setting-II checkpoint, with the repository's own test options, loader and network, through [../photo-chunk/bsf_timer.py](../photo-chunk/bsf_timer.py) unchanged | `HorizonTEL/AIGIBench` at 6c423c5b (CC BY-NC-SA 4.0, evaluation only), `BSF-main/checkpoint-best.pth`, SHA-256 ce8ce061…; code `detector_codes/` at 70d5b75e |
| 6 | **NPR** | as BSF | `NPR-DeepfakeDetection-main/model_epoch_best.pth`, c580a34c… |
| 7 | **DFFreq** | as BSF | `DFFreq-main/model_epoch_last.pth`, 39ab7eeb… |
| 8 | **FreqNet** | as BSF | `FreqNet-DeepfakeDetection-main/model_epoch_best.pth`, ab2277a9… |
| 9 | **ResNet-50 baseline (AIGIBench)** | as BSF | `Resnet50-main/model_epoch_best.pth`, e00d0388… |

- **AIGIBench's five:**
  - FP32 on the Apple GPU (MPS), batch 32, 8 forked loader workers.
  - AIGIBench's test settings (`no_resize` False, `no_crop` True).
  - `.cuda()` calls go to MPS.
  - PyTorch 2.15.0 and torchvision 0.29.2 in the RAM-disk venv
    `/Volumes/SPEEDRAM/bsf/env`, Python 3.12.16.
  - DFFreq's dependencies were installed into that venv for this run:
    `pytorch_wavelets` 1.3.0, PyWavelets 1.10.0, einops 0.8.2 and
    setuptools 80.9.0, as in the AIGIBench speed run.
- **Their loaders drop the last partial batch.** BSF, DFFreq and FreqNet
  score 1,984 of the 2,000 files; NPR and the ResNet-50 baseline score all
  2,000. Every time is still divided by 2,000, which favours those three
  slightly (0.8%).
- **The checkpoints and GPTTrace's weights were downloaded today** from
  Hugging Face at the pinned revisions, to RAM disks, and each matched its
  SHA-256 above. The data volume, where GPTTrace's weights usually sit, is
  offline.
- **Detectors 2 to 4 run through Tintype's engine,** not as released. Each
  is faster this way than its released pipeline (`docs/BENCHMARK.md`), so
  this favours them.

**Not in this run:**
- **DDA and DGS-Net.** Their weights, code and slim inference file are not
  on this Mac, and the data volume is offline. On 2026-11-26 they took 143
  and 72 ms per image, against 2.55 for Tintype v0.4.0. Their figures are
  cited in the result as that day's, not ranked.
- **AIGIBench's larger released models,** such as AIDE and the CLIP and
  ViT-L detectors: addendum 4 of the AIGIBench speed protocol found them no
  faster than DGS-Net.
- **The released Python pipelines** of GPTTrace (ONNX), Community
  Forensics and SwinV2: their ports above are faster.

## Files and machine

- **Files:** TPB v1's speed sample, the 2,000 open-split files with the
  smallest SHA-256 (1,092 generated, 908 real, 27 sets), and the next 100
  as a warm-up, on the RAM disk `/Volumes/TPBRAM`.
  - The reference scorers read them through manifests of absolute paths
    (`/Volumes/SPEEDCACHE/w/{sample,warm}.tsv`).
  - AIGIBench's loaders read them through `0_real/` and `1_fake/` symlinks
    (`/Volumes/SPEEDRAM/bsf/ifold_b`).
  - Both views were checked to list exactly the files of the folders that
    `batch` reads.
- **Machine:** the Apple M6, macOS 27.2. Each detector's GPU cache is a
  directory of its own on `/Volumes/SPEEDCACHE`.
- **Quiet:** the research, photo-precision and PE-Core sessions are asked
  before the timed run. Before every timed pass,
  [speed_run.py](speed_run.py) waits until:
  - no `cargo` or `rustc` runs;
  - no other `tintype` runs, meaning a process that is not stopped and
    uses at least 1% of a processor (idle servers do not count);
  - the GPU's utilisation is under 30%.

  It records the 1-minute load, the processes above 20% CPU and the GPU's
  utilisation with each pass.

## Measure

- **Time per image:** wall-clock seconds from process start to exit over
  the 2,000 files, divided by 2,000. Model loading and decoding are
  included.
- **Rounds:** each detector runs once on the warm-up, then once on the
  2,000 files. There are three rounds in rotated order: 1–9, 4–9 then 1–3,
  7–9 then 1–6.
- **Reported:** every pass, each detector's median of three, images per
  second, its ratio to Tintype's median, and what each pass scored.
- **Ranking,** Tintype against each other detector:
  - "Tintype faster" if each of its three rounds beats each of the other's
    three;
  - "the other faster" if each of the other's three beats each of
    Tintype's;
  - otherwise "not separated".
- **Wording:** only if Tintype is faster than all eight, it is the
  "fastest of the detectors timed on this sample and machine". Nothing
  broader.
- **One timed run,** reported as it is. If it stops on an error, the
  passes before the error are reported and the run starts again from
  round 1, with the stop disclosed.

## Before this registration (disclosed)

- **Function check:** [speed_run.py](speed_run.py) `check` ran each
  detector once on the warm-up, untimed, to confirm it runs and scores
  ([check.txt](check.txt)). Per-detector times were neither printed nor
  recorded. A first version of the script miscounted the reference
  scorers' rows (their output has no header). It was fixed before this
  commit, and `check.txt` gives the corrected counts.
- **Expectation, from the earlier runs and not from this one:**
  - Tintype main about 1.7 ms per image, from round 4's `batch` passes;
  - BSF about 2.5;
  - Community Forensics about 3.0;
  - the ResNet-50 baseline and NPR about 4.3;
  - DFFreq about 5.2;
  - SwinV2 about 13.5;
  - FreqNet about 29;
  - GPTTrace about 61.

  So I expect Tintype to be faster than all eight. BSF, the only one
  within a factor of two, is the comparison that could fail.

## Scope

- One machine, one sample. This says nothing about other hardware or
  other image sizes.
- Speed only. No accuracy is measured or claimed here.
- The data that must stay blind is not used.

Script: [speed_run.py](speed_run.py), run once.
