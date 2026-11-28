# Protocol: idle re-time of the JPEG-quality rule, and the causes of its ~2% gap (registered before the timed run)

## Why

[RESULT.md](RESULT.md)'s gate 6 ran with the GPU shared (RETRAIN-3). The
rule's build J was 1.9% slower than origin/main by the median, 4.301
against 4.223 ms per image, and slower within every one of five rounds, by
0.5–2.7%. Reading the 2,000 photos' JPEG headers, the only new work, takes
48 ms one after another, on a thread of its own.

The research session reports the GPU idle at 13:43 on 2026-11-28: no
`tintype score/batch/train`, no cargo or rustc, load 1.3.

## Binaries

All built with rustc 1.99.1.
- **B:** main before #62, bacc3dec (SHA-256 7966047e…).
- **J:** main with #62 merged, 3509325b (c0a72131…). This is the same binary
  as #62's merged branch head, 071866b0, whose sources are identical.
- **Builds of the same sources do not come out bit-identical here.** A
  rebuild of J's sources gave 4869f92a…, and a rebuild of B's gave
  f9520abc…. These rebuilds, J2 and B2, measure how much an unchanged
  build moves the time: code layout.
- **Jnr:** J's binary with the v0.5.0 models
  (`/Users/aaron/Code/veracity-scratch/wt-pr55/models`). Their spec has no
  `jpeg_rule`, so the header reads happen and no score is shifted.
- **Jnt:** J's sources with the header reads taken out. Quality is always
  null and nothing is shifted. Built locally (87fc400a…) and not committed:
  `scan.rs`'s quality thread is replaced by `vec![None; n]`.

B, B2, J, J2 and Jnt run with this branch's `models/`, whose spec has
`jpeg_rule` and which B and B2 ignore. Jnr runs with the v0.5.0 models.
The weights are byte-identical in both directories.

## Run

- **Data:** the TPB v1 speed sample (2,000 files) and warm-up (100), copied
  from `data/fresh10` to a fresh RAM disk of this session's own, with every
  SHA-256 checked. `/Volumes/SORAM` is not touched.
- **Script:** [speed_retime.py](speed_retime.py), seven rounds. In each, the
  six binaries run in an order rotated each round. Each runs the warm-up,
  then the timed 2,000, from process start to exit, with its own GPU cache
  directory.
- **Recorded before every timed run:** the 1-minute load, processes above
  20% CPU, and `pgrep -fl "tintype (score|batch|train)"`. A round in which
  another such process shows up is marked shared and kept, not rerun.
- Each binary's rows must equal its own first timed run's.
- **One timed run**, reported as it is. The RAM disk is detached at the end.

## Reported

- Every round, the median of each binary, and each median's ratio to B's.
- **The registered comparison, J against B**, under `../benchmark/v1/speed/PROTOCOL.md`'s rule:
  "faster" or "slower" only if each of one's rounds beats each of the
  other's, otherwise "not separated"; with the comparison within each round.
- **The account of the gap,** from the medians:
  - J against J2, and B against B2: an unchanged rebuild, i.e. layout;
  - J against Jnr: the shift itself, and the models directory;
  - Jnr against Jnt: the header reads;
  - Jnt against B: the rest of the code change, i.e. the output field and
    the rule's path, plus layout.

  These are read only where they exceed the rebuild variation.
