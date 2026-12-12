# Addendum 2: SPAI's largest photos get their second try

Recorded 2026-12-12 at about 07:50 PST. All 14 detectors have finished their run on the open split. Only row counts,
duplicates and error types have been looked at, and no score or accuracy figure.

- **What happened.** 189 of SPAI's 24,957 files ended as out-of-memory errors. All are photos of 12 megapixels or more. The
  other 13 detectors have no errors.
- **The fault is in the adapter.** The protocol gives an image that doesn't fit in GPU memory a second try. The SPAI adapter
  had none, so these errors aren't the registered outcome.
- **The second try.** The protocol names the CPU. For SPAI it is the GPU again, with 50 patches at a time instead of the
  configuration's 400. SPAI's network treats each patch by itself at that stage and combines them afterwards, so the group
  size changes memory use and not the calculation. A CPU pass would need more memory than the machine can spare while
  other jobs run.
- **Check first.** The job starts by scoring the 12 largest check images both ways and printing the largest difference.
- **Only those 189 files are run.** The 24,768 scores already saved are kept. A file that fails again is an error, as
  registered.
- **The read waits.** All 14 detectors are read together, once, after these files are in.

## Outcome, recorded before the read

All 189 files have a score, with no errors. The merged file holds the 24,768 first-run scores unchanged plus these 189.

**The two group sizes agree less closely than I expected.** On the 12 largest check images, the largest difference in the
logit is 0.66, on a photo scoring about −55.9 (1.2% of its value, and far from the cutoff). In exact arithmetic the group
size changes nothing, so this is numerical, but I haven't traced it further. The statement above that it doesn't change the
calculation is true only up to that. 23 of the 189 files score within 0.66 of the cutoff, counted without labels. So at most
23 verdicts out of 24,961 could depend on the group size, under 0.1% of the files.
