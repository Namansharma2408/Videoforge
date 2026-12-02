#!/usr/bin/env bash
# Upload the Striver 150 series from data/output/striver_150_series, strictly in order.
#
# Usage:
#   ./upload_striver.sh FIRST [LAST] [--privacy public|unlisted|private] [--only full|reel|instagram|both]
#   ./upload_striver.sh --list            show what is uploaded where
#   ./upload_striver.sh --check [F [L]]   check the packages without uploading anything
#
# Examples:
#   ./upload_striver.sh 001               episode 1: full lesson, then its reel
#   ./upload_striver.sh 001 010           episodes 1-10 in order
#   ./upload_striver.sh 001 150 --only full
#   ./upload_striver.sh 015 020 --only instagram   reels to Instagram only (YouTube already done)
#
# For each episode, in this order:
#   1. Full lesson (16:9): YouTube only, with its 1280x720 thumbnail.
#   2. Reel (9:16): YouTube Shorts and Instagram Reels in parallel. Its description and caption
#      get the full lesson's YouTube link in place of {full_video_url}, so the full lesson
#      must be on YouTube first.
#
# The order is strict. If anything fails, the batch stops, so later episodes never get
# ahead of earlier ones. Whatever already uploaded is skipped, so after fixing a failure
# (or when the YouTube quota resets the next day) re-run the same command to resume.
# Results are saved in each package as <video name>_upload_results.json.
set -uo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
SERIES="$SCRIPT_DIR/data/output/striver_150_series"
STAGE="$SCRIPT_DIR/data/work/striver_upload"
cd -- "$SCRIPT_DIR" || exit 2

die() { printf 'ERROR: %s\n' "$1" >&2; exit 2; }
usage() { sed -n '2,25p' "$0" | sed 's/^# \{0,1\}//'; }

