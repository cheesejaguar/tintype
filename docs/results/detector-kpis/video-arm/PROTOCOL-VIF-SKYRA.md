# Protocol: Skyra-RL's public weights on the ViF-Bench clips Tintype was read on

**Registered 2026-11-25 by the main session, after the user approved
the 16.6 GB download and the run. No Skyra score exists at
registration.** Drafted by the side session; the decisions on its open
points are in "Registration decisions" at the end, and they override
the draft text where the two differ. Facts about Skyra below come from its README
(read directly today) and from
[RUNNABLE-BASELINES.md](RUNNABLE-BASELINES.md) (a scouting agent's
reading); items marked *to confirm* must be settled from the repo's
code before registration.

## Why

Every Tintype-against-Skyra statement so far uses the paper's figure
(91.02 accuracy, 90.27 F1), which is for the authors' own run. This
measures the released Skyra-RL on the same 3,160 files Tintype was
scored on, so the two can be compared clip for clip, and checks
whether the public weights reproduce the paper.

## Data

ViF-Bench as already held: `A:\tintype-train\data\vid\vif` on the
5090 (3,161 files there: 3,160 clips and one other file, *to
confirm*), from `source_videos.zip` (SHA-256 `41e79dff…907a8`): 165
authentic clips and 2,995 generated clips from 19 generators, paired
by file name ([VIF-RESULT.md](VIF-RESULT.md)). The same clip list as
the Tintype reads; no clip added or dropped. This set is no longer
blind for Tintype (three reads), and Skyra's authors built it, so it
is their home benchmark.

## Detector, to be fixed at registration

- **Weights:** Hugging Face `JoeLeelyf/Skyra-RL` (16.6 GB, ungated,
  CC BY 4.0 per the README), on Qwen2.5-VL-7B. The revision hash is
  recorded at download.
- **Recipe: the repo's own, unchanged.** Frames by its
  `video_processor.py` (16 uniformly sampled frames, short side 256),
  its prompt and its answer parsing, from
  `eval/inference_end2end/` (`eval_vifbench.py`, which the README
  says reports paired balanced accuracy, recall and F1). The repo
  commit is recorded. All code that will run is read in full first.
