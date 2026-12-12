# Pilot: a model that reads 16 consecutive frames jointly

Registered before any window is extracted or any model trained.

**Question.** Every frame model so far reads frames one at a time and
is weak on image-to-video clips (held-out mean AUROC 0.928 for ViT-Base
arm F, 0.861 for V-L9). Does a video transformer that attends across
16 consecutive frames separate them better?

**Data.** The ViF-CoT training pairs, split as in `PILOT-V7.md`
(`md5(basename) % 5 == 0` held out). ViF-Bench is not touched.

**Input.** `extract_windows.py`: from each clip, two windows of 16
consecutive frames starting at 25% and 60% of its length, centre crop
224×224 with no resize, stored losslessly.

**Model.** `MCG-NJU/videomae-base-finetuned-kinetics` (public weights),
classifier replaced by one logit. `train_video.py`: 8 epochs, batch 8,
AdamW lr 2e-5 with cosine decay, weight decay 0.05, one of the two
windows at random per step, random horizontal flip, seed 1. One run;
no setting is changed after seeing held-out numbers.

**Read.** Held-out clip score = mean logit of its two windows. AUROC
of each generator against the held-out authentic clips, and recall at
the cutoff 1% of held-out authentic clips exceed. Also the same for
the sum of this model's and arm F's standardised clip scores.

**Bar.** Mean AUROC over the three image-to-video generators at least
0.948 for the model alone or for the sum with arm F. If met, a full
build (with GenVideo-side training and the guard bars) is registered
next. If not, the many-frame route is set aside.

**Known limit.** As in `PILOT-V8.md`, arm F began from a model with
earlier video training; this model sees only the ViF-CoT training
four fifths.
