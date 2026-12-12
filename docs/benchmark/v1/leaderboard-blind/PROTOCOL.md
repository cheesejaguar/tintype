# Protocol: the same published detectors on TPB v1 `blind`

Registered 2026-12-12, before any file of the split is listed, rebuilt or scored for this purpose, and before any of these
detectors has an `open` result.

## Approval

The user was asked: "Do you approve scoring the 15 missing detectors once on the protected blind split (23,843 photos),
after their open-split runs succeed?" The user answered: "Yes" (2026-12-12, in the session that runs this work). The
approval covers TPB v1 `blind` (`docs/benchmark/v1/blind.tsv.gz`), these 15 detectors, and one scoring each. It doesn't
cover blind-3, blind-4, TPB v2 or any other protected set, or rescoring Tintype, GPTTrace, Community Forensics or SwinV2.
Publishing needs a separate approval.

## Rules

- **Order.** A detector goes to `blind` only after its `open` run is complete and has passed its coverage checks
  ([open protocol](../leaderboard-open/PROTOCOL.md)).
- **Nothing changes in between.** Code revision, weight hash, preprocessing, cutoff, score mapping and failure rules are
  the open protocol's. No setting changes because of an open result. If an adapter turns out to have a bug, it is fixed and
  the open run is settled first.
- **Blocked or failed on `open`:** the detector isn't scored here. Its blind row stays empty, with the reason.
- **One scoring per detector.** A stopped run resumes from its saved rows.
- **These are evaluation data only:** no training, calibration, cutoff fitting or model selection.

## Data

The files are no longer on disk. `scripts/benchmark/tpb.py rebuild` fetches them from their sources, and
`tpb.py verify` then checks every SHA-256. The download size is estimated from the manifest first. Downloads stay under
25 MB/s from 01:00 to 07:00 and 10 MB/s otherwise, and the files go to the project's data drives. A file that can't be
rebuilt with its recorded SHA-256 is reported. If any are missing, no detector is scored until the missing files are listed
in an addendum, and the same files are then left out for every detector, with the count stated beside the table.

## Measures and read

The open protocol's: TP, FP, TN, FN, precision, recall, real photos flagged, recall at 1% FPR, F1 and AUROC, with the same
2,000 bootstrap draws and seed, plus errors per detector. Before reading, the archived scores in `blind-scores.tsv.gz`
must reproduce the four published blind rows through the same code. All detectors that complete are read together, once.

The published blind rows omit AUROC. The four existing rows keep their dash there unless the user decides otherwise.

**Also reported:** each detector's blind minus open difference in precision, recall and real photos flagged, with unpaired
intervals (`tpb.py diff`). It's a description, with no pass mark.

## Known limits, stated with the results

- The split is blind for Tintype. It is not blind for these detectors: its 27 sets come from public datasets that some of
  them trained on or report on. The open protocol lists the overlaps that are known.
- Tintype's blind row is v0.4.0.

Per-file scores stay out of the website.
