# Addendum 1: the user's approval of the rebuild, and how the runs go

Recorded 2026-12-12, after the open read and before any file of the split is rebuilt or scored. The split's manifest was
read earlier the same day, after this protocol was committed, to count files and estimate the download (15.1 GB).

## Approval

The first answer, quoted in the protocol, covered scoring. It didn't say that the files would have to be downloaded again.
So the user was asked on 2026-12-12, at about 09:45:

> Do you approve downloading the 23,843 protected blind-split photos again to the 5090 PC, so these 14 detectors can be
> scored on them once?

The user answered: "Approve downloading the blind split". Both answers reached this work through the session that
coordinates it. Together they cover one rebuild of TPB v1 `blind` on the 5090 PC and one scoring of each of the 14 detectors
that completed the open run. They cover no other protected set, no rescoring and no published detector. Darkroom's data
guard is overridden with those words for these jobs only. Publishing the blind rows needs its own approval.

## Settings

- **Download:** 9 MB/s at most, at any hour, which is stricter than the protocol. The client name sent to the sources is
  generic. The files go straight to the 5090 PC, and no detector starts until every file matches its SHA-256.
- **Detectors:** the 14 of the [open result](../leaderboard-open/RESULT.md), with the same weights and the same
  `lb_score.py`, unchanged since the open run's second addendum. Nothing changes because of the open results.
- **SPAI** has its second try for photos that don't fit in GPU memory from the start
  ([open addendum 2](../leaderboard-open/ADDENDUM-2.md)).
- **`simlbr`** isn't in this run: it has no open result.
- **Read:** [lb_read_blind.py](lb_read_blind.py), once, when all 14 are complete. It runs the open read's own code on this
  split, after the archived scores reproduce the four published blind rows. The blind minus open differences use
  independent bootstrap draws of the two splits.
