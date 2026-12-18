# Why the original Jura speed comparison stopped

December 18, 2026. The [registered comparison](../PROTOCOL.md)
required the same decision or missing response for every input as
in the [open accuracy test](../../../jura-trace/RESULT.md). The first
batch failed that check. We have no verified Jura time from that run.

We verified the signed app, model identifiers, input hashes and both
archived answer files. The 100 warm-up decisions agreed. The client
returned 2,000 entries for the timed sample. At least one differed
from its archived outcome. The driver stopped before logging a time.
It did not keep the response vector. We cannot determine the exact
number or identity of the differences in that attempt.

## What the diagnostic established

We registered a [separate diagnostic](PROTOCOL.md) before checking
coverage. Of the 2,000 archived responses, three were degraded and
one was missing a complete check. None of the 100 warm-up responses
were missing. In one fresh service session using the same client,
three of those four previously missing inputs received a complete
decision with no synthetic flag. One remained unanswered. That
change triggered the stop rule. We made no other diagnostic calls.

This establishes a change in coverage. It cannot establish whether
any previously answered input changed in the failed pass. We left
all original accuracy counts, scores, errors and ranks unchanged.

## Earlier observations

The Apple M6 had 32 GiB of unified memory and ran macOS 27.2
(26B123). Six scheduled starts failed the idle checks. The next
start passed with load 1.91, GPU 0%, network 0.05 MB/s and disk
0.99 MB/s. The run logged two waits for the GPU. Three paused
jobs remained in memory or on hold. There were no checkpoint
transfers. The scheduler recorded one 4,961-byte receipt and an
overlap of less than one second with the next job at shutdown.

Tintype v0.6.0 finished its [first control pass](first-control.tsv) with 2,000 results,
no errors, 1.671 ms per input and a peak footprint of 1,944.7 MB.
The preceding load was 1.93 and GPU use was 0%. That is one
observation. It supplies neither a median nor a paired ranking.
No result from the stopped job or the diagnostic enters the speed
table.
