# Protocol: decode a photo once for both networks

Registered 2026-11-28, before any parity run or timing of this change.

## The change

Today a photo the second opinion is asked about is decoded twice.
- The first stage decodes it, cuts its views and drops it.
- The Community Forensics network then reads and decodes the same file
  again.

That happens in all three paths:
- `batch`, in `Detector::score_files_adaptive_with_second`;
- `detect`, through `photo_second_opinion_with`;
- `serve`, in `score_uploads`.

In the TPB v1 speed sample, 516 of 2,000 photos (25.8%) go to the second
opinion. A 23 MP camera JPEG in the band spent 126–140 ms decoding in
`detect`, two decodes of about 65 ms each, out of 0.30–0.34 s in all
(`TINTYPE_STATS=1`, release build of main 3509325b, on a shared
machine).

With this change, the first stage keeps a copy of each decoded photo
(`detector::KeptPhotos`) until its first verdict.
- **Not asked about:** the copy is dropped.
- **Asked about:** the second stage takes the copy instead of decoding
  the file.
- **Bounded:** at most `SECOND_KEPT_BYTES` (512 MB) of pixels per batch
  chunk or `detect` call, and `SERVE_KEPT_BYTES` (160 MB) per `serve`
  request. A photo that does not fit is decoded again, as before.

The pixels are the same either way. So no view, logit, score or verdict
changes; only how often a file is decoded.

## Binaries

- **B:** main at 3509325b, `cargo build --release --locked`.
- **D:** this branch.
- Both run with this branch's `models/`, as main ships them.

## Gates

1. **Unit test:** `kept_photos_stay_within_their_budget_and_are_taken_once`
   passes.
2. **Rows, batch:** `batch --json` lines of B and D are byte-identical:
   - on the speed sample (2,000 files) and its warm-up set (100);
   - on the large cohort (below);
   - on the warm-up set with `--all-views`, `--fast`, `--strict` and
     `--sensitive`.
3. **Rows, detect:** `detect --json` output of B and D is byte-identical.
   This is on 16 single photos: 8 in the band and 8 outside it, picked by
   B's speed-sample rows. They are the 4 largest and 4 at the median
   file size of each group.
4. **Rows, serve:** the two servers give the same results on the speed
   sample, sent 16 files to a request: score, verdict, views,
   `jpeg_quality` and `second_opinion`, compared as JSON.
5. **Speed:** on a RAM disk with each binary's own GPU cache, and the GPU
   idle as the speed protocols require (other jobs are recorded).
   - **(a) `detect` on the 8 in-band photos of gate 3:** seven
     alternating rounds per photo. Reported is the median per photo and
     the median of the per-photo ratios D / B.
   - **(b) `batch` on the speed sample:** seven interleaved rounds, with
     `docs/jpeg-rule/speed_ab.py`'s method.
   - **(c) `batch` on the large cohort:** five interleaved rounds.
   - **Peak memory:** `/usr/bin/time -l`'s maximum resident set size for
     (b) and (c), one run each.

**The large cohort:** the 100 largest JPEGs of
`docs/benchmark/v1/open.tsv.gz` by bytes (3.7 to 20 MB; 99 from
sofake-ood). Its files are checked by SHA-256 when staged.

**Kept if:**
- gates 1–4 pass;
- D is faster on (a), with median ratio below 1;
- D is not slower than B on (b) or (c) by more than 2%;
- D's peak memory on (b) and (c) is at most B's plus the kept budget
  (512 MB).

On the GPU-bound speed sample, (b) is expected to be a wash: the time
saved is CPU time, and the CPU there is not the limit. (a) and (c) are
where it should show.
