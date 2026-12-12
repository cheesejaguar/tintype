# Addendum 2: a start gate

Recorded 2026-12-12, before any of the nine is timed. `speed_run.py` and `mac_score.py` are unchanged.

- **The gate refuses instead of waiting.** [gate.py](gate.py) runs first and exits without timing anything if another
  unpaused job of the queue runs on this Mac, or a build, copy or backup, or any process above 50% of a processor. It also
  refuses when network or disk traffic is above 1 MB/s, the GPU is above 10% busy or the load is above 3, over 20 seconds.
  A frozen job holds memory but uses no processor, so it is allowed and named in the report.
- **During the run,** the checks of `speed_run.py` apply before every pass, and they wait.
- **The job takes the Mac's whole GPU and CPU allowance in the queue,** so the queue starts nothing beside it.
- **Smoke test:** each detector first scores the 100 warm-up photos once through the same script. It shows rows, errors and
  whether peak memory was recorded, and no times.
- **RAM disk:** filled beforehand, with every one of the 2,100 files checked by SHA-256.
