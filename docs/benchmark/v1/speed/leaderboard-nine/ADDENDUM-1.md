# Addendum 1: adapter check, fixed settings, and two blocks

Recorded 2026-12-12, before any of the nine is timed.

## Adapter check

All nine pass on the 48 check photos: no errors and no changed verdict against their saved PC scores
([check.txt](check.txt)). The largest logit differences are 1.31 for SPAI, on a photo scoring about 24, then 0.27 for
FatFormer and 0.14 for RINE. The others are at most 0.12.

## Settings

| Detector | Device | Batch |
|---|---|---|
| Tintype v0.6.0 | Apple GPU, its own engine | its own |
| Detectra v3 | Apple GPU, through ONNX Runtime's CoreML provider | 1 (the published file's fixed size) |
| UniversalFakeDetect, RINE, FatFormer, CLIP-based | Apple GPU, through PyTorch | 32 |
| Smaug | Apple GPU, through PyTorch (its own Mac path) | 8 photos, 24 crops |
| SPAI, DMImageDetection | Apple GPU, through PyTorch | 1 (photos keep their own size) |
| RAIW Source Classify | **CPU**: its published package has no GPU path | 1, in 8 threads |

- The networks run in 32-bit, as published for this hardware. Eight threads decode images ahead of the network.
- **No hidden CPU fallback.** PyTorch's fallback is off, so an operation that Metal lacks would stop the run. ONNX Runtime
  places all of Detectra's network on CoreML, which compiles it at every start. That time is counted. DMImageDetection sums
  its tile averages on the CPU.
- Detectra also ran on the CPU in the check, and the GPU route is the faster one for 2,000 photos.
- Weights are read from the Mac's SSD, and each detector's warm-up pass reads them just before its timed pass. Photos are
  read from the RAM disk.
- Package versions: [env-main.txt](env-main.txt) and [env-spai.txt](env-spai.txt).

## Two blocks

From the untimed check, one round of everything would take nearly two hours, and three rounds about six. The run is
therefore split into two, and each block has its own Tintype passes and three rotated rounds:

- **fast:** Tintype, Detectra, UniversalFakeDetect, RINE, FatFormer, CLIP-based and RAIW, about 1 hour;
- **slow:** Tintype, Smaug, SPAI and DMImageDetection, about 4.5 to 5 hours.

The blocks may run at different times, each on an idle Mac. A detector is compared with Tintype only within its own block.
The report gives both blocks' Tintype medians.

Script: [speed_run.py](speed_run.py), through [mac_score.py](mac_score.py). Neither changes after this commit and before the
run.
