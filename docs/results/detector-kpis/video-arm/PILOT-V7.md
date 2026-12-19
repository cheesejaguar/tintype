# Pilot: frame differences as input (exploratory, registered 2026-11-24)

## Why

[RESULT-V6.md](RESULT-V6.md): after training on ViF-CoT-4K the frame
model still misses clips generated from a real first frame. A check on
the training set itself (not registered, run after the result) showed
V-B6 separates its own training clips almost perfectly (AUROC 0.997 to
1.000 per generator) but the same generators' test clips much less
(0.82 to 0.89 on the image-to-video ones): it memorised rather than
learned something that carries over. The clips are 256 px high, so no
resolution was lost. A single frame of such a clip is close to a real
photo; the hypothesis is that the motion is not.

## Design

ViF-CoT-4K only, split by pair name (`md5(name) % 5 == 0` held out,
about 20%; a real clip and its generated versions stay on one side).
Two arms, same start (V-B4, which never saw ViF-CoT), same settings
(`--size 224 --epochs 3 --batch 64 --lr 2e-5 --p-dist 0.3 --seed 1`),
eight positions per clip:

- **F**: frames (the existing training frames).
- **D**: differences of two consecutive frames at the same eight
  positions (`ffmpeg tblend=all_mode=grainextract`: frame minus the
  previous one, plus 128), stored as PNG.

Read on the held-out pairs: per generator, AUROC of the clip score
(mean of eight) against the held-out authentic clips, and recall at
the cutoff that flags 1% of them. No ViF-Bench read. No bar; this
decides whether a registered arm with difference input is worth
building (it would need differences for all training clips). Sign of
worth: D above F by at least 0.05 AUROC on the image-to-video
generators' mean.

Limits: held-out pairs come from the same sources and generators as
training, so this measures carry-over to new clips, not to new
generators; about 700 held-out authentic clips, so the 1% cutoff
rests on 7.
