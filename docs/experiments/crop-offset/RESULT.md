# Eight-pixel offset at the v0.6.0 cutoff

On 400 paired JPEGs the offset found seven additional generated photos overall. Neither arm flagged an authentic photo. The offset required 22 additional second opinions, so it failed the registered workload gate. Keep the shipped crop grid.

| Source | Generated / authentic | True positives, control → offset | False positives, control → offset | Second calls, control → offset |
|---|---:|---:|---:|---:|
| ARForensics | 100 / 0 | 81 → 80 | 0 → 0 | 43 → 46 |
| GenImage++ | 100 / 0 | 87 → 95 | 0 → 0 | 34 → 25 |
| FloreView | 0 / 100 | 0 → 0 | 0 → 0 | 10 → 29 |
| HDR+ | 0 / 100 | 0 → 0 | 0 → 0 | 7 → 16 |
| Total | 200 / 200 | 168 → 175 | 0 → 0 | 94 → 116 |

Pooled recall rose from 84.0% to 87.5%. Precision was 100% in both arms on this sample. All eight newly correct AI verdicts came from GenImage++, and one ARForensics verdict became incorrect. Zero false positives in 200 authentic examples leaves meaningful uncertainty about rare false alarms. Both endpoints scored every photo in the replacement sample. These data establish neither a serving-time improvement nor transfer to new generators.

The first attempt stopped after 101 paired files because the next original did not exist on the local share. It produced no aggregate. The committed availability amendment excluded that entire original selection before the replacement run. All replacement inputs passed SHA-256 verification before inference. This development replay used no v1 open rows, blind draw, model fitting or cutoff fitting.

## Reproduction

Use the v0.6.0 weights and sources from 1962dc97. Build two release binaries in distinct target directories from that commit. Apply this folder's `offset.patch` only to the candidate checkout before building. The patch reconstructs the experimental source used in the read and leaves ordinary builds of this research record at the control setting.

Run `python run.py /absolute/path/to/control /absolute/path/to/candidate /path/to/frozen-root` with Pillow 13.0.0 and the frozen calibration originals available. The script starts two localhost CPU servers. The availability amendment means different restored subsets can select different files. The accompanying sample hash list fixes the exact read independently of local availability.
