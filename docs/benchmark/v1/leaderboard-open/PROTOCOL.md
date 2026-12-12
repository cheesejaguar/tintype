# Protocol: 15 published detectors on TPB v1 `open`

Registered 2026-12-12, before any detector weight is downloaded and before any of these 15 detectors scores a TPB file.
The user asked for benchmark runs for the leaderboard's empty rows. This protocol covers the `open` split only
([queue guide](../../LEADERBOARD-QUEUE.md), items 1 to 3). The protected `blind` split gets a protocol of its own.

Read before this commit: each project's README and inference code (text), file listings with their published hashes, and
the AIGIBench code and checkpoints already used by the [speed run](../speed/more-detectors/PROTOCOL.md). No existing open
score was found for any of the 15, in Darkroom or in the repository's reports.

## Data

`docs/benchmark/v1/open.tsv.gz`: 24,961 files (13,475 generated, 11,486 real), 27 sets, 15.7 GB. They are copied from the
project's data volume to the GPU machine, and every file must match the manifest's SHA-256. Evaluation only: nothing is
trained, calibrated or tuned on them, and no setting below changes after a score is seen.

## Detectors

Each runs as its publisher ships it: own code, preprocessing, weights and cutoff. Scores go on TPB's scale, where 0.5 is
the publisher's cutoff and a file is flagged above it. For a probability p and cutoff t, the score is
sigmoid(logit(p) − logit(t)). For a logit with cutoff 0, it is sigmoid(logit).

