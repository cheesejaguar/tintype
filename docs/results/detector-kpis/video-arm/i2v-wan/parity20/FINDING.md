# 20-step parity pilot: checks 2 and 3, and speed (written before the flag share was read)

**Clips:** 60 at 20 steps from training rows 0 to 59, made on 2026-11-26.
The protocol is [PROTOCOL-I2V-WAN.md](../../PROTOCOL-I2V-WAN.md),
section "Steps: the speed parity pilot".

## Check 2: frame count, rate and resolution

**Passes.** All 60 clips have 121 frames at 24 fps: 40 at 1280×704 and
20 at 704×1280, the pilot's resolutions.

## Check 3: contact sheets

[sheet20.jpg](sheet20.jpg) shows clips 0, 5, … 55 at 20 steps;
[sheet40.jpg](sheet40.jpg) shows the first 12 pilot clips at 40 steps.
Each has 8 evenly spaced frames per clip. On the sheets, portrait clips
appear narrow with black bars; that is only how the sheet lays them out.

**Both sets share the same artefacts:**
- **Intrusions:** the generic prompt often makes a person, frequently
  holding a camera, walk into the scene.
  - 20 steps: rows 1, 2, 6, 10 and 11.
  - 40 steps: rows 2, 4, 6, 9, 10 and 11.
- **Near-static clips:**
  - 20 steps: lemons and bungalow.
  - 40 steps: motorcycle and the black-and-white field.
- **Objects that merge or morph:**
  - 20 steps: the moth row, where an object grows through the wings, and
    the planes.
  - 40 steps: the figure rising out of the light trails.

**No artefact appears at 20 steps that the 40-step clips lack.** At this
thumbnail scale, neither set shows more blur than the other. **Passes**,
with the caveat that thumbnails cannot show fine blur.

## Speed: the reason for the pilot did not hold

| Steps | Median per clip | Clips timed |
|---|---|---|
| 20 | 640 s | 60 |
| 40 | 579 s | 40 |

20 steps is not faster on the 5090. The time per clip is dominated by
something other than the denoising steps, most likely VAE decode and
model offload. Halving the steps saves nothing.

## Check 1: flag share (read after the sections above were committed in f6a187a2)

Shipped v0.4.0 (`tintype batch --json`) flagged **28 of 60 (46.7%,
Wilson 95% interval 34.6 to 59.1%)**. That is within the 40-step pilot's
interval of 42.5 to 66.9%, so **check 1 passes**. No clip failed to
decode. Per-clip rows are in `p20-v040.jsonl`.

**All three checks pass**, and the registered rule allows 20 steps.
Because 20 steps is not faster, the protocol's amendment 3 keeps 40
steps for every remaining clip.
