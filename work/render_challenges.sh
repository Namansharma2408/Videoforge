#!/bin/bash
# Render every Coding Cinema challenge spec.
#
# Usage: bash work/render_challenges.sh [first] [last]
set -u
cd /home/naman/CodeFiles/videoforge

ORDER=(P01 P02 P03 P04 P05 P06 P07 P08 P09 P10 P11 P12 P13 P14 P15 \
       P16 P17 P18 P19 P20 P21 P22 P23 P24 P25 N01 N02 N03 N04 N05)

FIRST=${1:-150}
LAST=${2:-179}

index=0
for id in "${ORDER[@]}"; do
  number=$((FIRST + index))
  folder=$(printf "%d_%s" "$number" "$(echo "$id" | tr 'A-Z' 'a-z')")
  out="data/output/uploading/${folder}"
  mkdir -p "$out"
  echo "=== ${id} -> ${out}"
  .venv/bin/python main.py render "work/specs/challenge/${id}.json" \
      --quality final --tts-provider auto --workers 4 --out "$out" \
      > "/tmp/render_${id}.log" 2>&1
  status=$?
  if [ $status -ne 0 ]; then
    echo "RENDER FAILED ${id} (exit ${status})"
    tail -5 "/tmp/render_${id}.log"
  else
    echo "ok ${id} -> $(ls -la "$out"/*.mp4 2>/dev/null | awk '{print $5}') bytes"
  fi
  index=$((index + 1))
done
echo "ALL DONE"
