#!/usr/bin/env bash
# Upload a range of numbered reels IN ORDER, one at a time.
#
#   ./upload_reels.sh FIRST LAST [upload_reel.sh options...]
#   ./upload_reels.sh 363 370 --platform instagram --privacy public
#
# Order is strict: if any reel fails, the batch stops there and nothing after it is
# uploaded, so the feed never gets a later reel ahead of an earlier one. Reels that
# already uploaded successfully are skipped by upload_reel.sh, so after a failure you
# just re-run the same command and it resumes at the failed reel.
# Each upload runs under scripts/safe_run.sh (CPU/memory caps). Ctrl-C stops the batch.
set -uo pipefail

[[ $# -ge 2 ]] || { sed -n '2,11p' "$0" >&2; exit 2; }
FIRST=$1 LAST=$2
shift 2
[[ "$FIRST" =~ ^[0-9]{3}$ && "$LAST" =~ ^[0-9]{3}$ ]] || { echo "ERROR: IDs must be three digits" >&2; exit 2; }
(( 10#$FIRST <= 10#$LAST )) || { echo "ERROR: FIRST must be <= LAST" >&2; exit 2; }

cd -- "$(dirname -- "${BASH_SOURCE[0]}")" || exit 2
trap 'echo; echo "Interrupted; batch stopped." >&2; exit 130' INT TERM

for (( n = 10#$FIRST; n <= 10#$LAST; n++ )); do
  id=$(printf '%03d' "$n")
  start=$SECONDS
  if ! scripts/safe_run.sh ./upload_reel.sh "$id" "$@"; then
    printf '\nSTOPPED at %s: it failed, so later reels were NOT uploaded (order kept).\n' "$id" >&2
    printf 'Fix it, then re-run: %s %s %s %s\n' "$0" "$id" "$LAST" "$*" >&2
    exit 1
  fi
  printf '### %s done in %ss\n' "$id" "$(( SECONDS - start ))"
done
printf '\nAll reels %s-%s uploaded in order.\n' "$FIRST" "$LAST"
