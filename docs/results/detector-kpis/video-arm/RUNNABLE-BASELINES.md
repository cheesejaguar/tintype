# Which published video detectors can be run here from public code and weights

2026-11-25. Read-only web research by a scouting agent; nothing
downloaded, no weight file opened, nothing run. **[seen]** means the
agent read it on the page (repo README, model card, paper), through a
fetch summariser; **[inferred]** is deduction. I have not re-opened
the pages myself, so every figure here should be checked against its
source before it is quoted elsewhere.

Constraint: one RTX 5090 (32 GB), Windows, the ViF-Bench and RA-Bench
clips already on that machine.

| Detector | Public trained weights | Licence | Base model, memory | Table it heads | Runnable here |
|---|---|---|---|---|---|
| Skyra-RL / Skyra-SFT | Yes: Hugging Face `JoeLeelyf/Skyra-RL`, `/Skyra-SFT`, 16.6 GB each, ungated [seen] | CC BY 4.0 [seen] | Qwen2.5-VL-7B, about 17 GB [seen] | ViF-Bench; RA-Bench among the language-model detectors | Yes |
| CaDet | Yes: `Jack97/CaDet`, about 17 MB a seed [seen] | Code MIT; backbone under the DINOv3 licence (click-through) [seen] | DINOv3 ViT-L/16, about 3 GB | DF26 and AIGVDBench, self-reported | Yes; tested on Linux only |
| D3 | None needed, training-free [seen] | MIT [seen] | XCLIP-B/16 | GenVideo, in its own paper | Yes |
| GenD-PE | Yes: `yermandy/GenD_PE_L` [seen] | MIT [seen] | Perception Encoder L | DF26 paper's table | Yes, but a face-forgery model |
| Effort | Yes, Google Drive; trained on FF++, GenImage, Chameleon [seen] | CC BY-NC 4.0 [seen] | CLIP L/14 | None | Yes, weak published numbers |
| NSG-VD | Yes, in the repo; Pika and SEINE one-to-many [seen] | Apache-2.0 [seen] | Guided diffusion 256, 24 GB | None on ViF or RA | Yes, awkward |
| BusterX++ | Yes, gated; different base model from the papers' [seen] | BSD-3 repo, MIT card [seen] | Qwen3.5-4B | None | Yes after the gate; not the evaluated model [inferred] |
| TUE-Detector | Only a pre-RL checkpoint [seen] | Code MIT; weights none stated | Qwen2.5-VL-7B | ViF-Bench (96.90 accuracy) [seen] | Not the paper model |
| DeMamba (official) | **No** [seen] | Apache-2.0 | XCLIP + Mamba | | No |

## Notes

**Skyra** (`github.com/JoeLeelyf/Skyra`).
- ViF-Bench, paper Table 1 [seen]: RL 91.02 accuracy / 88.35 recall /
  90.27 F1; SFT 90.11 / 84.65 / 88.76.
- RA-Bench paper Table 4 [seen]: mean balanced accuracy 69.5 (RL),
  68.5 (SFT) with official timestamps, 54.9 / 54.4 with frame
  indices; the paper ties the gap to clips ending at exactly 5.00 s,
  a duration shortcut.
- Recipe [seen]: 16 uniform frames, short side 256; a vLLM server or
  `infer.py --local`. vLLM is impractical on Windows [inferred]; use
  the local path.
- **Weights may not match the paper** [seen]: open issue 4 (September
  2026, unanswered) reports 77.31 accuracy / 74.82 F1 (RL) and 75.63
  / 69.73 (SFT) from the public weights on the repo's 3,160 clips.

**DeMamba** (`github.com/chenhaoxing/DeMamba`). The README links
datasets only; issues 16 and 21 asking for weights are open; no
official checkpoint was found on Hugging Face or ModelScope [seen].
The DeMamba row in Skyra's ViF-Bench table (64.29 accuracy) used
weights the Skyra authors retrained and did not release [seen]. So
the published GenVideo DeMamba cannot be run; only third-party
retrains such as the DaVODi checkpoint already used in
[RESULT-VRT.md](RESULT-VRT.md).

**CaDet** (`github.com/showlab/vae-rhythm`). Trained on AIGVDBench
Open-Sora plus real clips and VAE round-trip pairs; 8 frames, centre
crop, 256x256; output is a z-score, not a probability [seen]. AUROC,
self-reported [seen]: DF26 78.5; AIGVDBench 93.9 open, 95.8 closed.
No published ViF-Bench or RA-Bench number [inferred].

**D3** (`github.com/Zig-HS/D3`). Up to 2 s at 8 fps, 224x224 [seen].
GenVideo 98.46 mAP / 97.72 AUC in its own paper; RA-Bench AUC 44.0
(open-source generators) and 35.1 (closed), below chance [seen].

**GenD-PE.** Best in the DF26 paper's table at 69.7 AUROC, mean of 32
frames, trained on FF++ [seen]; a face model, so for talking heads
only [inferred].

**Effort.** DF26 with the public FF++ checkpoint: 44.0 AUROC [seen];
the 70.4 in CaDet's table is a retrain without public weights
[inferred].

**BusterX++.** Published: ViF-Bench 56.90 accuracy / 21.94 F1;
RA-Bench fake recall 4.1 to 9.1% [seen].

**NSG-VD.** 49.65 accuracy / 98.66 recall on ViF-Bench in Skyra's
table, with retrained weights; wants 50 to 100 real reference videos
from the target domain [seen].

Not checked: weights for VidGuard-R1, VideoVeritas, Ivy-xDetector,
DeCoF, ReStraV; the checkpoint sources in RA-Bench's appendix.

## Recommendation: which two to run first

1. **Skyra-RL (then Skyra-SFT).** The only detector that heads both
   benchmarks and has matching public weights, a permissive licence
   and fits the 5090. Run RA-Bench both ways (timestamps and frame
   indices). Expect it may land near 77, not 91, on ViF-Bench per
   issue 4; report what comes out beside both figures.
2. **CaDet.** The strongest non-language-model detector with public
   weights, and small. It has no published row on either benchmark,
   so it is a new baseline, not a replication. Needs the DINOv3
   licence click-through, which is the user's to accept, and an
   untried Windows install.

Cheap third: **D3**, no weights to fetch, with a published RA-Bench
row to check a replication against.

Not runnable as published: official DeMamba (no weights); TUE-Detector
(final-stage weights not public); BusterX++, Effort and NSG-VD as they
appear in the benchmark tables (those rows used retrained or different
weights).
