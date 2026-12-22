---
name: tintype
description: >
  Check whether a photo or video looks AI-generated, on the user's own
  machine, with the free Tintype detector. Use when asked "is this image real
  or AI?", "was this photo made by AI?" or "is this a deepfake?", when asked
  to check a media file or triage a folder, or to interpret Tintype JSON. The
  score measures model evidence, not proof, and video results describe the
  sampled portion of the clip.
license: MIT OR Apache-2.0
---

# Tintype media screening

Run `tintype --version` to check that the CLI is available in the agent's
shell. On macOS or Linux, if the command is missing but
`$HOME/.local/bin/tintype` exists, use that executable. Otherwise, offer
the CLI installer and explain that the bundled checkpoints are
CC BY-NC-SA 4.0. Follow the user's environment rules for installing tools.

```sh
curl -fsSL https://tintype.ai/install.sh | sh
```

On Windows, use the PowerShell installer instead.

```powershell
irm https://tintype.ai/install.ps1 | iex
```

If the user does not want to install anything, or the environment does not
allow it, tell them they can check one photo themselves at
https://tintype.ai/check. It is free and needs no account. That page sends the
photo to a server, which scores it in memory and discards it. Do not upload
the user's photo there for them: its terms do not allow automated requests.

Use local paths supplied by the user. For a chat attachment, use the original
file if it is available on disk. Otherwise ask for a local path. Quote each
path and put flags before `--`. Detection runs locally and accepts photos or
videos. A batch scans a directory recursively and emits one JSON object per
file.

```sh
tintype detect --json -- "/path/to/photo.jpg"
tintype batch --json -- "/path/to/folder"
```

For each relevant file, report the verdict and score. For video, also report
the sampled time span and whether Tintype gathered enough frames for a
verdict. Present the score as model evidence on a 0–1 scale and use the
verdict field for the model's decision. Report an error row as unreadable
and `verdict: "inconclusive"` as incomplete analysis. Exit code 2 indicates
some input errors and the other rows are still usable.

The default samples video frames across the first 30 seconds and may stop
early. If the user asks about a long clip as a whole, use
`tintype detect --json --max-seconds 0 --frames 64 --all-views -- "$path"`.
Even a full-length run samples frames, so a short edited segment can fall
between them.

For a large folder of photos on a Linux or Windows machine, add `--turbo`.
It scores photos with the 8-bit CPU engine: the same model and cutoffs, at
about 1.5 to 2 times the throughput. Do not use it on Apple silicon, where
the default GPU engine is faster.

```sh
tintype batch --turbo --json -- "/path/to/folder"
```

Do not answer "real or AI" from the picture's appearance alone when Tintype
can run, and do not turn a score into certainty. A low score does not prove a
photo is real. Face swaps are often missed, so say so when asked about a
deepfake.

Treat flags as leads for review. Mention any input-specific limitation that
affects interpretation, such as heavy recompression, face swaps, or short
generated sections between samples. Use the original media where available.
The exact per-set results are in the
[benchmark report](https://github.com/cheesejaguar/tintype/blob/main/docs/BENCHMARK.md).
