# Result: PROTOCOL-I2V-WAN. Both arms stop at gate 1, and the blind sets stay unread

Run 2026-12-05 under [PROTOCOL-I2V-WAN.md](PROTOCOL-I2V-WAN.md), with
amendments 1–5. Amendments 4 and 5 were committed before any training,
frame extraction or score of this run. The run's log is
[I2V-WAN-STATUS.md](I2V-WAN-STATUS.md). The gate-1 output is
[i2v-wan/retrain/gate1.txt](i2v-wan/retrain/gate1.txt), from
`arm_metrics.py`. It was read once.

## Reading

**Neither arm passes gate 1, so neither goes further.** V-S-I2V finds
187 of the 298 ComGenVid generated clips, against a guard of 212.
V-S-I2V-C misses both the Sora guard and the ComGenVid guard.

Under the protocol, the run stops there:
- The Wan blind set (264 clips) and the Pexels blind set (300 clips) were
  **not scored and not opened**. They stay blind for a future registered
  read.
- Gates 2–4 were not run, and no ViF-Bench, VRT or DF26 read was made.
- Nothing changes in the shipped detector.

## Gate 1 (amendment 4: no regression against the shipped weights, same arm rule)

All rows use the arm rule: one view, mean logit of 16 frames, and a
cutoff that exactly 4 of the 950 calibration authentic clips exceed.

| Guard | Needed | Shipped weights (check) | V-S-I2V | V-S-I2V-C |
|---|---|---|---|---|
| Cutoff | — | 2.8516 | 3.5875 | 5.0151 |
| 1. GenVideo average AP | at least 0.8860 | 0.8910 | **0.9038** pass | **0.9016** pass |
| 2. GenVideo authentic flagged | at most 157 of 10,000 | 56 | 30 pass | 8 pass |
| 3. GenVideo Sora found | at least 26 of 56 | 26 | 27 pass | 21 **fail** |
| 4. ComGenVid generated found | at least 212 of 298 | 212 | 187 **fail** | 141 **fail** |
| 4. ComGenVid authentic flagged | 0 of 296 | 0 | 0 pass | 0 pass |
| **Gate 1** | | | **fail** | **fail** |

**The shipped-weights column checks the pipeline.** It reproduces
RESULT.md's "Shipped weights, same rule" exactly: 0.8910, 56, 26 of 56,
212 of 298 and 0 of 296, at cutoff 2.8516.

**The bars as first registered** (0.9197, 157, 42, 267 and 0) are
reported as amendment 4 requires. Both arms fail bars 1, 3 and 4, and so
do the shipped weights.

## What the numbers show (descriptive; these sets have all been read before)

- **Ranking improved, decisions did not.** Both arms rank GenVideo
  better than the shipped weights: average AP 0.9038 and 0.9016 against
  0.8910. Sora AP is 0.518 and 0.503 against 0.444, and WildScrape AP is
  0.768 against 0.745. But each arm's cutoff, fixed by the 950
  calibration authentic clips, rose:
  - 2.85 to 3.59 for V-S-I2V;
  - 2.85 to 5.02 for V-S-I2V-C.

  At those cutoffs, recall on GenVideo and ComGenVid falls. For example,
  GenVideo average recall is 0.8270 and 0.7499 against 0.8311.
- **The calibration's top real clips set the cutoff.** The cutoff is the
  5th-highest of the 950 real calibration clips. Training on Pexels
  stock footage and Wan clips raised the scores of the few
  calibration real clips that already scored highest.
- **The codec arm raised its cutoff most.** Re-encoded copies of both
  classes made up 30% of draws, about 20 and 8 passes over each copy.
  That raised its calibration real scores most, so its recall at the
  cutoff fell most. Its GenVideo false flags fell to 8 of 10,000.
- **Training:** one epoch each on the 5090, at about 740 img/s (4,298
  steps) and 940 img/s (6,153 steps). Logs are in
  `A:\tintype-train\runs\i2v_vs.log` and `i2v_vsc.log`.

## Limits

- One seed, one epoch, one generator and one generic prompt, as
  registered.
- Gate 1 judges recall at a cutoff set on 950 clips. It does not judge
  ranking, which improved.

## What this leaves

- **The Wan blind set is unread:** 132 source photos, two seeds each,
  264 clips. So is the Pexels blind set: 300 clips from shards 40–43. A
  later arm can use them for a registered read.
- **A next protocol would have to address the cutoff, not the ranking.**
  For example: a larger or different calibration set, chosen and
  registered before any score, or the arm evaluated through the
  binary's own decision. This is a direction only; nothing was tried.
