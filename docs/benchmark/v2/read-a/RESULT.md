# Result: TPB v2 draw A (scored and read once, 2026-12-02)

Scored and read once with the user's yes, under
[PROTOCOL.md](../PROTOCOL.md), [Addendum 1](../ADDENDUM-1.md) and
[Addendum 2](../ADDENDUM-2.md). Draw A's manifests and build report were on
main (#73, 1eb966c7) before any file was scored. Draw A is now spent.

- **Output:** [read-a.txt](read-a.txt) (every table) and
  [read-a.json](read-a.json) (every figure, interval and check).
- **Scores:** [scores/](scores/), every detector in both conditions,
  gzipped, with each run's stderr, [provenance.txt](scores/provenance.txt),
  [seconds.txt](scores/seconds.txt) and the run logs.
- **Scripts:** [score_tpb_v2.sh](../../../../scripts/benchmark/score_tpb_v2.sh)
  and [read_tpb_v2.py](../../../../scripts/benchmark/read_tpb_v2.py),
  committed before scoring (f4d09100), with one fix during scoring
  (ffc1dc81, see Disclosures).

## The read supports: **v0.6.0 stays**

Under the registered table, any failure among CP, CD or CR means v0.6.0
stays. CP and CD failed. v0.6.0's bars P and D are reported as drafted, and
both failed.

| Bar | Verdict | Why |
|---|---|---|
| **P** (`precise` − GPTTrace) | **fail** | Precision is ahead, but recall is 21 points behind |
| **D** (`default` − GPTTrace) | **fail** | Behind on both precision and recall |
| **CP** (`c-precise` − GPTTrace) | **fail** | Precision is ahead, but recall is 21 points behind |
| **CD** (`c-default` − GPTTrace) | **fail** | Precision interval includes zero; recall is 10 points behind |
| **Gate CR** (C against v0.6.0) | **pass** | Both precise intervals include zero. Default precision rose. |

**No v2 bar passed, so public copy may cite none of them.** The read decides
only which spec it supports. Shipping and merging still need the user's yes.

## The bar condition: pooled, format-controlled

All 46 sets were format-flagged, so every set enters as its
format-controlled copy (JPEG q90, same size, both classes).
- **Files:** 25,742 read: 11,250 AI and 14,492 real.
- **Dropped:** 2 real files (see below).

| Detector | Precision [95%] | Recall [95%] | Real flagged | Recall at 1% FPR |
|---|---|---|---|---|
| Tintype `--precise` (t₂) | 98.89 [98.61, 99.13] | 53.61 [52.75, 54.55] | 0.47% | n/a |
| Tintype default (0.5) | 97.87 [97.54, 98.18] | 68.11 [67.27, 68.99] | 1.15% | 65.97 |
| C `--precise` (t_C) | **99.00** [98.75, 99.22] | 53.59 [52.70, 54.55] | **0.42%** | n/a |
| C default (0.5) | 98.55 [98.27, 98.81] | 64.72 [63.83, 65.61] | 0.74% | 67.88 |
| GPTTrace | 98.44 [98.18, 98.70] | **74.81** [73.99, 75.59] | 0.92% | **75.59** |
| commfor | 92.25 [91.42, 93.06] | 33.12 [32.26, 33.99] | 2.16% | 23.47 |
| swinv2 | 85.16 [84.46, 85.89] | 59.65 [58.75, 60.52] | 8.07% | 40.61 |

| Comparison (paired 95%) | Precision | Recall | Real flagged |
|---|---|---|---|
| **P:** `precise` − GPTTrace | +0.44 [+0.18, +0.71] | **−21.20 [−22.00, −20.32]** | −0.45 [−0.59, −0.31] |
| **D:** `default` − GPTTrace | **−0.58 [−0.89, −0.26]** | **−6.70 [−7.43, −5.90]** | +0.23 [+0.06, +0.41] |
| **CP:** `c-precise` − GPTTrace | +0.55 [+0.28, +0.83] | **−21.22 [−22.02, −20.31]** | −0.50 [−0.65, −0.36] |
| **CD:** `c-default` − GPTTrace | +0.11 [−0.17, +0.39] | **−10.09 [−10.84, −9.30]** | −0.18 [−0.34, −0.02] |
| **CR:** `c-precise` − `precise` | +0.11 [−0.09, +0.31] | −0.02 [−0.60, +0.56] | −0.05 [−0.13, +0.03] |
| **CR:** `c-default` − `default` | **+0.68 [+0.47, +0.91]** | −3.39 [−3.83, −2.94] (not gated) | −0.41 [−0.54, −0.30] |

**What the bars show:**
- **GPTTrace finds far more AI images once format is controlled.** Its
  recall beats every Tintype rule by 7–21 points.
- **Tintype `--precise` keeps a small precision lead** (+0.44) and flags
  half as many real photos. The recall gap is too large for the bar.
- **C did what it was built for:** at the default it is more precise than
  v0.6.0 (+0.68) and flags 0.41 points fewer real photos, for 3.4 points
  of recall. At `--precise`, the data are compatible with a loss of up
  to 0.09 points of precision and 0.60 points of recall at the lower
  ends of the respective paired 95% intervals. Gate CR passes because
  both upper ends reach zero or higher and default precision improved.
  Establishing noninferiority would require prespecified acceptable
  losses and lower confidence bounds above them. Both of C's joint
  precision-and-recall comparisons against GPTTrace failed.

## Reported, no bar

None of these rows carries a pass or fail, and public copy may not cite
them.

### The other condition: as delivered

25,740 files: 11,250 AI and 14,490 real.

| Detector | Precision | Recall | Real flagged |
|---|---|---|---|
| Tintype `--precise` | 98.91 | 72.08 | 0.61% |
| Tintype default | 97.68 | **86.09** | 1.59% |
| C `--precise` | **99.08** | 73.95 | **0.53%** |
| C default | 98.27 | 85.52 | 1.17% |
| GPTTrace | 98.58 | 71.69 | 0.80% |
| commfor | 93.70 | 50.12 | 2.62% |
| swinv2 | 86.15 | 70.00 | 8.74% |

Paired, as delivered:
- **`precise` − GPTTrace:** precision +0.33 [+0.08, +0.59], recall +0.39
  [−0.53, +1.32].
- **`c-precise` − GPTTrace:** precision +0.50 [+0.27, +0.75], recall +2.26
  [+1.32, +3.18].
- **`default` − GPTTrace:** precision −0.90 [−1.21, −0.58], recall +14.40
  [+13.56, +15.25].

### Format control is what moved the result

The bars use format-controlled copies because AIGCGuard and MLLM deliver
PNG fakes with JPEG reals, which would reward a detector for reading the
format.
- **Tintype's default recall** falls from 86.09 as delivered to 68.11 in
  the bar condition, 18 points.
- **GPTTrace's recall** goes the other way, from 71.69 to 74.81.

The fall is concentrated in sets whose fakes were delivered as PNG
(default recall, as delivered → format-controlled; GPTTrace in brackets):

| Set | Tintype default | GPTTrace |
|---|---|---|
| mllm-gpt-image-2-structure-images | 97.18 → 6.69 | (0.35 → 0.35) |
| mllm-gpt-image-2-hybrid-images | 93.31 → 27.82 | (22.18 → 22.89) |
| mllm-nano-banana-2-structure-images | 51.76 → 3.52 | (1.76 → 5.63) |
| aigcguard-qwen-image-2.0 | 79.76 → 27.38 | (39.29 → 45.83) |
| aigcguard-gpt-image-2 | 81.66 → 39.64 | (41.42 → 43.20) |
| aigcguard-gemini-3.1-flash-image-preview | 90.53 → 56.21 | (66.86 → 66.27) |

Sets delivered as JPEG move little, for example mediaeval-ai
(82.87 → 83.13) and sidset-synthetic (99.67 → 99.00).

**What this suggests (not tested here):** on PNG-delivered fakes, much of
Tintype's recall rests on traces that a JPEG q90 re-encode erases.
GPTTrace's doesn't. That is a research lead for robustness to re-encoding,
not a finding of this read.

### The other reported rows (format-controlled)

| Row | Files (AI / real) | `precise` R | default R | GPTTrace R | P: precision, recall | D: precision, recall |
|---|---|---|---|---|---|---|
| Without sources above 25% of either class | 8,999 (4,500 / 4,499) | 80.20 | 88.91 | 94.64 | +0.28 [−0.01, +0.56], −14.44 [−15.58, −13.29] | −0.43 [−0.82, −0.08], −5.73 [−6.64, −4.82] |
| GPTTrace-unseen subset (AIGCGuard) | 4,875 (3,375 / 1,500) | 39.64 | 62.22 | 69.45 | +0.14 [−0.66, +0.92], −29.81 [−31.67, −27.94] | −0.64 [−1.35, +0.07], −7.23 [−8.95, −5.54] |
| Without SID-Set (Addendum 2) | 22,742 (9,750 / 12,992) | 47.06 | 63.35 | 71.16 | +0.45 [+0.13, +0.78], −24.10 [−25.04, −23.16] | −0.70 [−1.09, −0.30], −7.81 [−8.67, −6.93] |

- **Without SID-Set:** every detector's recall drops (Tintype default
  68.11 → 63.35, GPTTrace 74.81 → 71.16). Both are near the ceiling on
  `sidset-synthetic`: 99.00 and 98.53. No bar's verdict would change, since
  every bar but CR already fails pooled.
  - CR holds without SID-Set:
    - `c-precise` − `precise`: precision +0.10 [−0.15, +0.35], recall
      −0.24 [−0.85, +0.40];
    - `c-default` − `default`: precision +0.79 [+0.54, +1.05].
