#!/bin/bash
# blind-4 (PROTOCOL.md, addendum 1): build | score | read. Each detector scores once.
set -euo pipefail
cd ~/Code/veracity-scratch
H=/Users/aaron/.codex/worktrees/afe8/veracity/docs/results/detector-kpis/tpb-blind4
PY="envs/bghead/bin/python -I"
ROOT=/Volumes/veracity-data/data/tpb-blind4
S=runs/blind4
PRECISE="env TINTYPE_MODEL_DIR=$PWD/wt-main-3509325b/models $PWD/target-precise/release/tintype batch --json --precise"
R=/Users/aaron/.codex/worktrees/afe8/veracity/target/release/tintype
GT="$R batch --json --gpttrace /Volumes/veracity-data/models/gpttrace-flag-pec-v3-e5e2423e/model.safetensors"
mkdir -p $S
case ${1:?phase} in
build)
  [ -s $H/blind4.tsv.gz ] || $PY $H/build_blind4.py $PWD/wt-pr55 --out $H/blind4.tsv.gz --report $H/blind4-build.txt --root $ROOT
  ;;
score)
  # the manifest must be committed before anything scores
  git -C $H ls-files --error-unmatch blind4.tsv.gz > /dev/null || { echo "commit blind4.tsv.gz first"; exit 1; }
  $PY - "$H/blind4.tsv.gz" "$ROOT" > $S/files.txt <<'PYEOF'
import csv, gzip, io, sys
for r in csv.DictReader(io.StringIO(gzip.decompress(open(sys.argv[1], "rb").read()).decode()), delimiter="\t"):
    print(f"{sys.argv[2]}/{r['path']}")
PYEOF
  echo "files: $(wc -l < $S/files.txt)"
  for d in precise gpttrace; do
    case $d in precise) CMD=$PRECISE;; gpttrace) CMD=$GT;; esac
    t0=$(date +%s); [ -s $S/$d.jsonl ] || { tr '\n' '\0' < $S/files.txt | xargs -0 -n 1500 $CMD > $S/$d.jsonl 2> $S/$d.err || [ $? -eq 123 ]; }  # 123: some inputs failed; the read drops them
    echo "$d: $(wc -l < $S/$d.jsonl) rows in $(( $(date +%s) - t0 )) s; load $(uptime | sed 's/.*averages: //')"
  done
  ;;
read)
  $PY $H/blind4_read.py $PWD/wt-pr55 $S | tee $H/read.txt
  ;;
esac
