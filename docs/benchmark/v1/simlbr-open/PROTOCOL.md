# SimLBR on TPB v1 open

December 17, 2026, 23:28 Pacific. This finishes the one remaining
row of [the original registration](../leaderboard-open/PROTOCOL.md)
at 1ee63b8b. That study fixed the AIGC head and cutoff before any of
its downloads. The operator now has approved DINOv3 access. This
execution note precedes any SimLBR accuracy run, file transfer to
the GPU worker, or inspection of an accuracy result. The separate
Mac speed study has already downloaded the four files under its own
advance registration, checked numerical agreement on 48 open photos
and tested the warm-up loader. Reuse only those official weights.
No tuning from checks, timings, per-set outcomes or other detectors.

## Frozen implementation

* [MVRL SimLBR](https://huggingface.co/MVRL/SimLBR/tree/d92b9a5c34c39ed2ea05ce164f85716bf7fa82c9/aigc)
  AIGC at d92b9a5c. MIT head. State SHA-256
  `0fc5cf6d30cb324ef651bdea4461ddd567569a16a89fca038b8ec839d8f21494`.
  Configuration SHA-256
  `d96ffbe471b1934b331735c07182d4aa1b8f93b3d1f3d2a55d5b0e076c44cbba`.
* [Meta DINOv3 ViT-L/16 LVD-1689M](https://huggingface.co/facebook/dinov3-vitl16-pretrain-lvd1689m/tree/ea8dc2863c51be0a264bab82070e3e8836b02d51)
  at ea8dc286 under the DINOv3 licence. State SHA-256
  `dcb2e45127cccbf1601e5f42fef165eea275c8e5213197e8dcf3f48822718179`.
  Configuration SHA-256
  `135ecd23e34a70b6fbed8b083fdecb319b7e3a54e3d849258bbe4ddcf1783bb5`.
  No redistribution of either model or individual inputs or outputs.
* Follow the [upstream transform and prediction](https://github.com/mvrl/SimLBR).
  Pillow RGB, integer tensor, antialiased bilinear 256 × 256, scale to
  float32, means 0.430, 0.411, 0.296 and deviations 0.213, 0.156, 0.143.
  Final normalized class token, released head in evaluation mode and
  sigmoid. Flag strictly above 0.5. No other views or thresholds.
* Local, isolated PyTorch 2.14.1 with CUDA 13 on the RTX 5090,
  torchvision 0.29.1, Pillow 13.0.0, Transformers 5.27.1 and
  safetensors 0.8.0. Use the official Transformers distribution and
  strict loading, as in the earlier Mac check. No remote code.
  Use batch 32, four input threads, float32, disable TF32 and dropout.
  Use the existing 100-file [check](../leaderboard-open/check.tsv)
  twice before any open scoring. Its two classes number 50 each and
  its contents have no exact open overlap. Require all hashes, finite
  output, a higher mean on generated files, no verdict changes and
  maximum repeat logit difference below 0.0001. The upstream prediction
  example names placeholder files. No example download.

## Score and report once

Verify SHA-256 `8067550f8c19c7f9c2f584afb5d5b506c5cf7da5ab3848ac786b89d351959011`
for the original open manifest. Keep its exact order. Hash every
worker file before inference. The 24,957 stored inputs use digest
and extension as keys. Evaluate each key once and map back to all
24,961 paths, including the four repeated occurrences. Use only the
open split. No access to protected files, training, commercial API,
phone data, or private submissions.

Save atomic, hashed score blocks. Resume only verified blocks of the
same model, manifest, adapter and configuration. Stop on storage,
hardware, registry or verification errors. On an individual GPU
out-of-memory error follow the initial CPU retry rule in float32.
Record failures, count failed paths as unflagged, and score them
at zero for ranking, as in the existing reader. Never use the Mac
speed answers as accuracy scores or the accuracy run as a timing.

Before the single aggregate, require all input, weight and coverage
checks and reproduce the four historical rows with their original
control commit. Use the registered open reader and TPB bootstrap
(2,000 draws, seed 20261125), all 27 sets, the same F1, tie-aware
AUROC, precision, recall, false-positive counts and rate, and
recall at 1% false positives. Include intervals and errors. State
possible training overlap, including ProGAN, and the limits of the
older public sample. No inference to a protected or field cohort.
Keep the result separate from the speed work. Publishing this
accuracy row requires specific approval.
