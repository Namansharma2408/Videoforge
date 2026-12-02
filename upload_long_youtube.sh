#!/usr/bin/env bash
# Upload a numbered long-form (16:9) video from data/output/long_form_youtube to YouTube only.
#
# Usage:
#   ./upload_long_youtube.sh ID [--privacy public|unlisted|private] [--no-promote]
#   ./upload_long_youtube.sh --list
#
# Examples:
#   ./upload_long_youtube.sh 001
#   ./upload_long_youtube.sh 001 --privacy unlisted
#
# After a public upload it promotes the video: posts the Instagram Story (instagram_story.mp4,
# built with `python main.py story` from the folder's spec if missing) and writes youtube_community_post.txt
# for you to paste in YouTube Studio > Create > Create post. --no-promote skips all of it.
#
# Each folder holds one MP4, youtube_metadata.json and a 1280x720 thumbnail
# (youtube_thumbnail_16x9.jpg, else .png). The Instagram link is added to the
# description, a second run never re-uploads (it only retries the thumbnail),
# and the result is saved next to the MP4 as <name>_upload_results.json.
# Chapters are already in the description. captions_en.srt can be added in
# YouTube Studio under Subtitles.
set -uo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
ROOT_DIR="${VF_LONG_ROOT:-$SCRIPT_DIR/data/output/long_form_youtube}"
cd -- "$SCRIPT_DIR" || exit 2

die() { printf 'ERROR: %s\n' "$1" >&2; exit 2; }
usage() { sed -n '2,22p' "$0" | sed 's/^# \{0,1\}//'; }

