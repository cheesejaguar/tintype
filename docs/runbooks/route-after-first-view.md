# Does an early exit make a second opinion redundant?

The November policy comparison measured a narrower logit band. Another signal is already available when the first network exits: how many views it needed. If a photo stopped after its first view, try keeping that verdict even when its logit is inside the second network's band.

## Protocol

Use only the committed, previously reported WS3 test score archives from 864ce982. This is a development replay of the historical model. Every photo has a first-stage logit, a count of scored views and a separately measured Community Forensics logit. Use the historical scale and bias, the historical strict band (−7, 0.5), and its original fusion and zero-logit decision threshold. Pair all rows by exact path and check their labels. Require the control to reproduce every archived two-stage verdict before reporting.

The single candidate skips the second opinion on one-view exits. Include every row and report TP, FP, FN, TN, precision, recall, second-network calls and paired verdict flips. The candidate advances to a current-model serving trial only if it saves at least 10% of baseline second-network calls, loses at most 0.25 percentage points of recall, and loses at most 0.10 points of precision. Those limits are engineering choices. This replay uses point estimates and cannot qualify a release. Calls avoided measure workload. The speculative GPU schedule can start work before the first network finishes, so an HTTP latency claim requires a separate timed implementation.
