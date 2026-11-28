# Result: the JPEG-quality rule in the Rust photo path passes every gate

The protocol is [PROTOCOL.md](PROTOCOL.md), registered in 51ef7e21 before
any gated or timed read.
- **Amendment 1** came before gates 2 to 6. It records that Δ is 0.454089,
  not 0.454102, and that the release manifest pins the new spec.
- **Amendment 2** came after gate 3's first run on the speed sample. It adds
  a probability-space shift check beside the registered logit-space one,
  which an f32 score near 0 or 1 cannot meet. Both checks are reported
  below.

**Binaries**, built with rustc 1.99.1:
- B, origin/main 456d5ab0 (SHA-256 a3e4d4ba…);
- J, 390b8e81 (5fa8a308…). The code has not changed since; later commits
  touch only `docs/`.

Both ran with this branch's `models/`, whose weights are the release's.

## Gates: all passed

1. **The estimate.** The Rust tool and `jpeg_quality.py tsv` (Pillow
   13.0.0) gave byte-identical output on every file:

   | Files | Quality ≤ 95 (bin J) | > 95 | No quality | Differences |
   |---|---|---|---|---|
   | 24,961 batch-9 open files (includes the speed sample) | 2,634 | 2,725 | 19,602 | **0** |
   | Arena's 4,076 files (`original`, `jpeg-q4`) | 3,425 | 169 | 482 | **0** |
   | Mixed folder, 1,300 files | | | | **0** |

2. **Bin N.** On all 24,961 files, staged from `data/fresh10` in 25 chunks
   with every SHA-256 matching the manifest, all **22,327** bin-N rows were
   byte-identical to B's once their `jpeg_quality` key was removed. The same
   held for the speed sample's 1,800. No file failed to score
   ([gate_all.txt](gate_all.txt), [gate_sample.txt](gate_sample.txt)).
3. **Bin J.** On all **2,634** bin-J rows of the 24,961 files, and the speed
   sample's 200:
   - every field but `score`, `verdict` and `jpeg_quality` equals B's;
   - |J score − sigmoid(logit(B score) + Δ)| ≤ 1e-6;
   - J's verdict is `ai-generated` exactly when B's score > 0.388389.

   **0 mismatches**, and every row's `jpeg_quality` equals gate 1's Python
   value.

   The registered logit-space check, |logit(J score) − logit(B score) − Δ| ≤
   1e-5, as amendment 2 explains:
   - 256 of the 2,634 rows exceed it, by at most 2.55e-3. All have B scores
     between 0.9908 and 0.99998, where an f32 score's last bit moves its
     logit by more than that. None of them changes verdict.
   - The other rows are within 9.85e-6.
   - On the sample, 22 of 200 exceed it; the first run is in
     [gate_sample-first.txt](gate_sample-first.txt).
4. **Mixed folder and serve:**
   - **Mixed folder** ([gate_mixed.txt](gate_mixed.txt)): all 300 clip rows
     are byte-identical to B's. The 921 bin-N and 79 bin-J photos give 0
     mismatches.
   - **serve** ([gate_serve.txt](gate_serve.txt)): on the speed sample, 16
     to a request, every result equals J's own `batch` row on score,
     verdict, views and `jpeg_quality`, with 200 in bin J. `serve`'s decode
     limit refused none.
5. **Tests:** `cargo test --release` passed 322 tests, with 12 ignored. That
   is the 313 of origin/main plus nine new:
   - seven for the estimate: Python's 100 sums, quality ≥ 96, quality ≤ 95,
     PNG and other files, a tie, a 16-bit table, and files Pillow would
     refuse;
   - one for the rule's shift and its equivalence with the 0.388389
     cutoff;
   - one for the row's JSON.

## What the rule changes on batch 9 (without OpenFake)

**7 verdicts change, all from likely-real to ai-generated.** All are
generated `sofake-ood` JPEGs, so all seven are newly caught:

| File (`data/fresh10/`) | Generator | Quality | B score | J score |
|---|---|---|---|---|
| sofake-ood/test_image-00010-of-00046/0000158.jpg | Flux.1 pro | 75 | 0.441376 | 0.554411 |
| sofake-ood/test_image-00010-of-00046/0001444.jpg | Seedream 3.0 | 95 | 0.390904 | 0.502643 |
| sofake-ood/test_image-00010-of-00046/0001618.jpg | Seedream 3.0 | 95 | 0.489557 | 0.601642 |
| sofake-ood/test_image-00010-of-00046/0001651.jpg | Flux.1 pro | 75 | 0.429482 | 0.542429 |
| sofake-ood/test_image-00010-of-00046/0001759.jpg | FLUX.2 | 95 | 0.496850 | 0.608613 |
| sofake-ood/test_image-00025-of-00046/0000009.jpg | Ideogram 2 | 95 | 0.392062 | 0.503859 |
| sofake-ood/test_image-00025-of-00046/0001985.jpg | Ideogram 2 | 95 | 0.435818 | 0.548829 |

| | Recall | Precision | Real flagged |
|---|---|---|---|
| B (origin/main) | 93.31% (12,574 / 13,475) | 98.95% | 1.16% (133 / 11,486) |
| J (the rule) | **93.37%** (12,581 / 13,475) | 98.95% | 1.16% (133 / 11,486) |

That is the record's figure exactly: +0.06 points of batch-9 recall, at the
same false-flag rate. It is a check, not a new read.

## Speed: not separated, pending an idle re-time

**This is shared-machine timing.** The research session's RETRAIN-3 was
training on the GPU throughout (`tintype train`, pid 35476, recorded by
`pgrep` before every timed run), and runs took about twice their idle time.
- **Run:** five rounds, alternating, 09:56:22 to 09:57:55 on 2026-11-28, at a
  1-minute load of 5.9 to 8.3 ([speed.tsv](speed.tsv)).
- **A first attempt stopped after its first round** (B 4.227, J 4.280 ms per
  image; [speed-stopped.tsv](speed-stopped.tsv)). The script checked J's rows
  against B's, which the rule makes differ by design. It now checks each
  binary against its own first run.

| Round | Order | B | J | J against B |
|---|---|---|---|---|
| 1 | B, J | 4.259 | 4.314 | +1.3% |
| 2 | J, B | 4.205 | 4.228 | +0.5% |
| 3 | B, J | 4.178 | 4.247 | +1.7% |
| 4 | J, B | 4.244 | 4.301 | +1.3% |
| 5 | B, J | 4.223 | 4.339 | +2.7% |
| **Median** | | **4.223** | **4.301** | ratio 1.019 |

- **By the all-rounds rule the two are not separated**: J's fastest round,
  4.228, beats B's slowest, 4.259.
- **But J was slower within every round,** by 0.5–2.7%.
- **The header reads are not the likely cause.** Reading the quality of all
  2,000 photos one after another takes 48 ms, and `batch` does it on its own
  thread beside the scoring.
- **Unexplained, pending the idle re-time:** the rest of the difference
  could be noise from the shared GPU or code layout between the two builds.
  The idle re-time should settle it.

## Scope

- Photos only, default profile, as specified. Clips, the `fast`, `strict`
  and `sensitive` profiles, early exit, the views scored and the
  second-opinion routing are unchanged.
- `site/` and the website figures are not touched. Changing them needs a
  registered read and the user's agreement.
