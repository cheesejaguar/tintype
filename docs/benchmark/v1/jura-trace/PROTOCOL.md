# Jura Trace 1.3.0 on TPB v1 open

Registered 17 December 2026 before fetching the software or scoring. Only the
publisher's release text, metadata and model card were consulted. No prior
Jura run was found in the local Darkroom job list or published table.

## Scope

Use the fixed [open manifest](../open.tsv.gz) with SHA-256
`8067550f8c19c7f9c2f584afb5d5b506c5cf7da5ab3848ac786b89d351959011`.
All 24,961 original files across 27 sets (13,475 generated and 11,486 real)
must match by size and hash. No transformations, fitting, exclusions or new
data. Preserve the existing evaluation-only licences and restrictions.
Treat possible overlap with the publisher's training sources as unknown.
Do not access the blind split. No third-party service receives photos.

## Detector and decision

Use the [official Apple Silicon distribution](https://github.com/Jura-Labs/jura-trace/releases/tag/v1.3.0),
AGPL-3.0-or-later for the code. Verify the app archive against
`7a0ae8224dc06feddbe6217260b29b928c749f1cc9cf6e9a20b64850da756a24`
and verify the signature. Pin the B2 [card](https://github.com/Jura-Labs/jura-trace/releases/download/v1.3.0/model-card-b2.json)
at `43eaf40b3b6797a64dd5ffd1710b732a6c19bd4e43d2d0f3be180ac81543f307`.
Use the shipped AI image check (B2 plus GBM v4), its preprocessing and its
AI-positive decision. No fallback to the older probe. Exclude the overall
trust score, which also measures non-AI edits and metadata. The release
notes mention both 0.58 and 0.66. Resolve the exact output, direction,
tie handling and cutoff from the shipped interface on unrelated fixtures,
and commit the adapter and these details before any open image is scored.
Stop without a ranking if a faithful local interface cannot be verified.
Do not infer the application's result from one of its component models.

## Read once

Register in Darkroom. Save one finite score or explicit error per unique
file, resuming only unfinished rows after interruption. Require a complete,
duplicate-free mapping to the manifest. Use the [open conventions](../leaderboard-open/PROTOCOL.md)
for failures (negative decision and lowest rank), pooling, per-set results
and 2,000 bootstrap draws with seed 20261125. Report coverage, errors, TP,
FP, TN, FN, precision, recall, F1, FPR, recall at 1% FPR, AUROC with half
credit for ties and uncertainty. Reproduce known open control results before
reading. Publish aggregate evidence only. No timing claim or comparison of
the publisher's in-house metrics to TPB. No deployment from this protocol.

## Interface freeze before any open scores

Darkroom jobs 3804 and 3805 used only the signed application's bundled
practice files. The archive and the five B2 files match the published
digests. The GBM digest starts with 512def7ec62c. Apple M6, macOS,
Apple Silicon app with the bundled CLI, local ephemeral server and model
runtime. The server is restricted to local connections. Deep mode, API 1.0.
The two camera runs agreed. The generated example returned synthetic and
the camera and resaved examples returned authentic. In deepfakeResult the
threshold metadata specifies **above 0.66** for the blended synthetic verdict.
Use that returned verdict, counting inconclusive as no flag. Map the
continuous score x to 0.5 + (x − 0.66)/2 and preserve the verdict at a
rounded boundary. Fail closed on a version change or a service failure.
Count unsupported formats and unavailable AI checks as errors.
Use sorted SHA-256 plus extension, two interleaved shards, with duplicate
paths for identical bytes joined back to their original manifest rows.
No score inspection before completion. Partial output is never a ranking.

## Recovery at 12:16 Pacific

Job 3808 stopped on a combined mode, hash and degraded-service check after
18 completed files. The unsuccessful response was discarded without a
score. Resume only rows with no saved answer. Separate the checks so that
a wrong mode or digest still halts, and log a degraded result as an error
as for an unavailable AI check. No change to any valid decision. The
second shard still has the original code until its next start. No aggregate
or individual detector scores were examined for this repair.

## Memory recovery at 14:42 Pacific

The two long-lived helpers each grew to about 34 GB after more than
4,500 inputs. Stop both helpers gracefully. Keep every saved answer in
order, revalidate the completed prefix on resume and continue with the
first missing file. For the remainder, restart the same local service
after at most 250 files per process and rerun both fixture checks on
every start. Keep the decision rule, model checks and error handling
unchanged. This is an accuracy comparison only. No individual scores or
interim aggregates were inspected.

## Aggregate on a separate computer

After both scoring workers finish, compute the single aggregate on
the MacBook Pro. Only the completed answer files, verification marker,
frozen open manifest, reader and existing control data are needed.
No images move. The worker receives the original four-system reference
from commit b7226c525b2ed70c0b948de15b91834b7b5f28b8 as a file.
Check its SHA-256 both on the repository and on the worker, and require
the same four control results before accessing either new answer file.
No change to the score transformation, definitions or bootstrap.
