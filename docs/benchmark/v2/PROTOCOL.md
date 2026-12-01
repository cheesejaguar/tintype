# Protocol (draft): TPB v2, building and reading a blind split

**Status: registered 2026-12-01.**
- **Approved:** the user approved this protocol with candidate C, and
  building draw A.
- **Declined:** Part G's spend.
- **The approval and the source list** are in
  [Addendum 1](ADDENDUM-1.md), registered with this protocol.
- **Nothing below has been listed, fetched or scored yet.**
- **Fetching starts once this is on main.** Listing waits until t_C is
  committed.
- **Scoring and reading draw A** each need a new yes from the user.

It mirrors v1's [BLIND-PROTOCOL.md](../v1/BLIND-PROTOCOL.md) and the
builder rules of [blind-3](../v1/tpb-blind3/PROTOCOL.md) and
[blind-4](../v1/tpb-blind4/PROTOCOL.md). The changes from those rules are
marked **(new in v2)**.

## Why

- **TPB v1 is exhausted.** Blind-4 took its last unused files
  ([RESULT](../v1/tpb-blind4/RESULT.md)). No AIGIBench fake and almost no
  CNNDetection file is left.
- **A candidate can't ship without a fresh blind read.** That includes a
  model whose default decision beats GPTTrace on precision.
- **v1 measures 2023–2024 generators.** Its AI images come from AIGIBench,
  CNNDetection's GANs and So-Fake-OOD. v2 should measure the generators in
  use now.

## What v2 is

| Part | What | Read |
|---|---|---|
| **P (public)** | Files from public detection datasets that Tintype has never trained on, calibrated on or scored, with their own real photos, plus camera photos from a source used only as real photos. Sources ranked in [SCOPE.md](SCOPE.md) | Draw A at the registered read; draw B kept for the next candidate |
| **G (generated), optional; not funded** | Content-matched twins for current generators that Part P lacks: one real photo from a fresh pool, captioned, then one image from each generator. Made under its own playbook protocol, with spend approved by the user | **Not made for draw A:** the user declined the spend on 2026-12-01. Its rules stay below for a later read with draw B |

- **Version rules** are v1's ([README](../README.md#versions)). v2's
  manifests are never edited once committed.
- **No `open` split is read first.** Every v2 file is blind until its draw
  is read.

## Part P: selection rule

### Sources

- **The source list** is fixed in Addendum 1, from SCOPE.md's ranking:
  - one row per source, with repository and pinned revision (or archive
    SHA-256);
  - its licence as stated at the source on that day;
  - the **sets** it contributes (one set per generator, or per real
    source), and which classes each set has.
- **Excluded whole, without being opened:**
  - OpenSDI, megalith-10m, Semi-Truths and Pico-Banana;
  - any source built from them. Its card is read to check this, never its
    files.
- **Not used as v2 sources:** sources Tintype already evaluates on, since
  their files have been read. These are AIGIBench, CNNDetection, So-Fake,
  OpenFake, the WasItAIGenerated frontier bench, AI Detector Arena, NTIRE
  2026, WildAIGC, MIRAGE, AIGenImages2026, ARForensics, GenImage++,
  Synthbuster, HDR+, FloreView and CSAFE iPhone 14.
- **Training sources too:** no source Tintype trains on is used (the
  store list in [DATA.md](../../DATA.md) and the store manifests on the
  share).
  - That includes Qwen-Image-Bench, whose generators and counts match
    Tintype's `frontier` stores.
- **Not used either:** any source that GPTTrace flag-pec-v3's card says
  it trained on or calibrated its cutoff on. These are listed in
  SCOPE.md: Rapidata, DRAGON, ELSA, DiffusionDB, DailyBench, RealChain,
  Community Forensics eval, and others.
  - Real sides from Wikimedia Commons, Flickr CC0 (megalith-small) or
    PD12M are not used either, since GPTTrace trained on those reals.

### Real-only and AI-only sets (new in v2)

- **A set may have one class.** It is a set like any other: the 100-file
  rule applies to the class it has.
  - Real-only example: a camera-photo source such as CSAFE.
  - AI-only example: the AI side of a source whose real photos are
    excluded.
- **Its files count in the pooled class they belong to.**
- **Its format audit** is against the pooled files of the other class.

### Unused files

A file is unused only if it passes every check below. Each check reads
**paths, sizes and hashes only**. No earlier score file is opened.

