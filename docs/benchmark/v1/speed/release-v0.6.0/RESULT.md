# Result: v0.6.0's release candidate passes the release parity gate

The protocol is [PROTOCOL.md](PROTOCOL.md), registered in f9d9fcb3 before any file was scored. The gate ran once, from 14:50:26 to 15:04:59 on 2026-12-02 ([parity_all.txt](parity_all.txt)).

## Binaries

| | Source | SHA-256 |
|---|---|---|
| **B** | the release candidate, 2ac779a7 (`tintype 0.6.0`) | 7871ad82f09174ae… |
| **C** | #75's gated binary | 10183fdb36cc91dc… |

Both ran with this branch's `models/`, which are the release's.

## The gate passed

- **Files:** all 24,961 open-split files, staged from `data/fresh10` in 100 chunks of 250. Every SHA-256 matched the manifest, and no copy was retried.
- **`batch`:** 0 rows differ, and every chunk's standard output is byte-identical.
- **Served results:** 0 of 24,961 differ.
- **Serve against `batch`:** 4 disagreements, the same 2 files for both binaries:
  - `sofake-ood/test_image-00010-of-00046/0000775.png`;
  - `sofake-ood/test_image-00025-of-00046/0001760.jpg`.

  `serve` refuses these photos at its 50-megapixel limit. They are the same two as in the gates of #71, #72 and #75.

So the four dependency updates of #74 and the version bump change no row and no served result.

## Notes

- **Server log:** each server printed `Failed to import MPS module` eight times at start-up, for both binaries. The same line is in earlier gates' server logs, `../drain-fill/` and `../gpu-fed-2/`. Both servers then scored every request.
- **Shared GPU:** photo-precision's scoring shared the GPU during the gate. Nothing here is timed, so this changes no result.
