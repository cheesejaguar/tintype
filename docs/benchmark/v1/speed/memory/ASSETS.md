# Archived runners

We recorded the private inventory before staging. SHA-256
`c2904b3bcf5bd62a53d590948d422818d0645034b3ecf8d6e8ead0ce6f8bf478`
covers 21,168 build, weight, manifest, library and link entries.
[Asset checks](assets.py) identify the original binary and checkpoint
digests. We remapped only the storage paths and checked the
content, the reference manifests and the 2,100 original loader links.
Keep the archived paths and per-file keys private.

The original speed run had the GPTTrace weights on a RAM disk. Here
the identical weights are on the external data volume. The Tintype
executable is the archived build on the external SSD. Image input
remains on the RAM disk. Each detector uses the released settings from
[the matched run](../more-detectors/PROTOCOL.md). The reference
runners use their own original binary. The five AIGIBench commands
use the archived Python 3.12 environment, Torch 2.15.0, torchvision
0.29.2, the same loaders, scores, batch size and eight workers.
No speed comparison comes from these supplementary runs.

## Repeating the checks

Use absolute paths for the four local settings. Set `M6_ARCHIVE_ROOT`
to the directory containing the archived RAM disks and saved programs,
`M6_GPTTRACE_RUNNER` to the archived GPTTrace executable,
`M6_GPTTRACE_WEIGHTS` to the checkpoint file and `M6_ARCHIVE_PYTHON`
to the Python 3.12 interpreter used by the archived environment.
The published scripts read these paths from the environment. All recorded
hashes, argument lists, integrity tests and timing checks stay fixed.
The directory layout and private inventory are required to repeat
this run. The inventory includes individual input locations and
loader links and is excluded from the published material.