if [[ "${1:-}" == --list ]]; then
  shopt -s nullglob
  for d in "$ROOT_DIR"/[0-9][0-9][0-9]_*/; do
    d=${d%/}
    status="not uploaded"
    for r in "$d"/*_upload_results.json; do
      [[ $(basename -- "$r") == instagram_story_* ]] && continue
      status=$(python -c 'import json,sys; d=json.load(open(sys.argv[1])).get("youtube",{}); print(d.get("url","no video id") if d.get("video_id") else "failed / incomplete")' "$r")
    done
    title=$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))["title"])' "$d/youtube_metadata.json" 2>/dev/null || echo "(no metadata)")
    printf '%s  %-75s %s\n' "$(basename "$d" | cut -c1-3)" "$title" "$status"
  done
  exit 0
fi

[[ $# -gt 0 ]] || { usage >&2; exit 2; }
[[ "$1" == -h || "$1" == --help ]] && { usage; exit 0; }

ID=$1; shift
[[ "$ID" =~ ^[0-9]{3}$ ]] || die "ID must be exactly three digits, such as 001"
PRIVACY=public
PROMOTE=1
while [[ $# -gt 0 ]]; do
  case "$1" in
    --privacy) [[ $# -ge 2 ]] || die "--privacy needs public, unlisted, or private"; PRIVACY=$2; shift 2 ;;
    --no-promote) PROMOTE=0; shift ;;
    -h|--help) usage; exit 0 ;;
    *) die "Unknown option: $1 (this script uploads to YouTube only)" ;;
  esac
done
case "$PRIVACY" in public|unlisted|private) ;; *) die "Invalid privacy: $PRIVACY" ;; esac

shopt -s nullglob
folders=("$ROOT_DIR/${ID}_"*)
[[ ${#folders[@]} -eq 1 && -d "${folders[0]}" ]] || die "Expected one folder for ID $ID in $ROOT_DIR; found ${#folders[@]}"
DIR=${folders[0]}

videos=()
for v in "$DIR"/*.mp4; do [[ $(basename -- "$v") == instagram_story* ]] || videos+=("$v"); done
[[ ${#videos[@]} -eq 1 ]] || die "Expected exactly one MP4 in $(basename -- "$DIR"); found ${#videos[@]}"
VIDEO=$(realpath -- "${videos[0]}")

METADATA="$DIR/youtube_metadata.json"
[[ -f "$METADATA" ]] || die "Missing youtube_metadata.json in $(basename -- "$DIR")"

THUMBNAIL=
for t in youtube_thumbnail_16x9.jpg youtube_thumbnail_16x9.png; do
  if [[ -f "$DIR/$t" && $(stat -c %s "$DIR/$t") -lt 2000000 ]]; then THUMBNAIL="$DIR/$t"; break; fi
done
[[ -n "$THUMBNAIL" ]] || printf 'Notice: no 16:9 thumbnail under 2 MB; uploading without a custom thumbnail.\n' >&2

# Sanity checks YouTube would otherwise reject: landscape video, title length, no angle brackets.
python - "$VIDEO" "$METADATA" <<'PY' || die "Pre-upload checks failed"
import json, subprocess, sys
video, meta_path = sys.argv[1:]
meta = json.load(open(meta_path, encoding="utf-8"))
title, desc = meta.get("title", ""), meta.get("description", "")
problems = []
if not title.strip(): problems.append("title is empty")
if len(title) > 100: problems.append(f"title is {len(title)} characters (max 100)")
if any(c in title + desc for c in "<>"): problems.append("title or description contains < or >")
if len(desc) > 5000: problems.append(f"description is {len(desc)} characters (max 5000)")
w, h = map(int, subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
    "stream=width,height", "-of", "csv=p=0:s=x", video], capture_output=True, text=True).stdout.strip().split("x"))
if w <= h: problems.append(f"video is {w}x{h}, not landscape")
for p in problems: print("  -", p, file=sys.stderr)
sys.exit(1 if problems else 0)
PY

TMP=$(mktemp -d "${TMPDIR:-/tmp}/vf-long-${ID}.XXXXXX") || die "Could not create a temporary directory"
trap 'rm -rf -- "$TMP"' EXIT

TITLE=$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))["title"])' "$METADATA")
python "$SCRIPT_DIR/scripts/enforce_channel_links.py" --metadata "$METADATA" --caption - --title "$TITLE" \
  --metadata-out "$TMP/youtube_metadata.json" --caption-out "$TMP/unused_caption.txt" ||
  die "Could not add the channel link to the description"

RESULTS="${VIDEO%.*}_upload_results.json"

# Instagram Story + YouTube community post text for a public video. Safe to re-run: a posted Story is
# never re-posted, and the community post text is just rewritten (you post it by hand).
promote() {
  [[ $PROMOTE -eq 1 ]] || return 0
  if [[ "$PRIVACY" != public ]]; then
    printf 'Skipping the Story and community post: the video is %s.\n' "$PRIVACY"; return 0
  fi
  printf '\n---- Promotion ----\n'
  if [[ ! -f "$DIR/instagram_story.mp4" ]]; then
    printf 'Building the Instagram Story from the spec (a few minutes)...\n'
    scripts/safe_run.sh .venv/bin/python main.py story "$DIR" | grep -v '  frame ' ||
      { printf 'WARNING: no Story built for %s (its spec needs a "story" block); the YouTube upload itself is fine.\n' "$ID" >&2; return 0; }
  fi
  if [[ -f "$DIR/instagram_story.mp4" ]]; then
    ./upload_story.sh "$ID" || printf 'WARNING: Story upload failed; retry with ./upload_story.sh %s\n' "$ID" >&2
  fi
  python scripts/community_post.py "$DIR" &&
    printf 'Community post: paste %s/youtube_community_post.txt in YouTube Studio > Create > Create post.\n' "$(basename -- "$DIR")" ||
    printf 'WARNING: could not write the community post text.\n' >&2
}

printf '\n========================================\n'
printf '   VideoForge Long-Form YouTube Upload\n'
printf '========================================\n'
printf 'ID:        %s\n' "$ID"
printf 'Folder:    %s\n' "$(basename -- "$DIR")"
printf 'Video:     %s\n' "$(basename -- "$VIDEO")"
printf 'Title:     %s\n' "$TITLE"
printf 'Privacy:   %s\n' "$PRIVACY"
printf 'Thumbnail: %s\n' "${THUMBNAIL:+$(basename -- "$THUMBNAIL")}"
printf '========================================\n'

# Already uploaded? Only retry the thumbnail, never upload twice.
VIDEO_ID=
if [[ -f "$RESULTS" ]]; then
  VIDEO_ID=$(python -c 'import json,sys; print(json.load(open(sys.argv[1])).get("youtube",{}).get("video_id",""))' "$RESULTS" 2>/dev/null)
fi
if [[ -n "$VIDEO_ID" ]]; then
  printf 'Already on YouTube: https://youtu.be/%s (skipping the upload).\n' "$VIDEO_ID"
  if [[ -n "$THUMBNAIL" ]]; then
    printf 'Re-applying the thumbnail...\n'
    "$SCRIPT_DIR/.venv/bin/python" "$SCRIPT_DIR/main.py" set-thumbnail -- "$VIDEO_ID" "$THUMBNAIL" || die "Could not apply the thumbnail"
  fi
  promote
  exit 0
fi

cmd=("$SCRIPT_DIR/.venv/bin/python" "$SCRIPT_DIR/main.py" upload "$VIDEO" --platform youtube --privacy "$PRIVACY" --metadata "$TMP/youtube_metadata.json")
[[ -n "$THUMBNAIL" ]] && cmd+=(--thumbnail "$THUMBNAIL")

if "${cmd[@]}"; then
  printf '\nUpload finished. Results: %s\n' "$RESULTS"
  printf 'Next in YouTube Studio: add captions_en.srt (Subtitles), end screen (last 12 s are kept clear) and a playlist.\n'
  promote
else
  die "YouTube upload failed; see the output above"
fi
