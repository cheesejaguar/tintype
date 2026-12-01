# Result: blind-4, `--precise` against GPTTrace (read once, 2026-12-01)

Built, scored and read once with the user's yes, under
[PROTOCOL.md](PROTOCOL.md) (7c80ac62) and its addendum 1 (af42615d). The
manifest was committed before scoring (60e193a4). Output:
[read.txt](read.txt) and [read.json](read.json).

## The draw

From [blind4-build.txt](blind4-build.txt): TPB v1's last unused files.
- **Size:** 11,570 files, 7,201 AI and 4,369 real, from 3 sets:
  - classic-crn: 982 real, 982 AI;
  - classic-imle: 982 AI;
  - So-Fake-OOD's 7 unread shards: 8,624 files.
- **Exclusions:** no file overlaps the open split or blind-1, -2 or -3.
- **Dropped sets:** every AIGIBench set and the other classic sets fall
  under the 100-file rule, as addendum 1 expected.
- **Unscored:** GPTTrace couldn't score 2 files, which are dropped. 11,568
  files are read.
- **Check:** every `--precise` verdict is "score above t₂" (0 differ).

## The bar: **pass**

| Detector | Precision | Recall | Real flagged |
|---|---|---|---|
| **Tintype `--precise`** | **99.45** | 72.71 | **0.66%** |
| Tintype default (0.5) | 98.55 | **88.70** | 2.15% |
| GPTTrace | 98.97 | 66.95 | 1.14% |

| Comparison (paired 95%) | Precision | Recall | Real flagged |
|---|---|---|---|
| **`--precise` − GPTTrace** | **+0.48 [+0.14, +0.81]** | **+5.76 [+4.28, +7.28]** | −0.48 [−0.87, −0.09] |
| default − GPTTrace | −0.42 [−0.78, −0.04] | +21.75 [+20.44, +22.96] | +1.01 [+0.50, +1.49] |
| `--precise` − default | +0.90 [+0.66, +1.14] | −15.98 [−16.82, −15.12] | −1.49 [−1.85, −1.14] |

**`--precise` beats GPTTrace on both precision and recall**, with both
intervals above zero. t₂ was fitted on the open split before this draw
existed, so this is the clean test blind-3's second read could not be.

## Where the recall lead comes from

| Set | Files (AI) | `--precise` recall / real flagged | GPTTrace recall / real flagged |
|---|---|---|---|
| classic-crn | 1,964 (982) | 88.90 / 1.63% | 22.30 / 0.00% |
| classic-imle | 982 (982) | 95.82 / – | 36.97 / – |
| So-Fake-OOD | 8,622 (5,237) | 65.34 / 0.38% | 80.94 / 1.48% |

**Without classic-crn** (reported, no bar), 9,604 files:
- **`--precise` − GPTTrace:** precision +0.78 [+0.48, +1.08], but recall
  −3.84 [−5.32, −2.35]. GPTTrace finds more there.
- **The default − GPTTrace:** precision +0.41 [+0.09, +0.72] and recall
  +13.11 [+11.83, +14.36]. The default beats GPTTrace on both without
  CRN.

**What this says:**
- The pooled recall lead at t₂ rests on the older CRN and IMLE sets,
  where GPTTrace finds 22–37%.
- **On So-Fake-OOD's social-media images,** GPTTrace at its cutoff finds
  more than Tintype at t₂ (80.9% against 65.3%). It also flags about four
  times as many real photos (1.48% against 0.38%).
- The draw's mix decides which side recall falls on. It is fixed by
  what TPB v1 had left, as registered, not chosen.

## With blind-3's second read

| | Precision, `--precise` − GPTTrace | Recall |
|---|---|---|
| blind-3, second read (t₂ chosen after its first read) | +0.31 [+0.16, +0.45] | +8.89 [+8.16, +9.61] |
| **blind-4, never read before** | **+0.48 [+0.14, +0.81]** | **+5.76 [+4.28, +7.28]** |

**Both pass.** TPB v1 has no unused files left. A further confirmation
needs new sources.