- **AIGCGuard's real photos** are flagged often by every detector: default
  6.53%, GPTTrace 6.20%, `--precise` 3.40%, swinv2 14.07%.

Per-set figures (one generator or real source per set) and per-source
figures, for both conditions and every detector, are in
[read-a.txt](read-a.txt) and [read-a.json](read-a.json).

## Files dropped and checks

- **Format-controlled:** 2 real files dropped (0.014% of real), 0 AI:
  - CSAFE's truncated JPEG (`note10_5_natural_wide2.4_corrupt/20230614_104932.jpg`)
    has no format-controlled copy (build report).
  - GPTTrace couldn't decode RRDataset `real_008098.jpg.q90.jpg`: its
    decoder's memory limit is 512 MiB, and the estimate was 618 MB.
- **As delivered:** 4 real files dropped (0.028%), 0 AI:
  - CSAFE's truncated JPEG: every detector failed on it.
  - GPTTrace failed on three more:
    - RRDataset `real_007380.jpg` and `real_008098.jpg`, both over the
      memory limit;
    - an AIGCGuard real (`6070000416_…_0.jpg`), which is a PNM image with
      a `.jpg` name.
- **Stop rule:** neither condition comes near the 1% that would stop the
  read.
- **Checks, all 0 in both conditions:**
  - every `--precise` verdict is score above t₂ = 0.9899039, and every
    cutoff is t₂;
  - every C `--precise` verdict is score above t_C = 0.9540288;
  - every GPTTrace score equals σ(logit − 3.562);
  - no duplicate rows.
  - commfor's and swinv2's missing rows equal the unreadable counts they
    reported.

