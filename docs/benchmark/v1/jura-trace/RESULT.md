# Jura Trace 1.3.0 on TPB v1 open

Jura Trace flagged 13,031 of 13,475 generated images and 2,449 of 11,486 real photos.
On this mix, 84.18% of the photos it flagged were generated.
It missed 444 generated images and left 9,037 real photos unflagged.

| Measure | Estimate | 95% interval |
| --- | ---: | ---: |
| Precision | 84.18% | 83.73% to 84.66% |
| Recall | 96.71% | 96.40% to 97.00% |
| False positive rate | 21.32% | 20.55% to 22.04% |
| F1 | 90.01% | 89.71% to 90.32% |
| Recall at 1% FPR | 37.96% | 32.53% to 40.56% |
| AUROC | 0.9583 | 0.9559 to 0.9607 |

Precision depends on how many photos in the sample are generated. The open
split covers 27 sets. Training overlap for Jura Trace is unknown. Tintype’s
researchers saw these photos before calibration. These results do not estimate
performance on a new generator or a typical camera roll.

## Coverage and decisions

We verified the size and SHA-256 of every original. The 24,961 rows map to
24,957 distinct combinations of file hash and extension. Each repeated file
keeps its original place in the counts. The run used the signed Apple Silicon
[release](https://github.com/Jura-Labs/jura-trace/releases/tag/v1.3.0) on an
Apple M6 with local processing. We used the deep image check (B2 and GBM v4).
Only its synthetic verdict flags an image. The overall trust score measures
other properties too, so it plays no part in these results.

The check returned a usable decision on 24,950 of 24,961 rows.
The 11 errors affected 0 generated images and 11 real photos.
The benchmark treats them as unflagged and ranks them below every valid score.
Here the missing checks affect only the count of false alarms.

| Reason | Rows |
| --- | ---: |
| Degraded response | 9 |
| No complete ai check | 2 |

For ranking we mapped the model’s 0.66 cutoff to 0.5, keeping the returned
decision if a rounded value landed on the boundary. Recall at 1% FPR uses
a separate cutoff from real-photo scores on this sample. AUROC counts ties
as half. The intervals use 2,000 bootstrap samples drawn within each class
with seed 20261125. They capture variation across files in these sets.
They do not measure variation across new sources.

## Counts by set

| Set | Generated | Real | TP | FP | FN | TN | Errors | Recall | Real flagged |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| aigibench-blip | 400 | 400 | 400 | 54 | 0 | 346 | 0 | 100.00% | 13.50% |
| aigibench-dalle-3 | 440 | 412 | 440 | 37 | 0 | 375 | 0 | 100.00% | 8.98% |
| aigibench-flux1-dev | 440 | 419 | 437 | 39 | 3 | 380 | 0 | 99.32% | 9.31% |
| aigibench-glide | 397 | 386 | 388 | 41 | 9 | 345 | 0 | 97.73% | 10.62% |
| aigibench-imagen3 | 450 | 411 | 438 | 40 | 12 | 371 | 0 | 97.33% | 9.73% |
| aigibench-infinite-id | 400 | 365 | 399 | 29 | 1 | 336 | 0 | 99.75% | 7.95% |
| aigibench-instantid | 400 | 372 | 394 | 30 | 6 | 342 | 0 | 98.50% | 8.06% |
| aigibench-ip-adapter | 400 | 368 | 327 | 40 | 73 | 328 | 0 | 81.75% | 10.87% |
| aigibench-midjourney | 199 | 152 | 196 | 4 | 3 | 148 | 0 | 98.49% | 2.63% |
| aigibench-photomaker | 400 | 369 | 370 | 33 | 30 | 336 | 0 | 92.50% | 8.94% |
| aigibench-progan | 450 | 447 | 450 | 151 | 0 | 296 | 0 | 100.00% | 33.78% |
| aigibench-r3gan | 400 | 365 | 400 | 42 | 0 | 323 | 0 | 100.00% | 11.51% |
| aigibench-sd3 | 450 | 420 | 449 | 33 | 1 | 387 | 0 | 99.78% | 7.86% |
| aigibench-sdxl | 450 | 0 | 450 | 0 | 0 | 0 | 0 | 100.00% | — |
| aigibench-stylegan-xl | 400 | 373 | 400 | 38 | 0 | 335 | 0 | 100.00% | 10.19% |
| aigibench-stylegan3 | 400 | 361 | 396 | 62 | 4 | 299 | 0 | 99.00% | 17.17% |
| aigibench-styleswim | 400 | 367 | 400 | 33 | 0 | 334 | 1 | 100.00% | 8.99% |
| classic-biggan | 540 | 540 | 540 | 76 | 0 | 464 | 0 | 100.00% | 14.07% |
| classic-crn | 600 | 600 | 577 | 515 | 23 | 85 | 0 | 96.17% | 85.83% |
| classic-cyclegan | 300 | 299 | 299 | 167 | 1 | 132 | 0 | 99.67% | 55.85% |
| classic-deepfake | 450 | 600 | 435 | 494 | 15 | 106 | 0 | 96.67% | 82.33% |
| classic-gaugan | 600 | 600 | 600 | 78 | 0 | 522 | 0 | 100.00% | 13.00% |
| classic-imle | 600 | 0 | 598 | 0 | 2 | 0 | 0 | 99.67% | — |
| classic-stargan | 540 | 540 | 539 | 81 | 1 | 459 | 0 | 99.81% | 15.00% |
| classic-stylegan | 600 | 564 | 571 | 153 | 29 | 411 | 0 | 95.17% | 27.13% |
| classic-stylegan2 | 828 | 730 | 770 | 114 | 58 | 616 | 0 | 93.00% | 15.62% |
| sofake-ood | 1,541 | 1,026 | 1,368 | 65 | 173 | 961 | 10 | 88.77% | 6.34% |

A dash means the corresponding class is absent. Errors are already in the counts.

## Reproduction

The [protocol](PROTOCOL.md) pins the archive, model card, [manifest](../open.tsv.gz)
and decision. We registered it in `3d1fad58`, checked the bundled examples
and froze the [adapter](jura_open.py) in `8d12fd3b`. Revision `aa955f30`
separated degraded responses from digest or mode failures. Only files without
a saved decision or error were resumed. After 9,351 saved responses, the two
local workers were restarted to limit memory use. From `f0831a5a` each worker
processed at most 250 files per start and rechecked both examples every time.
The [reader](jura_read.py) at `50072e0f` reproduced four archived
controls on a MacBook Pro before the single aggregate read there.
The [full results](result.json) contain aggregate statistics only.
This run covers the open split. It includes no blind evaluation or matched batch timing.
