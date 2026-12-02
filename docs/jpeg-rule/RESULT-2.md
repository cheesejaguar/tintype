# Result 2: the rule's row parity holds on the merged code

[RESULT.md](RESULT.md) gated the rule against origin/main 456d5ab0. Since
then #60 and #61 have been squash-merged, and main has been merged into the
rule's branch. This re-runs the same row gates on the merged code, with the
same scripts and the same Python quality values from gate 1. No timing was
done: the GPU was shared with RETRAIN-3, and the rule's idle re-time is
still pending.

**Binaries**, built with rustc 1.99.1:
- B, main at bacc3dec, which has #60 and #61 and no rule (SHA-256
  7966047e…);
- J, 071866b0, #62 with main merged in (c0a72131…).

Both ran with J's `models/`. B's serde ignores `jpeg_rule`.

**Data:** the data share was force-reattached at about 11:48.
- Every staged file's SHA-256 matched `open.tsv.gz`: the speed sample, the
  warm-up, and all 24,961 files in 25 staged chunks.
- The mixed folder's 1,000 photos come from the checked sample. Its 300 clips
  matched the sizes in `../benchmark/v1/speed/photo-chunk/mixed_videos.txt`.
- J's `jpeg_quality` tool again equals `jpeg_quality.py`'s output on all
  24,961 open files, Arena's 4,076 and the mixed folder, byte for byte.

## All gates passed

| Set | Bin N rows (byte-identical without the new key) | Bin J rows (fields equal, shift within 1e-6 in probability, verdict ⇔ B score > 0.388389) | Mismatches | Verdicts that change |
|---|---|---|---|---|
| 24,961 batch-9 open files ([gate_all-merged.txt](gate_all-merged.txt)) | 22,327 | 2,634 | **0** | 7 |
| Speed sample, 2,000 ([gate_sample-merged.txt](gate_sample-merged.txt)) | 1,800 | 200 | **0** | 0 |
| Mixed folder ([gate_mixed-merged.txt](gate_mixed-merged.txt)): 1,000 photos, 300 clips byte-identical | 921 | 79 | **0** | 0 |

- **serve** ([gate_serve-merged.txt](gate_serve-merged.txt)): on the speed
  sample, 16 to a request, every result equals J's own `batch` row on score,
  verdict, views and `jpeg_quality`, 200 of them in bin J. None was refused.
- **The seven verdict changes are the same seven, with the same scores**, as
  in RESULT.md. All are generated `sofake-ood` JPEGs that are now caught.
  Batch-9 recall goes from 93.31% to 93.37%, at precision 98.95% and real
  flagged 1.16% (133 / 11,486) for both.
- **The registered logit-space check** (amendment 2 explains it) gives the
  same counts as before: 256 of 2,634 bin-J rows exceed 1e-5, all with B
  scores of 0.9908 or more, and the other rows are within 9.85e-6. On the
  sample, 22 of 200.

The merge changed none of the rule's rows.
