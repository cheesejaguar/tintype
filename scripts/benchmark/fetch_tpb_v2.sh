#!/usr/bin/env bash
# Fetch TPB v2 draw A's source archives, whole and as published, under
# docs/benchmark/v2/ADDENDUM-1.md. Nothing is listed or extracted here:
# each archive is downloaded (resumably) and checked against its published
# checksum, and its SHA-256 is written to $SRC/fetched.tsv for SOURCES.md.
#
#   scripts/benchmark/fetch_tpb_v2.sh [source ...]   # default: all six
#
# Needs: curl, shasum, md5; envs/tpbv2 (huggingface_hub) for MLLM-Generated.
set -uo pipefail
SRC=${SRC:-/Volumes/veracity-data/data/tpb-v2/src}
PY=${PY:-/Users/aaron/Code/veracity-scratch/envs/tpbv2/bin/python}
UA="tpb-v2-fetch/1"
mkdir -p "$SRC"
LOG="$SRC/fetch.log"
say() { echo "$(date -u +%FT%TZ) $*" | tee -a "$LOG"; }

# get URL OUT [sha256|md5:HEX] -> resumable download, checked, recorded
get() {
  local url=$1 out=$2 want=${3:-} tries=0
  mkdir -p "$(dirname "$out")"
  if [ -f "$out.ok" ]; then say "have $out"; return 0; fi
  until curl -fL --retry 8 --retry-delay 20 --retry-all-errors -C - -A "$UA" -o "$out.part" "$url"; do
    tries=$((tries + 1)); [ $tries -ge 5 ] && { say "FAILED $url"; return 1; }; sleep 60
  done
  local sha; sha=$(shasum -a 256 "$out.part" | cut -d' ' -f1)
  case "$want" in
    md5:*) local m; m=$(md5 -q "$out.part"); [ "$m" = "${want#md5:}" ] || { say "MD5 MISMATCH $out $m"; return 1; } ;;
    "") ;;
    *) [ "$sha" = "$want" ] || { say "SHA256 MISMATCH $out $sha"; return 1; } ;;
  esac
  mv "$out.part" "$out" && touch "$out.ok"
  printf '%s\t%s\t%s\t%s\n' "${out#$SRC/}" "$(stat -f %z "$out")" "$sha" "$url" >> "$SRC/fetched.tsv"
  say "ok $out $sha"
}

# pget URL OUT SIZE md5:HEX -> many range requests at once (servers that cap each connection)
pget() {
  local url=$1 out=$2 size=$3 want=$4
  mkdir -p "$(dirname "$out")"
  [ -f "$out.ok" ] && { say "have $out"; return 0; }
  local res
  local check=(--md5 "${want#md5:}"); case "$want" in md5:*) ;; *) check=(--sha256 "$want");; esac
  res=$(python3 -I "$(dirname "$0")/pget.py" "$url" "$out" --size "$size" --workers "${WORKERS:-24}" "${check[@]}" | tee -a "$LOG" | tail -1) || { say "FAILED $url"; return 1; }
  printf '%s\t%s\t%s\t%s\n' "${out#$SRC/}" "$size" "${res##* }" "$url" >> "$SRC/fetched.tsv"
  say "ok $out ${res##* }"
}

aigcguard() {
  local rev=2d57f86190a017bae3a5f495f2d7cf25d8837039 base=https://huggingface.co/datasets/ernie-research/AIGCGuard/resolve
  local d="$SRC/aigcguard"
  get "$base/$rev/SHA256SUMS" "$d/SHA256SUMS" || return 1
  # parts 00-07 are 21,474,836,480 bytes and part 08 is 17,826,529,280 (the repository's file sizes)
  while read -r sha name; do
    local size=21474836480; [ "$name" = AIGCGuard.tar.part_08 ] && size=17826529280
    pget "$base/$rev/$name" "$d/$name" "$size" "$sha" || return 1
  done < "$d/SHA256SUMS"
  # the joined tar's SHA-256, as the card gives it, streamed (not written)
  if [ ! -f "$d/joined.ok" ]; then
    local j; j=$(cat "$d"/AIGCGuard.tar.part_0[0-8] | shasum -a 256 | cut -d' ' -f1)
    [ "$j" = 002b66c1b762fde2f77d19dc5f053ff62fe086627c92a1f1d0ef123c8d42a4f8 ] || { say "AIGCGuard joined tar MISMATCH $j"; return 1; }
    touch "$d/joined.ok"; say "ok AIGCGuard joined tar $j"
  fi
}

