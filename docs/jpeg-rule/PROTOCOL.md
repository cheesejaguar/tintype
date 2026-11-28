# Protocol: the JPEG-quality rule in the Rust photo path, for v0.6.0 (registered before any gated or timed read)

## The decision being shipped

The rule passed blind-2's bar 3 at its joint clean cutoff. The record is in
the research repository:
- `docs/results/detector-kpis/tpb-blind2/RESULT.md` (bar 3, 90d0b7ba);
- `docs/results/detector-kpis/tpb-blind2/PROTOCOL.md`, amendment 2;
- `docs/generators/or26/diag/jpeg-rule-joint.md` (ca480f66), whose clean
  sets passed.

**The rule:** a photo file that is a JPEG of estimated quality ≤ 95 (bin J)
is flagged when its final score is above 0.388389. Every other photo (bin
N) keeps the 0.5 cutoff.

## How it is built

**The quality estimate** is `src/jpeg_quality.rs`, which reproduces the
record's `docs/generators/or26/diag/jpeg_quality.py`:
- It sums the 64 values of quantization table 0. A 16-bit table counts at
  its full values.
- It picks the IJG quality 1–100 whose scaled standard luminance table has
  the closest sum, the higher quality on a tie. The sums come from the
  script's own float arithmetic, which a unit test checks for all 100
  qualities.
- "A JPEG" and "table 0" are what Pillow 13's header parser makes of the
  file, since the script reads them through Pillow. A file Pillow would not
  open as `JPEG` has no quality: a bad marker or truncated segment, a frame
  that is not 8-bit or has a component count other than 1, 3 or 4, no
  frame at all, over 178,956,970 pixels, or a multi-picture (MPO) file.
- Only the header up to the first start of scan is read.

**The decision:**
- `models/tintype.json` gets `"jpeg_rule": {"max_quality": 95, "cutoff":
  0.388389}`. A spec without it applies no rule.
- In the default profile, a photo in bin J has its final calibrated logit
  `c` shifted by Δ = ln((1 − cutoff) / cutoff) ≈ 0.454102. Its score
  becomes sigmoid(c + Δ). The cutoff stays at 0.5, so score > 0.5 ⇔ old
  score > 0.388389, up to f32 rounding within about 1e-7 of the cutoff in
  `c`, which gate 3 checks on every file.
- The shift comes after the second-opinion band, on the final score only.
  Early exit, the views scored, and which photos the band routes to the
  second network are unchanged.
- The fields `logit` and `threshold_logit` keep describing the primary
  model, as they already do for second-opinion rows.
- The opt-in review band measures its margin on the shifted logit. The
  opt-in face check sees the shifted verdict.
- The `fast`, `strict` and `sensitive` profiles, and clips, are unchanged.

**The new output:** `"jpeg_quality": <1–100>` or `null` on every scored
photo row:
- `batch --json` and `detect --json` (from the file);
- `serve` (from the upload).

## Binaries and models

- **B:** origin/main 456d5ab0, built with rustc 1.99.1 (SHA-256
  a3e4d4ba…).
- **J:** this branch's head, which RESULT.md records with its hash.

Both run with `TINTYPE_MODEL_DIR` set to this branch's `models/`. Its
weights are byte-identical to the verified release weights. B's serde
ignores the new spec field, so B behaves exactly as released.

## Gates (all must hold; any failure is reported, and nothing is tuned to it)

1. **The estimate.** On every file, the Rust tool `jpeg_quality`
   (`src/bin/jpeg_quality.rs`) must equal `jpeg_quality.py tsv`, run with
   Pillow 13.0.0 from the research environment (used, not installed into),
   including which files have no quality:
   - the 24,961 batch-9 open files (`data/fresh10`, as listed in
     `docs/benchmark/v1/open.tsv.gz`), which include the speed sample;
   - Arena's 4,076 files (`/Volumes/veracity-data/data/arena/v050/original`
     and `jpeg-q4`).
