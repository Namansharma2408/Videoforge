
#!/usr/bin/env bash
set -uo pipefail

usage() {
  cat <<'EOF'
Upload a numbered video from data/output/uploading.

Usage:
  ./upload_reel.sh ID [--platform youtube|instagram|both] [--privacy public|unlisted|private]

Examples:
  ./upload_reel.sh 181
  ./upload_reel.sh 211 --platform youtube --privacy unlisted
  ./upload_reel.sh 222 --platform both --privacy public

The ID selects the folder and the script finds its MP4, YouTube metadata,
Instagram caption, and approved custom thumbnail automatically. It never
uses thumbnail.png or thumbnail.jpg and never generates a thumbnail.
EOF
}

die() {
  printf 'ERROR: %s\n' "$1" >&2
  exit 2
}

[[ $# -gt 0 ]] || { usage >&2; exit 2; }

if [[ "$1" == -h || "$1" == --help ]]; then
  usage
  exit 0
fi

REEL_ID=$1
shift

[[ "$REEL_ID" =~ ^[0-9]{3}$ ]] || die "ID must be exactly three digits, such as 181"

PLATFORM=both
PRIVACY=public

while [[ $# -gt 0 ]]; do
  case "$1" in
    --platform)
      [[ $# -ge 2 ]] || die "--platform needs youtube, instagram, or both"
      PLATFORM=$2
      shift 2
      ;;
    --privacy)
      [[ $# -ge 2 ]] || die "--privacy needs public, unlisted, or private"
      PRIVACY=$2
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      die "Unknown option: $1"
      ;;
  esac
done

case "$PLATFORM" in
  youtube|instagram|both) ;;
  *) die "Invalid platform: $PLATFORM" ;;
esac

case "$PRIVACY" in
  public|unlisted|private) ;;
  *) die "Invalid privacy: $PRIVACY" ;;
esac

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
PROJECT_ROOT=$SCRIPT_DIR
UPLOAD_ROOT="${VF_UPLOAD_ROOT:-$PROJECT_ROOT/data/output/uploading}"

cd -- "$PROJECT_ROOT" || die "Could not change to project directory"

shopt -s nullglob

folders=("$UPLOAD_ROOT/${REEL_ID}_"*)

[[ ${#folders[@]} -eq 1 && -d "${folders[0]}" ]] ||
  die "Expected one upload folder for ID $REEL_ID; found ${#folders[@]}"

REEL=${folders[0]}

videos=("$REEL"/*.mp4)

[[ ${#videos[@]} -eq 1 && -f "${videos[0]}" ]] ||
  die "Expected exactly one MP4 in $(basename -- "$REEL"); found ${#videos[@]}"

VIDEO=${videos[0]}
VIDEO=$(realpath -- "$VIDEO")

TMP=$(mktemp -d "${TMPDIR:-/tmp}/vf-upload-${REEL_ID}.XXXXXX") ||
  die "Could not create temporary directory"

trap 'rm -rf -- "$TMP"' EXIT

METADATA=
METADATA_TEXT=
CAPTION=

if [[ -f "$REEL/youtube_metadata.json" ]]; then
  METADATA="$REEL/youtube_metadata.json"
elif [[ -f "$REEL/youtube_metadata.txt" ]]; then
  METADATA_TEXT="$REEL/youtube_metadata.txt"
fi

if [[ -f "$REEL/instagram_caption.txt" ]]; then
  CAPTION="$REEL/instagram_caption.txt"
fi

INSTAGRAM_COVER_URL=${INSTAGRAM_COVER_URL:-}

if [[ -z "$INSTAGRAM_COVER_URL" && -f "$REEL/instagram_cover_url.txt" ]]; then
  INSTAGRAM_COVER_URL=$(tr -d '\r\n' < "$REEL/instagram_cover_url.txt")
fi

# Convert legacy YouTube text metadata to JSON.

if [[ -n "$METADATA_TEXT" ]]; then
  METADATA="$TMP/youtube_metadata.json"

  if ! python - "$METADATA_TEXT" "$METADATA" <<'PY'
import json, sys
from pathlib import Path

source, target = map(Path, sys.argv[1:])
lines = source.read_text(encoding="utf-8").splitlines()

title = next(
    (line.split(":", 1)[1].strip()
     for line in lines if line.lower().startswith("title:")),
    ""
)

try:
    description_start = next(
        i for i, line in enumerate(lines)
        if line.strip().lower() == "description:"
    ) + 1
except StopIteration:
    description_start = len(lines)

try:
    tags_index = next(
        i for i, line in enumerate(lines)
        if line.lower().startswith("tags:")
    )
except StopIteration:
    tags_index = len(lines)

description = "\n".join(lines[description_start:tags_index]).strip()

tags = []

if tags_index < len(lines):
    tags = [
        tag.strip()
        for tag in lines[tags_index].split(":", 1)[1].split(",")
        if tag.strip()
    ]

if not title:
    raise SystemExit("Metadata text has no Title field")

target.write_text(
    json.dumps({
        "title": title,
        "description": description,
        "tags": tags
    }, indent=2) + "\n",
    encoding="utf-8"
)
PY
  then
    die "Could not convert youtube_metadata.txt in $(basename -- "$REEL")"
  fi
fi

# Detect approved portrait thumbnail.

THUMBNAIL=

if [[ -f "$REEL/youtube_thumbnail_9x16.png" ]]; then
  THUMBNAIL="$REEL/youtube_thumbnail_9x16.png"
else
  covers=("$REEL"/*_cover_9x16.png)

  if [[ ${#covers[@]} -eq 1 ]]; then
    THUMBNAIL=${covers[0]}
  elif [[ ${#covers[@]} -gt 1 ]]; then
    die "Multiple portrait covers found in $(basename -- "$REEL"); choose one corrected cover"
  fi
fi

# Validate metadata.

if [[ -n "$METADATA" ]]; then
  if ! python - "$METADATA" <<'PY'
import json, sys

with open(sys.argv[1], encoding="utf-8") as f:
    data = json.load(f)

if not isinstance(data.get("title"), str) or not data["title"].strip():
    raise SystemExit("YouTube metadata has no title")
PY
  then
    die "Invalid YouTube metadata in $(basename -- "$REEL")"
  fi
fi

# Notices.

if [[ -z "$METADATA" ]] &&
   [[ "$PLATFORM" == youtube || "$PLATFORM" == both ]]; then
  printf 'Notice: no YouTube metadata; MP4 filename will be used as title.\n' >&2
fi

if [[ -z "$CAPTION" ]] &&
   [[ "$PLATFORM" == instagram || "$PLATFORM" == both ]]; then
  printf 'Notice: no Instagram caption; uploader will use an empty/default caption.\n' >&2
fi

if [[ -z "$THUMBNAIL" ]] &&
   [[ "$PLATFORM" == youtube || "$PLATFORM" == both ]]; then
  printf 'Notice: no approved 9:16 Shorts thumbnail; uploading without custom thumbnail.\n' >&2
fi

TITLE=$(basename -- "$VIDEO")

if [[ -n "$METADATA" ]]; then
  TITLE=$(python - "$METADATA" <<'PY'
import json, sys

with open(sys.argv[1], encoding="utf-8") as f:
    print(json.load(f).get("title", ""))
PY
  ) || die "Could not read YouTube title"
fi

# Enforce reciprocal channel links on every upload. Work from temporary
# sidecars so the staged source metadata stays untouched by the uploader.
LINKED_METADATA="$TMP/youtube_metadata_linked.json"
LINKED_CAPTION="$TMP/instagram_caption_linked.txt"

if ! python "$SCRIPT_DIR/scripts/enforce_channel_links.py" \
  --metadata "${METADATA:--}" \
  --caption "${CAPTION:--}" \
  --title "$TITLE" \
  --metadata-out "$LINKED_METADATA" \
  --caption-out "$LINKED_CAPTION"; then
  die "Could not add the channel cross-links to upload metadata"
fi

METADATA="$LINKED_METADATA"
CAPTION="$LINKED_CAPTION"

RESULTS="${VIDEO%.*}_upload_results.json"

EXISTING="$TMP/existing.json"
YOUTUBE_RESULT="$TMP/youtube.json"
INSTAGRAM_RESULT="$TMP/instagram.json"

if [[ -f "$RESULTS" ]]; then
  cp -- "$RESULTS" "$EXISTING" ||
    die "Could not read existing upload results"
else
  printf '{}\n' > "$EXISTING"
fi

# Initialize independent result files.

python - "$EXISTING" "$YOUTUBE_RESULT" "$INSTAGRAM_RESULT" <<'PY'
import json, sys

try:
    with open(sys.argv[1], encoding="utf-8") as f:
        old = json.load(f)
except Exception:
    old = {}

for platform, path in (
    ("youtube", sys.argv[2]),
    ("instagram", sys.argv[3])
):
    result = old.get(platform, {}) if isinstance(old, dict) else {}

    if not isinstance(result, dict):
        result = {}

    with open(path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
PY

# Check whether a platform has already uploaded successfully.

has_success() {
  python - "$1" "$2" <<'PY'
import json, sys

try:
    with open(sys.argv[1], encoding="utf-8") as f:
        result = json.load(f)
except Exception:
    result = {}

key = "video_id" if sys.argv[2] == "youtube" else "media_id"

sys.exit(
    0 if isinstance(result, dict) and result.get(key) else 1
)
PY
}

# Extract the platform result from the uploader's combined JSON.

capture_result() {
  local platform=$1
  local destination=$2
  local key=media_id

  [[ "$platform" == youtube ]] && key=video_id

  python - "$RESULTS" "$destination" "$platform" "$key" <<'PY'
import json, sys

path, output, platform, key = sys.argv[1:]

with open(path, encoding="utf-8") as f:
    data = json.load(f)

result = data.get(platform) if isinstance(data, dict) else None

if not isinstance(result, dict) or not result.get(key):
    raise SystemExit(
        f"Upload result has no {key} for {platform}"
    )

with open(output, "w", encoding="utf-8") as f:
    json.dump(result, f, indent=2)
PY
}

# Upload one platform.
# This function returns its own exit status, which is important for parallel execution.

upload_platform() {
  local platform=$1
  local result_file=$2

  local -a cmd=(
    "$PROJECT_ROOT/.venv/bin/python" "$PROJECT_ROOT/main.py" upload
    "$VIDEO"
    --platform "$platform"
  )

  # Avoid duplicate uploads.

  if has_success "$result_file" "$platform"; then

    if [[ "$platform" == youtube && -n "$THUMBNAIL" ]]; then

      local video_id

      video_id=$(python - "$result_file" <<'PY'
import json, sys

try:
    data = json.load(open(sys.argv[1], encoding="utf-8"))
    print(data.get("video_id", ""))
except Exception:
    print("")
PY
      )

      if [[ -n "$video_id" ]]; then
        printf '%s already uploaded; retrying thumbnail after processing checks.\n' "$platform"

        if "$PROJECT_ROOT/.venv/bin/python" "$PROJECT_ROOT/main.py" set-thumbnail -- "$video_id" "$THUMBNAIL"; then

          if ! python - "$result_file" "$THUMBNAIL" <<'PY'
import json, sys

p, thumbnail = sys.argv[1:]

with open(p, encoding="utf-8") as f:
    data = json.load(f)

data["thumbnail"] = thumbnail
data["thumbnail_status"] = "applied"
data.pop("thumbnail_error", None)

with open(p, "w", encoding="utf-8") as f:
    json.dump(data, f, indent=2)
    f.write("\n")
PY
          then
            printf 'ERROR: Could not update thumbnail result metadata.\n' >&2
            return 1
          fi

        else
          printf 'ERROR: Could not apply the YouTube thumbnail.\n' >&2
          return 1
        fi
      fi

    else
      printf '%s already uploaded successfully; skipping duplicate.\n' "$platform"
    fi

    return 0
  fi

  # Platform-specific options.

  if [[ "$platform" == youtube ]]; then
    cmd+=(--privacy "$PRIVACY")

    [[ -n "$METADATA" ]] && cmd+=(--metadata "$METADATA")

    [[ -n "$THUMBNAIL" ]] && cmd+=(--thumbnail "$THUMBNAIL")

  elif [[ -n "$CAPTION" ]]; then
    cmd+=(--caption-file "$CAPTION")
  fi

  if [[ "$platform" == instagram && -n "$INSTAGRAM_COVER_URL" ]]; then
    cmd+=(--instagram-cover-url "$INSTAGRAM_COVER_URL")

  elif [[ "$platform" == instagram && -n "$THUMBNAIL" ]]; then
    cmd+=(--instagram-cover-file "$THUMBNAIL")
  fi

  printf '\n[%s] Uploading %s\n' \
    "$platform" "$(basename -- "$VIDEO")"

  if "${cmd[@]}"; then

    if ! capture_result "$platform" "$result_file"; then
      printf 'ERROR: Could not capture the %s upload result.\n' "$platform" >&2
      printf '{"error":"Upload result could not be captured."}\n' > "$result_file"
      return 1
    fi

    printf '[%s] Upload successful.\n' "$platform"
    return 0

  else
    printf 'ERROR: %s upload failed.\n' "$platform" >&2
    printf '{"error":"Upload failed; see command output."}\n' > "$result_file"
    return 1
  fi
}

# Display upload information.

printf '\n'
printf '========================================\n'
printf '         VideoForge Uploader\n'
printf '========================================\n'

printf 'ID:        %s\n' "$REEL_ID"
printf 'Folder:    %s\n' "$(basename -- "$REEL")"
printf 'Video:     %s\n' "$(basename -- "$VIDEO")"
printf 'Title:     %s\n' "$TITLE"
printf 'Platform:  %s\n' "$PLATFORM"

if [[ "$PLATFORM" == youtube || "$PLATFORM" == both ]]; then
  printf 'Privacy:   %s\n' "$PRIVACY"
  printf 'Thumbnail: %s\n' "${THUMBNAIL:+$(basename -- "$THUMBNAIL")}"
fi

printf '========================================\n'

# PARALLEL EXECUTION.

failed=0

if [[ "$PLATFORM" == both ]]; then

  printf '\nStarting parallel uploads...\n'
  printf 'YouTube and Instagram will upload simultaneously.\n\n'

  upload_platform youtube "$YOUTUBE_RESULT" &
  YOUTUBE_PID=$!

  upload_platform instagram "$INSTAGRAM_RESULT" &
  INSTAGRAM_PID=$!

  # Wait independently so both processes finish even if one fails.

  if wait "$YOUTUBE_PID"; then
    printf '\nYouTube process completed successfully.\n'
  else
    printf '\nYouTube process failed.\n' >&2
    failed=1
  fi

  if wait "$INSTAGRAM_PID"; then
    printf 'Instagram process completed successfully.\n'
  else
    printf 'Instagram process failed.\n' >&2
    failed=1
  fi

elif [[ "$PLATFORM" == youtube ]]; then

  upload_platform youtube "$YOUTUBE_RESULT" || failed=1

elif [[ "$PLATFORM" == instagram ]]; then

  upload_platform instagram "$INSTAGRAM_RESULT" || failed=1

fi

# Merge results only after all upload processes have finished.

if ! python - "$YOUTUBE_RESULT" "$INSTAGRAM_RESULT" "$RESULTS" <<'PY'
import json, os, sys

combined = {}

for name, path in (
    ("youtube", sys.argv[1]),
    ("instagram", sys.argv[2])
):
    try:
        with open(path, encoding="utf-8") as f:
            combined[name] = json.load(f)
    except Exception:
        combined[name] = {}

destination = sys.argv[3]
temporary = destination + ".tmp"

with open(temporary, "w", encoding="utf-8") as f:
    json.dump(combined, f, indent=2)
    f.write("\n")
    f.flush()
    os.fsync(f.fileno())

os.replace(temporary, destination)
PY
then
  die "Could not save upload results"
fi

# Final status.

printf '\n========================================\n'

if (( failed )); then
  printf 'One or more uploads failed.\n'
  printf 'Check the output above for details.\n'
  printf 'Results: %s\n' "$RESULTS" >&2
  exit 1
fi

printf 'All requested uploads completed successfully!\n'
printf 'Results: %s\n' "$RESULTS"
printf '========================================\n'

exit 0
