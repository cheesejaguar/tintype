# Result: on the idle GPU, the JPEG-quality rule costs no measurable time

The protocol is [PROTOCOL-RETIME.md](PROTOCOL-RETIME.md), registered in
1d01fae8 before the timed run. This was its only timed run, from 13:47:08 to
13:50:42 on 2026-11-28 ([speed-retime.tsv](speed-retime.tsv)).
- **Data:** the speed sample and warm-up, on a fresh RAM disk of this
  session's, with every SHA-256 matching. The disk was detached afterwards.
- **Rows:** every binary's rows equalled its own first run's in all seven
  rounds.

**Not fully idle.** The research session ran eleven short `tintype score`
jobs on the GPU between about 13:46 and 13:56. The `pgrep` check before
each timed run caught one five times, marked * below:
- B in rounds 1 and 2;
- B2, J2 and Jnr in round 3.

As registered, those runs are kept and marked shared, not rerun. Four of the
five took about twice as long. Jnr's in round 3 (2.174) looks unaffected.
Since 11 jobs of a few seconds spread over 10 minutes, a job that started
after a check would not show in it. The 1-minute load was 3.0 to 6.5, partly
from the runs' own threads.

Milliseconds per image over 2,000 files, from process start to exit:

| Round | B | J | B2 | J2 | Jnr | Jnt |
|---|---|---|---|---|---|---|
| 1 | 4.094* | 1.882 | 1.867 | 1.909 | 1.877 | 1.889 |
| 2 | 4.045* | 1.952 | 1.982 | 2.001 | 2.030 | 2.043 |
| 3 | 2.129 | 2.162 | 4.626* | 4.787* | 2.174* | 2.135 |
| 4 | 2.074 | 2.059 | 2.058 | 2.099 | 2.085 | 2.065 |
| 5 | 2.053 | 2.057 | 2.045 | 2.040 | 2.059 | 2.161 |
| 6 | 2.031 | 2.036 | 2.024 | 2.025 | 2.025 | 2.034 |
| 7 | 2.043 | 2.072 | 2.043 | 2.018 | 2.029 | 2.017 |
| **Median, all rounds** | **2.074** | **2.057** | 2.043 | 2.025 | 2.030 | 2.043 |
| Median without * rounds | 2.053 | 2.057 | 2.034 | 2.022 | 2.030 | 2.043 |
| Images per second (all rounds) | 482 | 486 | 490 | 494 | 493 | 489 |

**The binaries:**
- **B:** main before #62.
- **J:** main with #62.
- **B2 and J2:** rebuilds of the same sources, which are not bit-identical.
- **Jnr:** J without the rule (the v0.5.0 spec).
- **Jnt:** J without the header reads.

## J against B (the registered comparison)

- **Medians:** J 2.057 against B 2.074 ms per image, a ratio of 0.992. B's
  median includes its two shared rounds; without them, J 2.057 against B
  2.053, a ratio of 1.002.
- **Not separated** under `../benchmark/v1/speed/PROTOCOL.md`'s rule. J's
  slowest round, 2.162, is slower than B's fastest, 2.031, and B's slowest
  is slower than J's fastest.
- **Within the five rounds in which both ran unshared** (3 to 7), J was
  −0.7% to +1.6% against B: faster once, about level in two (+0.2% each),
  and slower in two.

## The ~2% gap of RESULT.md

The six configurations all fall within 2.02–2.07 ms per image by their
medians, a spread of ±1.2%.

| Comparison | What it isolates | Medians (all rounds) | Difference |
|---|---|---|---|
| J against J2, B against B2 | the same sources, rebuilt (code layout and noise) | 2.057 / 2.025; 2.074 / 2.043 | 1.6%; 1.5% (0.9% without B's * rounds) |
| J against Jnr | the shift itself, and the models directory | 2.057 / 2.030 | 1.3% |
| Jnr against Jnt | the header reads on their own thread | 2.030 / 2.043 | −0.6% (the reads cost nothing measurable) |
| Jnt against B | the rest of the change, plus layout | 2.043 / 2.074 | −1.5% |

- **Every difference is no larger than** what rebuilding the same sources
  does, 1.5–1.6%.
- **The header reads cost nothing measurable.** Without them (Jnt) the build
  was no faster.
- **The rule's shift** is one f32 addition per bin-J photo. Its 1.3% here is
  within the rebuild variation.

**Best account:** the rule's work costs no measurable time.
- The 1.9% of RESULT.md, measured while RETRAIN-3 shared the GPU, is the
  size of the differences between two builds of the same sources, which
  shift with code layout. Contention could have exaggerated it.
- On the idle GPU, J is level with B: a ratio of 0.992 over all rounds, and
  1.002 without the shared ones.
- Separating effects this small would need more rounds than the seven
  registered.

The speed sample's throughput on the idle GPU is now about 486 images per
second (2.06 ms per image) with the rule, against 482 for main before it.
