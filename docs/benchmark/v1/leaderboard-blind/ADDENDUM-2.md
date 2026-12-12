# Addendum 2: Tintype v0.6.0 on `blind`, and v0.6.0 in both tables

Recorded 2026-12-12, before v0.6.0 scores any file of this split and before any speed run. No score of the 14 published
detectors on this split exists yet either.

## Approval

The user was asked on 2026-12-12, at about 10:10:

> Do you approve scoring v0.6.0 once on the blind split, then replacing v0.4.0 with v0.6.0 in both the open and blind
> tables on the public page?

The user answered: "Yes, score v0.6.0 on blind and replace both rows. Also, ensure we fill out the Speed benchmarks too."
The answer reached this work through the session that coordinates it. It covers one scoring of v0.6.0 on TPB v1 `blind` at
its default, and the swap of both rows. It amends the protocol's line that Tintype isn't rescored. It covers no other cutoff,
version or protected set. The speed runs have [their own protocol](../speed/leaderboard-nine/PROTOCOL.md).

## Detector

- **Tintype v0.6.0 as released:** the binary that passed the [release parity check](../speed/release-v0.6.0/RESULT.md),
  SHA-256 7871ad82…, with the release's `tintype.safetensors` 1187032f…, `tintype.json` d9eab690… and
  `commfor-384.safetensors` b89f3627….
- **Command:** `tintype batch --json`, with no options, so the shipped default with the second opinion. A file is flagged
  when `score` is above 0.5.
- **Machine:** an Apple M6, as for the published Tintype rows. Other jobs may share it, and no speed is claimed.

## Run

- The files are the ones rebuilt for the 14 detectors. They are copied to the Mac at 5 MB/s at most, and each is checked by
  SHA-256 as it arrives.
- **One scoring.** Every file gets one score or one declared error. An error counts as not flagged.
- **Measures:** the protocol's, through [lb_read_tintype.py](lb_read_tintype.py), which uses the same code as the 14
  detectors' read. It also reports v0.6.0 minus v0.4.0 on this split with paired intervals, as a description with no pass
  mark.
- **Read separately.** This read may come before the 14 detectors' read. The two don't affect each other.
- **The open row isn't scored again.** It comes from v0.6.0's committed open scores
  ([v060-open.jsonl.gz](../tpb-strict-claim/scores/v060-open.jsonl.gz)), through the same code.

## Said beside the result

- This is the second Tintype version scored on this split. v0.4.0 was read on it on 2026-11-26, so its result was known
  while v0.5.0 and v0.6.0 were developed. Nothing was trained, calibrated or tuned on the split's files or scores.
- v0.6.0 has also been read on other protected draws from the same sources (blind-3 and blind-4).

## The site

Both Tintype rows change in one commit, with every sentence that names the version. The v0.4.0 figures stay in
[docs/benchmark/README.md](../../README.md), labelled as the earlier release. The result is published whatever it shows.
