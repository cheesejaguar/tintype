# One continuous photo score

Registered 2026-12-12, before any score outside the open split is read for this. Branch `exp/score-scale` (local). No network
is run and nothing is trained: every number comes from scores v0.6.0 already wrote. Merging needs the user's yes.

## The fault

A photo whose first calibrated logit z is inside the band (−4, 4) gets the final logit (4.3 z + c − 0.94) / 2, where c is the
second network's logit. Outside the band the final logit is z. So at z = 3.99 with c = 0 the score is 0.9997, and at z = 4.01
it is 0.982: a more confident photo scores lower. The default cutoff (logit 0) isn't affected. `--precise` (cutoff 0.9899, logit
4.585) misses every photo with z between 4 and 4.585, and any ranking measure suffers.

## The rule

Outside the band the final logit is **(4.3 z − 0.94) / 2**: the in-band formula with the second network read as neutral. The JPEG
rule's shift is added afterwards, as now. Constants come from the shipped spec; none is fitted.
- **Default verdicts can't change.** For |z| ≥ 4 the new logit has z's sign, and the JPEG shift (0.454) is too small to flip it.
- **`--precise` needs a new cutoff,** t₂′, by the old rule on the open split only: the lowest cutoff with at most 45 real files above it.

## Already seen

An exploratory look at the open split on 2026-12-12, with the JPEG shift handled approximately: AUROC 0.982 to 0.992, and recall at 45
real flags 83.1% to 85.3%. The open split therefore sets t₂′ and confirms nothing.

## Confirmation

**Blind-3's committed v0.6.0 scores** (`tpb-blind3/scores/v060.jsonl.gz`). That draw is spent and has been read twice, though never for
this rule, so this is a retrospective confirmation. Old `--precise` at t₂ against new `--precise` at t₂′, on the same files:
- **Primary:** recall, new minus old. Paired bootstrap, 2,000 draws, seed 20261212. It must be entirely above zero.
- **Guard:** real photos flagged, new minus old: the interval's upper end at most +0.10 points.
- **Also required:** no default verdict changes, on either split.
- **Reported:** AUROC, recall at 1% real flags, and recall at equal real flags.

A fresh confirmation could use v0.6.0's scores on TPB v1 `blind`, being made today for the leaderboard. That would be an extra
read of a protected split, so it needs the user's yes and an addendum before it is done.

## If it passes

Implement it in `PhotoSecondOpinion` and every caller (`scan`, `server`, `eval`, `main`), with t₂′ for `--precise`. Then check on the open split
that every default verdict is unchanged and every score equals this script's. The displayed score of a confident photo changes, so the release
notes must say so.

## Limits

- Blind-3 shares its 19 sets with the open split.
- In the files behind t₂′, c is unknown outside the band; "neutral" is a convention, not a measurement.
- The gain is in ranking and in `--precise`. The default finds exactly what it found before.
