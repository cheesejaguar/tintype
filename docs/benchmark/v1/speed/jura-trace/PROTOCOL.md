# Jura Trace 1.3.0 and Tintype 0.6.0 on the Apple M6

Registered on December 17, 2026, before any speed pass. The request is
to fill the Speed table. [Jura's open-split study](../../jura-trace/RESULT.md)
already measured accuracy. Its wall times included interruptions,
concurrent work and retries and are ineligible here.

## Conditions

Use [the same comparison](../leaderboard-nine/PROTOCOL.md), its
[control and RAM disk](../leaderboard-nine/ADDENDUM-1.md) and its
[idle check](../leaderboard-nine/ADDENDUM-2.md). Reserve all six Mac
CPU slots and the Apple GPU. No concurrent local training, backup,
bulk transfers or other GPU work. Check the machine before each pass.
A start refusal records no timing. Record the three stopped controller
jobs if they remain suspended. Keep the daily backup window free.

* Verify the open manifest, the ordered first 2,000 paths and next
  100 paths sorted by SHA-256 then path, their contents and the exact
  RAM disk inventory. Keep duplicate content at distinct paths.
  Job 4528 checked all 2,100 paths. Use no blind, private or new inputs.
* Tintype uses the release binary 7871ad82 and its shipped models and
  defaults, with the existing batch runner. Jura uses the same verified,
  signed Apple Silicon app and deep-mode decision as the
  [open protocol](../../jura-trace/PROTOCOL.md). Use the full local
  service and bundled command-line client, including the additional
  checks run in deep mode. No component-only substitute. Restrict
  networking to this machine. Leave engine placement at app defaults.
* Use two concurrent Jura services as in the open run. Split by alternating
  paths. Pass explicit path lists to the client's native multi-file
  command. Each service runs at most 250 requests per process because
  memory grew in the open run. Count every process and model start,
  decode, response and shutdown in the time. Use two threads only to
  feed these processes. Do not reuse services between passes. Do not
  count fixtures or an extra scan of image bytes in a timed pass.
* First check the client's multi-file handling on the app's examples,
  then check all 100 warm-up results against the archived open decisions
  by digest and path suffix. Require exact decisions and coverage before
  timing. Keep all response details private. No new accuracy reading.

## Timing and reporting

Run Tintype then Jura, Jura then Tintype, Tintype then Jura. Before each
timed pass run the same detector once on the 100 warm-up paths. Use
wall time from process launch through exit. For Jura include the complete
batch driver process. Report milliseconds per input using all 2,000
paths, three rounds and their median, throughput from the median,
coverage, errors, preceding load and GPU activity. Record peak memory
only where the same single-process measurement is available. A client
alone cannot represent Jura's services.

Require exactly one response per path, unchanged mode, hashes, model
versions, thresholds and decisions against the archived run. Count
unsupported or incomplete responses as errors. Do not report a ranking
for an unexplained change in coverage or decisions. A broken service,
bad digest, incomplete run or missing paths stops the run. Keep
finished passes, disclose any interruption, and retry only a failed
detector from its first round after fixing the cause. No selection of
faster repeats. Report a win only if every round beats every round of
the other detector in this block. Leave the existing website control
unchanged and flag any difference of more than 10% in the two control
medians. Publish aggregate evidence only.
