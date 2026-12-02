#!/bin/bash
# TPB v2 draw A (PROTOCOL.md, Addendum 2): build | verify | score. Each detector scores once per condition.
#
#   bash scripts/benchmark/score_tpb_v2.sh build    # the two Tintype builds, from their exact commits
#   bash scripts/benchmark/score_tpb_v2.sh verify   # every file of both conditions against its manifest SHA-256
#   bash scripts/benchmark/score_tpb_v2.sh score    # refuses until draw A's manifests are on origin/main
#
# The read is read_tpb_v2.py. Outputs that exist are never overwritten: a rerun after a failure means moving the
# failed output aside by hand, and the rerun is disclosed in the result.
set -euo pipefail
export PATH=/Users/aaron/.rustup/toolchains/stable-aarch64-apple-darwin/bin:$PATH   # no rustup shims on this machine
HERE=$(cd "$(dirname "$0")/../.." && pwd)                 # the tpb-v2-build checkout
SCR=/Users/aaron/Code/veracity-scratch
D=/Volumes/veracity-data/data/tpb-v2
S=$D/scores
PY="$SCR/envs/tpbv2/bin/python -I"
V060_COMMIT=8636dd5912348f801a3f4b86c20b41c6ebe003a4        # PR #66's --precise build, as blind-4 scored v0.6.0
C_COMMIT=23f44029678b16440aa90d6da1bc030d5968990b           # candidate C's registered build (candidate-c.json)
V060_WT=$SCR/tpb-v2-v060; V060_T=$SCR/target-tpbv2-v060
C_WT=$SCR/tpb-v2-c;       C_T=$SCR/target-tpbv2-c
GT_BIN=/Users/aaron/.codex/worktrees/afe8/veracity/target/release/tintype   # the research build blind-3 and blind-4 used
GT_W=/Volumes/veracity-data/models/gpttrace-flag-pec-v3-e5e2423e/model.safetensors
REF_BIN=$SCR/release-040/target/release/tintype                            # v1's reference runs (score_v1_blind.py)
COMMFOR_W=$SCR/baselines/commfor-384.safetensors
SWINV2_W=$SCR/baselines/swinv2-detector.safetensors

lists() {  # absolute file lists per condition, in manifest order; NUL-separated (some paths have spaces)
  mkdir -p $S
  $PY - "$HERE/docs/benchmark/v2/blind-a.tsv.gz" "$D/A" "$S/files.as-delivered" <<'EOF'
import csv, gzip, sys
rows = list(csv.DictReader(gzip.open(sys.argv[1], "rt"), delimiter="\t"))
open(sys.argv[3], "w").write("".join(f"{sys.argv[2]}/{r['path']}\0" for r in rows))
EOF
  $PY - "$HERE/docs/benchmark/v2/blind-a-fc.tsv.gz" "$D/A-fc" "$S/files.fc" <<'EOF'
import csv, gzip, sys
rows = list(csv.DictReader(gzip.open(sys.argv[1], "rt"), delimiter="\t"))
open(sys.argv[3], "w").write("".join(f"{sys.argv[2]}/{r['path']}\0" for r in rows))
EOF
  for c in as-delivered fc; do  # `tintype score` manifests: path, label, generator, dataset. No label is passed.
    tr '\0' '\n' < $S/files.$c | awk '{print $0"\t0\tx\ttpbv2"}' > $S/files.$c.manifest.tsv
  done
}

case ${1:?phase} in
build)
  for x in "v060 $V060_COMMIT $V060_WT $V060_T" "c $C_COMMIT $C_WT $C_T"; do
    set -- $x
    [ -d $3 ] || git -C "$HERE" worktree add --detach $3 $2
    [ "$(git -C $3 rev-parse HEAD)" = "$2" ] || { echo "$3 is not at $2"; exit 1; }
    [ -z "$(git -C $3 status --porcelain --untracked-files=no)" ] || { echo "$3 has local changes"; exit 1; }
    t0=$(date +%s)
    (cd $3 && CARGO_TARGET_DIR=$4 cargo build --release --locked -q)
    echo "$1: built $2 in $(( $(date +%s) - t0 )) s with $(rustc --version); $(shasum -a 256 $4/release/tintype | cut -c1-64)"
  done
  ;;
verify)
  lists
  $PY - "$HERE/docs/benchmark/v2" "$D" <<'EOF'