## The run

- **Detectors:**
  - **v0.6.0:** built from 8636dd59, the PR #66 `--precise` build that
    blind-4 scored, with v0.6.0's models. Binary SHA-256 d767052c….
  - **C:** built from 23f44029, the registered build. Binary SHA-256
    33dc3889….
  - **GPTTrace:** the research build blind-3 and blind-4 used. Binary
    SHA-256 dc1cd035….
  - **commfor and swinv2:** release-040's `tintype score --reference`,
    as in v1. Binary SHA-256 d5322de2….
  - Both Tintype builds are fresh, with rustc 1.99.1. Weight hashes are in
    [provenance.txt](scores/provenance.txt).
- **Files:** every file of both conditions was checked against its manifest
  SHA-256 before scoring: 25,744 and 25,743, with 0 differing.
- **When:** 2026-12-02, scoring 19:59–22:04 UTC on the Mac (Apple
  silicon). The read ran once at 22:04 UTC.
- **Detector time:** about 2 h in all. GPTTrace took 41 min per condition;
  each other detector took 3–7 min per condition
  ([seconds.txt](scores/seconds.txt)).

## Disclosures

- **One stop during scoring, fixed and resumed.** No metric had been
  printed. The first run stopped after v0.6.0 had written all 25,744
  as-delivered rows.
  - **Cause:** one batch held CSAFE's truncated JPEG, so `tintype batch`
    exited 1. macOS `xargs` then exits 1, while GNU `xargs` exits 123,
    which was the only code the script accepted.
  - **Fix (ffc1dc81):** accept exit 1 only when every file has a row.
  - **Resume:** the script never overwrites an output, so v0.6.0's two
    outputs were kept as written. Nothing was scored twice.
  - **Logs:** run 1's log is [score.run1.out](scores/score.run1.out). The
    resume is noted in [score.out](scores/score.out).
  - **Missing timing:** v0.6.0's as-delivered time isn't in seconds.txt.
    Its output was written from 20:03 to 20:08 UTC.
  - **provenance.txt** was rewritten at the resume, with the same binaries.
- **swinv2 printed an Apple Neural Engine compile error** at model load, in
  both conditions ("Reshape layer dimension order is inconsistent…").
  Before the read, its outputs were checked: every row present, all
  finite, 9,538 distinct values, and every probability matching its logit.
  None of the logs committed under `docs/` contains this message. Whether
  earlier swinv2 runs printed it is unknown.
- **The Mac's GPU was left to this run.** The speed, photo-precision and
  research sessions held their GPU work until scoring ended. During
  scoring, the photo-precision session downloaded NTIRE shards to the same
  share. No timing here is a speed claim.
- **Four bars against GPTTrace were read,** as the protocol discloses. None
  passed, so no multiple-comparison question arises.

## Draw A is spent

Draw B needs a new yes. The bars, cutoffs and decision table stay as
registered.