1. **Path.** Its source and member path are in no earlier manifest:
   - TPB v1: `open`, `openfake`, `blind`, blind-2, blind-3, blind-4 and
     FS-3;
   - `docs/manifests/*.frozen.tsv.gz`: the benchmarks, `confirm1` to
     `confirm7`, and the frozen split's `fit`, `calibrate` and `test`;
   - batches 7 to 9: `data/fresh8`, `data/fresh9` and `data/fresh10` on
     the share;
   - every training-store manifest: `data/store/*/manifest.tsv`,
     `land26store` and `or26store`.
2. **CRC-32 and size.** For zip sources, its CRC-32 and uncompressed size
   (from the central directory) match no member used under rule 1, in any
   archive of any source.
3. **SHA-256, earlier evaluation.** Its SHA-256 matches no file in any
   manifest under rule 1 that records hashes.
4. **Exact training duplicate.** It is byte-identical to no training-store
   file. This uses v1's routine (`build_blind_v1.store_sizes` and
   `in_training`: size first, then SHA-256), with the size table rebuilt
   over every store on the share on the build day.
   - Stores of the excluded sets above are not opened. They are covered by
     excluding those sources whole.
5. **Perceptual near-duplicate (new in v2).** Its 64-bit DCT perceptual
   hash is more than 6 bits from every training-store file and every
   rule-1 evaluation file of the same class.
   - The threshold is the playbook's grouping threshold.
   - It is only needed where a source's real photos may be re-encoded
     copies of a pool Tintype trains on. Exact hashes can't catch those.
   - It runs on the CPU. The hash table is built once and kept on the
     share.
6. **Blind sets that may not be read** (`fresh11`, `data/dev8/confirm16*`
   and `confirm17*`, `docs/generators/*/blind.frozen.tsv.gz`):
   - their files are never opened;
   - their builder code and plans are read instead;
   - any v2 source they drew from is dropped whole.

Members are image files: `.png`, `.jpg`, `.jpeg`, `.webp`, `.tif`,
`.tiff`, `.bmp` and `.gif`, named by their magic bytes when a parquet row
has no name, as blind-4's builder does.

### Groups (new in v2)

- Some sources pair a generated image with a real photo, or several
  generators with one prompt. There the **group** is the pair or the
  prompt.
- A group is never split between draws.
- Where a source has no such link, each file is its own group.

### How many

**Per set and class:**
- Eligible files are split into **draw A** and **draw B** by
  `int(sha256("tpb-v2-draw:" + group_id)[:8], 16) / 2**32 < 0.5` → A.
- Draw A takes up to **1,500** files per set and class, chosen as below.
  The rest of A's eligible files are not used.
- A set with fewer than **100** eligible draw-A files in any class it has
  is dropped, and the drop is reported (v1's rule).

**Pooled, draw A:**
- **Minimum:** at least **8,000 real and 8,000 generated** files after
  every drop.
  - Why: blind-4 (4,369 real) gave a precision interval of ±0.33 points;
    blind-3 (17,979 real) gave ±0.15.
  - At blind-4's rates, 8,000 real gives about ±0.25.
  - If the minimum is not met, the build stops before anything is scored.
    The counts go to the user, and no read happens on an underpowered
    split.
- **No single source above 30%** of either class. A source over that has
  its sets cut down in proportion, keeping the evenly spaced rule.
- **Recent generators:** draw A should hold at least 6 generators released
  in 2025 or 2026, each with at least 300 files. This is a goal, not a
  stop rule. The build report states whether it was met.

### Which ones

Sort the eligible draw-A files of a set and class by path. With `n` to
take from `m`, take the indices `floor((i + 0.5) * m / n)` for `i` in
`0 .. n-1`. This is v1's `pick`.

### Parquet sources

- Rows are kept only where the source labels them wholly real or wholly
  generated. Partial edits, inpainting and face swaps are dropped, as
  blind-4 kept only `REAL` and `FULL_SYNTHETIC`.
- A row's `member` is its 0-based index in the pinned shard.

### Files

- **Stored as fetched**, never on the Mac's internal disk, and bytes are
  never re-encoded:
  - archives under `/Volumes/veracity-data/data/tpb-v2/src/`;
  - draw A's chosen files under `/Volumes/veracity-data/data/tpb-v2/A/`.
  Addendum 1 gives the details.
- **Sources off Hugging Face (new in v2).** For Zenodo, GitHub releases or
  a project's server:
  - the archive is pinned by SHA-256;
  - `tpb.py` gains a `url` container kind, which fetches by HTTP range
    requests where the server allows it and otherwise whole;
  - that change is gated: `tpb.py verify` must still pass on v1's `open`
    split, byte for byte.

## Part G: generated twins (optional; not funded)

**Not funded.** The user declined the spend on 2026-12-01, so draw A's
read has no Part G. The rules below stay for a later read with draw B. That
read would need a new yes for the spend.

- **Made only after the user approves the spend.** It runs under its own
  protocol in `docs/generators/tpb-v2-twins/`, registered before any photo
  is listed, and it follows the
  [new generator playbook](../../NEW_GENERATOR_PLAYBOOK.md).
- **Real pool (new in v2).** It must be disjoint from every earlier run
  without reading their pools, and it must be outside the compared
  detectors' training reals.
  - **The pool:** CSAFE's iPhone 12 Pro archive, natural scenes only
    (CC BY 4.0). Part P takes CSAFE's other four archives (iPhone 11 Pro,
    Galaxy Note10, S20 and S21). Neither part uses the iPhone 14 archive,
    which is in the frozen split.
  - **Not Wikimedia Commons, the playbook's default.** GPTTrace
    flag-pec-v3 trained on Commons photos, as well as on Flickr CC0
    (megalith-small) and PD12M. A Commons real side would not be blind for
    GPTTrace (see SCOPE.md).
