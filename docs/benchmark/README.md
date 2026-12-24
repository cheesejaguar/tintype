# Tintype Photo Benchmark (TPB)

TPB is a fixed, versioned benchmark for detectors of generated photos. It
is built from public research sets. Each version is frozen as manifests
of every image, giving its source, label and SHA-256, plus one script
that rebuilds the images from their sources and scores any detector the
same way.

The current version is **v1**, frozen on 2026-11-25.

## Splits of v1

| Split | Files | Generated | Real | Sets | Blind for Tintype? |
|---|---|---|---|---|---|
| [`open`](v1/open.tsv.gz) | 24,961 | 13,475 | 11,486 | 27 | No: read in research before Tintype's shipped calibration was fitted |
| [`openfake`](v1/openfake.tsv.gz) | 6,990 | 3,520 | 3,470 | 1 | No; Tintype trains on other shards of the same collection |
| [`blind`](v1/blind.tsv.gz) | 23,843 | 13,244 | 10,599 | 27 | Yes: registered in [BLIND-PROTOCOL.md](v1/BLIND-PROTOCOL.md) before any file was listed, and scored once ([result](v1/BLIND-RESULT.md)) |

- **`open`** is the pool behind the website's table: Tintype's photo
  batch 9 without its OpenFake shard. Its 27 sets come from three
  sources:
  - 17 AIGIBench test archives;
  - 9 families of CNNDetection's classic test set;
  - 2 So-Fake-OOD shards.
- **`openfake`** is batch 9's OpenFake test shard. It is reported
  separately.
- **`blind`** holds files from the same sets that no earlier work had
  used. It is never used to train, calibrate or tune any Tintype model.

## Sources and licences

