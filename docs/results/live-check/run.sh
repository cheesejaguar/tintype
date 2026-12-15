#!/bin/bash
# Live-check replay (docs/runbooks/live-check.md). Phases, run by Darkroom:
#   manifests | pilot | pilot-report | replay | transfer | report
# Exploratory, development clips only.
set -euo pipefail
cd ~/Code/veracity-scratch
W=$PWD/live-replay
O=$W/runs/live-replay
B=$O/bin/tintype
M=$W/models/tintype-video.safetensors
PY=/opt/homebrew/bin/python3.14
DR=$PWD/darkroom/bin/dr
mkdir -p "$O"

# How busy the Mac is: load averages, and what holds its CPU and GPU in Darkroom.
machine() {
  { date '+%F %T %Z'; uptime; "$DR" status 2>/dev/null | sed -n '/^resources/,/^running/p' | grep -E 'Mac (GPU|CPU)|Data volume' || true; } > "$O/machine-$1.txt"
}
busy() {
  for f in "$@"; do
    printf '%s: %s; %s. ' "$(basename "$f" .txt | sed 's/^machine-//')" "$(grep -o 'load averages*:.*' "$f" | head -1)" "$(grep 'Mac CPU' "$f" | sed 's/  */ /g' | head -1)"
  done
}
replay() {  # out, then the replay's own arguments
  local out=$1; shift
  [ -s "$O/$out/meta.json" ] && { echo "$O/$out exists"; return 0; }
  shasum -a 256 "$B" "$M" | tee "$O/$out.hashes.txt"
  machine "$out-start"
  "$B" live-replay --weights "$M" --windows 2,4,8 --threads 3 --out "$O/$out.part" "$@"
  machine "$out-end"
  mv "$O/$out.part" "$O/$out"
}

case ${1:?phase} in
manifests)
  "$PY" -I "$W/scripts/live-check-manifests.py" --out "$O/manifests" \
    --durations runs/vp1/pool.S.jsonl runs/vp1/cgv.S.jsonl runs/vp1/gv.S.jsonl
  wc -l "$O"/manifests/*.tsv "$O"/manifests/pilot/*.tsv ;;
pilot)
  # A pipeline check on the CPU engine (no GPU queue); its numbers are not results.
  P=$O/manifests/pilot
  replay pilot --device cpu --manifest "$P/pool.tsv" --manifest "$P/generated.tsv" --partners "$P/partners.tsv" \
    --session 0 --session '0;seek@4=12' --session '0;switch@4'
  replay pilot-transfer --device cpu --manifest "$P/transfer.tsv" --session 0 ;;
pilot-report)
  "$PY" -I "$W/scripts/live-check-report.py" --run "$O/pilot" --transfer "$O/pilot-transfer" --out "$O/pilot-report" --draws 200 \
    --busy "$(busy "$O/machine-pilot-start.txt" "$O/machine-pilot-end.txt")" > /dev/null
  echo "pilot report: $O/pilot-report/report.md (a pipeline check, not a result)" ;;
replay)
  replay main --manifest "$O/manifests/pool.tsv" --manifest "$O/manifests/generated.tsv" --partners "$O/manifests/partners.tsv" \
    --session 0 --session '0;seek@4=12' --session '0;switch@4' ;;
transfer)
  replay transfer --manifest "$O/manifests/transfer.tsv" --session 0 ;;
report)
  # Read once (Darkroom protocol live-replay). The report is committed on this local branch whatever it says.
  st=0
  "$PY" -I "$W/scripts/live-check-report.py" --run "$O/main" --transfer "$O/transfer" --out "$W/docs/results/live-check" \
    --busy "$(busy "$O/machine-main-start.txt" "$O/machine-main-end.txt" "$O/machine-transfer-start.txt" "$O/machine-transfer-end.txt")" || st=$?
  cp "$O/bin/hashes.txt" "$W/docs/results/live-check/hashes.txt"
  cp "$O/main/meta.json" "$W/docs/results/live-check/meta-main.json"
  cp "$O/transfer/meta.json" "$W/docs/results/live-check/meta-transfer.json"
  git -C "$W" add docs/results/live-check/report.md docs/results/live-check/summary.json docs/results/live-check/hashes.txt \
    docs/results/live-check/meta-main.json docs/results/live-check/meta-transfer.json
  git -C "$W" commit -q -m "Live-check replay: the report, exploratory, development clips only (report exit $st)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- docs/results/live-check/report.md docs/results/live-check/summary.json \
    docs/results/live-check/hashes.txt docs/results/live-check/meta-main.json docs/results/live-check/meta-transfer.json
  exit $st ;;
*) echo "phases: manifests | pilot | pilot-report | replay | transfer | report"; exit 1 ;;
esac
