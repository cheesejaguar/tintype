# Timing the JPEG quality lookup

Compare the lookup in 1962dc97 with a cache of the 100 IJG table sums computed by the same function. Hold the header parser, quality tie rule and detector fixed. This measures CPU time spent assigning a quality after the luminance table has been read. An HTTP request also pays for upload, decoding and inference.

Compile both modules with the same native rustc, edition 2021 and -O. In one process, time 2,048 lookups per arm per round on sums 64 + (i × 7919 mod 16257), for i from 0 through 2047. Pass inputs and outputs through black_box. Warm each arm with one sweep, then run ten paired sweeps, alternating which arm goes first. Report median nanoseconds per lookup and the range. Check every sum from 0 through 16,320 against the old rule and the boundaries for 16-bit tables. A mismatch rejects the change. This experiment measures neither model accuracy nor requests per second.

## Local HTTP check

Before measuring either server, fix the workload to the repository's share.jpg in four successive POST requests after one warm-up, at batch sizes 1 and 16. Use release binaries, identical bundled weights and the CPU device on this machine. Run four paired rounds, alternating control-first and candidate-first. Use one resident server per arm per round. Measure wall time from POST through the completed response, require HTTP 200, and compare every JSON result with the first control response for its batch size. Report the median of the four round medians for each arm and the paired differences. Treat overlapping or inconsistent rounds as inconclusive. This small repeated-file localhost workload does not measure production traffic or GPU throughput.

## Result

The optimized Rust lookup on this Apple silicon Mac took a median **4.09 ns** (round range 3.58–6.49 ns). The original took **13,960.56 ns** (13,785.73–14,378.58 ns). All tested sums produced identical qualities. The first lookup initializes the cache. The timing measures subsequent calls. Toolchain was rustc 1.99.1.

Every HTTP result matched, including the warm-ups. In each column below, times are milliseconds per request. The paired differences change sign for both batch sizes. The HTTP trial therefore establishes no end-to-end speedup.

| Files | Control, median of medians | Cache, median of medians | Cache minus control, paired round medians |
|---|---:|---:|---|
| 1 | 80.17 | 80.02 | −0.15, −0.19, +0.11, +0.05 |
| 16 | 747.34 | 747.99 | +0.58, +1.97, −8.60, +0.08 |

The servers used four Rayon threads and the bundled CPU models. Source and candidate binaries were separately rebuilt and their hashes differed before the HTTP check.
