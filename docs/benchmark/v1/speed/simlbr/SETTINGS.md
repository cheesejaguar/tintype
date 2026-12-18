# SimLBR settings and adapter check

December 17, 2026, before timing. The [protocol](PROTOCOL.md) is
registered at e953ef22. Downloaded the listed model files through
the Hugging Face CLI at those revisions after authorization. All
four match their recorded digests. No model code was downloaded.

The [Mac adapter](score.py) uses PyTorch 2.14.1 with Metal on the
Apple M6. It uses the Hugging Face implementation of DINOv3 from
Transformers 5.27.1, float32, scaled dot-product attention, batch 32,
eight loader threads, Pillow 13.0.0 and torchvision 0.29.1. PyTorch's
CPU fallback for unavailable Metal operations is disabled. Image
decoding, resize and normalization run on CPU, followed by the network
and classifier on GPU. Load the weights from the external SSD at each
start and include this in the measured time. The control uses the
same released Tintype binary as the [other M6 blocks](../leaderboard-nine/ADDENDUM-1.md).

[Independent check](check.py) in 325f4a35, job 4535. The 48 inputs
from the earlier adapter study include 24 authentic and 24 generated
files, none in the warm-up or timed sample. Compared with a separate
float32 CPU implementation of the patch, rotary, attention, residual,
normalization and head operations. All 48 decisions agree. Median
absolute logit difference 0.00001383, maximum 0.00005198. This tests
implementation agreement on the same tensors. It does not independently
authenticate a conversion from an original Torch Hub checkpoint.

* Runner at a65ddffa. Score adapter SHA-256 `141dd0578acb9b0fd48ee1be612572ce7d91ce7bd4df36246f16abad2c801c75`.
* [MVRL classifier and transforms](https://github.com/mvrl/SimLBR/tree/main/simlbr) and [Meta's ViT-L/16 implementation](https://github.com/facebookresearch/dinov3/blob/main/dinov3/hub/backbones.py).
* All 415 backbone tensors and six classifier tensors load strictly.
  The only key adjustment adds the current library's encoder prefix.
  Rotary frequencies are generated from the configuration.