2. **Bin N.** Each file whose J row has `jpeg_quality` null or above 95,
   and that both binaries scored, must be byte-identical to B's row once
   the `jpeg_quality` key is removed. The rows come from `batch --json` on
   the 24,961 files, staged through a RAM disk in chunks, and on the speed
   sample.
3. **Bin J.** For each file with `jpeg_quality` ≤ 95:
   - every field but `score`, `verdict` and `jpeg_quality` equals B's;
   - |logit(J score) − logit(B score) − Δ| ≤ 1e-5;
   - J's verdict is `ai-generated` exactly when B's score > 0.388389.

   Zero mismatches are allowed, over the 24,961 files and over the speed
   sample. `jpeg_quality` must equal gate 1's Python value for every row.
4. **Mixed folder and serve:**
   - The mixed folder of `docs/benchmark/v1/speed/photo-chunk/` (1,000
     photos and 300 clips): every clip row byte-identical to B's, and the
     photos as in gates 2 and 3.
   - `serve` on the speed sample, 16 photos to a request: each result
     agrees with J's own `batch` row on score, verdict, views and
     `jpeg_quality`, except files `serve`'s 50-megapixel limit refuses.
5. **Tests:** `cargo test --release` passes, with new unit tests for the
   estimate: quality ≥ 96, quality ≤ 95, PNG, a tie, and a 16-bit table.
6. **Speed:** interleaved A/B of B and J on the speed sample, five rounds,
   with `docs/benchmark/v1/speed/e2e-overlap/speed_ab.py`. The aim is
   within the noise. **The GPU is shared** with a training run until about
   09:45, so every timing is labelled shared-machine unless the research
   session says the GPU is idle.

**Reported in RESULT.md:**
- the bin counts;
- every verdict that changes, by path, with both scores;
- recall, precision and real flagged on batch 9 without OpenFake, B against
  J, as a check against the record's +0.06 recall points, not as a new
  read.

## Off limits

None of these is read: `data/dev8/confirm1[0-7]*`, `fresh11`, OpenSDI,
megalith, any `blind.frozen` file, and blind-2's files. `site/` and the
website figures are not touched.

## Amendment 1 (before gates 2 to 6 were read; gate 1 had been read and passed)

**Δ is 0.454089, not 0.454102 as written above.** ln(0.611611 / 0.388389)
= 0.4540890. The 0.454102 in the hand-over was a slip in its last digits,
and corresponds to a cutoff of 0.388386. The code computes Δ from the
cutoff with the formula, so nothing in the rule changes. Gate 3's tolerance
is checked against the formula.

**The release manifest changes.** `models/tintype.json` gains the
`jpeg_rule` entry, so its pinned size and SHA-256 change:
- in `src/integrity.rs` (`MODEL_FILES`, checked by `tintype verify-models`);
- in `docs/DATA.md`;
- to 3,516 bytes and SHA-256 d9eab690….

The weights files are unchanged. `tests/cli.rs` pins a photo row's JSON
keys, and now lists `jpeg_quality`.

## Amendment 2 (after gate 3 was first run on the speed sample)

**Gate 3's shift check, as registered, cannot be met by the scores
themselves.** On the speed sample, 22 of the 200 bin-J rows had
|logit(J score) − logit(B score) − Δ| above 1e-5. Every one had B's score
above 0.99 and the same verdict for both binaries.

Near 0 or 1, an f32 score cannot fix its own logit to 1e-5. At 0.99995 its
last bit is 6e-8, which moves the logit by about 1e-3. The code adds Δ to
the calibrated logit in f32, and the check reads that logit back from the
rounded score. The registered check is kept, counted and reported as it
stands.

**Added beside it:** |J score − sigmoid(logit(B score) + Δ)| ≤ 1e-6, in
probability space, which an f32 score resolves everywhere. It must hold on
every bin-J row. The verdict condition, J ai-generated ⇔ B score >
0.388389, is unchanged, with zero mismatches allowed.

The sample's first run is in `gate_sample-first.txt`. Nothing in the rule
or the code changes.
