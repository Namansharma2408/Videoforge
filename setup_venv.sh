#!/usr/bin/env bash
# Build (or rebuild) the project's plain pip virtualenv in .venv.
#
#   ./setup_venv.sh            build .venv from requirements.txt (the old one is kept as .venv-old)
#
# After that, day-to-day use is just:
#   source .venv/bin/activate   # once per terminal; your prompt shows (videoforge)
#   python main.py --help                   # every project command
#   pip install NAME            # add a package
#   deactivate                  # leave the venv
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
ROOT=$PWD

die() { printf 'ERROR: %s\n' "$1" >&2; exit 1; }

# The project needs Python 3.12 exactly (3.13+ breaks onnxruntime / manim pins).
find_python() {
  local c
  for c in "${VF_PYTHON:-}" python3.12 "$HOME"/.pyenv/versions/3.12*/bin/python3.12 \
           "$HOME"/.local/share/uv/python/cpython-3.12*/bin/python3.12 /usr/bin/python3.12; do
    [[ -n "$c" ]] || continue
    c=$(command -v "$c" 2>/dev/null) || continue
    [[ "$c" == "$ROOT/.venv/"* ]] && continue          # never build from the venv being replaced
    "$c" -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))' 2>/dev/null && { echo "$c"; return; }
  done
  return 1
}
PY=$(find_python) || die "No Python 3.12 found. Install one (e.g. 'pyenv install 3.12') or set VF_PYTHON=/path/to/python3.12."

# Swapping .venv under a running render or dashboard would crash it.
if pgrep -f "$ROOT/.venv/bin/" >/dev/null; then
  echo "These processes are running from .venv:" >&2
  pgrep -af "$ROOT/.venv/bin/" >&2
  die "Stop them first (or wait for them to finish), then run ./setup_venv.sh again."
fi

echo "Using $PY ($("$PY" --version))"
if [[ -d .venv ]]; then
  rm -rf .venv-old
  mv .venv .venv-old
  echo "Old environment kept as .venv-old"
fi

restore() {
  echo "Setup failed; putting the old environment back." >&2
  rm -rf .venv
  [[ -d .venv-old ]] && mv .venv-old .venv
}
trap restore ERR

"$PY" -m venv --prompt videoforge .venv
.venv/bin/python -m pip install --upgrade pip
nice -n 10 .venv/bin/pip install -r requirements.txt
.venv/bin/pip install -e . --no-deps

# Smoke check: the CLI loads and the key packages import.
.venv/bin/python main.py --help >/dev/null
.venv/bin/python -c "import manim, kokoro_onnx, onnxruntime, faster_whisper, django, googleapiclient, pytest"
trap - ERR

echo
echo "Done. Activate it with:   source .venv/bin/activate"
echo "When everything works you can delete the backup:   rm -rf .venv-old"
