# Result: v0.6.0 at t₂ against GPTTrace on blind-3 (blind-3's second read)

Read once on 2026-11-30, with the user's yes, under
[PROTOCOL.md](PROTOCOL.md) (35c2df2b). t₂ = 0.989904 was fitted on TPB
v1's open split alone and committed before the read
([t2.json](t2.json), fb947eb2). Nothing was rescored: the read uses
blind-3's committed scores ([../tpb-blind3/scores/](../tpb-blind3/scores/)).
Output: [read.txt](read.txt) and [read.json](read.json).

## The bar: **pass**

**v0.6.0 at t₂ beats GPTTrace on both precision and recall**, with
paired 95% intervals above zero, pooled over blind-3: 41,699 files,
23,720 AI and 17,979 real. The 3 files GPTTrace could not score are
dropped, as in the first read.

| Detector | Precision | Recall | Real flagged | Recall at 1% FPR |
|---|---|---|---|---|
| **v0.6.0 at t₂ (0.989904)** | **99.59** | 82.02 | **0.44%** | 92.15 |
| v0.6.0 at its default (0.5) | 98.95 | **94.03** | 1.31% | 92.15 |
| GPTTrace (σ(logit − 3.562) > 0.5) | 99.28 | 73.12 | 0.70% | 77.69 |

| Comparison | Precision [95%] | Recall [95%] | Real flagged [95%] |
|---|---|---|---|
| **v0.6.0 at t₂ − GPTTrace** | **+0.31 [+0.16, +0.45]** | **+8.89 [+8.16, +9.61]** | −0.25 [−0.40, −0.10] |
| v0.6.0 at t₂ − v0.6.0 at 0.5 | +0.64 [+0.53, +0.74] | −12.02 [−12.42, −11.62] | −0.87 [−1.00, −0.73] |

**Without classic-crn** (post hoc, as registered): 38,099 files.
- v0.6.0 at t₂ − GPTTrace: precision +0.54 [+0.42, +0.68], recall
  +4.18 [+3.49, +4.93].
- It passes there too.

## What it costs, and what it doesn't say

- **t₂ is not the shipped default.**
  - At its default 0.5, v0.6.0 finds 12 points more and flags three
    times as many real files.
  - At the default, its precision on blind-3 is below GPTTrace's as a
    point estimate (98.95 against 99.28).
  - Shipping t₂ as a profile is a separate decision under its own
    protocol (PROTOCOL.md, "Afterwards").
- **This is blind-3's second read.** The "half GPTTrace's false flags"
  rule was chosen after blind-3's first read had tied, and after its
  per-set breakdown. Only the open split fits t₂, but the rule's form is
  not independent of blind-3. Fresh blind data would be stronger.
- **The pooled recall lead depends on the mix.**
  - Of the 17 sets with both classes, GPTTrace finds more on 7:
    aigibench-imagen3, -infinite-id, -instantid, -photomaker, -sd3 and
    -styleswim, and sofake-ood.
  - Tintype at t₂ finds more on 9, most of all CRN (86.89 against
    20.67), GLIDE (92.11 against 39.32) and StyleGAN3 (81.11 against
    31.67).
  - They tie on BLIP.
- **Precision depends on prevalence.** Blind-3 is 57% AI.
  - The real-flagged rates (0.44% against 0.70%) carry to other mixes;
    the precision figures don't.
- **Real files flagged, by set:** t₂ flags fewer than GPTTrace on 14 of
  the 17 sets. The exceptions:
  - CRN's squeezed GTA V renders: 2.56% against 0%;
  - GauGAN: 0.18% against 0%;
  - StyleGAN3: both 0%.

## Per set (v0.6.0 at t₂ | GPTTrace)

| Set | Files | Recall | Real flagged |
|---|---|---|---|
| aigibench-blip | 1,798 | 100.00 \| 100.00 | 0.11% \| 0.67% |
| aigibench-glide | 1,873 | 92.11 \| 39.32 | 0.21% \| 0.52% |
| aigibench-imagen3 | 1,089 | 67.11 \| 93.78 | 0.47% \| 0.63% |
| aigibench-infinite-id | 1,787 | 89.83 \| 99.33 | 0.11% \| 0.67% |
| aigibench-instantid | 1,757 | 84.14 \| 97.73 | 0.00% \| 0.69% |
| aigibench-ip-adapter | 1,745 | 69.56 \| 62.33 | 0.12% \| 0.83% |
| aigibench-photomaker | 1,764 | 51.39 \| 94.44 | 0.23% \| 0.81% |
| aigibench-r3gan | 1,743 | 92.78 \| 89.11 | 0.12% \| 0.83% |
| aigibench-sd3 | 1,053 | 95.53 \| 99.11 | 0.00% \| 0.66% |
| aigibench-stylegan-xl | 1,758 | 83.78 \| 79.00 | 0.23% \| 0.58% |
| aigibench-stylegan3 | 1,753 | 81.11 \| 31.67 | 0.00% \| 0.00% |
| aigibench-styleswim | 1,747 | 88.11 \| 94.44 | 0.00% \| 1.18% |
| classic-crn | 3,600 | 86.89 \| 20.67 | 2.56% \| 0.00% |
| classic-gaugan | 2,202 | 98.46 \| 92.82 | 0.18% \| 0.00% |
| classic-stylegan | 2,657 | 87.06 \| 80.06 | 0.35% \| 1.28% |
| classic-stylegan2 | 3,758 | 79.63 \| 79.23 | 0.08% \| 0.78% |
| sofake-ood | 7,365 | 65.08 \| 80.33 | 0.51% \| 1.25% |

aigibench-sdxl (450 files) and classic-imle (1,800) hold one class each,
so they count only in the pooled figures.

## Afterwards (as registered)

- **Public copy:** the README and website may now say that, at a cutoff
  fitted on TPB's open split to half GPTTrace's false flags, Tintype
  v0.6.0 beats GPTTrace on both precision and recall on blind-3's second
  read. That change goes to main by PR and needs the user's yes to
  merge.
- **No further cutoff** is tried on blind-3.
