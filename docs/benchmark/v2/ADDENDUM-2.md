# Addendum 2: one reported row without SID-Set

**Registered 2026-12-02, before any v2 file is scored.** Draw A is built
and committed ([blind-a-build.txt](blind-a-build.txt)). No detector has
scored a v2 file. This adds one reported row to the read. It changes
nothing else.

## What the user approved

The user answered on 2026-12-02, relayed by the research session with
their words quoted:
- **"Score and read once (Recommended)".** The option read: "Before
  scoring, I add an addendum with one extra reported row: the pooled
  result without SID-Set, with no bar. Then every detector scores draw A
  once, in a few hours of Mac GPU time, and it's read once."
- **"Merge when CI is green (Recommended)".** This is for PR #73 (draw A's
  manifests and build report), before scoring starts. The research session
  merges it, not the build session.

What this means:
- **Approved:** this addendum, scoring draw A once in both conditions with
  every registered detector, and reading it once.
- **Not changed:** the bars, the cutoffs, the detectors, the conditions,
  the metrics, the unscored-file rule, and the table of which spec the
  read supports. All stay as registered in [PROTOCOL.md](PROTOCOL.md).
- **Draw A's manifests** (`blind-a.tsv.gz`, `blind-a-fc.tsv.gz`) are not
  edited.

## The added row (reported, no bar)

**Without SID-Set:** every detector pooled over draw A without the sets
`sidset-real` and `sidset-synthetic`.
- **Detectors:** all of them: `precise`, `default`, `gpttrace`,
  `c-default`, `c-precise`, `commfor` and `swinv2`.
- **Condition:** the bar condition. All 46 sets of draw A are
  format-flagged, so this is every set as its format-controlled copies.
- **Figures:** the same as the pooled bar table:
  - precision, recall and real flagged at each decision rule;
  - recall at 1% false positives;
  - 95% intervals, and the paired differences the bars use, from the same
    bootstrap (2,000 draws, seed 20261125).
- **No pass or fail** is attached to it. It does not change which spec
  the read supports, and public copy may not cite it as a bar.
- **Unscored files** are dropped as in every other comparison.
- **The files are not re-picked.** The row is draw A's files minus
  SID-Set's two sets, so the 30% source cap is not applied again:

  | Class | Files (format-controlled) | Sources above 30% |
  |---|---:|---|
  | Real | 12,993 | CSAFE 4,347 (33.5%), MLLM-Generated 4,146 (31.9%) |
  | Generated | 9,750 | AIGCGuard 3,375 (34.6%), MLLM-Generated 3,375 (34.6%) |

  The real count is one below 12,994. CSAFE's truncated JPEG has no
  format-controlled copy (build report, disclosures).

## Why

- **SID-Set test files are in Tintype's training data.** Rule 4 found 131
  of them byte-identical to files in the So-Fake-Set training store
  (`data/store/sofake-set`): 50 real and 81 synthetic on draw A's side.
  All were dropped.
- **Re-encoded copies would not be caught.** Rule 5 is not applied to AI
  classes, so a re-encoded copy of a SID-Set synthetic image in training
  passes every rule.
- So-Fake-Set comes from SID-Set's group. The store keeps 12 of its 2,343
  shards (every 200th), and those 12 alone held 131 matches.
- The pooled bar still includes SID-Set, as registered. This row shows
  how much the pooled figures lean on it.

## Order of work

1. **This addendum** is committed to the `tpb-v2-build` branch and
   pushed, before any v2 file is scored.
2. **PR #73 is merged** when CI is green. The research session merges it.
3. **No scoring until #73 is on main.** The research session says when it
   is.
4. **GPU windows** are agreed with the other sessions using the Mac GPU
   before scoring starts.
5. **Score once:** every registered detector, both conditions, in the same
   run.
   - A file a detector cannot decode is dropped from every comparison and
     counted.
   - A failure before any metric is printed may be fixed and rerun, and
     the rerun is disclosed.
6. **Read once.** Every bar (P, D, CP, CD and gate CR) is reported pass or
   fail, with the spec the read supports under the registered table.
   - The result, read outputs and scores go to a new PR, not merged.
   - Draw A is then spent.
