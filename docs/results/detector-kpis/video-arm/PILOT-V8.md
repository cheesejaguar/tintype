# Pilot: a larger frame model on the ViF training set (exploratory, registered 2026-11-24)

## Why

Diagnostic on scores already read (not a result): at the best cutoff
anyone could pick after the fact, V-B6 alone reaches 87.67 mean
accuracy on ViF-Bench and the fused rule 85.72, both below the
published 91.02. So no choice of cutoff closes the gap; the ranking
has to improve. [PILOT-V7-RESULT.md](PILOT-V7-RESULT.md) ruled out
frame differences.

## Design

Same split and read as PILOT-V7 (held-out fifth of the ViF-CoT-4K
pairs, no ViF-Bench read). One arm, **L**: `vit_large_patch14_reg4_dinov2`
from its public pretrained weights, frames of the training four
fifths, `--size 224 --epochs 5 --batch 32 --lr 1e-5 --p-dist 0.3
--seed 1`. Compared with arm F of PILOT-V7 (ViT-B, 0.928 mean AUROC
on the three image-to-video generators).

Sign of worth: L at least 0.96 on that mean. Then a registered arm
would train L on all video training data plus ViF-CoT. Otherwise
frame models of this kind are set aside for this benchmark.

Limits as in PILOT-V7. A ViT-L costs about three times a ViT-B per
frame, so any gain comes with a speed cost that would be measured.
