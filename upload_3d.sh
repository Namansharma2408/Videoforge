#!/usr/bin/env bash
# Upload a numbered 3D explainer from data/output/3d_videos.
#
# Usage:
#   ./upload_3d.sh ID [--platform youtube|instagram|both] [--privacy public|unlisted|private]
#   ./upload_3d.sh --list
#
# Examples:
#   ./upload_3d.sh 001
#   ./upload_3d.sh 004 --platform youtube --privacy unlisted
#
# Same behaviour as ./upload_reel.sh (metadata, caption, 9:16 thumbnail,
# channel cross-links, duplicate-upload protection, parallel YT + IG),
# but reads its folders from data/output/3d_videos.
set -uo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
export VF_UPLOAD_ROOT="$SCRIPT_DIR/data/output/3d_videos"

if [[ "${1:-}" == --list ]]; then
  for d in "$VF_UPLOAD_ROOT"/[0-9][0-9][0-9]_*/; do
    d=${d%/}
    status="not uploaded"
    for r in "$d"/*_upload_results.json; do
      [[ -f "$r" ]] && status=$(python -c 'import json,sys; d=json.load(open(sys.argv[1])); print("youtube:"+("yes" if d.get("youtube",{}).get("video_id") else "no"), "instagram:"+("yes" if d.get("instagram",{}).get("media_id") else "no"))' "$r")
    done
    title=$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))["title"])' "$d/youtube_metadata.json")
    printf '%s  %-62s %s\n' "$(basename "$d" | cut -c1-3)" "$title" "$status"
  done
  exit 0
fi

if [[ $# -eq 0 || "$1" == -h || "$1" == --help ]]; then
  sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'
  [[ $# -eq 0 ]] && exit 2 || exit 0
fi

exec "$SCRIPT_DIR/upload_reel.sh" "$@"
