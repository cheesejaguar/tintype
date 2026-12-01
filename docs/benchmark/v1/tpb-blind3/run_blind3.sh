#!/bin/bash
# blind-3 (PROTOCOL.md): build | score | read. Each detector scores once.
set -euo pipefail
cd ~/Code/veracity-scratch
H=/Users/aaron/.codex/worktrees/afe8/veracity/docs/results/detector-kpis/tpb-blind3
PY="envs/bghead/bin/python -I"
ROOT=/Volumes/veracity-data/data/tpb-blind3
S=runs/blind3
V050="env TINTYPE_MODEL_DIR=$PWD/wt-pr55/models $PWD/wt-pr55/target/release/tintype batch --json"
V060="env TINTYPE_MODEL_DIR=$PWD/wt-main-3509325b/models $PWD/target-main/release/tintype batch --json"
R=/Users/aaron/.codex/worktrees/afe8/veracity/target/release/tintype
GT="$R batch --json --gpttrace /Volumes/veracity-data/models/gpttrace-flag-pec-v3-e5e2423e/model.safetensors"
SO="--photo-second-opinion baselines/commfor-384.safetensors"
A25=runs/land26fz10/cand-A25
mkdir -p $S
case ${1:?phase} in
build)
  [ -s $H/blind3.tsv.gz ] || $PY $H/build_blind3.py $PWD/wt-pr55 --out $H/blind3.tsv.gz --report $H/blind3-build.txt --root $ROOT
  [ -s $H/fs3.tsv.gz ] || $PY $H/build_fs3.py $PWD/wt-pr55 --out $H/fs3.tsv.gz --report $H/fs3-build.txt
  ;;
score)
  # both manifests must be committed before anything scores
  git -C $H ls-files --error-unmatch blind3.tsv.gz fs3.tsv.gz > /dev/null || { echo "commit blind3.tsv.gz and fs3.tsv.gz first"; exit 1; }
  $PY - "$H/blind3.tsv.gz" "$ROOT" "$H/fs3.tsv.gz" > $S/files.txt <<'PYEOF'
import csv, gzip, io, sys
for r in csv.DictReader(io.StringIO(gzip.decompress(open(sys.argv[1], "rb").read()).decode()), delimiter="\t"):
    print(f"{sys.argv[2]}/{r['path']}")
for r in csv.DictReader(io.StringIO(gzip.decompress(open(sys.argv[3], "rb").read()).decode()), delimiter="\t"):
    print(r["path"])
PYEOF
  awk '{print $0"\t0\tx\tblind3"}' $S/files.txt > $S/files.manifest.tsv
  echo "files: $(wc -l < $S/files.txt)"
  for d in v050 v060 gpttrace; do
    case $d in v050) CMD=$V050;; v060) CMD=$V060;; gpttrace) CMD=$GT;; esac
    t0=$(date +%s); [ -s $S/$d.jsonl ] || { tr '\n' '\0' < $S/files.txt | xargs -0 -n 1500 $CMD > $S/$d.jsonl 2> $S/$d.err || [ $? -eq 123 ]; }  # 123: some inputs failed; the read drops them
    echo "$d: $(wc -l < $S/$d.jsonl) rows in $(( $(date +%s) - t0 )) s; load $(uptime | sed 's/.*averages: //')"
  done
  t0=$(date +%s); [ -s $S/a25.tsv ] || $R score --weights $A25/tintype.safetensors $SO --manifest $S/files.manifest.tsv --out $S/a25.tsv 2> $S/a25.err || echo "A25 exited $?"
  echo "A25: $(wc -l < $S/a25.tsv) rows in $(( $(date +%s) - t0 )) s"
  ;;
read)
  $PY $H/blind3_read.py read $PWD/wt-pr55 $S | tee $S/read.txt
  ;;
esac
