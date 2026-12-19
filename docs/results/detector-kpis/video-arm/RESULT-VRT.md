# Result: blind read on Video Reality Test

Registered in `PROTOCOL-VRT.md` (ac6f1f5b, with rules added from the
release before any score was seen). Read script `vrt_read.py`
(d6b2bcf1) committed before the candidate's scores existed; run once;
output `vrt-read.txt`. Data and shipped scoring by the side session,
V-B6 and V-M11 scoring by the main session on the 5090. 1,628 clips:
148 real ASMR clips (100 hard, 48 easy) and 1,480 generated in 17
arms. No clip was undecodable for any system.

## Reading

**Shipped v0.4.0 flags none of the 148 real clips and finds 64.6% of
the generated ones (precision 100%).** It is strong on Wan 2.2,
HunyuanVideo and OpenSora-V2 and nearly blind to Sora 2
image-conditioned clips (4 of 194) and Veo 3.1-fast (5 of 100).

**The V11 candidate is not better.** It finds a little more (68.1%)
but flags 18 of 148 real clips (12.2%), 16 of them among the 48
"easy" real clips, so its balanced accuracy over the 17 arms is lower
(80.6 against 83.7). Its ranking is better where shipped is weakest
(Veo 3.1-fast AUROC 0.884 against 0.644; Sora 2 with watermark 0.834
against 0.689) and worse on the easy subset.

| | Shipped v0.4.0 | V11 candidate |
|---|---|---|
| Generated found, pooled (of 1,480) | 956 (64.6%) | 1,008 (68.1%) |
| Real flagged (of 148) | 0 | 18 (2 hard, 16 easy) |
| Precision, pooled | 100.0% | 98.2% |
| Pooled AUROC | 0.8720 | 0.8890 |
| Mean over 17 arms: AUROC / balanced accuracy | 0.9050 / 83.7 | 0.9263 / 80.6 |
| Hard, image-conditioned (7 arms): found / AUROC | 58.7% / 0.8488 | 61.6% / 0.8936 |
| Hard, text-only (5 arms): found / AUROC | 74.8% / 0.9718 | 75.4% / 0.9716 |
| Veo 3.1-fast: found / AUROC | 5.0% / 0.6435 | 33.0% / 0.8842 |
| Sora 2 image-conditioned, no watermark: found / AUROC | 0.0% / 0.4344 | 3.1% / 0.5744 |

Per-arm rows are in `vrt-read.txt`.

## What this does and does not show

- It is the first blind video figure for the shipped product: no
  false flag on 148 real clips of one kind, about two thirds of
  generated clips found, with two current closed generators (Sora 2,
  Veo 3.1-fast) almost entirely missed.
- It is not a state-of-the-art result. The set's published baselines
  are vision-language model accuracies at no matched false-positive
  rate; no detector was run beside Tintype here.
- The candidate's 16 false flags on the easy real clips were not
  investigated before writing this (the release's easy clips differ
  in size and encoding from the hard ones; cause unknown). It stays a
  research rule.

## Limits

ASMR close-ups only; 148 real clips; arms are not paired with their
source clip (pairing metadata missing or unreliable in the release);
most generated arms have no audio track while the real clips do, a
container-level difference none of the scored models reads. Generator
overlap with training: Wan 2.2 and HunyuanVideo families are in
ViF-CoT (different clips), and arm V's frame training includes a Veo 3
folder; Sora 2, OpenSora-V2 and StepVideo were not checked against
arm V's source lists. The set is not blind any more.

## Context only: the paper's published accuracies (added by the side session, 2026-11-24)

**Not a head-to-head.** These are from arXiv 2512.13281v4, Table 13
("Detection Accuracy for Video Understanding"), read from the HTML as
flattened cells. They are balanced accuracy-style figures on a 1:1
real-to-fake set per generator, for vision-language models asked to
judge a clip; they are at no fixed false-positive rate, the clip
counts behind each cell are not stated, and the table does not say
whether its Sora 2 column has the watermark. Tintype's figures above
are at its built-in decision over all clips of the release. The two
cannot be ranked against each other.

| Judge | Veo 3.1-fast | Sora 2 | Wan 2.2 A14B | Wan 2.2 5B | OpenSora-V2 | HunyuanVideo | StepVideo | Average |
|---|---|---|---|---|---|---|---|---|
| Human | 81.25 | 91.25 | 86.25 | 91.25 | 91.25 | 91.25 | 91.25 | 89.11 |
| Gemini-3-Pro-Preview | 77.89 | 89.90 | 57.67 | 73.87 | 65.83 | 80.90 | 87.94 | 76.27 |
| Gemini-2.5-Pro | 51.56 | 84.49 | 59.09 | 60.21 | 62.30 | 65.76 | 87.98 | 67.34 |
| GPT-5 | 54.55 | 95.43 | 55.26 | 57.50 | 56.78 | 56.50 | 93.97 | 67.14 |
| Qwen3-VL-8B | 57.79 | 87.69 | 55.56 | 56.28 | 51.50 | 54.50 | 83.84 | 63.88 |
| GPT-4o | 51.50 | 51.27 | 55.26 | 55.50 | 56.50 | 56.50 | 95.00 | 60.22 |
| Chance | 50 | 50 | 50 | 50 | 50 | 50 | 50 | 50 |