- **Engine.** The README's path is vLLM, which does not run on
  native Windows. Order of preference, the first that works: (1)
  `eval_vifbench.py --local` under WSL2 on the 5090 if WSL2 with GPU
  is already set up there; (2) the repo's `eval/inference.py`
  (plain transformers, per the README's Qwen2.5-VL quick start) on
  Windows; (3) a thin wrapper that calls the repo's frame extraction,
  prompt construction and parsing and swaps only the generate call
  from vLLM to transformers. The engine used and any difference in
  decoding settings (temperature, max tokens, sampling) are recorded;
  decoding settings are copied from the repo, greedy if it is greedy.
  *To confirm:* which path the paper's 91.02 used.
- **Frame indices or timestamps.** The RA-Bench paper reports that
  Skyra's result there depends heavily on how frames are labelled in
  the prompt: mean balanced accuracy 69.5 with the official
  timestamps against 54.9 with frame indices, which it ties to clips
  ending at exactly 5.00 s. *To confirm from `model_engine.py` before
  registration:* which labelling the repo's ViF-Bench recipe uses.
  The run uses that one and does not change it. Whether ViF-Bench
  clips share a tell-tale duration by class is checked from file
  metadata alone (durations by generator and for authentic clips),
  before any Skyra score exists, and reported beside the result.
- **Decision:** the repo's parsed answer (Real or Fake). A clip
  whose answer cannot be parsed is counted as the repo's script
  counts it; the number of such clips is reported, and the headline
  is also given with them counted as wrong.
- **Skyra-SFT** (second 16.6 GB) only if the user approves it too;
  it is not needed for the comparison.

## Scoring, once

Run by an agent that computes nothing by label; the repo's own
`eval` output is not opened by it. One read, with a script committed
before the predictions exist, using the definition fixed in
[VIF-READ-PLAN.md](VIF-READ-PLAN.md) (generated is positive; each
generator against its own paired authentic clips; accuracy_g =
(recall_g + 1 − flagged_g) / 2; F1_g at equal class sizes; mean over
the 19 generators). The repo's own metric output is then compared
with ours; a difference above 0.5 points means the definitions
differ, and that is reported with both.

Tintype's rows are the stored decisions from the earlier reads, not
rescored: shipped default (76.48 accuracy / 65.49 F1 at v0.3.0; the
v0.4.0 figure if the main session has it), fused V6 (80.96 / 72.18)
and V11 (80.74 / 71.30).

## Readings, fixed before any score

**Reproduction.** With Skyra-RL's measured mean accuracy A and F1:

- "Reproduces the paper" if A is within 2.0 points of 91.02 and F1
  within 2.0 of 90.27.
- "Matches the user report" if A is within 2.0 of 77.31 and F1
  within 2.0 of 74.82 (issue 4; that report was on "the repo's 3,160
  clips", *to confirm* that this is ViF-Bench).
- Otherwise "neither", with the figures.

Whatever comes out, the measured figure is what Tintype is compared
with on these files; the paper's 91.02 stays quoted as published.

**Tintype against Skyra-RL as measured.** For each Tintype row, the
difference in mean accuracy and in mean F1, with a 95% interval from
a paired bootstrap (2,000 draws; authentic clips resampled by clip
id, generated clips resampled within each generator, the same draw
applied to both detectors).

- **Tintype ahead:** both intervals (accuracy and F1) lie wholly
  above zero.
- **Tintype behind:** both lie wholly below zero.
- **Not separated:** anything else, including one metric each way.

Also reported, without a bar: recall by generator for both, the
count of authentic clips flagged of 165, and the agreement table
(both right, only one right, both wrong) for generated clips, which
says whether the two miss the same clips.

**Speed, for context only:** seconds per clip for Skyra on the 5090,
beside Tintype's recorded per-clip time ([SPEED-V11.md](SPEED-V11.md)).
Different kinds of system; no bar.

## Cost

- **Disk:** 16.6 GB of weights plus a few GB for the environment
  (transformers, and vLLM if WSL2). Checked today: `A:` has 40.9 GB
  free, `X:` 202.7 GB. The weights and the Hugging Face cache go on
  `X:` (`HF_HOME` set there), leaving `A:` alone.
- **Memory:** about 17 GB for the weights in half precision plus
  working memory for 16 frames; it should fit in 32 GB only with no
  other job on the GPU (5.3 GB was in use by another job when
  checked). The run starts only when the main session says the GPU
  is free and "no python.exe running" holds.
- **Time:** unknown until timed. The model writes a reasoning
  passage per clip, so with plain transformers a rough guess is 10
  to 20 seconds a clip, 9 to 18 hours for 3,160 clips; vLLM under
  WSL2 would be several times faster. A timing pilot on 20 clips
  that are not in ViF-Bench (from the calibration set) comes first,
  and its predictions are not read by class. The run is resumable
  (the repo's script supports it).

## Limits, fixed now

- One run of one released checkpoint; the authors' own evaluation
  may have used a different engine or settings.
- ViF-Bench is Skyra's own benchmark and Skyra-RL was trained on the
  authors' ViF-CoT data from the same generators; Tintype was not.
  Each system as released.
- A language-model detector's answers can vary with decoding
  settings; only the repo's settings are run.
- 165 authentic clips: the flagged-authentic figure is coarse for
  both systems.
- If the result depends on a duration cue, as on RA-Bench, that
  bears on what Skyra's figure means, not on Tintype's.

## Open points for review

1. Engine: is WSL2 with GPU available on the 5090, or is the
   transformers path the only one?
2. Which Tintype row is primary: shipped, or fused V6?
3. Is the 2.0-point reproduction tolerance right?
4. Whether to run the frame-index variant as a labelled extra after
   the registered read (it would not change the reading).

## Settled from the repo's code and issue 4 (read directly, 2026-11-25; still a draft)

Read from `eval/inference_end2end/model_engine.py`,
`video_processor.py`, `eval_vifbench.py` on the repo's main branch
and from issue 4, by fetching the raw files; nothing was run.

- **Timestamps, not frame indices.** The user prompt begins "Here
  are the video frames and their corresponding timestamps" and lists
  each frame's time, computed as frame index divided by the file's
  frame rate. So the ViF-Bench recipe is the timestamp form, the one
  that scored high on RA-Bench and that the RA-Bench paper tied to a
  duration cue. The duration check by class from file metadata,
  already in this draft, therefore matters here.
- **Decoding:** temperature 0, top_p 1.0, up to 8,192 new tokens:
  greedy and deterministic. A transformers run copies these.
- **Frames:** 16 uniformly sampled, short side 256, Lanczos resize,
  saved as PNG, read with OpenCV.
- **Answer parsing:** "Fake" if the answer text contains "fake",
  else "Real" if it contains "real"; anything else is unparsed.
- **Metric:** per generator, each generated clip is paired with its
  authentic clip by name; scikit-learn's balanced accuracy, recall
  and F1 with generated as positive over those pairs; then the mean
  over generators. This is the same as the definition in
  [VIF-READ-PLAN.md](VIF-READ-PLAN.md), so the cross-check between
  the repo's output and our read should agree to rounding.
- **Issue 4 is on ViF-Bench:** the reporter used the repo's
  `test_index.json` (3,160 clips, 19 generators, about 165 pairs
  each), the repo's own pre-extracted 16 PNG frames, its prompt,
  greedy decoding and its scorer, at repo commit `51dc07cb`, with
  vLLM 0.10.0 on eight A100s. Result: Skyra-RL 77.31 accuracy /
  71.72 recall / 74.82 F1; Skyra-SFT 75.63 / 62.12 / 69.73; all
  3,160 answers parsed. So the 77.31 band in this draft is a like-for-
  like reference.
- **A choice this opens, for review:** the reporter fed the repo's
  pre-extracted frames. The run here could do the same (if those
  frames are in the ViF-Bench release already on the 5090) or
  extract frames from the clip files with `video_processor.py`. The
  draft proposes the pre-extracted frames as primary if present,
  since that is what the authors' script reads, and extraction from
  the files only if they are absent, stated either way.
- Still not known: which engine and settings produced the paper's
  91.02.

## Duration check, done ahead of any Skyra score (2026-11-25; file metadata only)

Script [vif_duration_check.py](vif_duration_check.py), output
[vif-duration-check.txt](vif-duration-check.txt). No detector is
involved; it reads duration, frame rate, frame count and size of all
3,160 clips.

- ViF-Bench is normalised: nearly every clip is 81 frames at 16
  frames a second, 5.06 s, 256 pixels high. That holds for all
  clips of 17 of the 19 generators.
- The authentic clips are not uniform: 97 of 165 are 5.06 s, **65
  are 5.00 s**, and 3 are shorter (2.69 s and up). No generated clip
  is 5.00 s. Sixty-five is also the number of HD-VILA clips in the
  set, so this is probably one source's clips cut one frame short
  (not verified by name here).
- Two generators stand out in format: HunyuanVideo-I2V (100 of 165
  clips at 24 frames a second, 5.04 s, 928x544, where everything
  else is 16 frames a second at 256 high) and Wan2.1-VACE (3 clips
  shorter than 5.06 s).

What this means for the comparison: a detector told each frame's
timestamp, as Skyra's prompt does, could tell that a 5.00 s clip is
authentic without looking at it. That cue covers at most 68 of the
165 authentic clips (41%) and identifies no generated clip except
through HunyuanVideo-I2V's odd format, so it could lower the
authentic-flagged rate but not raise recall. It is weaker than the
RA-Bench case (where generated clips ended at exactly 5.00 s), and
whether Skyra uses it is not known. Tintype's video path does not
take the clip's duration as an input, though frame size and rate
reach it through the frames themselves.

Proposed addition to the reading, for review: report Skyra's and
Tintype's authentic-flagged counts separately for the 97 authentic
clips of 5.06 s and the 68 others, without a bar.

## Registration decisions (main session, 2026-11-25, before any Skyra score)

1. **Engine: transformers on Windows**, not vLLM. WSL2 (Ubuntu 24.04)
   exists on the 5090 but has no vLLM; installing it is a further
   large third-party install. `skyra_run.py` imports the repository's
   own `video_processor.extract_frames_from_video`,
   `eval_vifbench.build_user_prompt` and `eval_vifbench.parse_answer`,
   reads `SYSTEM_PROMPT` from `model_engine.py` without importing it,
   and copies `model_engine.run_inference`'s message construction
   (min_pixels 224*224, max_pixels 1280*28*28 per frame, through
   `qwen_vl_utils.process_vision_info`, version 0.0.11, used from its
   source and not installed). Only the generate call changes: vLLM
   `temperature=0, top_p=1.0, max_tokens=8192` becomes transformers
   `do_sample=False, max_new_tokens=8192`, bfloat16, SDPA attention.
   Repository commit `51dc07cb`.
2. **Batching.** Clips are generated in batches with left padding.
   Batched and single bfloat16 greedy decoding can differ in rare
   tokens; the batch size is fixed after the timing pilot (20
   calibration clips, not ViF-Bench, answers not read by class) and
   stated in the result.
3. **Frames** are extracted from the clip files with the repository's
   `video_processor` (the authors' pre-extracted frames are not held
   here). Clips are the 3,160 of `list.tsv`, the same as Tintype's.
4. **Primary Tintype row: shipped v0.3.0**, the version users run.
   Fused V6 and V11 are reported under the same rule.
5. **Reproduction tolerance** stays at 2.0 points.
6. **Frame-index variant:** not run.
7. **Read script** `vif_skyra_read.py`, committed with this
   registration. It was checked against Tintype's stored decisions
   with no Skyra rows present and reproduces shipped 76.48 / 65.49, V6
   80.96 / 72.18 and V11 80.74 / 71.30. It is run once, and only when
   all 3,160 clips have a row. Headline: unparsed answers counted as
   Fake (as the repository's scorer counts them); also shown counted
   as wrong. Bootstrap seed 20261125.
8. **Speed** for context: Skyra's seconds per clip on the 5090 GPU
   from the run log; Tintype's on the Mac CPU from SPEED-FL.md. Not
   comparable machines; no bar.

## Pilot outcome and batch size (2026-11-25, before the ViF-Bench run)

Twenty calibration clips (not ViF-Bench; answers not read by class).
Three engine problems were found and fixed, none of which changes the
recipe: the released `config.json` (saved by transformers 4.56) needed
its duplicate nested `text_config` dropped for transformers 4.51 (all
729 weights load, none missing); loading straight to the GPU and
Windows' shared-memory fallback were avoided by loading on the CPU and
capping the allocator at 85% of the card; and the released
`generation_config.json` sets `use_cache: false`, a training leftover
that vLLM ignores, so the KV cache is turned on (without it each token
re-ran the whole 3,200-token prompt, about one token a second).

With those fixes, batch 1: 20 clips in 130 s (6.5 s a clip, peak 16.7
GB), every answer parsed, the first clip's answer identical across
runs. Batch 8 ran out of memory in the vision tower. **The run uses
batch 1**, which also matches vLLM's per-request processing most
closely. Expected time for 3,160 clips: about 5.7 hours.
