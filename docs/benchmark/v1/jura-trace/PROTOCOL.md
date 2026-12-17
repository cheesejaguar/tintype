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