import csv, gzip, hashlib, sys
from concurrent.futures import ThreadPoolExecutor
def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()
for man, root in (("blind-a.tsv.gz", "A"), ("blind-a-fc.tsv.gz", "A-fc")):
    rows = list(csv.DictReader(gzip.open(f"{sys.argv[1]}/{man}", "rt"), delimiter="\t"))
    with ThreadPoolExecutor(16) as ex:
        got = list(ex.map(lambda r: sha(f"{sys.argv[2]}/{root}/{r['path']}"), rows))
    bad = [r["path"] for r, g in zip(rows, got) if g != r["sha256"]]
    print(f"{man}: {len(rows)} files, {len(bad)} differ from the manifest {bad[:3]}")
    if bad:
        sys.exit(1)
EOF
  ;;
score)
  # Addendum 2: nothing scores until draw A's manifests are on main, byte for byte as committed here.
  git -C "$HERE" fetch -q origin main
  for f in blind-a.tsv.gz blind-a-fc.tsv.gz ADDENDUM-2.md; do
    [ "$(git -C "$HERE" rev-parse origin/main:docs/benchmark/v2/$f 2>/dev/null)" = "$(git -C "$HERE" rev-parse HEAD:docs/benchmark/v2/$f)" ] \
      || { echo "docs/benchmark/v2/$f is not on origin/main as committed here: wait for #73"; exit 1; }
  done
  lists
  echo "files: as-delivered $(tr -cd '\0' < $S/files.as-delivered | wc -c | tr -d ' '), fc $(tr -cd '\0' < $S/files.fc | wc -c | tr -d ' ')"
  {
    echo "date $(date -u +%FT%TZ); macOS $(sw_vers -productVersion); $(sysctl -n machdep.cpu.brand_string)"
    for b in $V060_T/release/tintype $C_T/release/tintype $GT_BIN $REF_BIN; do echo "binary $(shasum -a 256 $b)"; done
    for w in $V060_WT/models/* $C_WT/models/* $GT_W $COMMFOR_W $SWINV2_W; do echo "weights $(shasum -a 256 "$w")"; done
    echo "v060 commit $V060_COMMIT; c commit $C_COMMIT; gpttrace: the research build blind-3 and blind-4 used (binary dated $(stat -f %Sm $GT_BIN))"
  } > $S/provenance.txt
  for d in v060 c gpttrace commfor swinv2; do
    case $d in
      v060)     CMD="env TINTYPE_MODEL_DIR=$V060_WT/models $V060_T/release/tintype batch --json --precise";;
      c)        CMD="env TINTYPE_MODEL_DIR=$C_WT/models $C_T/release/tintype batch --json --precise";;
      gpttrace) CMD="$GT_BIN batch --json --gpttrace $GT_W";;
      commfor)  CMD="$REF_BIN score --reference commfor --weights $COMMFOR_W";;
      swinv2)   CMD="$REF_BIN score --reference swinv2 --weights $SWINV2_W";;
    esac
    for c in fc as-delivered; do
      case $d in commfor|swinv2) o=$S/$d.$c.tsv;; *) o=$S/$d.$c.jsonl;; esac
      [ -s $o ] && { echo "$d $c: have $o"; continue; }
      t0=$(date +%s)
      case $d in
        commfor|swinv2) $CMD --manifest $S/files.$c.manifest.tsv --out $o 2> $S/$d.$c.err || { echo "$d $c exited $?"; exit 1; } ;;
        # A batch with an input it could not decode exits 1; those rows carry an `error` and the read drops them. macOS
        # xargs then exits 1 (GNU xargs: 123; the first run stopped here, after v060 as-delivered had written every row).
        # Accept that only with a row for every file: a batch that stopped or crashed leaves rows missing, and stops.
        *) xargs -0 -n 1500 $CMD < $S/files.$c > $o 2> $S/$d.$c.err || {
             x=$?; n=$(tr -cd '\0' < $S/files.$c | wc -c | tr -d ' '); r=$(wc -l < $o | tr -d ' ')
             [ $x -eq 1 ] && [ "$r" = "$n" ] || { echo "$d $c: xargs exited $x with $r of $n rows"; exit 1; }
             echo "$d $c: xargs exited 1 with all $n rows (inputs it could not decode: $d.$c.err)"; } ;;
      esac
      dt=$(( $(date +%s) - t0 ))
      echo "$d $c: $(wc -l < $o | tr -d ' ') rows in $dt s; load $(uptime | sed 's/.*averages: //')"
      echo "$d $c $dt" >> $S/seconds.txt
    done
  done
  ;;
esac
