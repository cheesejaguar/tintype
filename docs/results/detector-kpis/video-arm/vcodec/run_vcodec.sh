#!/bin/bash
# DIAGNOSTIC-VIDEO-CODEC.md (822b7845). Variants made one at a time in scratch, scored with v0.4.0, deleted.
set -u
W=/Volumes/veracity-data/data/vstore/wasitai
T=/Users/aaron/Code/veracity-scratch/release-040/target/release/tintype
R=/Users/aaron/Code/veracity-scratch/runs/vcodec
TMP=/private/tmp/claude-501/-Users-aaron-Code/215db136-19e4-46e2-b427-9ac1fc9a56aa/scratchpad/vcodec
mkdir -p $R $TMP
cd /Users/aaron/Code/veracity-scratch/release-040

score() {  # name, files...
  local n=$1; shift
  [ -s $R/$n.jsonl ] && return
  $T batch --json "$@" > $R/$n.jsonl 2> $R/$n.err
}
score orig $W/videos/*.mp4
score messenger $W/videos_social/messenger/*.mp4

sc() { echo "scale='if(gt(iw,ih),$1,-2)':'if(gt(iw,ih),-2,$1)':flags=lanczos"; }
declare -a V=(
  "s848_crf18|-vf $(sc 848) -c:v libx264 -crf 18"
  "full_crf30|-vf scale=trunc(iw/2)*2:trunc(ih/2)*2 -c:v libx264 -crf 30"
  "full_crf36|-vf scale=trunc(iw/2)*2:trunc(ih/2)*2 -c:v libx264 -crf 36"
  "s848_crf30|-vf $(sc 848) -c:v libx264 -crf 30"
  "s848_crf36|-vf $(sc 848) -c:v libx264 -crf 36"
  "s480_crf28|-vf $(sc 480) -c:v libx264 -crf 28"
  "s848_hevc30|-vf $(sc 848) -c:v libx265 -crf 30 -x265-params log-level=error"
  "s848_vp9_40|-vf $(sc 848) -c:v libvpx-vp9 -crf 40 -b:v 0 -row-mt 1"
  "s848_av1_40|-vf $(sc 848) -c:v libsvtav1 -crf 40 -preset 8"
)
for v in "${V[@]}"; do
  n=${v%%|*}; a=${v#*|}
  [ -s $R/$n.jsonl ] && continue
  rm -rf $TMP/$n; mkdir -p $TMP/$n
  for f in $W/videos/*.mp4; do
    ffmpeg -nostdin -loglevel error -y -i $f -an $a -pix_fmt yuv420p $TMP/$n/$(basename $f) || echo "encode fail $n $f" >> $R/fails.txt
  done
  for f in $TMP/$n/*.mp4; do
    echo -e "$(basename $f)\t$(ffprobe -v error -select_streams v:0 -show_entries stream=width,height -show_entries format=bit_rate -of csv=p=0 $f | tr '\n' ',')"
  done > $R/$n.probe.tsv
  score $n $TMP/$n/*.mp4
  rm -rf $TMP/$n
  echo "$n done $(date +%H:%M)"
done
for f in $W/videos_social/messenger/*.mp4; do
  echo -e "$(basename $f)\t$(ffprobe -v error -select_streams v:0 -show_entries stream=width,height -show_entries format=bit_rate -of csv=p=0 $f | tr '\n' ',')"
done > $R/messenger.probe.tsv
for f in $W/videos/*.mp4; do
  echo -e "$(basename $f)\t$(ffprobe -v error -select_streams v:0 -show_entries stream=width,height -show_entries format=bit_rate -of csv=p=0 $f | tr '\n' ',')"
done > $R/orig.probe.tsv
echo "all done"