- **Twins.** One caption per photo, from the playbook's caption model and
  instruction. Then one t2i image per generator, at the supported aspect
  ratio closest to the photo's.
- **Every generated image is blind.** None goes to training. Part G has no
  training portion.
- **Size per generator:** at least 300 generated images, against the shared
  real photos. The real side has at least 1,500 photos.
- **Terms.** Each provider's terms are checked for evaluation use and
  redistribution before its pilot, as or26's `TERMS.md` recorded them
  (research records; not on main). A provider that bars testing (for
  example Riverflow) is not used.
  Training bans do not matter here, because nothing trains on Part G.
- **Files** stay on the share until the read. They are published only
  afterwards, so no detector can train on them before it.
- **In the bar or not.** Part G's manifest is committed with draw A's,
  or not at all for this read.
  - If it is committed, Part G's files enter the pooled bar like any
    Part P set, format audit included. The 30% cap applies to it as one
    source.
  - If Part G is made later, it is read with draw B.

## Duplicates within v2

After download, a file whose SHA-256 equals an earlier v2 file is dropped
and counted. This holds across sources too.

## What is committed before any score

All of the following are committed before any detector scores a v2 file:

- **The draw-A manifest:** `docs/benchmark/v2/blind-a.tsv.gz`, with v1's
  columns plus `group`.
  - Columns: `path label set generator source revision container member
    sha256 bytes group`.
- **The build report:** `docs/benchmark/v2/blind-a-build.txt`. It gives,
  per set and class:
  - eligible files, files chosen, and files dropped under each of rules 1
    to 6;
  - dropped sets, with the reason;
  - file formats, and the share of each format by class.
- **A format audit from file headers only (new in v2).** For each set,
  the AUROC of telling real from generated by container format and JPEG
  quality alone, with `scripts/metadata-probe.py`'s columns minus the size
  columns.
  - A set at 0.90 or above is **format-flagged** in the report.
  - The flag is computed before any detector runs, and it fixes how that
    set enters the bar (below).
- **The format-controlled manifest:** `docs/benchmark/v2/blind-a-fc.tsv.gz`,
  with each copy's SHA-256 (Addendum 1).
- **The licence table:** `docs/benchmark/v2/SOURCES.md`, one row per
  source, with each fetched archive's SHA-256.
- **Candidate C's t_C,** and any other candidate's registration. These
  come before the build starts, so they are committed earlier still.

Draw B gets no manifest. Only its rule is fixed here: the eligible files
on the B side of the hash rule. The A-side files that draw A did not
choose are not used by draw B.

## Detectors (each scores draw A once)

