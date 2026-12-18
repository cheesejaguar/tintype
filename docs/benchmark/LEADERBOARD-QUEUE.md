# Photo leaderboard queue

This backlog describes work for the ML platform. This update submits no jobs.
A dash on the website means a comparable figure is unavailable. It says
nothing about queue status. Check the scheduler and prior reports before
creating jobs. Use the IDs in [leaderboard.json](../../site/leaderboard.json).

## What to schedule

The plan has 20 detectors and six accuracy cohorts. As of 2026-12-17, 37 of
120 detector/cohort pairs have published results. The other 83 include two
protected pairs. Treat the four new sample sizes as planning targets.

| Cohort | Images | Missing pairs | Action |
| --- | ---: | ---: | --- |
| TPB v1 `open` | 24,961 | 1 | [First 18](v1/leaderboard-open/RESULT.md) and [Jura Trace](v1/jura-trace/RESULT.md) complete. Access to SimLBR’s DINOv3 backbone is approved. Its accuracy row requires a separate open comparison. |
| TPB v1 `blind` | 23,843 | 2 | [Done for 18](v1/leaderboard-blind/RESULT.md), once each. Any further scoring needs a new approval. |
| `modern` | 20,000 | 20 | Register 2025–26 generators and matched authentic controls. |
| `social` | 15,000 | 20 | Pair originals with resizes and recompressions for both classes. Record the pipeline and group copies by parent. |
| `camera` | 10,000 | 20 | Stratify authentic captures by iPhone and Android device and editing history. |
| `screenshots` | 5,000 | 20 | Verify provenance for screenshots, memes, illustrations and artwork. |

For authentic-only cohorts, report false-positive counts and rates. Leave
F1, recall, recall at 1% FPR and AUROC unavailable. For mixed cohorts, fix
the class balance before collection. Keep each cohort separate when
reporting results.

1. **First open runs.** Smaug, SPAI, Detectra v3 and SimLBR. Check access to
   the DINOv3 backbone separately. A blocked job need not delay the others.
2. **Reuse existing adapters.** BSF, ResNet-50, NPR, DFFreq and FreqNet.
   Match [the five AIGIBench Setting-II checkpoints](v1/speed/more-detectors/PROTOCOL.md).
   Recover the final partial batch for accuracy. Their [timed runs](v1/speed/more-detectors/RESULT.md)
   covered only 1,984 or 1,999 of the nominal 2,000 images.
3. **Complete the open table.** FatFormer, RINE, UniversalFakeDetect,
   CLIP-Based Synthetic Image Detection, DMImageDetection and RAIW Source
   Classify. For attribution models, fix the binary decision rule up front.
4. **New cohorts.** Establish manifests, labels and permissions first.
   Include Tintype, GPTTrace, Community Forensics and SwinV2 alongside the
   16 additions. Use one immutable manifest per cohort for all detectors.
5. **Resources.** Add the [SimLBR timing](v1/speed/simlbr/RESULT.md) to
   the original nine M6 rows. Complete the [nine detectors in two groups](v1/speed/leaderboard-nine/PROTOCOL.md)
   and [Jura Trace](v1/speed/jura-trace/PROTOCOL.md) using separate matched
   controls. Record loading, decoding, warm-up, batch size,
   backend, precision, OS, hardware, concurrent load, sample coverage, peak
   memory definition and weight bytes including required backbones. Keep each
   hardware series separate. The existing Apple M6 medians use Tintype v0.6.0.
   The open and blind tables use v0.6.0 too ([result](v1/leaderboard-blind/RESULT-TINTYPE.md)).
   Evaluate the iPhone build separately on device.

## Before any run

- Follow [AGENTS.md](../../AGENTS.md) and [preregistration](../PREREGISTRATION.md).
  Commit a versioned protocol **before** downloading, generating or scoring.
  Specify eligibility, sample sizes, overlap checks, transformations, metrics,
  failure handling and publication criteria. Obtain any required permissions
  for data access, paid compute, generation or restricted reads. Follow the
  [new generator playbook](../NEW_GENERATOR_PLAYBOOK.md) for new sources.
- Leave protected manifests, media and score files unopened and unlisted.
  A new registered read with the required approval must explicitly cover any
  additional blind evaluations. The [v2 draw A report](v2/read-a/RESULT.md)
  restricts public claims. Keep it and other cohorts out of v1 results.
  Never train or calibrate on evaluation data.
- Pin source revisions, checkpoint and dependency hashes, runtime, inference
  options, preprocessing, score direction, publisher cutoff and abstentions.
  Verify code, model, backbone and data licences independently. Test adapters
  on unrelated fixtures. Use the designated data drives for all media.
- Deduplicate jobs by protocol commit, manifest hash, detector ID, checkpoint,
  inference configuration and hardware profile. Record job IDs and blockers
  in the platform. Preserve the original logs if a job stops.

## Score once and publish reviewed results

Use the [TPB rules](README.md#metrics-fixed-for-every-version). Require one
finite score or declared error per file. Check for duplicate and missing
paths before aggregation. Map the shipped cutoff to 0.5 and flag strictly
above it. Preserve raw scores and the mapping. For a registered open run,
use [tpb.py](../../scripts/benchmark/tpb.py) with the platform's output paths.
The input is a path/score TSV or JSON Lines with `path` and `score`. TPB
counts a JSON error without a score as unflagged. Report that count.

```sh
python3 scripts/benchmark/tpb.py score docs/benchmark/v1/open.tsv.gz \
  --system "$DETECTOR_ID=$SCORE_FILE" --out "$REPORT_FILE"
```

Report TP, FP, TN, FN, precision, recall, FPR and recall at 1% FPR.
Include pooled and per-set results, coverage, failures and 95% intervals.
Derive positive-class F1 from counts as `2 TP / (2 TP + FP + FN)` and
compute AUROC from continuous scores with half credit for ties. Document
these extra calculations in the protocol. Leave undefined metrics empty.

Attach the protocol, run revision, artifact hashes and a reviewable aggregate
report. Keep raw media, private logs, credentials and per-file data off the
website. In [leaderboard.json](../../site/leaderboard.json), append each
approved cohort run with its source, observed class counts and detector
scores. Use percentages for `recallAt1` and 0–1 for `auroc`. Leave missing
metrics absent or null. Keep measured zeros. Only add compatible timings
to `speed.runs`. See [the site guide](../WEBSITE.md) and regenerate from
the repository root.

```sh
python3 scripts/leaderboard.py
python3 scripts/leaderboard.py --check
```

Review the generated diff, column units, denominators, sorting and dashes.
Open a PR with the evidence and site changes together. After deployment,
check the live row against its report.