rrdataset() {
  pget https://zenodo.org/api/records/14963880/files/RRDataset_test.tar.gz/content \
      "$SRC/rrdataset/RRDataset_test.tar.gz" 20117869400 md5:13c3ff3d61986170cc0c8cf76a35cd4b
}

csafe() {
  # figshare's S3 links run at about 0.5 MB/s per connection, hence pget
  pget https://ndownloader.figshare.com/files/49404274 "$SRC/csafe/iPhone11.zip" 20552133876 md5:13850196f7dd463e695668becf9069e9 || return 1
  pget https://ndownloader.figshare.com/files/49389907 "$SRC/csafe/note10.zip" 28830456375 md5:32f11abba10f71496733df643c8f8b35 || return 1
  pget https://ndownloader.figshare.com/files/49387540 "$SRC/csafe/s20.zip" 18619734674 md5:516be5aa13aee9f13b991b9154058fe3 || return 1
  pget https://ndownloader.figshare.com/files/49387618 "$SRC/csafe/s21.zip" 17588803163 md5:5c5f79e3e508a5cbf7a19e75846091d8
}

mediaeval() {
  # no published checksum: the SHA-256 recorded here pins it (Addendum 1)
  pget https://artifacts.mever.iti.gr/MediaEval2025/itw-sm-sid-val.zip "$SRC/mediaeval/itw-sm-sid-val.zip" 3553693205 md5:
}

sidset() {
  # Google Drive serves large files after a virus-scan notice; confirm=t skips it.
  # If it answers with a sign-in page instead, the file is dropped (Addendum 1).
  local out="$SRC/sidset/test.zip"
  get "https://drive.usercontent.google.com/download?id=1_ivsEV5e14efuv93tJgXjWOondYnEC2G&export=download&confirm=t" "$out" || return 1
  if ! head -c 4 "$out" | xxd -p | grep -q '^504b0304'; then
    say "SID-Set test.zip is not a zip (Google Drive refused?); see $out"; mv "$out" "$out.notzip"; rm -f "$out.ok"; return 1
  fi
}

mllm() {
  # the whole repository at the pin; each file then checked against its LFS SHA-256
  local d="$SRC/mllm" rev=651a325f0ece2744c21d6c68280d2aaac227177b
  [ -f "$d/verified.ok" ] && { say "have mllm"; return 0; }
  HF_HUB_DISABLE_TELEMETRY=1 "$PY" - "$d" "$rev" <<'EOF' 2>&1 | tee -a "$LOG"
import hashlib, json, os, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from huggingface_hub import snapshot_download
d, rev = sys.argv[1], sys.argv[2]
repo = "zr-zhang/MLLM-Generated-Image-Detection-Dataset"
snapshot_download(repo, repo_type="dataset", revision=rev, local_dir=d, max_workers=16)
files, url = [], f"https://huggingface.co/api/datasets/{repo}/tree/{rev}?recursive=true"
while url:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "tpb-v2-fetch/1"}), timeout=120) as r:
        files += [f for f in json.loads(r.read()) if f["type"] == "file"]
        nxt = [p.split(";")[0].strip("<> ") for p in r.headers.get("Link", "").split(",") if 'rel="next"' in p]
        url = nxt[0] if nxt else None
def check(f):
    p = os.path.join(d, f["path"])
    want = (f.get("lfs") or {}).get("oid")
    if not want:
        return None
    h = hashlib.sha256(open(p, "rb").read()).hexdigest()
    return None if h == want else f["path"]
with ThreadPoolExecutor(16) as ex:
    bad = [b for b in ex.map(check, files) if b]
json.dump(files, open(os.path.join(d, "tree.json"), "w"))
print(f"mllm: {len(files)} files, {len(bad)} LFS mismatches", bad[:5])
if bad:
    sys.exit(1)
open(os.path.join(d, "verified.ok"), "w").close()
EOF
  [ -f "$d/verified.ok" ] && printf 'mllm/\t-\t-\thf:zr-zhang/MLLM-Generated-Image-Detection-Dataset@%s (per-file LFS SHA-256 checked)\n' "$rev" >> "$SRC/fetched.tsv"
}

srcs=("$@"); [ ${#srcs[@]} -eq 0 ] && srcs=(mediaeval sidset rrdataset mllm csafe aigcguard)
status=0
for s in "${srcs[@]}"; do say "start $s"; "$s" || { say "source $s FAILED"; status=1; }; done
say "done (status $status)"
exit $status
