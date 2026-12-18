# Investigating a decision mismatch in the Jura speed run

December 18, 2026. A diagnostic for the [registered M6 comparison](../PROTOCOL.md).
The first Tintype sample completed. The first Jura warm-up agreed with the
archived decisions. The full client returned a response for every path.
The check against the open run failed before a Jura time could be recorded.
The driver did not save the returned vector. We cannot infer which files
differed or how many from this failure. Retain the original file, including
the completed Tintype observation. No change to the accuracy results.

## Scope and fixed checks

One possible cause is a previously unavailable response becoming
available. Others are a new failed response or a different synthetic
decision. Look for these separately. Do not read labels, calculate
accuracy, tune decisions, replace missing outputs, time these checks or
go outside the original ordered 2,000 sample and 100 warm-up paths.
Use the same RAM disk, signed binary, hardware, model, restricted network,
deep mode, thresholds, input hashes and pinned open archives. Check
every path, counting repeated bytes separately.

1. Before any further inference, verify the input and archive hashes
   and count the old errors by reason. Check the two archived maps
   agree in the required order. Keep each named input and response private.
2. If the sample contains any prior failures, check just those using
   the registered client in one fresh session. If any now give a
   decision, the missing responses have changed. Stop at that evidence
   of inconsistent coverage. This cannot identify every difference in
   the lost vector. Do not use a new answer to fill an old error.
3. Otherwise make at most one diagnostic pass with the same batch driver,
   first checking its 100 warm-up decisions. Count transitions among no
   result, flag and no flag. For at most eight changed entries in order,
   verify each once using an individual client request in a fresh service
   to distinguish persistent differences from unstable results. If the
   full set agrees this time, report that the discrepancy could not be
   reproduced. Keep all diagnostic timings out of the public comparison.

Use the scheduler and occupy the Mini for the inference checks.
Limit the diagnostic to 35 minutes, outside backup and public timing.
No accuracy read. No new timing attempt here. Withhold the speed
ranking on any unresolved difference. Only a documented correction
of the cause could permit a new attempt under the existing protocol.
Leave the protected set closed. Publish aggregate evidence only.