Other rows of the table (Qwen, GLM and smaller GPT and Gemini models)
fall between 54.87 and 63.61 on average. The paper says removing the
Sora 2 watermark costs the models about 30 points (for example 95.4 to
53.4), which fits what is seen here: both systems find almost none of
the Sora 2 image-conditioned clips without the watermark. Caveats on
the source: the fetch found small inconsistencies inside the paper (a
human average of 87.50 in its Table 2 against 89.11 here; clip totals
that do not reconcile), and bar-chart values could not be read.

What can be said beside these, loosely: on Wan 2.2, OpenSora-V2 and
HunyuanVideo, where the language models sit near chance, both Tintype
systems rank clips well (the per-arm AUROCs in `vrt-read.txt`); on
Veo 3.1-fast and Sora 2 without the watermark, shipped Tintype is as
blind as most of them.

## Generator overlap with arm V's training list (added by the side session)

`data\varm-train9.rel.tsv` on the 5090 lists frames by source folder:
genvideo100k (79,144), vifcot (44,583), genbuster (39,200), graftset
(38,352), vidguard (35,412), aigvd and aigvd2 to aigvd4 (65,530), veo3
(12,000), seedance2 (5,999), rapidata (5,968), kling (1,940), and real
or non-photographic sources (k400, ucf101, pexels, cartoons,
animation, gameplay). No folder is named for Sora 2, OpenSora-V2 or
StepVideo. That does not settle it: genvideo100k, genbuster, the aigvd
folders and rapidata each mix many generators, and the list does not
name the generator of a frame. Whether Sora 2, OpenSora-V2 or
StepVideo clips are inside those mixed sources is **unresolved**; it
needs each source's own generator metadata. Known from the list: the
Veo 3 family is in training (12,000 frames, different clips and
version), as stated above.

## Reference row: DeMamba (DaVODi checkpoint), read once (added by the side session, 2026-11-24)

Registered as an addendum to `PROTOCOL-VRT.md` (93533912) with its
read script `vrt_read_ref.py` committed before the model was run. The
main session ran it on the 5090 at the script's default decision
(`prob_fake > 0.5`); the side session read the predictions once;
output `vrt-read-demamba.txt`. All 1,628 clips have a prediction.
**Only this row is new**: the set was already read for both Tintype
systems above.

| At each system's own decision | Shipped Tintype v0.4.0 | DeMamba (DaVODi checkpoint) |
|---|---|---|
| Generated found, pooled (of 1,480) | 956 (64.6%) | 514 (34.7%) |
| Real flagged (of 148) | 0 | 32 (21.6%): 16 of 100 hard, 16 of 48 easy |
| Precision, pooled | 100.0% | 94.1% |
| Pooled AUROC | 0.8720 | 0.5787 |
| Mean over 17 arms: AUROC / balanced accuracy | 0.9050 / 83.7 | 0.6091 / 58.1 |
| Hard, image-conditioned (7 arms): found / AUROC | 58.7% / 0.8488 | 18.7% / 0.4964 |
| Hard, text-only (5 arms): found / AUROC | 74.8% / 0.9718 | 53.8% / 0.7549 |
| Veo 3.1-fast: found / AUROC | 5.0% / 0.6435 | 22.0% / 0.5555 |
| Sora 2 image-conditioned, no watermark: found / AUROC | 0.0% / 0.4344 | 20.6% / 0.5255 |

- On these clips shipped Tintype is ahead of this DeMamba checkpoint
  on every pooled figure: it finds nearly twice as many generated
  clips and flags no real clip where the checkpoint flags about one in
  five.
- The checkpoint finds more of the two arms Tintype misses (Veo
  3.1-fast 22% against 5%; Sora 2 without the watermark 21% against
  0%), but at a decision that flags 21.6% of real clips, and its AUROC
  there is near 0.5, so that is its general tendency to flag, not
  detection of those generators.
- It ranks image-conditioned clips at chance (mean AUROC 0.50) and
  HunyuanVideo image-to-video clips below it (0.28): it scores those
  as more real than the real clips.

What this is and is not:

- It is a head-to-head on one set between the shipped product and one
  published method's checkpoint, each at its own decision.
- It is not a comparison with the GenVideo paper's DeMamba-XCLIP-FT:
  this is the DaVODi project's checkpoint trained on GenVideo-100K,
  not shown to be those weights. On GenVideo itself, Tintype v0.3.0 is
  behind the published DeMamba-XCLIP-FT figure (PROTOCOL.md).
- It is not blind for Tintype (read earlier today); ASMR clips only;
  148 real clips; one checkpoint. Whether GenVideo-100K's generators
  include any of this set's is not known here.
- Speed was not measured in this run.