# Python helper: list, check, look up the full lesson's URL, and stage a package. Staging makes a
# folder of symlinks in the layout upload_reel.sh / upload_long_youtube.sh expect. The reel's
# metadata and caption are copies with {full_video_url} filled in. The MP4 is a symlink, and
# both uploaders resolve it, so results land next to the real video.
helper() {
  python - "$SERIES" "$STAGE" "$@" <<'PY'
import json, re, shutil, subprocess, sys
from pathlib import Path

series, stage, cmd, *args = sys.argv[1:]
series, stage = Path(series), Path(stage)

def episode(n):
    hits = [p for p in series.glob(f"{n:03d}_*") if p.is_dir()]
    if len(hits) != 1:
        sys.exit(f"Expected one folder for episode {n:03d}; found {len(hits)}")
    return hits[0]

def package(n, kind):
    ep = episode(n)
    folder = ep / f"{ep.name}_{kind}"
    videos = [v for v in folder.glob("*.mp4")]
    if len(videos) != 1:
        sys.exit(f"Expected one MP4 in {folder.name}; found {len(videos)}")
    return ep, folder, videos[0]

def results(video):
    try:
        return json.loads(video.with_name(video.stem + "_upload_results.json").read_text())
    except Exception:
        return {}

def full_url(n):
    yt = results(package(n, "full")[2]).get("youtube", {})
    return yt.get("url") or (f"https://youtu.be/{yt['video_id']}" if yt.get("video_id") else "")

def check(n):
    problems = []
    for kind in ("full", "reel"):
        try:
            _, folder, video = package(n, kind)
        except SystemExit as e:
            problems.append(str(e)); continue
        if (folder / ".render-pending").exists():
            problems.append(f"{kind}: render did not finish verification")
        need = ["youtube_metadata.json"] + (["youtube_thumbnail_16x9.jpg"] if kind == "full"
                                            else ["instagram_caption.txt", "youtube_thumbnail_9x16.png"])
        problems += [f"{kind}: missing {f}" for f in need if not (folder / f).is_file()]
        meta = json.loads((folder / "youtube_metadata.json").read_text())
        t, d = meta.get("title", ""), meta.get("description", "")
        if not t.strip() or len(t) > 100: problems.append(f"{kind}: title length {len(t)}")
        if any(c in t + d for c in "<>"): problems.append(f"{kind}: < or > in title/description")
        if len(d) > 5000: problems.append(f"{kind}: description {len(d)} chars")
        thumb = folder / "youtube_thumbnail_16x9.jpg"
        if kind == "full" and thumb.is_file() and thumb.stat().st_size >= 2_000_000:
            problems.append("full: thumbnail is 2 MB or more")
        if kind == "reel" and (folder / "instagram_caption.txt").is_file() \
                and len((folder / "instagram_caption.txt").read_text()) > 2200:
            problems.append("reel: Instagram caption over 2200 chars")
    return problems

if cmd == "list":
    for ep in sorted(p for p in series.glob("[0-9][0-9][0-9]_*") if p.is_dir()):
        n = int(ep.name[:3])
        f = results(package(n, "full")[2]).get("youtube", {})
        r = results(package(n, "reel")[2])
        mark = lambda ok: "yes" if ok else " - "
        print(f"{n:03d}  full YT {mark(f.get('video_id'))}  reel YT {mark(r.get('youtube', {}).get('video_id'))}"
              f"  IG {mark(r.get('instagram', {}).get('media_id'))}  {ep.name[4:]}")

elif cmd == "check":
    first, last = int(args[0]), int(args[1])
    bad = 0
    for n in range(first, last + 1):
        for p in check(n):
            print(f"{n:03d}  {p}"); bad += 1
    print(f"Checked {last - first + 1} episodes: " + ("all OK." if not bad else f"{bad} problem(s)."))
    sys.exit(1 if bad else 0)

elif cmd == "check-one":
    problems = check(int(args[0]))
    for p in problems: print("  -", p, file=sys.stderr)
    sys.exit(1 if problems else 0)

elif cmd == "done":  # exit 0 if this package is fully uploaded
    n, kind = int(args[0]), args[1]
    r = results(package(n, kind)[2])
    ok = r.get("youtube", {}).get("video_id") and (kind == "full" or r.get("instagram", {}).get("media_id"))
    sys.exit(0 if ok else 1)

elif cmd == "ig-done":  # exit 0 if the reel is already on Instagram
    sys.exit(0 if results(package(int(args[0]), "reel")[2]).get("instagram", {}).get("media_id") else 1)

elif cmd == "stage":  # stage N KIND -> prints the staging root
    n, kind = int(args[0]), args[1]
    ep, folder, video = package(n, kind)
    root = stage / kind
    dest = root / ep.name
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    (dest / video.name).symlink_to(video)
    for f in ("youtube_thumbnail_16x9.jpg", "youtube_thumbnail_16x9.png", "youtube_thumbnail_9x16.png",
              "captions_en.srt", "chapters.txt"):
        if (folder / f).is_file():
            (dest / f).symlink_to(folder / f)
    url = full_url(n) if kind == "reel" else ""
    for f in ("youtube_metadata.json", "instagram_caption.txt"):
        if not (folder / f).is_file():
            continue
        text = (folder / f).read_text(encoding="utf-8")
        if "{full_video_url}" in text:
            if not url:
                sys.exit(f"{n:03d} reel needs the full lesson's link, but the full lesson is not on YouTube yet")
            text = text.replace("{full_video_url}", url)
        if f.endswith(".json"):
            json.loads(text)  # still valid after the substitution
        (dest / f).write_text(text, encoding="utf-8")
    print(root)
PY
}

# ---- arguments ----
[[ $# -gt 0 ]] || { usage >&2; exit 2; }
case "$1" in
  -h|--help) usage; exit 0 ;;
  --list) helper list; exit $? ;;
  --check)
    shift
    F=${1:-001}; L=${2:-${1:-150}}
    [[ "$F" =~ ^[0-9]{3}$ && "$L" =~ ^[0-9]{3}$ ]] || die "Episode numbers must be three digits"
    helper check "$((10#$F))" "$((10#$L))"; exit $? ;;
