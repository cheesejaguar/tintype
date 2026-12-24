<div align="center">

# Tintype

**Detects AI-generated photos and videos. Small, fast, and written in Rust.**

[![Built with Rust](https://img.shields.io/badge/built%20with-Rust-dea584?logo=rust&logoColor=white)](Cargo.toml)
[![Code: MIT or Apache-2.0](https://img.shields.io/badge/code-MIT%20OR%20Apache--2.0-2a78d6)](#-licence)
[![Weights: CC BY-NC-SA 4.0](https://img.shields.io/badge/weights-CC%20BY--NC--SA%204.0-eb6834)](models/LICENSE.md)
[![Platforms: macOS, Linux and Windows](https://img.shields.io/badge/platform-macOS%20%C2%B7%20Linux%20%C2%B7%20Windows-52514e)](#-build-from-source)
[![Model: ViT-S/16, 22M parameters](https://img.shields.io/badge/model-ViT--S%2F16%20%C2%B7%2022M%20params-1baf7a)](#-how-it-works)
[![GitHub stars](https://img.shields.io/github/stars/cheesejaguar/tintype?style=flat&color=898781)](https://github.com/cheesejaguar/tintype/stargazers)

[Website](https://tintype.ai/) · [Check a photo](https://tintype.ai/check) · [Beat Tintype](https://tintype.ai/play) · [Quick start](#-quick-start) · [Results](#-results) · [How it works](#-how-it-works) · [Use](#-use) · [Limits](#%EF%B8%8F-limits) · [Leaderboard](https://tintype.ai/leaderboard.html) · [Benchmark](docs/BENCHMARK.md)

</div>

One Rust crate and one binary cover inference, training, dataset preparation,
the reference detectors it is compared against, and the evaluation. It needs
no Python and calls no external tool.

```bash
tintype detect holiday.jpg clip.mp4
```

```
AI-GENERATED   0.987  holiday.jpg
likely real    0.021  clip.mp4  [sampled through 13.1 s of 44.3 s, 8 frames]
```

The number is a detection score between 0 and 1, flagged above 0.5. It is
not a probability that the file is AI-generated ([why](#-reading-the-output)).

| 📷 Photos | 🎬 Video | ⚡ Speed |
|:---:|:---:|:---:|
| **0.990** precision · **0.934** recall | **0.997** precision · **0.941** recall | **596–604** photos/s on an Apple GPU |
| 24,961 photos in batch 9 (not a blind test) | 2,056 clips in 3 blind sets | benchmark speed sample; BSF 389–402 in the same rounds |

A tintype is a photograph made directly on a metal plate: one exposure, one
original. This project is about telling that kind of picture from the other
kind.

## 🚀 Quick start

```bash
curl -fsSL https://tintype.ai/install.sh | sh
tintype demo
tintype detect photo.jpg clip.mp4
```

On Windows, run this in PowerShell instead.

```powershell
irm https://tintype.ai/install.ps1 | iex
tintype demo
```

The demo scores one bundled image with a known AI-generated label.
`tintype demo --sensitive` runs the same bytes with a lower threshold.

The installers run on Apple silicon macOS, glibc Linux (x86-64, 32-bit x86
or ARM64) and Windows 10 or later (x86-64 or 32-bit x86).
Detection runs on your machine. See [installation and deployment](docs/DISTRIBUTION.md)
for release archives, source builds, model paths and code-only installation.

```bash
tintype batch ./media --json > detections.jsonl
tintype serve --bind 127.0.0.1:8080
```

The recursive scanner streams JSON Lines and keeps its models loaded across
chunks. The server keeps models loaded across requests. See the
[HTTP API](docs/API.md), [Linux container images](docs/DISTRIBUTION.md#published-images), and [hosting on Cloud Run](docs/HOSTING.md).

### Run a local photo API

The [photo container](deploy/photo/README.md) bundles both photo models.
Start it with Docker, then check a file from the same shell. The example
binds the host port to loopback and generates a fresh bearer token.

```sh
TINTYPE_API_TOKEN="$(openssl rand -hex 32)" && export TINTYPE_API_TOKEN && \
docker run -d --rm --init --name tintype-photo --read-only --cap-drop=ALL \
  --security-opt=no-new-privileges:true --cpus=2 --memory=1g --pids-limit=128 \
  -p 127.0.0.1:8080:8080 -e TINTYPE_API_TOKEN -e RAYON_NUM_THREADS=2 \
  ghcr.io/cheesejaguar/tintype-bundled:v0.6.0-photo.1 && \
curl -q --noproxy '*' -fsS --retry 15 --retry-connrefused --retry-delay 1 http://127.0.0.1:8080/health && \
printf 'Authorization: Bearer %s\n' "$TINTYPE_API_TOKEN" | \
  curl -q --noproxy '*' --fail-with-body -H @- -F 'file=@photo.jpg' http://127.0.0.1:8080/v1/detect
```

Read `verdict` and `score` from the JSON response. Stop with
`docker stop tintype-photo` and `unset TINTYPE_API_TOKEN`. For a persistent
service use [Compose](deploy/photo/README.md#docker-compose) or
[Unraid](deploy/photo/README.md#unraid) with a token file. The
[bundled Tintype weights](models/LICENSE.md) are for noncommercial use.

### Agent skill

Install the Tintype CLI above, then run this in a terminal to add the
skill to Claude Code and Codex.

```sh
curl -fsSL https://tintype.ai/install-skill.sh | sh
```

On Windows, use PowerShell.

```powershell
irm https://tintype.ai/install-skill.ps1 | iex
```

The command installs or updates [the same skill file](skills/tintype/SKILL.md)
in `~/.claude/skills/tintype/` and `~/.agents/skills/tintype/` for your user
account. Start a new agent session and ask it to check a local image for
signs of AI generation. You can also invoke it as `/tintype` in Claude Code
or `$tintype` in Codex.

To install for just one agent, replace the last `sh` with
`sh -s -- claude-code` or `sh -s -- codex`. In PowerShell, run
`& ([scriptblock]::Create((irm https://tintype.ai/install-skill.ps1))) -Agent codex`
or use `-Agent claude-code`.

### MCP server

`tintype mcp` requires Tintype **v0.6.1 or later**. It lets an AI assistant
that supports the Model Context Protocol check files on your computer.
Install or upgrade the CLI above, check `tintype --version`, then add it
to your assistant.

```sh
claude mcp add --scope user tintype -- tintype mcp   # Claude Code
codex mcp add tintype -- tintype mcp                 # Codex
```

For an app with a JSON configuration, such as Claude Desktop, use the full
path that `command -v tintype` prints.

```json
{"mcpServers": {"tintype": {"command": "/Users/you/.local/bin/tintype", "args": ["mcp"]}}}
```

The server has one read-only tool, `check_image_or_video`. It takes a file's
absolute path and returns the same result as `tintype detect --json`. Your
assistant may ask before running it. A photo attached to a chat has to be
saved as a file first.

Tintype runs over stdin and stdout, opens no port and uploads no media.
Only connect a trusted assistant. It can request checks of files Tintype
can read, and it receives the file path and result. Its own privacy
settings govern what it sends to its provider.

### Inspect an embedded Content Credential

The optional source build can check embedded C2PA credentials offline.
[Download the signed original](docs/assets/provenance-original.png) and save
it as `provenance-original.png` in the checkout directory.

```sh
cargo build --release --locked --bin tintype --features provenance
target/release/tintype provenance provenance-original.png --json
```

The command reports whether it could verify the credential and what the
active manifest declares about creation. Supply local signer and timestamp
trust lists to verify the signer. The original contains an AI-generation
declaration. The resized demo copy has no embedded credential. See the
[provenance guide](docs/PROVENANCE.md) for trusted verification and the paired
pixel scores.

## 📊 Results

Tintype is compared with released open-weight detectors:
[Community Forensics](https://github.com/JeongsooP/Community-Forensics) for
photos and
[WaveRep](https://github.com/grip-unina/WaveRep-SyntheticVideoDetection) for
video. The [leaderboard](https://tintype.ai/leaderboard.html)
adds GPTTrace, SwinV2 and 14 more photo detectors. The charts and default-threshold table below use *blind batches*
scored after the configuration and protocol were committed. Each system
runs at its shipped threshold.

> **The charts below predate the current photo default.** Version 0.3.0
> retrained the photo network (phase 7), and since then `detect`, `batch` and
> `serve` have given every uncertain photo (about a quarter of photos) the Community Forensics second
> opinion by default (the 384-pixel network is bundled;
> `--no-photo-second-opinion` turns it off). Version 0.6.0 uses the same
> weights and adds a small adjustment for JPEGs of quality 95 or lower. In
> the charts and in the tables measured on batch 7, "Tintype" means the
> earlier weights without the second opinion. See
> [docs/DATA.md](docs/DATA.md#phase-7-8000-steps--the-released-photo-weights).
>
> Two later batches, at each configuration's built-in decision, pooled
> without the OpenFake test shard (batch 9: 13,475 AI and 11,486 real
> photos; batch 8: the 11,684 AI and 9,624 real photos still on disk):
>
> | | Batch 8 precision / recall / real photos flagged | Batch 9 precision / recall / real photos flagged |
> |---|---|---|
> | Previous weights, default | 99.09% / 90.10% / 1.01% | 98.87% / 90.55% / 1.22% |
> | Previous weights, `--photo-second-opinion` | 98.30% / 93.99% / 1.97% | 97.33% / 94.86% / 3.05% |
> | **Current weights, default (0.3.0 to 0.5.0)** | **99.40% / 92.89% / 0.68%** | **98.95% / 93.31% / 1.16%** |
> | **Version 0.6.0, default** | not measured | **98.95% / 93.37% / 1.16%** |
> | Current weights, `--no-photo-second-opinion` | 98.75% / 92.94% / 1.43% | 98.46% / 93.03% / 1.71% |
> | Community Forensics alone | 96.92% / 79.38% / 3.07% | 95.24% / 84.12% / 4.94% |
> | GPTTrace flag-pec-v3 | not measured | 99.11% / 74.09% / 0.78% |
>
> GPTTrace's precision on batch 9 is not separated from the default's (95%
> interval for the difference −0.09 to +0.40 points). Its recall is 19
> points lower, mostly on older generators, and its recall at 1% false
> positives is 76.51% against 92.29%. Its training data cannot be checked
> against these files. See the
> [GPTTrace comparison](docs/results/batch9-gpttrace/report.md).
>
> **At a stricter cutoff, on a third blind draw, v0.6.0 beats GPTTrace on
> both precision and recall.** Blind-3 holds 41,699 unused files from 19 of
> the benchmark's sets (23,720 AI, 17,979 real). Flagging scores above
> 0.9899 instead of 0.5, a cutoff fitted on the open split to half
> GPTTrace's false flags, Tintype had 99.59% precision and 82.02% recall
> and flagged 0.44% of real photos. GPTTrace had 99.28% / 73.12% / 0.70%.
> The paired 95% intervals for the differences are +0.16 to +0.45 points of
> precision and +8.16 to +9.61 of recall. This was blind-3's second read,
> and the cutoff rule was chosen after the first read had tied on
> precision. The stricter cutoff gives up 12 points of recall against the
> default, and GPTTrace finds more on 7 of the 17 sets with both classes.
> [Result](docs/benchmark/v1/tpb-strict-claim/RESULT.md)
>
> **Confirmed on a fourth draw, read once with the cutoff fixed
> beforehand.** `--precise` applies that cutoff. On blind-4, the
> benchmark's last 11,568 unread files (CRN, IMLE and So-Fake-OOD; 7,201
> AI, 4,367 real), it had 99.45% precision and 72.71% recall and flagged
> 0.66% of real photos, against GPTTrace's 98.97% / 66.95% / 1.14%: +0.48
> [+0.14, +0.81] points of precision and +5.76 [+4.28, +7.28] of recall.
> That recall lead comes from the older CRN and IMLE sets. On So-Fake-OOD's
> social-media images GPTTrace found more (80.9% against 65.3%) while
> flagging about four times as many real photos (1.48% against 0.38%).
> [Result](docs/benchmark/v1/tpb-blind4/RESULT.md)
>
> **On newer generators saved as JPEG, GPTTrace finds more.** The first draw
> of benchmark v2 holds newer generators, with every image re-saved as a
> JPEG (11,250 AI, 14,492 real). Version 0.6.0 had 97.87% precision and
> 68.11% recall and flagged 1.15% of real photos, against GPTTrace's 98.44%
> / 74.81% / 0.92%. With `--precise` its precision was higher (98.89%), but
> it found only 53.61%.
> [Result](docs/benchmark/v2/read-a/RESULT.md)
>
> Batch 9's pool is now the `open` split of the
> [Tintype Photo Benchmark v1](docs/benchmark/README.md). Its `blind`
> split, 23,843 unused files from the same 27 sets registered before
> scoring, gave version 0.6.0's default 98.96% / 93.05% / 1.22%, with 92.52%
> recall at 1% false positives, in line with its batch 9 row above. Version
> 0.4.0 had been read on it first (98.98% / 93.01% / 1.20%), and nothing was
> tuned on the split.
>
> On batch 9's OpenFake test shard (3,520 AI, 3,470 real) the new default
> finds fewer: 74.18% recall at 0.14% flagged, against 76.48% at 0.17% for
> the previous default and 81.08% at 0.32% without the second network.
> GPTTrace finds 76.48% there at 0.03% flagged. Neither batch was blind for this configuration: the weights were chosen
> and the blend fitted on batch 7, then batches 8 and 9 were read in
> research before the calibration shipped here was fitted. The second
> network costs speed. On an idle Apple GPU, decode to verdict on 2,096
> batch 7 photos over five rounds, version 0.3.0's default ran at 300–364 photos a
> second, against 540–579 with `--no-photo-second-opinion` and 284–298 for
> Community Forensics alone on the same engine. The second network runs
> only on photos whose first score is uncertain; on all 53,259 photos of
> batches 8 and 9 that gave the same verdicts as running it on every photo.
> Later releases are faster: version 0.6.0's default runs at about 600 photos
> a second on the benchmark's
> [speed sample](docs/benchmark/v1/speed/more-detectors/RESULT.md).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/errors-dark.svg">
  <img alt="Bar chart of error rates. Photos: AI photos missed – Tintype 10.3%, Tintype with second opinion 6.5%, Community Forensics 21.1%; real photos flagged – 1.2%, 3.1%, 5.2%. Video: AI clips missed – Tintype 5.9%, with second opinion 4.0%, WaveRep 8.8%; real clips flagged – 0.3%, 0.3%, 2.0%." src="docs/assets/errors-light.svg" width="820">
</picture>

| | Precision | Recall |
|---|---|---|
| **Photos**, newest blind batch (12,305 AI, 10,747 real) | | |
| Tintype | **0.988** | 0.897 |
| Tintype `--photo-second-opinion` | 0.972 | **0.935** |
| Community Forensics | 0.945 | 0.789 |
| SwinV2 detector | 0.841 | 0.587 |
| **Video**, blind batch (1,156 AI, 900 real) | | |
| Tintype | **0.997** | 0.941 |
| Tintype `--second-opinion` | **0.997** | **0.960** |
| WaveRep | 0.983 | 0.912 |

At a common false-positive budget of 1%, Tintype recovered **88.5%** of AI
images in the 23,052-photo batch, compared with **63.1%** for Community
Forensics and **33.8%** for the SwinV2 detector. The 2,056-clip batch yielded
**96.1%** recall for Tintype and **87.4%** for WaveRep at the same 1% budget.
These operating points were measured retrospectively. The shipped thresholds
flagged 1.21% of real photos and 0.33% of real clips on the respective batches.
[Photo results](docs/results/confirm7.md) · [Video results](docs/results/confirm4.md)

On the 2,281 JPEGs in the So-Fake-OOD social-media subset, Tintype reached
**77.0%** recall at 1% false positives, compared with **46.7%** for SwinV2
and **28.8%** for Community Forensics. The JPEG filter was applied after
scoring. The archived scores reproduce both comparisons.
[Evidence and score archives](docs/EVIDENCE.md)

**External image benchmarks.** After both classes of 2,038 Arena images
were re-encoded with the same JPEG settings, Tintype reached 73.1% recall at 1% false positives and
Community Forensics reached 23.7%. GPTTrace reached 76.7% on the same
JPEGs. On the distorted NTIRE 2026 public
test, Tintype reached 2.2% at that budget. At the shipped cutoff it flagged
155 of the 600 authentic distorted inputs.
[Arena](docs/EVIDENCE.md#ai-detector-arena-v01) · [NTIRE](docs/EVIDENCE.md#cvpr-2026-ntire-public-test)

**Content-matched video.** On 20 scenes with four current generators,
Tintype flagged 72 of 80 generated clips and 3 of 20 authentic clips.
The tested 64-frame WaveRep reference flagged 34 generated and 4 authentic
clips at its shipped cutoff. Both systems used the same normalized clips.
[Methods and scores](docs/EVIDENCE.md#content-matched-generated-video-clips)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/speed-dark.svg">
  <img alt="Bar chart of photo throughput in photos per second. Apple GPU: Tintype 563–593, Tintype with second opinion 287–303, Community Forensics as released 82, Community Forensics ported to this engine 301–307. CPU: Tintype 75–78, with second opinion 39–41, Community Forensics as released 26, ported 39–42." src="docs/assets/speed-light.svg" width="820">
</picture>

Video runs at about 0.09 s per clip on the GPU on an idle machine; WaveRep
as released takes 4.0 s per clip.

### 🧾 What the charts do not show

These results are pooled, and pooled results hide things. Here "the default
profile" is the one in the charts: the earlier weights, with the second
opinion as an option. The points that matter:

- **Not every set is a win.** Community Forensics was trained on thousands
  of older generators and is the stronger detector on GAN images; Tintype is
  far ahead on current commercial generators (on social-media photos from
  them it finds 84% where Community Forensics finds 42%). On the newest
  batch the default profile is at or above Community Forensics on *both*
  precision and recall on 12 of the 30 sets.
- **The photo second opinion closes most of that gap, not all of it.** With
  `--photo-second-opinion` it is 26 of 30. The other four: one real photo
  flagged to none on Midjourney and on WFIR, lower precision with higher
  recall on SAN, and lower recall on face-swap deepfakes (0.480 against
  0.573).
- **The second opinions lean on the other detectors' own networks.**
  `--photo-second-opinion` sends the photos Tintype is not sure about – about
  half of a balanced test set, nine real photos in ten – to Community
  Forensics' released network, and `--second-opinion` sends about one clip in
  eight to WaveRep's. Rows labelled plain "Tintype" use only Tintype's
  weights.
- **Speed depends on what you compare with.** The default profile is 6.5–7×
  (GPU) and 3× (CPU) faster than Community Forensics as its authors release
  it. The grey bars are Community Forensics' network ported to
  Tintype's engine at 16 bits, a configuration nobody ships: against that the
  default is still about twice as fast, and the photo second-opinion mode is
  level, not faster. The default's lead also depends on early exit; looking
  at all six views of every image it is the slower of the two in the same
  engine.
- **The second opinion costs false alarms.** It flags 3.1% of real photos
  where the default flags 1.2% (Community Forensics: 5.2%).
- **Video, one set.** On one of the three video sets the plain video model's
  recall is a hair below WaveRep's (0.966 against 0.970), with higher
  precision.
- **Scope of the blind batches.** The author chose those test sets; several share generator families
  with the training data (through other collections, never the same files);
  and other released detectors – B-Free, GAPL, PGC among them – have not been
  run on them. Fourteen more have since been run on the benchmark's
  [open split](docs/benchmark/v1/leaderboard-open/RESULT.md). What the numbers support is "competitive with the released
  baselines it was tested against, on these documented tests", and much less
  on media that has been through a messenger or social app (see
  [Limits](#%EF%B8%8F-limits)).

<details>
<summary><b>Recall on each of the 30 photo sets</b></summary>
<br>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/recall-by-set-dark.svg">
  <img alt="Dot plot of recall for Community Forensics, Tintype and Tintype with the second opinion on each of the 30 blind photo sets. Tintype leads by a wide margin on commercial generators such as Midjourney, FLUX.1-dev, DALL-E 3 and Imagen 3; Community Forensics leads the default profile on most GAN sets, where the second opinion catches up; on face-swap deepfakes Community Forensics leads both." src="docs/assets/recall-by-set-light.svg" width="820">
</picture>

Precision, real photos flagged and the exact values for every set are in
[docs/BENCHMARK.md](docs/BENCHMARK.md#blind-batch-7-the-photo-second-opinion).

</details>

[docs/BENCHMARK.md](docs/BENCHMARK.md) has every set of every batch, the
speed tables, how the reference detectors were ported and checked, the Linux
runs, and the other places where Tintype is not ahead.
[docs/RESEARCH.md](docs/RESEARCH.md) is the survey behind the design,
[docs/DATA.md](docs/DATA.md) lists every dataset, and
[docs/PREREGISTRATION.md](docs/PREREGISTRATION.md) is what was fixed in
writing before each blind batch.

```mermaid
flowchart LR
    A["✍️ Fix the configuration<br/>and protocol in writing"] --> B["📥 Download test data<br/>nobody has seen"]
    B --> C["🎯 Score once,<br/>every system"]
    C --> D["📒 Report all of it,<br/>losses included"]
```

## 🧠 How it works

```mermaid
flowchart LR
    P["📷 Photo"] --> V["Six views<br/>1 fit + 5 native-resolution crops"]
    V --> N["ViT-S/16<br/>one view at a time"]
    N -- "score already clear" --> D["Verdict"]
    N -- "not yet" --> N
    N -- "still unsure" --> S["Second opinion<br/>Community Forensics, 384 px"]
    S --> D
```

**Several looks at every image.** A detector that only sees a downscaled image
loses the pixel-level fingerprint of the generator; one that only sees a small
native-resolution patch loses the global picture. Tintype runs the same
network on six views and averages the logits:

- a *fit* view – shorter side resized to 256, centre crop 224;
- the centre 224×224 pixels at native resolution, untouched by resampling;
- the four most *textured* 224×224 native-resolution windows. Flat regions
  such as sky or a studio backdrop carry almost no forensic signal, so the
  crops go where the detail is.

**But only as many looks as it takes.** Most images are obvious. The views are
looked at one at a time, most textured crop first, and as soon as the running
score is far enough from the threshold the rest are skipped: about two views
per image on average instead of six. The margins were fitted on the
development sets, where they kept pooled precision and recall within 0.001 of
the schedule before. `--all-views` turns this off.

**Video is frames, looked at the same way.** 16 frames are taken evenly across
the first 30 seconds of a clip (`--max-seconds` changes that), each gets the six views, and the clip score is the mean logit. Clips
stop early too: two frames from the first half of the clip, then four, then
all eight of that half, and only then the second half, stopping as soon as
the score is clear. That is about five frames per clip on average, decoding
stops at the half-way mark for the four clips in five decided by then, and on
the 6,783 development and blind clips it changed no verdict. Video has its
own checkpoint: the phase-3 photo weights trained for two more phases on
clips and three of the image stores, the clips including the kinds of real
footage the photo weights mistook for generated video (cartoons, animation,
gameplay).

**A second opinion, if you want one.** `--second-opinion` sends the clips the
video model is unsure about to the
[WaveRep](https://github.com/grip-unina/WaveRep-SyntheticVideoDetection)
network, re-implemented here in Rust and run on its authors' released
weights. The two models make different mistakes, so together they beat either
alone, and because most clips never reach the second network the pair is
still several times faster than WaveRep by itself. With a second opinion every
frame of every clip is looked at.

**And one for photos, on by default.** The
[Community Forensics](https://github.com/JeongsooP/Community-Forensics)
384-pixel network (MIT) is bundled as `models/commfor-384.safetensors`:
a photo Tintype's own network is not sure about is also scored by it, and
the two scores are combined (about a quarter of photos; the rest get the
same verdict without it). `--no-photo-second-opinion` scores with Tintype's own
network only; `--photo-second-opinion <weights>` names another copy.
`detect`, `batch` and `serve` all blend, and all take
`--no-photo-second-opinion`; `--fast`, `--strict`, `--sensitive` and turbo
mode score with the first stage alone. Community Forensics is
the stronger of the two on images from older GANs, Tintype on current
commercial generators; together they find more than either at a precision
between the two.

**Small network, wide training set.** The network is a plain ViT-S/16 at
224 px. It starts from the Community Forensics 224 px checkpoint (MIT) and is
retrained in [several phases](docs/DATA.md) on photos, frames and clips from about 1,200
generators – the commercial image generators of 2025–26 and the GAN families
before them – against real photos and footage from sixteen sources. The video
checkpoint is trained on clips from about thirty video generators, from open models
to Sora, Veo 3.1 and Gen-3.

**Trained against what happens to media in the wild.** Every training sample is
randomly JPEG-compressed before and/or after resizing, resized with a randomly
chosen kernel and cropped at a random scale; from the second phase on, a
quarter go through a messenger-style round trip (long side capped at 960–1700 px, JPEG quality
55–90). Video frames are drawn from clips re-encoded with random H.264 quality
and resolution, so bitrate cannot stand in for the label.

### 🎚️ Five operating points

Each is calibrated on held-out real media so that a set share of real items,
averaged over real sources, scores above 0.5. The first four rows'
precision and recall are from blind batch 7, with the earlier weights and no
second opinion; the profiles have been refitted since, so read them as a
guide to how the profiles compare.

| | Views | Calibrated false-positive rate | Precision / recall | Use |
|---|---|---|---|---|
| default | up to 6 | 1.5% (photos), 0.5% (video) | 0.988 / 0.897; version 0.6.0: 0.990 / 0.940 on TPB blind-3 | The balance |
| `--strict` | up to 6 | 0.5% | 0.995 / 0.824 | Review queues where false alarms are costly |
| `--sensitive` | up to 6 | 5% | 0.963 / 0.960 | Triage, where a missed fake costs more than a false alarm |
| `--fast` | 2 | 0.5% | 0.995 / 0.767 | Bulk scanning at the highest throughput |
| `--precise` | the default's | none: the default's score, flagged above 0.9962 (0.9899 in 0.6.0) | 0.997 / 0.842 on TPB blind-3 and 0.996 / 0.736 on blind-4, recomputed from 0.6.0's scores | Where a false alarm costs most; photos only |

`--precise` is not a separate calibration. It runs the default pipeline,
second opinion and JPEG rule included, and flags a photo only when the
default's score is above 0.9962 (t₂, fitted on the benchmark's open split
to half GPTTrace's false flags). In 0.6.0, with the cutoff then at 0.9899, on
the third blind draw of the
[Tintype Photo Benchmark](docs/benchmark/README.md) it flagged 0.44% of
real photos against the default's 1.31%, and found 82.0% of AI photos
against 94.0%. Its precision and recall were both above GPTTrace's, with
the caveats in [its result](docs/benchmark/v1/tpb-strict-claim/RESULT.md).
On blind-4, read once after `--precise` shipped, they were above
GPTTrace's again ([result](docs/benchmark/v1/tpb-blind4/RESULT.md)).
Rows say `"profile": "precise"` and `"cutoff"`; the score is the default's.

**Changed since 0.6.0: one score scale.** In 0.6.0 a photo the second network
was not asked about kept the first network's score, so a more confident photo
could score lower than a less confident one. Now every photo is scored on the
same scale. No default verdict changes (checked on all 24,961 open-split
photos), but a confident photo's score moves closer to 0 or 1, and
`--precise` has a new cutoff. On blind-3's saved scores `--precise` finds
84.2% of AI photos instead of 82.0% and flags 0.36% of real ones instead of
0.44%. That check was made after blind-3 had been read, so it is not a new
blind result ([details](docs/research/score-scale/RESULT.md)). The figures
earlier on this page are 0.6.0's.

### ⚡ Turbo mode

`--turbo` scores photos with the 8-bit CPU engine, `cpu-int8`. The model,
cutoffs and profiles are the same, so it combines with every flag above.

- **Speed.** On Linux and Windows CPUs with an 8-bit dot-product
  instruction (ARM64, or x86-64 with AVX-VNNI or AVX-512 VNNI), turbo gives
  about 1.5 to 2 times the throughput of the standard CPU engine.
- **Accuracy.** On the held-out split it matched the standard engine. At a
  1% false-positive cutoff:
  - recall on originals was 95.8% against 95.7%;
  - recall on processed copies was 82.3% against 82.2%;
  - authentic photos flagged were 1.31% against 1.29%.
- **Videos** keep the standard engine.
- **On Apple silicon** the default GPU engine is faster than turbo, and
  turbo says so.

The HTTP API takes `?mode=turbo` per request, or `tintype serve --turbo`
for every request ([API](docs/API.md#turbo-mode)).

```bash
tintype batch --turbo --json ./media > detections.jsonl
tintype serve --turbo
```

## ⚙️ Engines

| Engine | Where | Notes |
|---|---|---|
| `gpu` (default on macOS) | Apple GPU, 16-bit | The whole network is compiled into one MPSGraph, driven from Rust through `objc2`. Training uses the same graph builder, with autodiff and AdamW inside the graph. |
| `gpu-f32` | Apple GPU, 32-bit | The same graph in single precision throughout; slower than `gpu`. |
| `cpu` | Anywhere | An engine written for this network. The matrix products go to Accelerate on macOS and to pure-Rust kernels (NEON, AVX2 or AVX-512, chosen at run time) on Linux and Windows. |
| `cpu-int8` | Anywhere, only when asked for | The `cpu` engine with the blocks' linear layers in eight-bit integers, on byte dot-product instructions: NEON `SDOT` on ARM64, AVX-VNNI or AVX-512 VNNI on x86-64. Same model and cutoffs as `cpu`. On the held-out split it matched `cpu`'s accuracy at its own 1% cutoff: recall 95.8% on originals and 82.3% on processed copies, 1.31% of authentic photos flagged, against 95.7%, 82.2% and 1.29%. With the pure-Rust kernels that Linux and Windows run it is about 1.5 to 2x the throughput of `cpu`. On macOS, where Accelerate is already fast, it is about 1.2x. On x86-64 without VNNI it is slower than `cpu` and prints a note. This is the engine behind [turbo mode](#-turbo-mode) (`--turbo`); never chosen by `auto` ([results](docs/runbooks/cpu-profile-int8.md#step-6-integer-kernels-and-students-on-the-frozen-split)). |

Images are decoded and resized in Rust (`image`, `zune-jpeg`,
`fast_image_resize`) on all cores and fed to the engine through a bounded
queue. Video is decoded in-process by AVFoundation on macOS, with a pure-Rust
fallback that also runs on Linux and Windows (an MP4/MOV parser written for
this project feeding the `rust_h264`, `rust_h265` and `filmcraft-vp9`
decoders, and a WebM/Matroska reader on `matroska-demuxer` feeding
`filmcraft-vp9` and `filmcraft-vp8`). VP9 and WebM go to the fallback on
macOS too, since AVFoundation reads neither; its VP9 and VP8 frames match
libvpx's bit for bit ([check](docs/results/vp9-decode/README.md)). The
YCbCr→RGB conversion is done in Rust either way.

The GPU engine compiles the photo network ahead of time. It compiles one
network for the job's batch size, plus batches of 16 and 32 views for runs
that don't fill a batch. The smaller sizes share one copy of the weights,
and each is kept only after a probe shows it gives the full batch's logits
bit for bit on this machine. A network thread runs one batch while the next
is gathered. The compiled networks are cached in
`~/Library/Caches/tintype/gpu`, at about 41 MB per batch size with at most
eight kept, so a later run starts without reading the weights or compiling.
On an Apple M6 that took a single photo from 0.17 s to 0.06 s and 214 small
photos from 0.61 s to 0.38 s, with every score unchanged
([measurements](docs/runbooks/gpu-engine-speed.md)). `TINTYPE_GPU_CACHE=0`
turns the cache off; any other value is the directory to use.

Some views of an image are the same pixels: below 224 pixels the centre crop
and the four textured crops are one upscaled crop, an image with few crop
positions repeats them, and at a shorter side of exactly 256 pixels the
whole-image view is the centre crop. Such a view goes through the network
once and its score counts in each of its places, so the number of views, the
early-exit checks and the mean are unchanged. This is on wherever it leaves
every score bit for bit the same: always on the GPU engines and the pure-Rust
CPU kernels, and with Accelerate for one photo at a time (there a logit
depends in its last bits on how many views run together).
`TINTYPE_VIEW_REUSE=off` turns it off and `=on` forces it on everywhere;
`TINTYPE_STATS=1` prints how many frames were decoded and how many views were
prepared, scored and reused, on standard error
([measurements](docs/runbooks/view-reuse.md)), and where the time of a CPU
run goes, layer by layer ([profile](docs/runbooks/cpu-profile-int8.md)).

Early exit also prepares only what it gets to: a view is cut out, and a
video frame converted to RGB, when a stage is about to score it, so a clip
decided after two frames has two frames converted, not eight. This applies
to a single file on any engine and to many files on the GPU engines; many
files on the CPU engine are prepared up front as before, because there the
network sets the pace and the decoding threads have time to spare.

## 📦 Build from source

```bash
git clone https://github.com/cheesejaguar/tintype && cd tintype
cargo build --release --locked --bin tintype
./target/release/tintype detect photo.jpg clip.mp4
```

A recent stable Rust toolchain builds the executable. The checkout includes
three checkpoints of about 87 MB each (photo, video and the photo second
opinion) and their JSON specs. Run `tintype verify-models`
from the checkout to verify their hashes.

| | macOS on Apple Silicon | Linux and Windows |
|---|---|---|
| `detect`, photos and video | ✅ GPU and CPU | ✅ CPU |
| HEIC and HEIF photos (the iPhone's own format) | ✅ | ❌ convert them to JPEG or PNG first |
| Second opinions | ✅ | ✅ photos · ❌ video |
| Training and evaluation commands | ✅ | ❌ |

Release builds cover Linux on x86-64, 32-bit x86 (i686) and ARM64, and
Windows on x86-64 and 32-bit x86. The test suite runs on every release
target, and each release build is installed and run on the bundled demo
image. The 32-bit builds are slower; prefer the 64-bit build wherever the
system can run it.

To build on Windows, install Rust with the MSVC toolchain and run the same
`cargo build` command. The executable is `target\release\tintype.exe`. It
links the C runtime statically, so it needs no Visual C++ Redistributable.
For a 32-bit build, add `--target i686-pc-windows-msvc` on Windows or
`--target i686-unknown-linux-gnu` on Linux (with `gcc-multilib` installed).

On Linux (aarch64 Ubuntu, eight virtual cores) `detect` gave the same verdict
as the macOS CPU engine on every one of 16,324 photos of a blind batch. On
blind batch 7 it ran at 35.5 photos/s against 14.3 for Community Forensics'
released pipeline on the same machine. It scored the blind video batch at
0.43 s per clip with precision 0.997 and recall 0.942 (0.941 on the macOS
GPU engine, the same verdicts as the macOS CPU engine), on the 1,756 of
2,056 clips its video reader can open
([the Linux section of the benchmark](docs/BENCHMARK.md#five-speed-changes-before-and-after)).

## 🔍 Use

```bash
tintype detect *.jpg *.mp4                 # human-readable verdicts
tintype batch ./media --json               # recursive scan, one JSON row per file
tintype detect --json suspicious.png       # one JSON object per file
tintype detect --sensitive inbox/*.webp    # looser threshold
tintype detect --strict evidence.jpg       # tighter threshold
tintype detect --fast --device cpu a.jpg   # two views, CPU engine
tintype detect --turbo photos/*.jpg        # 8-bit CPU engine for photos
tintype detect --review-margin 1 inbox/*   # also mark results close to the threshold as needing review

tintype detect --no-photo-second-opinion *.jpg   # Tintype's own network only, faster
tintype data baselines                     # fetches the reference detectors' weights, once
tintype detect --second-opinion baselines/waverep-g4.ckpt *.mp4
```

The WaveRep weights are its authors' and come under their licence
(informational and non-profit use only); they are downloaded from the authors' site, not
shipped here. The Community Forensics weights are MIT.

### 📖 Reading the output

- **The score is not a probability.** It is the network's evidence passed
  through the chosen profile's calibration, so the same photo gets a
  different score under `--strict` than under the default. Above 0.5 is
  flagged. `--json` also gives the evidence itself (`logit`, the same under
  every profile), the profile's threshold on it (`threshold_logit`) and the
  `profile` name. Read it as a detector score: the calibration puts 0.5 at
  a false-positive target and fits the slope with both classes weighted
  equally, so a score of 0.9 does not mean nine such files in ten are
  AI-generated in your stream. What a flag is worth depends on how common
  AI-generated files are among your inputs (next point).
- **A flag is evidence, not a finding.** At the error rates version 0.6.0 had
  on the benchmark's third blind draw (94.0% of AI photos found, 1.31% of
  real ones flagged), a stream in which one photo in a hundred is
  AI-generated would have about 42% of its flagged photos be AI-generated – more than half the flags would
  be on real photos. That is arithmetic, not a measurement of any real
  stream; it is why a flag should lead to a second look, not an accusation.
  The arithmetic is `precision = recall·π / (recall·π + FPR·(1 − π))` for
  a share π of AI-generated inputs: 0.940·0.01 / (0.940·0.01 + 0.0131·0.99)
  ≈ 0.42. For nine flags in ten to be right at that share and 90% recall,
  the false-positive rate has to be about 0.10%, and showing a rate that
  low takes about 3,000 independent authentic files with none flagged.
  `tintype report --operating-points --prevalence 0.01` prints this
  column for any score file.
- **`needs review`** appears only when you ask for it. `--review-margin M`
  marks a result whose calibrated logit (the logit of its score, 0 at the
  threshold) lies within `M` of the threshold, and `--review-disagreement
  S` marks one when at least a share `S` of the views scored (frames, for a
  clip) fall on the other side of the threshold from the verdict. The
  verdict, the score and the exit status stay exactly as they are; text
  output gains `[needs review: margin]` and JSON gains `"review"` and, when
  true, `"review_reason"` (`"margin"`, or `"view_disagreement"`; the margin
  is reported when both apply). With early exit, disagreement is among the
  views that were looked at, and a file decided on its first view cannot
  disagree with itself. It reuses logits already computed, so it costs no
  inference. No band ships: a margin is a policy to fit on your own
  calibration data ([runbook](docs/runbooks/calibration-abstention.md)),
  and an AI-generated file sent to review is a miss as far as automatic
  detection goes. Without these flags the output has no review fields.
- **Video verdicts say what they rest on.** Sixteen frames are spread over
  the first 30 seconds of a clip, and a clear clip is decided from the first
  few of them, so most verdicts rest on the first 13 seconds or less. Each
  line gives the latest sampling target represented in the score
  (`analysed_until_s`) and the clip's duration (`duration_s` in JSON).
  The decoder uses the nearest available frame. `--max-seconds 0` spreads the frames over the whole
  clip and `--all-views` looks at every one of them, at a cost in speed:
  ```bash
  tintype detect --max-seconds 0 --all-views --frames 64 long-clip.mp4
  ```
  Even so, a few generated seconds inside a long real video can fall between
  the sampled frames. `--coverage segments` is an opt-in mode for looking
  at where a clip scores: it divides the same number of frames between
  early, middle and late windows of the whole clip, scores every one (no
  early exit) and reports each window beside the clip's score; `--coverage
  shots` also moves the window boundaries onto nearby cuts, and `--coverage
  uniform` reports the default sampling frame by frame. The verdict is
  still the clip's, from the mean over all scored frames; the per-window
  scores are for evaluation and are not calibrated as decisions
  ([JSON fields](docs/API.md#video-coverage-modes-cli),
  [runbook](docs/runbooks/partial-edits.md)).
- **`INCONCLUSIVE`** means decoding stopped before the verdict had the frames
  it needed (a damaged or cut-off file): the score of the frames that were
  read is shown, with no verdict (`"complete": false` in JSON).
- **Unreadable files** are listed with the reason, and in JSON as
  `{"path": …, "error": …}`.
- **Exit status**: 0 when every file got a result, whether or not anything
  was flagged; 2 when one or more files could not be read (the others are
  still reported); 1 for a setup error. Invalid command syntax also exits with status 2. `--fast`, `--sensitive` and
  `--strict` are photo profiles and are refused for mixed `detect` calls. A mixed `batch` call reports a per-file error for each clip.

## 🧰 Commands

| Command | Purpose |
|---|---|
| `detect` | Verdicts for image and video files |
| `batch` | Recursive directory scanning with streamed JSON Lines |
| `serve` | Local or self-hosted HTTP API |
| `mcp` | Local MCP server for AI assistants, over stdin and stdout |
| `demo` | Score the bundled, labeled sample |
| `verify-models`, `freeze-set`, `verify-set` | Verify released weights and reproduce the exact evaluation inputs |
| `split-groups`, `verify-split` | Divide manifests into fit, calibrate and test sets that keep parents, scenes, sources and generator families together, and fail if any cross ([runbook](docs/runbooks/frozen-eval.md)) |
| `interpolate`, `replay-pool` | Offline experiments: a weight-space sweep between two compatible checkpoints (or an average of sibling fine-tunes), written under `runs/` with an uncalibrated spec; and a replay of other ways of pooling saved view logits, with the threshold and early-exit margins refitted for each ([runbook](docs/runbooks/interpolation-pooling.md)) |
| `data` | Download and prepare a dataset plan |
| `train` | Fine-tune on image and video manifests. `--manifest-weight`, `--family-weight`, `--weights-file` and `--family-map` weight manifests and generator families, `--replay-manifest` with `--replay-share` draws a fixed share from a replay pool, `--print-sampling` prints the resulting shares and stops; with none of them sampling is unchanged ([runbook](docs/runbooks/source-family-matching.md)). Optional processing chains (`--p-chain`, `--chain-*`, `--messenger-*`), applied to real and generated items alike and off by default ([runbook](docs/runbooks/processing-chains.md)) |
| `sampling-shares` | How often a training recipe draws each manifest, generator family and generator, per class, without training. Runs on every platform |
| `augment-bench`, `hash-split` | Time the training loader's decoding and augmentation on the CPU; write the two sides of the path-hash validation split as manifests |
| `finalize`, `finalize-video`, `calibrate` | Freeze a checkpoint and fit its operating points. `calibrate --rule bound` fits the threshold to a Clopper–Pearson upper bound over independent authentic items instead of a quantile, and says how many items it needs ([runbook](docs/runbooks/calibration-abstention.md)) |
| `refit-exit` | Re-check an early-exit schedule against a new threshold from all-views score files, and refit its margins; runs on every platform and scores nothing |
| `evaluate` | Score a whole suite with Tintype and the reference detectors, print tables |
| `score`, `score-video` | Score one manifest (`--reference commfor|swinv2|waverep` runs a reference detector) |
| `report` | Precision, recall, F1, FPR, AUROC, recall at 1% FPR, bootstrap intervals; `--at-rate-of` compares systems at one system's false-positive rate; `--operating-points` gives recall at 0.1% and 1% FPR, the rates at each frozen cutoff with a Clopper–Pearson bound, precision at a stated prevalence, and per-slice tables; with `--transfer-budget`, each authentic stratum's rate at the frozen cutoff judged against a budget; with `--review-margin`, coverage, review rates and recall with reviewed AI items counted as misses |
| `latency` | Single-image latency, file to verdict: median, p90 and p95. Runs on every platform with `--device cpu`. `--photo-second-opinion <weights>` times the photo second opinion with it and prints the share of images sent on |
| `dump-video-features`, `fit-temporal-head`, `eval-temporal-head` | Offline experiment tooling, not part of detection: per-frame patch tokens with actual timestamps, shallow clip heads fitted on them, and their comparison with the frame mean under shuffled-order, blur and cadence controls ([runbook](docs/runbooks/temporal-head.md)) |
| `paste-edits`, `score-windows`, `partial-report` | Partial edits as a separate evaluation target: build pasted-region composites with controls from images on disk, score the model's views and a dense grid of native windows, and compare pooling rules at equal authentic FPR with window-level localisation against the masks ([runbook](docs/runbooks/partial-edits.md)). Nothing here changes a verdict |
| `profile` | Decoding, cropping and the network timed separately, the network at several batch sizes |
| `ingest`, `index-folder`, `overlap`, `check-videos`, `parquet-info` | Dataset tooling |

## 🔁 Reproduce

The training and benchmark pipeline runs through CLI subcommands.

<details>
<summary><b>The full sequence, from training data to the blind batches</b></summary>

```bash
tintype data train-images && tintype data train-video   # phase-1 data
tintype data phase2 && tintype data phase3              # later additions
tintype data baselines                                    # reference detectors' released weights

tintype train --init baselines/commfor-224.safetensors --init-prefix vit. \
    --manifest data/store/openfake/manifest.tsv ... --out runs/v2 --steps 14000 --p-messenger 0
tintype train --init runs/v2/step_014000.safetensors --manifest ... --out runs/v3 --steps 7000 --lr 2.5e-5 --warmup 300
tintype train --init runs/v3/step_007000.safetensors --manifest ... --out runs/v4 --steps 7000 --lr 2e-5 --warmup 300

tintype data dev && tintype data benchmarks && tintype data confirm1 && tintype data confirm2
tintype finalize runs/v4/step_007000.safetensors          # spec + calibration of every profile

tintype data confirm3 && tintype data confirm5           # the first two blind photo batches
tintype evaluate confirm3 --baselines                     # all systems, all tables
tintype evaluate confirm5 --baselines

# the phase-6 photo weights (the released phase-7 weights need two stores no plan fetches: docs/DATA.md)
tintype data phase6
tintype train --init runs/v4/step_007000.safetensors --manifest <photo and phase-1 video stores> ... --out runs/v7 --steps 8000 --lr 2e-5 --warmup 300
tintype finalize runs/v7/step_008000.safetensors --also-trained-on <phase-6 manifests> --also-scored-on <batch 3 and 5 manifests>
tintype data confirm6
tintype evaluate confirm6 --baselines

# the photo second opinion
tintype set-photo-second-opinion --band=-7,0.5,0.5,0   # the phase-6 band; phase 7 stores -4,4,4.3,0.94 (docs/DATA.md)
tintype data confirm7
tintype evaluate confirm7 --baselines

# the video checkpoint
tintype data phase4 && tintype data phase5
tintype train --init runs/v4/step_007000.safetensors --manifest <video stores> ... --out runs/v5 --steps 7000 --lr 2e-5 --warmup 300 --p-messenger 0.1
tintype train --init runs/v5/step_007000.safetensors --manifest <video stores> ... --out runs/v6 --steps 4000 --lr 1.5e-5 --warmup 200 --p-messenger 0.1
tintype finalize-video runs/v6/step_004000.safetensors --video-fpr 0.005 --second-opinion=-1,4,1
tintype data confirm4
tintype evaluate confirm4 --baselines
```

</details>

[docs/DATA.md](docs/DATA.md) lists the manifests each training run used.

## ⚠️ Limits

- A detector's verdict is evidence, not proof. Precision below 100% means real
  photos do get flagged, and where AI media is rare most flags can be false
  ([the arithmetic](#-reading-the-output)); do not act on a single score
  where the stakes are high.
- The API is designed for self-hosted deployments. Its application limits
  bound uploads and queued work. Set process memory limits and an ingress
  timeout when accepting untrusted media. See the [server guide](docs/API.md).
- Performance can shift on generators released after the November 2026
  training cutoff. Evaluate on the generators used in your workflow.
- Local edits (inpainting a region of a real photo) and face swaps are out of
  scope; the model is trained on fully generated images. On a face-swap
  deepfake set the default profile finds 14% (measured on face crops, a
  different task from a generated full frame). Partial edits are kept as a
  separate evaluation target with its own tooling and output
  ([runbook](docs/runbooks/partial-edits.md)); nothing there feeds the
  verdict. Two opt-in checks look for these cases, `--edit-check` and
  `--face-check`; their weights are not included
  ([what they find and cost](docs/DATA.md)).
- Images that have been shrunk and saved again, as messengers and social apps
  do, are much harder. On copies of 2026 images made by a script to imitate
  WhatsApp and Instagram, the default profile finds 31–36% of the AI images
  (flagging 0.21% of real ones); `--sensitive` finds 61–62% while flagging
  2.3–3.7%. Copies saved from the apps themselves haven't been tested.
- AI images saved as HEIC are found less often. Of 2,649 AI images from the
  training sets' validation parts, 85.5% were found as delivered, 84.3% as
  high-quality JPEG copies, and 76.3% as HEIC copies at a setting close to an
  iPhone's. The network may have seen some of them, so the drop matters more
  than the levels. Real photos were not flagged more often
  ([result](docs/research/heic/RESULT.md)).
- Older generators are a relative weak spot of the default profile: on
  several GAN sets it finds 84–89% where a detector trained on thousands of
  such generators finds nearly all. Those figures are the network's alone; the
  second opinion, now on by default, is there for that.
- On newer generators whose images are saved as JPEG, recall drops: 68% on
  benchmark v2's first draw, where GPTTrace found 75%
  ([result](docs/benchmark/v2/read-a/RESULT.md)).
- The GPU engine, training, the evaluation commands and the video second
  opinion are Apple-only.
- Photo formats: JPEG, PNG, WebP, GIF, BMP and TIFF everywhere, and HEIC and
  HEIF on macOS, where the system's own decoder reads them. Tintype scores the
  file's main picture at full size, turned the way the file says and converted
  to sRGB. It does not look at the short clip of a Live Photo, at depth maps or
  at HDR data. On Linux and Windows, `detect` reports a HEIC photo as
  unreadable and says to convert it, and `batch` skips HEIC files in a folder
  and says how many it skipped. AVIF does not work anywhere.
- Video containers and codecs: on macOS the system decoder reads MP4 and MOV
  with H.264, HEVC or MPEG-4 Part 2, and the pure-Rust reader takes over for
  what it cannot read. That reader, the only one on Linux and Windows, takes
  MP4 and MOV with H.264, HEVC or VP9, and WebM and Matroska with VP9 or VP8,
  all in 4:2:0 only – not lossless H.264, MPEG-4 Part 2, VP9 in 4:2:2 or
  4:4:4, or fragmented files – and such clips are reported as unreadable.
  AVI does not work anywhere. `TINTYPE_DECODER=rust` selects that reader on
  macOS for everything. The HTTP API takes MP4 and MOV uploads with H.264 or
  HEVC only.

## 📜 Licence

| What | Licence |
|---|---|
| Code | MIT OR Apache-2.0 ([LICENSE-MIT](LICENSE-MIT), [LICENSE-APACHE](LICENSE-APACHE)) |
| Trained weights | CC BY-NC-SA 4.0, because of the training data ([models/LICENSE.md](models/LICENSE.md)). **Non-commercial.** |
| Second-opinion weights | Community Forensics 384 px: MIT, bundled as `models/commfor-384.safetensors`. WaveRep: its authors' non-profit licence, not shipped here. |

Third-party notices: [NOTICE.md](NOTICE.md).
