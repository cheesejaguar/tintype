# SimLBR on the Apple M6

Registered December 17, 2026 before fetching any model. This is a
speed comparison only. It adds the detector pending backbone access
in the [nine-detector study](../leaderboard-nine/PROTOCOL.md).
No new accuracy, training, calibration or blind read.

## Model sources

Use only official releases with the operator's approved access. Preserve
their licences. No redistribution of weights, inputs or individual
predictions. Check byte lengths, SHA-256 of tensors and Git blob IDs
of configs. No remote model code. The only model files are as follows.

* [facebook/dinov3-vitl16-pretrain-lvd1689m](https://huggingface.co/facebook/dinov3-vitl16-pretrain-lvd1689m/tree/ea8dc2863c51be0a264bab82070e3e8836b02d51)
  * `config.json` (745 bytes) `ab2a8b183fd4fd5213e9898a7f499c7c857b1a86`
  * `model.safetensors` (1212559808 bytes) `dcb2e45127cccbf1601e5f42fef165eea275c8e5213197e8dcf3f48822718179`
* [MVRL/SimLBR](https://huggingface.co/MVRL/SimLBR/tree/d92b9a5c34c39ed2ea05ce164f85716bf7fa82c9)
  * `aigc/config.json` (142 bytes) `6ca2e340961ca64f5f50bb0e11082b43c497351c`
  * `aigc/model.safetensors` (2625988 bytes) `0fc5cf6d30cb324ef651bdea4461ddd567569a16a89fca038b8ec839d8f21494`

Follow [SimLBR](https://github.com/mvrl/SimLBR) and the previously
[registered variant](../../leaderboard-open/PROTOCOL.md). Use the
released AIGC head, frozen DINOv3 ViT-L/16 LVD-1689M, final normalized
CLS token and sigmoid above 0.5. Convert with Pillow to RGB then to
an image tensor. Use the original antialiased resize to 256 by 256 on
the integer tensor, scale to float32 and use channel means 0.430,
0.411, 0.296 and standard deviations 0.213, 0.156, 0.143. No augmentation.

## Verification before timing

The published code obtains DINOv3 through Torch Hub. This run uses
Meta's approved safetensors distribution on Hugging Face. Require
matching model structure and strict tensor loading. Before timing,
compare the complete Mac adapter with an independent full-precision
CPU reference using the published backbone math and AIGC head on the
same 48 off-sample open files used for adapter checks. Require all
48 results, no changed decisions, finite logits and maximum absolute
logit difference under 0.1. Disclose differences. Freeze adapter,
environment, placement and settings in a commit before timing.
Run a 100-file untimed smoke check. A failure blocks publication.

## Measurement

Follow the [original speed rules](../leaderboard-nine/PROTOCOL.md),
including [idle checks](../leaderboard-nine/ADDENDUM-2.md), exclusive
Mac GPU and CPU slots, the same 2,000 verified open photos and 100
warm-up paths on the same RAM disk, release Tintype binary 7871ad82
and three timed rounds. Order within rounds is Tintype then SimLBR,
SimLBR then Tintype, Tintype then SimLBR. Immediately before each pass
run that detector on the warm-up files. Use process launch through
exit including model load, decoding, transfer and output. Record
wall time divided by 2,000 even for a loader failure, coverage,
errors, peak memory, GPU use and load before each pass. Require
exact path coverage and stable decisions. Use the median of three
and its reciprocal in images per second. Compare only to the matched
control and call a win only when every pass beats every opposing pass.
Keep the original Tintype row. Note a control drift above 10 percent.
No faster-repeat selection. Disclose any failed passes and retain
completed measurements. An interrupted detector alone may restart
from round one after a documented fix.
