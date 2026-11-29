# Result: decode a photo once for both networks

The protocol is [PROTOCOL.md](PROTOCOL.md), committed with the change
(8b14a1a1) before any parity run or timing.
- **B:** main at 3509325b, built fresh in a detached worktree.
- **D:** this branch.
- **Machine:** Apple M6, 2026-11-28, 16:2x–16:5x.

**Every gate passes. Every row is unchanged.**
- **Faster:** a single large photo that goes to the second opinion, by
  about a fifth.
- **Unchanged:** `batch` speed.
- **Memory:** about 0.4 GB more at peak.

## Gates 1–4: identical output

| Gate | What | Result |
|---|---|---|
| 1 | `kept_photos_stay_within_their_budget_and_are_taken_once` | passes |
| 2 | `batch --json`, B against D, byte for byte | identical on the speed sample (2,000 rows), its warm-up set (100), the large cohort (100), and the warm-up set with `--all-views`, `--fast`, `--strict` and `--sensitive` |
| 3 | `detect --json` on 16 single photos, byte for byte | identical, 8 in the band and 8 outside it ([detect-photos.txt](detect-photos.txt)) |
| 4 | `serve`, 16 files to a request, every result object | identical on the speed sample: 0 of 2,000 differ, 516 with the second opinion |

Records:
- [parity.txt](parity.txt) for gates 2 and 3;
- [serve.txt](serve.txt) for gate 4;
- [parity.py](parity.py) and [serve_parity.py](serve_parity.py), the
  scripts.

**Beyond the gates:** `serve` on the large cohort, one file to a request,
because 16 of these files exceed the upload limit. 0 of 100 results
differ, and 17 go to the second opinion. One file is refused the same
way by both ([serve-large.txt](serve-large.txt)).

## Gate 5: speed and memory

Timed on the RAM disk, with each binary's own warmed GPU cache. No other
`tintype` scoring, batch or training process ran during any timed run.
The research session held its jobs for the window, and the load
averages are in the tables' files.

**(a) `detect` on the 8 in-band photos**: seven alternating rounds
([speed-detect.tsv](speed-detect.tsv)).

| Photo | B | D | D / B |
|---|---|---|---|
| sofake-ood 0000185.jpg (23 MP) | 0.208 s | 0.162 s | **0.779** |
| sofake-ood 0001874.jpg | 0.293 s | 0.238 s | **0.811** |
| sofake-ood 0001276.jpg | 0.106 s | 0.103 s | 0.968 |
| sofake-ood 0001046.png | 0.101 s | 0.100 s | 0.987 |
| four median-size photos | 0.100 s | 0.100 s | 0.996–1.006 |
| **Median of D / B over the 8** | | | **0.992** |

**(b) `batch` on the speed sample**: seven interleaved rounds
([speed-sample.tsv](speed-sample.tsv)).

| | Median | ms per image | Images per second |
|---|---|---|---|
| B | 3.917 s | 1.958 | 511 |
| D | 3.877 s | 1.939 | 516 |

D / B is 0.990, which is a wash.

**(c) `batch` on the large cohort**: five interleaved rounds
([speed-large.tsv](speed-large.tsv)).

| | Median | ms per image |
|---|---|---|
| B | 1.461 s | 14.61 |
| D | 1.479 s | 14.79 |

D / B is 1.013, inside the 2% the protocol allows.

**Peak memory**: one run each ([memory-sample.tsv](memory-sample.tsv),
[memory-large.tsv](memory-large.tsv)).

| | B | D | Change |
|---|---|---|---|
| Speed sample | 1,918 MiB | 2,287 MiB | +369 MiB |
| Large cohort | 2,723 MiB | 3,131 MiB | +408 MiB |

Both rises are within the 512 MB kept budget.

## Reading

**Against the registered bars:**
- gates 1–4 pass;
- (a) has median ratio 0.992, below 1;
- (b) and (c) are within 2%;
- memory is within budget.

So the change is kept.

**What it buys:**
- Single-photo latency on large photos inside the band: 19–22% less for
  23 MP camera JPEGs.
  - That is the `detect` and `serve` case for phone photos.
  - About a quarter of photos go to the second opinion (25.8% of the
    speed sample).
- Photos under about 1 MP gain nothing: their decode takes 1–4 ms.

**What it does not buy:**
- **`batch` throughput:**
  - On the speed sample the GPU is the limit, so CPU time saved doesn't
    shorten the run.
  - On the large cohort the copies of every photo (about 50 MB each)
    cost about what the 17 saved decodes give back. The 512 MB budget
    also holds only a few such photos at a time.
- **Memory:** `batch` holds about 0.4 GB more at peak.

**A narrower version (not built or measured):** keeping photos only in
`detect` and `serve`, where the latency gain is, would give `batch` its
old memory back. That is a choice for review. It would need its own
parity run, since `batch` would then be unchanged code.