| Source | Revision | Licence on the dataset card | Images in the benchmark |
|---|---|---|---|
| [HorizonTEL/AIGIBench](https://huggingface.co/datasets/HorizonTEL/AIGIBench) | `e44ec40e` | CC BY-NC-SA 4.0 | 17 test archives |
| [sywang/CNNDetection](https://huggingface.co/datasets/sywang/CNNDetection) | `f287cf3c` | CC BY-NC-SA 4.0 | `CNN_synth_testset.zip`, 9 families |
| [saberzl/So-Fake-OOD](https://huggingface.co/datasets/saberzl/So-Fake-OOD) | `b4b34d16` | CC BY-NC 4.0 | 2 test shards per split |
| [ComplexDataLab/OpenFake](https://huggingface.co/datasets/ComplexDataLab/OpenFake) | `00b2f0ae` | CC BY-NC 4.0 | test shard 7 |

All four licences are non-commercial. The real photos in these sets come
from third parties: FFHQ, CelebA-HQ, Open Images, LSUN, ImageNet, COCO and
social-media posts. The dataset licences do not clear those rights. **This
repository therefore ships the recipe, not the images.** It provides
manifests with source, revision, archive member or parquet row and
SHA-256, and a script that fetches each file from its source and checks
it. Use of the images is governed by each source's terms.

## Rebuild

```sh
python3 scripts/benchmark/tpb.py rebuild docs/benchmark/v1/open.tsv.gz --root ~/tpb/v1/open
python3 scripts/benchmark/tpb.py verify  docs/benchmark/v1/open.tsv.gz --root ~/tpb/v1/open
```

- **Zip archives** are read with HTTP range requests, so only the listed
  members are downloaded.
- **Parquet shards** are downloaded whole (about 3 GB each), read row by
  row and deleted. This needs `pyarrow`.
- **Hashes.** Every file must match its SHA-256, or the rebuild reports
  it.

## Metrics (fixed for every version)

`tpb.py score` computes these for each detector, pooled and per set.

| Metric | Definition |
|---|---|
| Precision, recall, real-photo false-positive rate | At the detector's shipped cutoff. Scores are on a 0–1 scale where 0.5 is that cutoff, and a file is flagged when its score is above 0.5 |
| Recall at 1% false positives | Sort the real files' scores in descending order. The cutoff `t` is the score at index `floor(0.01 × real files)`, and a generated file counts when its score is above `t` |
| Time per image | Wall-clock seconds from start-up to the last verdict, divided by the number of files, with the hardware and other load stated |
| Intervals | Bootstrap with 2,000 draws and seed 20261125, real and generated files resampled separately, 95% percentile intervals. Paired between detectors on the same split; unpaired between splits (`tpb.py diff`) |

A detector's output for `score` is either:
- a TSV of `path<TAB>score`, or
- JSON lines with `path` and `score`, as `tintype batch --json` writes
  them.

Paths are matched to the manifest by their longest suffix.

## Versions

- **A version is never edited** once its manifests are committed. A
  correction, a new set or a new generator goes into the next version,
  with its own manifests and, where it has one, its own blind split.
- **v2** collects the blind sets of generators added through the
  [new generator playbook](../NEW_GENERATOR_PLAYBOOK.md), starting with
  Imagen 3.
  - Its sources were scoped in [v2/SCOPE.md](v2/SCOPE.md).
  - Its protocol, [v2/PROTOCOL.md](v2/PROTOCOL.md), and source list,
    [v2/ADDENDUM-1.md](v2/ADDENDUM-1.md), were registered on 2026-12-01.
  - Draw A is being built. Nothing has been scored.
- **v3** is being planned, for the kinds of image people actually check.
  - Its collection protocol, [v3/PROTOCOL.md](v3/PROTOCOL.md), was
    registered on 2026-12-23.
  - [v3/SOURCING.md](v3/SOURCING.md) shows where its images can come from,
    and how large it can honestly be.
  - Its pilot, [v3/PILOT.md](v3/PILOT.md), has not run
    ([status](v3/PILOT-RESULT.md)). Nothing has been collected or scored.
- **Blind splits** are scored only under a protocol committed before the
  read. They are never used for training, calibration or threshold
  fitting.

## Results

Each detector is at its own shipped cutoff. All runs used an Apple M6.

### v1 `open` (24,961 files)

| Detector | Precision | Recall | Real flagged | Recall at 1% FPR |
|---|---|---|---|---|
| Tintype v0.6.0 default | 98.95% | 93.37% | 1.16% | 92.33% |
| GPTTrace flag-pec-v3 | 99.11% | 74.09% | 0.78% | 76.51% |
| Community Forensics (384) | 95.24% | 84.12% | 4.94% | 70.93% |
| SwinV2 detector | 83.83% | 48.84% | 11.05% | 28.27% |

### Time per image (matched, idle hardware)

The speed sample is the 2,000 open-split files with the smallest SHA-256,
read from a RAM disk on an idle Apple M6. The figures are medians of three
rotated rounds, with model loading included. The protocol and all nine
detectors are in [v1/speed/more-detectors/](v1/speed/more-detectors/RESULT.md).

| Detector | ms per image | Images per second |
|---|---|---|
| Tintype v0.6.0 default | 1.67 | 600 |
| Community Forensics (384, Tintype's engine) | 2.93 | 342 |
| SwinV2 detector (Tintype's engine) | 13.04 | 77 |
| GPTTrace flag-pec-v3 (Tintype's runtime) | 61.21 | 16 |

### v1 `blind` (23,843 files)

| Detector | Precision | Recall | Real flagged | Recall at 1% FPR |
|---|---|---|---|---|
| Tintype v0.6.0 default | 98.96% | 93.05% | 1.22% | 92.52% |
| GPTTrace flag-pec-v3 | 99.21% | 74.93% | 0.75% | 78.41% |
| Community Forensics (384) | 95.25% | 84.03% | 5.24% | 69.96% |
| SwinV2 detector | 85.92% | 49.71% | 10.18% | 28.94% |

Tintype v0.6.0's blind figures are within 0.32 points of its open-split
figures, and every difference's interval includes zero. It is the second Tintype version
scored on this split, and nothing was tuned on it. Its result is in
[v1/leaderboard-blind/RESULT-TINTYPE.md](v1/leaderboard-blind/RESULT-TINTYPE.md), and the other
three detectors' in [v1/BLIND-RESULT.md](v1/BLIND-RESULT.md). Fourteen more
published detectors are in [v1/leaderboard-open/](v1/leaderboard-open/RESULT.md) and
[v1/leaderboard-blind/](v1/leaderboard-blind/RESULT.md).

Per-file scores: [v1/blind-scores.tsv.gz](v1/blind-scores.tsv.gz) for
the blind split, and
[../results/batch9-gpttrace/scores.tsv.gz](../results/batch9-gpttrace/scores.tsv.gz)
for the open split.

### Earlier release: Tintype v0.4.0

The first reads of both splits, and the first matched speed run, used
v0.4.0. They are kept here as they were published.

| Measured on | Precision | Recall | Real flagged | Recall at 1% FPR |
|---|---|---|---|---|
| v1 `open` | 98.95% | 93.31% | 1.16% | 92.29% |
| v1 `blind` ([result](v1/BLIND-RESULT.md)) | 98.98% | 93.01% | 1.20% | 92.49% |

In that [speed run](v1/speed/RESULT.md), v0.4.0 took 2.57 ms per image (389 per second),
Community Forensics 3.04, SwinV2 13.52 and GPTTrace 61.25.

### blind-3, a third draw (41,699 files scored by both)

A third draw from 19 of v1's sets, with no file in the open split or
an earlier blind draw: 23,720 generated and 17,979 real files scored by
both detectors ([build](v1/tpb-blind3/blind3-build.txt),
[manifest](v1/tpb-blind3/blind3.tsv.gz)). Its first read
([v1/tpb-blind3/RESULT.md](v1/tpb-blind3/RESULT.md)) left precision
level with GPTTrace at the cutoff matched to GPTTrace's open-split false
flags. Its second read used t₂ = 0.9899, fitted on the open split alone
to half GPTTrace's false flags
([PROTOCOL.md](v1/tpb-strict-claim/PROTOCOL.md)):

| Detector | Precision | Recall | Real flagged | Recall at 1% FPR |
|---|---|---|---|---|
| Tintype v0.6.0, scores above t₂ | 99.59% | 82.02% | 0.44% | 92.15% |
| Tintype v0.6.0 default (0.5) | 98.95% | 94.03% | 1.31% | 92.15% |
| GPTTrace flag-pec-v3 | 99.28% | 73.12% | 0.70% | 77.69% |

At t₂, Tintype − GPTTrace is +0.31 [+0.16, +0.45] points of precision
and +8.89 [+8.16, +9.61] of recall (paired 95% intervals, 2,000
bootstrap draws), so both are above zero. The rule's form was chosen
after the first read had tied, and GPTTrace finds more on 7 of the 17
sets with both classes. Per-set results and caveats are in
[v1/tpb-strict-claim/RESULT.md](v1/tpb-strict-claim/RESULT.md).

These are 0.6.0's figures. Since then every photo is scored on one scale and
`--precise` uses 0.9962 ([result](../research/score-scale/RESULT.md)).

### blind-4, the last draw (11,568 files scored by both)

v1's last unused files, drawn by blind-3's rules with blind-3 also
excluded, and read once with t₂ fixed beforehand
([PROTOCOL.md](v1/tpb-blind4/PROTOCOL.md),
[build](v1/tpb-blind4/blind4-build.txt),
[manifest](v1/tpb-blind4/blind4.tsv.gz)). Only three sets had enough
left: classic-crn, classic-imle and So-Fake-OOD (7,201 generated, 4,367
real).

| Detector | Precision | Recall | Real flagged |
|---|---|---|---|
| Tintype `--precise` (above t₂) | 99.45% | 72.71% | 0.66% |
| Tintype default (0.5) | 98.55% | 88.70% | 2.15% |
| GPTTrace flag-pec-v3 | 98.97% | 66.95% | 1.14% |

`--precise` − GPTTrace is +0.48 [+0.14, +0.81] points of precision and
+5.76 [+4.28, +7.28] of recall, both above zero. Without classic-crn,
GPTTrace's recall is higher (−3.84 for `--precise`), and on So-Fake-OOD
it finds 80.9% against 65.3% while flagging 1.48% of real photos against
0.38%. The default beats GPTTrace on both without classic-crn (+0.41
precision, +13.11 recall). Per-set results are in
[v1/tpb-blind4/RESULT.md](v1/tpb-blind4/RESULT.md). v1 has no unused
files left.
