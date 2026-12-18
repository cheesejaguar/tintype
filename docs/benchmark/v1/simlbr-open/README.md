# Checking the SimLBR open result

[Results](RESULT.md) · [Protocol](PROTOCOL.md) · [Aggregate](result.json)

This run covered the open sample only. No protected images, predictions,
local inputs, model weights, access tokens or per-file outputs are part
of this report.

From this directory, run `python3 -IB test_simlbr.py` for the synthetic
checks. To verify the published counts, intervals and table text against
the aggregate, run `python3 -IB verify_report.py`. Neither command runs
a detector or opens a benchmark split.

The open accuracy implementation and the [M6 timings](../speed/simlbr/RESULT.md)
use the same head and backbone. The accuracy measurement used a 5090
with float32 predictions and a fixed threshold. The M6 measures the time
to process a separate ordered batch. Neither measurement substitutes for
the other.

The worker used the exact registered adapter, settings, weights and
input manifests. Its inventory records the original runner's SHA-256
as `842b113f8a91e4f770992a5bf09ee1d5167aa5a4161e3f20669730dc55ddc60b`.
For publication the single absolute worker directory in `open_run.py`
was replaced with the parent of the run folder. This changes the runner
file hash. Its source checks, scoring operations and original stop time
remain intact. Do not use it to resume or append to the completed run.
An independent assessment would require separate input access, approved
DINOv3 access and its own registration.
