#!/bin/bash
# Tintype v0.6.0's one scoring of TPB v1 blind (ADDENDUM-2). Run from veracity-scratch. Refuses to run twice.
set -u
out=runs/leaderboard-blind/tintype-v060.jsonl
mkdir -p runs/leaderboard-blind
[ -e "$out" ] && { echo "$out exists: this scoring runs once"; exit 1; }
w=wt-release
{ shasum -a 256 $w/target/release/tintype $w/models/tintype.safetensors $w/models/tintype.json $w/models/commfor-384.safetensors; } | cut -c1-16 | tr '\n' ' '
echo; [ "$(shasum -a 256 $w/target/release/tintype | cut -c1-8)" = 7871ad82 ] || exit 1
TINTYPE_MODEL_DIR=$PWD/$w/models $w/target/release/tintype batch --json "$1" > "$out.part" 2> runs/leaderboard-blind/tintype-v060.err
rc=$?
mv "$out.part" "$out"
echo "exit $rc, $(wc -l < "$out") rows"; tail -3 runs/leaderboard-blind/tintype-v060.err
[ "$(grep -c '^{' "$out")" = 23843 ]