| ID | Code and weights, pinned | Input and settings | Cutoff |
|---|---|---|---|
| `smaug` | abacusai/Smaug-AI-Image-Detector at c7c95951; `model.safetensors` c5ae3fac…, head b09918c3… | its `smaug_image_detect.py`: three 528 px crops, mean logit, bf16 | p > 0.5 |
| `spai` | mever-team/spai at 8ff7b3b6; `spai.pth` from the README's Google Drive link | `python -m spai infer`, `configs/spai.yaml`, original resolution | p > 0.5 |
| `detectra` | TensorFold/detectra-v1 at 2bbc3116; `model.onnx` 1414b9aa… | shorter edge to 440 (bilinear), centre crop 384, ImageNet normalisation | p > 0.65, the card's operating point |
| `simlbr` | MVRL/SimLBR at d92b9a5c, `aigc` head 0fc5cf6d… (the README's example) | 256 × 256, its DINOv3 statistics | p > 0.5 |
| `bsf` | HorizonTEL/AIGIBench 6c423c5b, code 70d5b75e; ce8ce061… | AIGIBench's test loader: centre crop 128, no resize | p > 0.5 |
| `resnet50` | same; e00d0388… | same: resize to 256 × 256, no crop | p > 0.5 |
| `npr` | same; c580a34c… | same: resize to 256 × 256, no crop | p > 0.5 |
| `dffreq` | same; 39ab7eeb… | same: centre crop 256, no resize | p > 0.5 |
| `freqnet` | same; ab2277a9… | same: resize to 256 × 256, no crop | p > 0.5 |
| `fatformer` | Michel-liu/FatFormer at febc24c3; checkpoint from the README's Google Drive link | its test transform: 256 × 256, centre crop 224; 3 ViT adapters, 8 context embeddings | softmax fake > 0.5 |
| `rine` | mever-team/rine at 9b7fd585; `ckpt/model_4class_trainable.pth` (the demo's model) | the demo's transform: centre crop 224 | p > 0.5 |
| `univfd` | WisconsinAIVision/UniversalFakeDetect at 030495ae; `fc_weights.pth` | `validate.py`: centre crop 224 | p > 0.5 |
| `clip` | grip-unina/ClipBased-SyntheticImageDetection at c76ef7f5; `clipdet_latent10k_plus` 1c9c9f48… | its `Clip224` transform | LLR > 0 |
| `dmimage` | grip-unina/DMimageDetection at 745ad9e1; `Grag2021_latent` from the README's Google Drive link | whole image, no resize, batch 1 | logit > 0 |
| `raiw` | wiltodelta/raiw-source-classify at 022f9e0c; `multi-provider-source-v11.npz` ff53f60e… | its package's `classify` on the file | its own `synthetic_detected` |

**Choices fixed here, where a project offers several:**
- `clip` is the paper's CLIP detector alone. The repository's default command also runs Corvi2023 and fuses the two, but
  Corvi2023 is the DMImageDetection network, which has its own row. The fusion is scored in the same pass and reported as
  a description only.
- `dmimage` is the network trained on latent diffusion, the paper's subject. The ProGAN one isn't scored.
- `raiw` attributes images to ten providers. Its binary answer is `synthetic_detected`, whatever the provider label,
  including `unknown`. Its score is `synthetic_probability`, mapped so that its threshold is 0.5. If a mapped score and
  `synthetic_detected` disagree, the decision follows `synthetic_detected`, and the count is reported.
- CLIP backbones are OpenAI's ViT-L/14 for `fatformer`, `rine` and `univfd`, and CommonPool ViT-L/14 for `clip`.

**Blocked from the start:** `simlbr` needs Meta's DINOv3 ViT-L/16 weights, which require accepting Meta's licence. Only
the user can do that. It is not run from an ungated mirror. The other detectors do not wait for it.

## Adapters

- The five AIGIBench loaders drop the last partial batch. Here the batches are complete, so all files are scored.
- The networks and transforms are the publishers' code. The adapters add the file list, batching, the score mapping and
  error handling. Where upstream code fails on current library versions, the fix is recorded and changes no arithmetic.
- Checkpoints load as safetensors, ONNX, or PyTorch with `weights_only=True` (allow-listing inert configuration classes
  only, after reading the pickle's opcodes). `rine`'s loader uses `exec` on parameter names; the adapter copies the same
  tensors by name instead. A checkpoint that needs full unpickling is blocked and reported.
- **Batch size and backend** change no setting above: CUDA on an RTX 5090, 32-bit unless the table says otherwise, and CPU
  for `raiw`.
- **Function check first,** on 100 images from the project's training stores (50 real, 50 generated, none in TPB), plus
  the publisher's own example where one exists. The check asks for finite scores, the right direction and repeatable
  results. It may fix a bug, never a setting.

## Failures

- Every file gets one finite score or one declared error. An error counts as not flagged, and as the lowest score in
  recall at 1% FPR and AUROC. Errors are reported per detector.
- If an image runs out of GPU memory, it is retried once on the CPU with the same weights in 32-bit. If that fails, it is
  an error.
- **Each detector is scored once.** A crashed run resumes from its saved rows. If an adapter bug is found after scoring,
  the old result is kept, disclosed, and replaced by one corrected run.

## Measures

Per detector, pooled over the split: TP, FP, TN, FN, precision, recall, real photos flagged, recall at 1% FPR
(`tpb.py score`, 2,000 bootstrap draws, seed 20261125), F1 = 2TP / (2TP + FP + FN), and AUROC with half credit for ties.
F1 and AUROC get intervals from the same draws. Per-set results go in the report. No speed is claimed.

**Check before reading:** the manifest and weight hashes match, every path appears exactly once, and the stored scores of
Tintype v0.4.0 and GPTTrace reproduce the published open rows through the same code.

## Publication

Every detector that completes is reported, whatever its result. The site change (`leaderboard.json` and the regenerated
page) is prepared as a commit. Publishing it needs the user's approval.

## Known limits, stated with the results

- **Home advantage.** The open split draws on AIGIBench, CNNDetection and So-Fake-OOD. `fatformer`, `rine` and `univfd`
  train on CNNDetection's ProGAN images, and their papers report on its test set, from which nine of the 27 sets come.
  The five AIGIBench checkpoints were trained by AIGIBench's authors on its Setting II, and 17 sets are its test archives.
  `smaug`, `detectra` and `raiw` use large recent mixes whose overlap with these files is unknown. File-level overlap is
  not checked for any of them.
- Tintype's own row is v0.4.0, and its researchers had read this split before its calibration.
- `open` says little about 2026 generators.
