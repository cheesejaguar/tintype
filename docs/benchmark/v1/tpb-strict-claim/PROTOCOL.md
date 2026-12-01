# Protocol: a stricter operating point for the precision claim (t₂)

Registered 2026-11-29, before v0.6.0 scores the open split and before t₂
exists. **The blind read in this protocol waits for the user's yes.**

## Why

**The claim:** Tintype beats GPTTrace on both precision and recall, with
paired 95% intervals above zero. It has failed three blind reads, each
at `t*`, the cutoff matched on the open split to GPTTrace's false flags:

| Read | Precision, t* − GPTTrace | Recall |
|---|---|---|
| TPB v1 blind | +0.19 [−0.02, +0.41] | +15.49 |
| blind-2 | +0.12 [−0.004, +0.25] | +13.63 |
| blind-3 | −0.01 [−0.17, +0.15] | +18.03 |

**Why it keeps missing:**
- At matched false flags, extra recall barely moves precision.
- On blind-3, GPTTrace flags 125 of 17,979 real files. With those same
  125 false flags, Tintype's 21,600 true positives against GPTTrace's
  17,300 would put its precision only about 0.14 points higher. That is
  about one interval width.
- Any shift in the draw's mix moves `t*`'s false flags past
  GPTTrace's. On blind-3, CRN's game renders took them from 0.78% on
  the open split to 0.88%.

**The change:** a cutoff with half GPTTrace's open-split false flags.
Precision should then separate while recall stays far ahead.

**Disclosed:** the "half" was chosen after seeing blind-3's tie and its
per-set breakdown. Only the open split fits t₂, but the rule's form is
not independent of blind-3. Whoever reads the result should weigh that.

## Detector

Tintype v0.6.0, the release on main (3509325b; #64 leaves every row
unchanged).
- Built as `target-main`, with `wt-main-3509325b/models`.
- `batch --json`; its score already includes the JPEG rule.

## Fit (open split only)

1. **Score.** v0.6.0 scores TPB v1's open split once: the 24,961 batch-9
   files in `data/fresh10`, listed in
   `docs/results/batch9-gpttrace/scores.tsv.gz` of the v0.5.0 checkout
   (`wt-pr55`).
   - Output: `runs/strict-claim/v060-open.jsonl`, committed gzipped as
     `scores/v060-open.jsonl.gz`.
2. **Fit t₂.**
   - G = the open-split real files GPTTrace flags (σ(logit − 3.562) >
     0.5), as in `t.json` of tpb-operating-point: 90 of 11,486.
   - t₂ = the lowest cutoff with at most ⌊G/2⌋ = 45 real open-split files
     strictly above it, by `op_point.py`'s rule.
3. **Record.** `t2.json` holds t₂, the open-split counts, and v0.6.0's and
   GPTTrace's open-split precision, recall and real-flagged rate at
   their cutoffs.
   - t₂ is committed before any blind file is read at t₂.

[fit_read.py](fit_read.py) does steps 2–3 (`fit`) and the read below
(`read`).

## Read (blind-3's second read, only with the user's yes)

- **Scores:** blind-3's v0.6.0 and GPTTrace scores, already committed in
  [tpb-blind3/scores/](../tpb-blind3/scores/). Nothing is rescored.
- **Files dropped:** the 3 files GPTTrace could not score, as in the
  first read.
- **Metrics:** TPB's `metrics()` and `bootstrap()`, as in blind-3:
  - 2,000 draws, seed 20261125;
  - classes resampled separately;
  - paired between detectors.
- **Flagged when:** v0.6.0 score > t₂; GPTTrace σ(logit − 3.562) > 0.5.

**Bar:** v0.6.0 at t₂ minus GPTTrace has paired 95% intervals above zero
for **both** precision and recall, pooled over blind-3.

**Reported, no bar:**
- per-set real-flagged rate and recall for both;
- v0.6.0 at t₂ against v0.6.0 at 0.5 (what the stricter cutoff costs in
  recall);
- the same comparison with classic-crn left out, labelled post hoc.

**Score once, read once.** A failure before any metric is printed may be
fixed and rerun, and is disclosed. t₂ is not refitted on blind-3.

## Afterwards

**If the bar passes:**
- The README and website may say that, at a cutoff fitted on TPB's open
  split to half GPTTrace's false flags, Tintype v0.6.0 beats GPTTrace on
  both precision and recall on a fresh blind draw.
- The copy names the draw as blind-3's second read.
- That copy change is a merge to main and needs the user's yes.
- Shipping t₂ as a profile is a separate decision and a separate
  protocol.

**If it fails:** logged. No further cutoff is tried on blind-3.