esac

FIRST=$1; shift
LAST=$FIRST
if [[ $# -gt 0 && "$1" =~ ^[0-9]{3}$ ]]; then LAST=$1; shift; fi
[[ "$FIRST" =~ ^[0-9]{3}$ ]] || die "Episode numbers must be three digits, such as 001"
(( 10#$FIRST >= 1 && 10#$LAST <= 150 && 10#$FIRST <= 10#$LAST )) || die "Episodes must be 001-150, FIRST <= LAST"

PRIVACY=public
ONLY=both
while [[ $# -gt 0 ]]; do
  case "$1" in
    --privacy) [[ $# -ge 2 ]] || die "--privacy needs public, unlisted, or private"; PRIVACY=$2; shift 2 ;;
    --only) [[ $# -ge 2 ]] || die "--only needs full, reel, instagram, or both"; ONLY=$2; shift 2 ;;
    *) die "Unknown option: $1" ;;
  esac
done
case "$PRIVACY" in public|unlisted|private) ;; *) die "Invalid privacy: $PRIVACY" ;; esac
case "$ONLY" in full|reel|instagram|both) ;; *) die "Invalid --only: $ONLY" ;; esac

trap 'echo; echo "Interrupted; batch stopped. Re-run the same command to resume." >&2; exit 130' INT TERM

stop() {
  printf '\nSTOPPED at %s %s: %s\n' "$1" "$2" "$3" >&2
  printf 'Nothing after it was uploaded (order kept). Fix it, then re-run:\n  %s %s %s --privacy %s --only %s\n' \
    "$0" "$1" "$LAST" "$PRIVACY" "$ONLY" >&2
  exit 1
}

upload_full() {
  local id=$1 root
  helper done "$((10#$id))" full && { printf '%s full: already on YouTube, skipping.\n' "$id"; return 0; }
  root=$(helper stage "$((10#$id))" full) || return 1
  VF_LONG_ROOT="$root" scripts/safe_run.sh ./upload_long_youtube.sh "$id" --privacy "$PRIVACY" --no-promote
}

upload_reel() {
  local id=$1 root
  helper done "$((10#$id))" reel && { printf '%s reel: already on YouTube and Instagram, skipping.\n' "$id"; return 0; }
  root=$(helper stage "$((10#$id))" reel) || return 1
  VF_UPLOAD_ROOT="$root" scripts/safe_run.sh ./upload_reel.sh "$id" --platform both --privacy "$PRIVACY"
}

# Reel to Instagram only, with its cover and the full lesson's link in the caption.
upload_instagram() {
  local id=$1 root
  helper ig-done "$((10#$id))" && { printf '%s reel: already on Instagram, skipping.\n' "$id"; return 0; }
  root=$(helper stage "$((10#$id))" reel) || return 1
  VF_UPLOAD_ROOT="$root" scripts/safe_run.sh ./upload_reel.sh "$id" --platform instagram
}

for (( n = 10#$FIRST; n <= 10#$LAST; n++ )); do
  id=$(printf '%03d' "$n")
  start=$SECONDS
  printf '\n################ Striver 150 #%s ################\n' "$id"
  helper check-one "$n" || stop "$id" package "the package has problems (see above)"
  if [[ "$ONLY" == instagram ]]; then
    upload_instagram "$id" || stop "$id" instagram "the Instagram upload failed"
    printf '### %s done in %ss\n' "$id" "$(( SECONDS - start ))"
    continue
  fi
  if [[ "$ONLY" != reel ]]; then
    upload_full "$id" || stop "$id" full "the YouTube upload failed"
  fi
  if [[ "$ONLY" != full ]]; then
    upload_reel "$id" || stop "$id" reel "the reel upload failed"
  fi
  printf '### %s done in %ss\n' "$id" "$(( SECONDS - start ))"
done
printf '\nStriver 150 episodes %s-%s uploaded in order.\n' "$FIRST" "$LAST"