| Name | How it runs | Flagged when |
|---|---|---|
| `precise` | Tintype v0.6.0 release build, `batch --json --precise`, with v0.6.0's models (hashes in `src/integrity.rs`) | score above t₂ = 0.9899039 ([t2.json](../v1/tpb-strict-claim/t2.json)) |
| `default` | the same scores | score above 0.5 |
| `gpttrace` | GPTTrace flag-pec-v3, pinned `nakas/gpttrace-img-flag-pec-v3@e5e2423e`, the research build's `batch --json --gpttrace` | σ(logit − 3.562) > 0.5 |
| `c-default` | candidate C (below): its build's `batch --json`, scored once | score above 0.5 |
| `c-precise` | the same scores | score above t_C (below) |
| other candidates | registered by name in an addendum **before draw A's build starts**: weights SHA-256, build commit, decision rule, cutoff and no-regression gates | as registered |
| `commfor`, `swinv2` (reported, no bar) | `tintype score --reference commfor` (384) and `--reference swinv2`, as in v1 | score above 0.5 |

- **One run per detector and condition** over all of draw A: as
  delivered, and format-controlled.
- **Cutoffs only change the verdict.** `precise` and `default` share one
  run of v0.6.0, and `c-precise` and `c-default` share one run of C. The
  read applies each cutoff to the scores. It checks that `--precise`'s
  verdicts equal score > t₂, as blind-4's read did, and does the same for
  C's verdicts if C's build carries t_C.
- **Unscored files:** a file any detector reports it cannot decode is
  dropped from every comparison, and the count is reported per detector.
  This is blind-3 and blind-4's rule.
  - If more than 1% of either class is dropped this way, the read stops
    before any metric is printed, and the user decides.

### Candidate C: the default-precision spec (named now)

