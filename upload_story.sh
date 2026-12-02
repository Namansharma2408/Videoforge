#!/usr/bin/env bash
# Publish the Instagram Story that promotes a long-form YouTube video.
#   ./upload_story.sh 006            # posts data/output/long_form_youtube/006_*/instagram_story.mp4
#   ./upload_story.sh 006 --force    # post again even though a result file exists
# Build the story first: scripts/safe_run.sh .venv/bin/python main.py story data/output/long_form_youtube/006_<slug>
set -euo pipefail
[[ $# -ge 1 && "$1" =~ ^[0-9]{3}$ ]] || { echo "Usage: ./upload_story.sh NNN [--force]" >&2; exit 2; }
SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
shopt -s nullglob
dirs=("$SCRIPT_DIR"/data/output/long_form_youtube/"$1"_*/)
[[ ${#dirs[@]} -eq 1 ]] || { echo "ERROR: expected one folder for $1, found ${#dirs[@]}" >&2; exit 2; }
story="${dirs[0]}instagram_story.mp4"
[[ -f "$story" ]] || { echo "ERROR: $story not found; build it with: python main.py story <its long-form folder>" >&2; exit 2; }
shift
cd "$SCRIPT_DIR"
exec "$SCRIPT_DIR/.venv/bin/python" "$SCRIPT_DIR/main.py" upload-story "$story" "$@"
