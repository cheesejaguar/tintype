# JPEG orientation: proposed pre-production gate

Registered before any detector score or timing is collected for this
candidate. This is a proposed preprocessing change, not a release verdict.
No blind split, private contributions, or unapproved data may be opened,
listed or scored. No calibration, threshold, model, or benchmark change.

## Arms

- A: PR #99 head `3d426f8f0ce962aca68d9b71c387784d518169ec` (includes
  PR #100's local allocation-limit fix).
- B: the patch in this review branch on exactly that parent. Record the
  candidate's full SHA in the run log before scoring.
- Build both with `cargo build --release --locked --bin tintype` and record
  binary SHA-256, Rust version, OS, CPU, RAM and GPU. Use the same v0.6.0
  weight files and model specs, record all SHA-256 hashes, verify them
  against the releases, pin `TINTYPE_MODEL_DIR`, and keep the same engine,
  flags, concurrency and input bytes in both arms. Do not tune against
  outcomes. Repeat on macOS and Linux; use Windows CI for correctness.

## Correctness and synthetic score diagnostic

Run the full locked tests, including all 8 JPEG fixture permutations and
HTTP/server-vs-local decode parity. Run both ignored 200 MP tests separately
on a host with sufficient headroom, not on a 32-bit or small-memory runner:
```sh
cargo test --release --locked a_200_megapixel_photo_decodes -- --ignored --nocapture
cargo test --release --locked a_200_megapixel_rotated_jpeg_decodes -- --ignored --nocapture
```
At the allocation boundary, admit exactly the old decoded raster budget
and reject one byte below it. Verify the same 50 MP, dimension and aspect
ratio guards on server uploads. Keep HEIF tests unchanged.

The nine generated fixtures are benign and share identical compressed
samples. A should give identical pixel buffers and scores on all nine;
B should preserve the no-tag and orientation-1 buffers and scores, and
permute only the tagged 2–8 pixels. Run both binaries once with the same
CPU engine and score the nine on default, sensitive and precise profiles,
with default second-opinion settings, retaining JSONL. Also run the default
profile with `--no-photo-second-opinion` to isolate the primary model.
For example in a clean output directory, where A and B are absolute binary
paths and INPUT is the fixture directory (repeat with the stated flags):
```sh
"$A" batch --device cpu --json "$INPUT" > a.default.jsonl
"$B" batch --device cpu --json "$INPUT" > b.default.jsonl
```
Check every paired path, errors, raw logit, final score, verdict, threshold,
views, JPEG quality and second-opinion use. Report absolute and signed
changes per orientation; if some scores survive a transform unchanged that
does not prove rotation invariance. Synthetic fixtures are not an accuracy
sample. Do not label the procedural pattern as a real or AI photograph.

## Paired accuracy and comparability

Before opening/scoring images, create and commit a new separate manifest
of eligible **already approved, non-blind development data**. Prefer native
camera JPEGs and generated JPEGs with actual non-identity EXIF tags; use a
matched non-JPEG/no-tag/1 control. Record source/licence, SHA-256, label,
orientation, size, generator/camera family, quality bin, and original-group
ID. Exclude uncertain labels and duplicate bytes by the same rules in both
arms. Do not inspect or repurpose blind or permanently held-out data. If
there is not enough eligible native tagged data, report the limitation and
stop the accuracy gate; obtain an approved cohort before scoring.
Do not substitute re-encoded JPEGs or count metadata copies as independent
photos. Generated orientation-only copies may be a separate diagnostic.

Score the frozen manifest once per arm/profile, paired on identical bytes.
Archive all JSONL and errors, including failures; no silent exclusions.
Report counts and paired changes in errors, raw and calibrated scores
(median, p95 and max absolute delta), verdict crossings in both directions,
views and second-opinion frequency. Report false-positive rate and true-
positive rate/recall with paired 95% bootstrap intervals by class, tag,
source and size; resample original-group IDs, 10,000 draws with fixed seed
20261215. Report aggregate as well as native 2–8 stratum. Recompute
AUROC/TPR at fixed FPR only as descriptive metrics, not as a threshold fit.
Do not equate unchanged thresholds with unchanged calibration.

Proposed go/no-go criteria (review before enrolling the cohort):
- Exact same decoded bytes on no-tag/1 JPEG and other formats; identical
  JPEG quality; no new errors or output differences for unmodified rows
  on the same deterministic engine. All 8 permutations exact.
- No unaccounted-for score or verdict differences outside eligible 2–8
  JPEGs on matched engines. Confirm default/sensitive/precise and both
  local and HTTP scores, and a sample on GPU and CPU-int8.
- On sufficiently powered native tagged development strata, upper 95%
  paired CI for FPR increase <= +0.10 percentage points and lower CI for
  recall change >= -1.0 point (both overall and native 2–8 stratum at
  each shipped profile). Inconclusive intervals are not a pass. Freeze
  thresholds; report per-family regressions and review verdict flips.
- Existing archives remain tied to their original bytes, binary, models,
  thresholds and preprocessing. Do not overwrite score archives or compare
  a newly normalized arm with old baselines as if it were the same detector.
  PR #99's HEIC experiment excluded originals with EXIF rotation; its
  reported difference is a compression study, not the orientation gate.
  An updated public benchmark claim requires its own registered evaluation
  under the repository's blind-data policy, with new run provenance and
  common paired cases/versions; do not run or inspect that split here.

## Performance

With the same hardware, power mode and release binaries, pre-register a
separate synthetic timing set on the data share. Use identical compressed
raster across tag variants (no tag, 1, 2, 3, 4, 5, 6, 7, 8); generate at
12 MP, 48 MP, and for local-only 200 MP. Include non-JPEG controls. At each
size use distinct asymmetric content rather than only a flat field; record
file hashes, encoding and dimensions. Warm up once, then time 20 alternating
A/B runs per stratum (5 for local 200 MP), on one otherwise idle host with
the same available CPU count. Report median batch decode/preprocess time
per image (set TINTYPE_STATS=1 and retain decode_ms/views_ms; these are
summed thread times, not wall time), end-to-end batch time/images per second,
median and p95 API request latency both serial and at the server's permitted
concurrency, plus peak RSS/OS
memory high-water mark. Run the large-image tests separately, measure
their peak RSS and explicitly report allocation failures. Repeat on the
supported CPU and Apple GPU engines. Record actual view counts and second-
opinion invocations, since orientation can change the inference work.

Expected complexity: one metadata-header read per JPEG, no extra image
buffer for orientation 1/no tag, in-place mirror or 180-degree rotation,
and a second decoded-size buffer for quarter turns including transpose/
transverse. 50 MP RGB requires 150 MB per raster, and 200 MP needs 600 MB;
the latter temporarily needs approximately 1.2 GB just for two RGB rasters.
The 1 GiB local limit caps the decode buffer, not whole-process RSS. Do not
lower the PR #100 limit or raise the server upload guard to mask an issue.

Proposed performance gates (review on target hardware): unchanged cohorts
<= 2% median end-to-end slowdown, and tagged cohorts <= 10% median / <= 20%
p95 end-to-end slowdown vs A (report p95 on strata with at least 20 timings). No OOM, timeouts, new rejects, or excessive
RSS at the existing supported sizes and concurrency; explicitly compare
RSS to the deployment's existing process/container budget (leave at least
20% headroom). If quarter turns exceed the budget, optimize their memory
path before shipping, then register a new candidate. The 200 MP local case
must remain supported. Do not use throughput or synthetic score results
alone to infer accuracy.

## State

Static assessment only until the gate runs. A draft for review is not
approval to merge, publish, recalibrate or alter production benchmarks.
