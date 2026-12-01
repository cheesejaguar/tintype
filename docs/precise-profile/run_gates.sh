#!/bin/bash
# docs/precise-profile/PROTOCOL.md, gates 2-4. Each run scores once.
set -euo pipefail
cd ~/Code/veracity-scratch
H=$(cd "$(dirname "$0")" && pwd)
M=$PWD/wt-main-3509325b/models            # v0.6.0's models, for both binaries
A=$PWD/target-main7d/release/tintype      # main 7d678015 (wt-t2claim: no source change)
B=$PWD/target-precise/release/tintype     # this branch
O=runs/precise-gates
mkdir -p $O
# Gate 2: default output byte-identical on the speed sample (RAM disk), main then branch, each timed once
for x in A B; do
  bin=${!x}
  s=$(python3 -c 'import time; print(time.time())')
  TINTYPE_MODEL_DIR=$M $bin batch --json /Volumes/TPBRAM/sample > $O/sample-$x.jsonl 2> $O/sample-$x.err
  e=$(python3 -c 'import time; print(time.time())')
  echo "$x $(python3 -c "print(round($e - $s, 2))") s" >> $O/sample-times.txt
done
# Gate 3: --precise on the open split (batch 9), every file once
gzip -dc wt-pr55/docs/results/batch9-gpttrace/scores.tsv.gz | awk -F'\t' 'NR>1 {print $1}' | tr '\n' '\0' > $O/open.paths0
xargs -0 -n 1500 env TINTYPE_MODEL_DIR=$M $B batch --json --precise < $O/open.paths0 > $O/open-precise.jsonl 2> $O/open-precise.err || [ $? -eq 123 ]
envs/bghead/bin/python -I $H/check_gates.py $O | tee $H/gates.txt
