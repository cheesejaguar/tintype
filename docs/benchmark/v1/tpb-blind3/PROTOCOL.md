# Protocol: a third blind draw (blind-3), with a face-swap supplement

Registered 2026-11-29, before any blind-3 file is listed, fetched or
scored, and before the face-swap supplement is scored.

## Why

**The user's decision (2026-11-29).** The user chose to re-judge land26
RETRAIN-7's A25 on a fresh blind draw. A25 had passed gates 1 and 3 and
missed gate 2 by 0.75 points
(land26 `RESULT.md`, RETRAIN-7, in the research records; not on main).
The user's yes covers:
- building the draw, which means reading the earlier blind manifests
  (paths and hashes only);
- registering A25 against v0.6.0 and GPTTrace;
- reading it once;
- a v0.6.x PR if A25 passes.

**What the earlier blind sets can no longer do:**
- Blind-2 and the land26 blind set have each been read three times.
- The precision claim against GPTTrace has also never cleared:
  - on blind-2, Tintype at `t*` was +0.12 [−0.00, +0.25] on precision;
  - on TPB v1's blind split, it was +0.19 [−0.02, +0.41].
- A fresh draw tests both questions once.

**Why there is a face-swap supplement.** A25 failed on
`classic-deepfake`, the FF++ Deepfakes frames in CNNDetection's test
set. Blind-2 took every unused file of that set (907 real, 1,198 fake),
so a TPB draw can't test it again. The supplement is FaceForensics++'s
own test split, face-cropped. It is on the share and has never been used
in designing, training or selecting any land26 candidate.

## Part 1: blind-3, from TPB v1's sources

**Selection:** blind-2's rules (blind-2's `PROTOCOL.md` and
`build_blind2.py`, in the research records; not on main), with these changes,
in [build_blind3.py](build_blind3.py):

1. **Unused** also excludes blind-2, in the same three ways as blind-1:
   - its member paths;
   - their CRC-32 and size, wherever they appear in any of the archives;
   - its SHA-256 hashes.
2. **How many:** per set and class, up to 3 × the open split's count.
   - If fewer unused files remain, take all of them.
   - If fewer than 100 remain in either class, drop the set and report it.
     `classic-deepfake` will be dropped this way.
3. **So-Fake-OOD:** six shards, all kept rows. They are the three lowest-
   and three highest-numbered shards (of 00000 to 00045) that none of
   these has read:
   - any `sofake_ood` call or `*_SOFAKE_SHARDS` constant in `src/plans.rs`
     of the release, the v0.5.0 checkout or the research branch;
   - the open split, blind-1 or blind-2.

   The builder computes the six and prints them before fetching.
4. **Training duplicates:** as blind-2. The size table is rebuilt over
   every training store on the share as it is today, so it includes
   land26store and or26store.
5. **Files:** stored as fetched, under
   `/Volumes/veracity-data/data/tpb-blind3/`.

The manifest and the build report are committed before any blind-3 file
is scored.

## Part 2: the face-swap supplement (FS-3)

**Files:** `data/store/ffpp-face/manifest.test.tsv`: 3,360 face crops.
- 560 originals;
- 560 each of Deepfakes, FaceSwap, Face2Face, NeuralTextures and
  FaceShifter.

**Checks before scoring** ([build_fs3.py](build_fs3.py)):
- **Earlier evaluation sets:** every file's SHA-256 is checked against
  TPB v1's open split, blind-1, blind-2 and blind-3. Hits are dropped.
- **Training:** an exact-overlap check against the photo training mix that
  shipped and A25 trained on: armL2's photo manifests, or26store and
  land26store, matched by size, then bytes. Hits are dropped.
- **Shared videos, reported only:** the FF++ video ids that FS-3 shares
  with `classic-deepfake`'s rows in the open split, blind-1 and blind-2.
  CNNDetection's member names begin with the FF++ video id.

**Its history:**
- Earlier face-model work read this split (FACE-SHIP and FACE-MODEL).
- The opt-in face check trained on FF++'s train split.
- No photo-network candidate, land26 or otherwise, was designed, trained
  or selected on it.

**Licence:** FaceForensics++ is research use only. It is used here for
evaluation only, and nothing trains on it.

## Detectors (each runs once, on blind-3 and FS-3 together)

| Name | How it runs | Flagged when |
|---|---|---|
| `v050` | Tintype v0.5.0 release build (`wt-pr55`, 112e4967), `batch --json`, with its models | score > 0.5 |
| `v050_t*` | the same scores | score > 0.897199 (`t*`, fitted on the open split on 2026-11-27) |
| `v060` | Tintype v0.6.0 release build (main 3509325b; #64 leaves every row unchanged), `batch --json`, with its models | score > 0.5 (its JPEG rule is inside the score) |
| `gpttrace` | GPTTrace flag-pec-v3, research build `batch --json --gpttrace`, pinned weights `e5e2423e` | σ(logit − 3.562) > 0.5 |
| `A25` | RETRAIN-7's A25 (`runs/land26fz10/cand-A25`), research build `score` with the commfor-384 second opinion | score > 0.976620 (its joint clean cutoff) |

**Unscored files:** a file that any run fails to score is dropped from
every comparison, and the count is reported.

## Metrics

These are TPB's `metrics()` and `bootstrap()`, as in blind-2:
- 2,000 draws, seed 20261125;
- real and generated files resampled separately;
- paired between detectors.

Pooled and per set. FS-3's five manipulations are five sets that share
its 560 originals.

## Bars

**Bar A: A25's gate on blind-3**, against `v050` (RETRAIN-7's gate 2):
- pooled recall doesn't fall with its interval below zero;
- pooled precision doesn't fall with its interval below zero;
- no set's recall falls more than 2 points with its interval below zero.

**Bar B: A25's face-swap gate on FS-3**, against `v050`:
- for each of the five manipulations, recall doesn't fall more than 2
  points with its interval below zero;
- FS-3's pooled precision doesn't fall with its interval below zero.

**Bar C: the precision claim**, on blind-3 only:
- `v050_t*` minus `gpttrace` has paired 95% intervals above zero for
  **both** precision and recall.

**Reported, no bar:**
- `v060` − `gpttrace` and `A25` − `gpttrace`, on precision and recall;
- `A25` − `v060`;
- `v060` − `v050`;
- recall at 1% FPR for each detector.

## Afterwards

**If bars A and B both pass:**
- A25 goes to a PR as the v0.6.x photo model, unmerged until the user
  says yes.
- The release applies its cutoff as a logit shift after the second
  opinion.
- Its JPEG rule and its fast, sensitive and strict profiles need their
  own registered refits before that PR can merge.

**Otherwise:** A25 is not shipped, and the result is logged.

**If bar C passes:** the README and website may say that, at a cutoff
matched on the open split to GPTTrace's false flags, Tintype beats
GPTTrace in both precision and recall on this blind draw. Changing the
public copy is a merge to main, and needs the user's yes.

**Score once, read once.** A failure before any metric is printed may be
fixed and rerun, and is disclosed. `t*` and A25's cutoff are not
refitted on blind-3.