C is a candidate photo spec: a default decision at GPTTrace's precision,
from the default-precision research on `exp/default-precision`
([PR #69](https://github.com/cheesejaguar/tintype/pull/69), not merged).

- **Spec:** `models/tintype.json` at commit `8525f523` on that branch.
  - 3,880 bytes, SHA-256 `a5df663ac39ffcff86212613ea2320917195594236e520c38a6b987f8b82a6c8`
    (as in that commit's `src/integrity.rs`).
  - It changes v0.6.0's spec in four ways:
    - early flags need twice the margin;
    - photos still undecided after five views get views rich4–7;
    - the second-opinion band narrows to (−2, 2);
    - `logit_bias` becomes −0.96.
  - **Weights are v0.6.0's.** Every other entry of `MODEL_FILES` is
    unchanged, including `tintype.safetensors` `1187032f…` and the
    Community Forensics 384 checkpoint.
- **`c-default`:** C's score above 0.5.
- **`c-precise`:** C's score above **t_C**, fitted by t₂'s rule
  ([tpb-strict-claim](../v1/tpb-strict-claim/PROTOCOL.md)). t_C is the
  lowest cutoff with at most ⌊G/2⌋ = 45 of v1's open-split real files
  above it, where G = 90 is GPTTrace's open-split false flags. It is fitted
  on v1's `open` split alone.
  - **t_C is pending.** The research session is fitting it now.
- **Registration, before draw A's build starts.** Before the builder lists
  any v2 file, the following are committed:
  - t_C, in a file like `t2.json`, with C's open-split counts;
  - the build commit C is scored with;
  - the spec SHA-256 above.

  A different spec hash means C is registered again, still before the
  build starts. If t_C is not committed by then, `c-precise` is dropped
  from this read and `c-default` is reported with no bar.

## Metrics

TPB's `metrics()` and `bootstrap()` in
[tpb.py](../../../scripts/benchmark/tpb.py), unchanged:
- precision, recall and real flagged at each decision rule;
- recall at 1% false positives;
- 2,000 bootstrap draws, seed 20261125, with real and generated files
  resampled separately;
- 95% percentile intervals, paired between detectors.

Pooled figures are over every file of draw A. Per-set figures are
reported too.

## The bars (fixed now)

Pooled over draw A. Each set enters as follows:
- **Sets not format-flagged:** as delivered.
- **Format-flagged sets (new in v2):** as their format-controlled copies.
  Both classes are re-encoded to JPEG q90 at the same size, with the
  encoder and settings fixed in Addendum 1.
  - **Why:** a set whose classes differ in container (AIGCGuard and
    MLLM-Generated: PNG fakes, JPEG reals) rewards a detector for reading
    the format.
  - v1 kept such sets as delivered. v2 doesn't, and says so in the
    result.

- **Bar P:** `precise` − `gpttrace` has paired 95% intervals above zero
  for **both** precision and recall.
- **Bar D:** `default` − `gpttrace` has paired 95% intervals above zero
  for **both** precision and recall.
- **Bar CP:** `c-precise` − `gpttrace` has paired 95% intervals above
  zero for **both** precision and recall.
- **Bar CD:** `c-default` − `gpttrace` has paired 95% intervals above
  zero for **both** precision and recall.
- **Gate CR (C against what it replaces).** C's spec would replace
  v0.6.0's for both decisions, so:
  - `c-precise` − `precise`: neither pooled precision nor pooled recall has
    its paired interval wholly below zero;
  - `c-default` − `default`: pooled precision's paired interval is above
    zero.
  - Recall is not gated for `c-default`. Giving up recall for precision is
    what C is for. The difference in recall is reported with its interval.
- **Which spec the read supports (fixed now):**

  | Outcome | Spec the read supports |
  |---|---|
  | CP, CD and CR all pass | C, for both the default and `--precise` |
  | Any of CP, CD or CR fails | v0.6.0 stays; its bars P and D are reported as drafted |

  - The read decides only which spec it supports. Shipping and merging
    still need the user's yes.
  - Either way, every bar (P, D, CP and CD) is reported pass or fail.
- **Other candidates** registered later are held to:
  - their own pair of bars, the CP and CD form, for each registered
    decision rule;
  - the no-regression gates their registration states, fixed before draw
    A's build starts.

Each bar is a separate claim and is reported pass or fail. No correction
for multiple comparisons is applied, as in v1. Public copy may cite only a
bar that passed.

- **Disclosed:** with C, four bars against GPTTrace are read. The chance
  that at least one passes by luck is higher than for a single bar.
- **C was committed after blind-4 had been read.** It was chosen on half
  of TPB v1's `open` split, then the other half was read once
  ([its RESULT](https://github.com/cheesejaguar/tintype/blob/exp/default-precision/docs/default-precision/RESULT.md)).
  Rule 1 excludes every `open` file and both blind draws from v2.

**Reported, no bar:**
- per set: precision, recall and real flagged for every detector;
- per generator and per real source;
- recall at 1% false positives;
- **the other condition of every set:** as delivered for format-flagged
  sets, and format-controlled for the rest. The whole of draw A is
  scored once in each condition, in the same run;
- **without the largest source:** pooled again without any source above
  25% of either class;
- **GPTTrace-unseen subset:** pooled over Part G and the sources first
  published after 2026-10-22, the date of GPTTrace flag-pec-v3's pinned
  weights. In draw A that is AIGCGuard alone: there is no Part G, and
  AIGI-26 is not in it. It is reported when
  the subset meets the 100-file rule in both classes;
- Part G on its own, per generator, when a read has one.

## Score once, read once

- A failure before any metric is printed may be fixed and rerun, and the
  rerun is disclosed.
- t₂, t_C and every other candidate's cutoff are fixed before the build.
  None is refitted on v2.
- After the read, draw A is spent for choosing between candidates. Its
  manifest and scores become public, as v1's blind split did.
- **Draw B** is built only with a new yes, for the next candidate, under
  an addendum that excludes draw A by path, CRC-32/size and SHA-256.

## What it cannot say

- **GPTTrace's training data cannot be checked file by file.** Part P is
  blind for GPTTrace only as far as its training excludes these sources.
  SCOPE.md records what its card says. The GPTTrace-unseen subset is the
  check.
- **Part P's generators are whatever the public sets hold.** Part G covers
  the gaps only if the spend is approved.
- **Real photos differ by source.** Each set's real photos come from its
  own dataset, so a pooled figure mixes real distributions. Per-set
  figures and the format audit show where this matters.
- **Real-only and AI-only sets are not content-matched.** A camera-photo
  set (phone scenes from one town) and an AI-only set (whatever its
  prompts asked for) differ in subject as well as in origin. Part G's
  twins are the content-matched part.

## Approvals

1. **This protocol and the source list** (Addendum 1): given 2026-12-01.
2. **Building draw A:** given 2026-12-01. Building reads the earlier blind
   manifests (blind-1 to blind-4, FS-3) for paths and hashes only.
3. **Any gated or by-request source.** The user accepts its terms
   personally. No session accepts terms or creates an account. None was
   requested for draw A.
4. **Part G's spend:** declined 2026-12-01.
5. **The read,** with candidate C's t_C and any other candidate
   committed before draw A's build starts.
6. **Merging,** including README and website copy that cites a bar.
