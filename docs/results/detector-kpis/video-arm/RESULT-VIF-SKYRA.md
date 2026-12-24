# Skyra-RL on ViF-Bench: result (2026-11-25)

The protocol is [PROTOCOL-VIF-SKYRA.md](PROTOCOL-VIF-SKYRA.md), registered
in 1a1a0b38 and fixed in dcf940c0 before any Skyra score existed.
[vif_skyra_read.py](vif_skyra_read.py) ran once, when all 3,160 clips had
an answer. Its output is [vif-skyra-read.txt](vif-skyra-read.txt).

**The run was interrupted once.** The RTX 5090 rebooted for Windows Update
at 13:22, when 1,002 clips were answered. The runner skips clips that
already have an answer, and the output file ended on a complete line, so
it was restarted at 16:40 and answered the other 2,158. No clip was
answered twice, and the read found no clip without an answer.

## Does the public checkpoint reproduce the paper?

**No. It matches the user report in issue 4.** Mean over the 19
generators, unparsed answers counted as Fake, as the repository's scorer
counts them:

| | Accuracy | F1 |
|---|---|---|
| Skyra-RL as run here | **76.80** | **74.50** |
| Paper | 91.02 | 90.27 |
| Issue 4 (the repository's 3,160 clips) | 77.31 | 74.82 |

Both figures are within the registered 2.0 points of issue 4. They are 14
and 16 points below the paper. The repository's own scorer, run as a
cross-check, gives 76.76 and 74.45. Every answer parsed, so counting
unparsed answers as wrong changes nothing.

## Against Tintype

| | Accuracy | Recall | F1 | Authentic clips flagged (of 165) |
|---|---|---|---|---|
| Skyra-RL | 76.80 | 72.10 | **74.50** | 29 |
| Tintype shipped v0.3.0 | 76.48 | 56.58 | 65.49 | 6 |
| Tintype fused V6 | **80.96** | 63.69 | 72.18 | 3 |
| Tintype fused V11 | 80.74 | 62.70 | 71.30 | **2** |

Paired bootstrap of Tintype − Skyra-RL (2,000 draws), 95% intervals:

| | Accuracy | F1 | Registered reading |
|---|---|---|---|
| Shipped v0.3.0 | −0.32 (−3.95 to +3.23) | −9.01 (−12.28 to −5.94) | not separated |
| Fused V6 | +4.16 (+0.81 to +7.49) | −2.32 (−5.43 to +0.59) | not separated |
| Fused V11 | +3.94 (+0.64 to +7.21) | −3.20 (−6.18 to −0.31) | not separated |

The registered rule needs both intervals on the same side of zero. So no
Tintype variant is ahead of or behind Skyra-RL on ViF-Bench.
- The fused variants are ahead on accuracy.
- The shipped model is behind on F1, and V11 is just behind on F1.

### What the averages hide

- **Real clips flagged.** All of Skyra-RL's 29 wrongly flagged authentic
  clips are among the 97 that last 5.06 s; it flags none of the other 68.
  Its false alarms follow a property those clips share, not content
  spread across the set. Tintype's 2 to 6 are split between the two
  groups.
- **Recall by generator splits sharply.**
  - Skyra-RL finds far more image-to-video clips: HunyuanVideo-I2V 98% vs
    13–25%, Wan2.2-I2V 53% vs 11–17%, SkyReels-I2V 60% vs 18–24%.
  - It also finds more Runway Gen-4 Turbo (69% vs 22–34%), Sora 2 (57% vs
    28–32%) and CogVideoX 1.5 (98% vs 63–79%).
  - Tintype finds more HunyuanVideo (89–97% vs 74%), SkyReels-V2 (87–96% vs
    72%), Wan2.2-TI2V-5B-T (85–94% vs 56%), Pika 2 and PixVerse 4.5.

## Speed (context only, as registered)

| System | Seconds per clip | Hardware |
|---|---|---|
| Skyra-RL | 8.03 for the first 1,002 clips, then 8.35 for the remaining 2,158 | RTX 5090, batch 1, plain transformers |
| Tintype shipped v0.3.0 | 0.26 to 0.68 ([SPEED-V11.md](SPEED-V11.md), [SPEED-FL.md](SPEED-FL.md)) | Apple M6, files read from the network volume |

These figures come from different machines and are not a matched
comparison. Skyra-RL takes roughly 12 to 30 times as long per clip.

## Reading

- **Reproduction.** The public Skyra-RL checkpoint does not reproduce
  the paper's ViF-Bench numbers. It reproduces the independent report in
  issue 4 to within half a point.
- **Accuracy and F1.** Against that measured checkpoint, Tintype is not
  separated under the registered rule. The fused research variants lead
  on accuracy by about 4 points and trail on F1 by 2 to 3.
- **Real clips.** Tintype flags far fewer authentic clips: 2 to 6
  against 29.
- **Speed.** Tintype is more than ten times faster per clip.
- **Where to improve.** Skyra-RL's lead is concentrated in
  image-to-video generators and a few closed models. That is where
  Tintype's video recall most needs work.
