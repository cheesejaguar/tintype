# Timing the JPEG quality lookup

Compare the lookup in 1962dc97 with a cache of the 100 IJG table sums computed by the same function. Hold the header parser, quality tie rule and detector fixed. This measures CPU time spent assigning a quality after the luminance table has been read. An HTTP request also pays for upload, decoding and inference.

Compile both modules with the same native rustc, edition 2021 and -O. In one process, time 2,048 lookups per arm per round on sums 64 + (i × 7919 mod 16257), for i from 0 through 2047. Pass inputs and outputs through black_box. Warm each arm with one sweep, then run ten paired sweeps, alternating which arm goes first. Report median nanoseconds per lookup and the range. Check every sum from 0 through 16,320 against the old rule and the boundaries for 16-bit tables. A mismatch rejects the change. This experiment measures neither model accuracy nor requests per second.
