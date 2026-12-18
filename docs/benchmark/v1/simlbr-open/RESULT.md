# SimLBR AIGC on TPB v1 open

SimLBR flagged 10,946 of the 13,475 generated images and 907 of the 11,486 authentic photos. On this sample, 92.35% of the images it flagged were generated. It missed 2,529 generated images and left 10,579 authentic photos unflagged.

| Measure | Estimate | 95% interval |
| --- | ---: | ---: |
| Precision | 92.35% | 91.94% to 92.77% |
| Recall | 81.23% | 80.57% to 81.88% |
| False positive rate | 7.90% | 7.43% to 8.36% |
| F1 | 86.43% | 86.00% to 86.89% |
| Recall at 1% FPR | 60.28% | 58.54% to 62.83% |
| AUROC | 0.9257 | 0.9225 to 0.9290 |

## Limits

Precision depends on the mix of authentic and generated images. The 27 sets in this open split include older generators. SimLBR may have seen related training data, including ProGAN. Tintype researchers had access to the open sample before calibration. The intervals describe variation across files in these sets. Performance on new generators, edited photos and typical camera rolls remains uncertain.

## Method and coverage

We used the [SimLBR AIGC head](https://huggingface.co/MVRL/SimLBR) with [DINOv3 ViT-L/16](https://huggingface.co/facebook/dinov3-vitl16-pretrain-lvd1689m). The [protocol](PROTOCOL.md) fixes the weights and preprocessing. A sigmoid score strictly above 0.5 flags an image. Inference used float32 on an RTX 5090 in batches of 32. Two checks of 100 separate training images produced identical decisions. Four previously published controls reproduced before the aggregate read.

All 24,957 distinct file hashes paired with their extensions were checked against the open manifest. The four repeated entries retain their original weight. The detector answered 24,961 of 24,961 rows with 0 errors. The run used 0 CPU fallbacks on distinct inputs. The benchmark counts failures as unflagged with a score of zero.

Recall at 1% FPR uses a separate cutoff determined by authentic photos in this sample. AUROC gives tied scores half credit. Intervals use 2,000 within-class bootstrap draws with seed 20261125. [Aggregate and verification hashes](result.json)

## Counts by set

| Set | Generated | Real | TP | FP | FN | TN | Errors | Recall | Real flagged |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| aigibench-blip | 400 | 400 | 380 | 9 | 20 | 391 | 0 | 95.00% | 2.25% |
| aigibench-dalle-3 | 440 | 412 | 426 | 27 | 14 | 385 | 0 | 96.82% | 6.55% |
| aigibench-flux1-dev | 440 | 419 | 406 | 18 | 34 | 401 | 0 | 92.27% | 4.30% |
| aigibench-glide | 397 | 386 | 354 | 18 | 43 | 368 | 0 | 89.17% | 4.66% |
| aigibench-imagen3 | 450 | 411 | 259 | 15 | 191 | 396 | 0 | 57.56% | 3.65% |
| aigibench-infinite-id | 400 | 365 | 384 | 16 | 16 | 349 | 0 | 96.00% | 4.38% |
| aigibench-instantid | 400 | 372 | 393 | 18 | 7 | 354 | 0 | 98.25% | 4.84% |
| aigibench-ip-adapter | 400 | 368 | 169 | 16 | 231 | 352 | 0 | 42.25% | 4.35% |
| aigibench-midjourney | 199 | 152 | 166 | 3 | 33 | 149 | 0 | 83.42% | 1.97% |
| aigibench-photomaker | 400 | 369 | 55 | 14 | 345 | 355 | 0 | 13.75% | 3.79% |
| aigibench-progan | 450 | 447 | 449 | 6 | 1 | 441 | 0 | 99.78% | 1.34% |
| aigibench-r3gan | 400 | 365 | 356 | 16 | 44 | 349 | 0 | 89.00% | 4.38% |
| aigibench-sd3 | 450 | 420 | 439 | 17 | 11 | 403 | 0 | 97.56% | 4.05% |
| aigibench-sdxl | 450 | 0 | 450 | 0 | 0 | 0 | 0 | 100.00% | — |
| aigibench-stylegan-xl | 400 | 373 | 273 | 20 | 127 | 353 | 0 | 68.25% | 5.36% |
| aigibench-stylegan3 | 400 | 361 | 340 | 8 | 60 | 353 | 0 | 85.00% | 2.22% |
| aigibench-styleswim | 400 | 367 | 304 | 17 | 96 | 350 | 0 | 76.00% | 4.63% |
| classic-biggan | 540 | 540 | 532 | 32 | 8 | 508 | 0 | 98.52% | 5.93% |
| classic-crn | 600 | 600 | 598 | 17 | 2 | 583 | 0 | 99.67% | 2.83% |
| classic-cyclegan | 300 | 299 | 292 | 64 | 8 | 235 | 0 | 97.33% | 21.40% |
| classic-deepfake | 450 | 600 | 418 | 320 | 32 | 280 | 0 | 92.89% | 53.33% |
| classic-gaugan | 600 | 600 | 600 | 34 | 0 | 566 | 0 | 100.00% | 5.67% |
| classic-imle | 600 | 0 | 598 | 0 | 2 | 0 | 0 | 99.67% | — |
| classic-stargan | 540 | 540 | 458 | 41 | 82 | 499 | 0 | 84.81% | 7.59% |
| classic-stylegan | 600 | 564 | 441 | 10 | 159 | 554 | 0 | 73.50% | 1.77% |
| classic-stylegan2 | 828 | 730 | 599 | 16 | 229 | 714 | 0 | 72.34% | 2.19% |
| sofake-ood | 1,541 | 1,026 | 807 | 135 | 734 | 891 | 0 | 52.37% | 13.16% |
