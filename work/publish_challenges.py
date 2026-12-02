"""Prepare and publish the Coding Cinema challenge videos.

For every rendered video this script

  * checks the render report, so nothing is published with a failed gate;
  * pads the series artwork to nine by sixteen and puts it in front of the
    video, which is what the platforms show as the cover;
  * writes the YouTube metadata and the Instagram caption sidecars;
  * uploads to YouTube as a private Short and then to Instagram as a Reel,
    one video at a time, and merges both platform results into one file.

Usage:
    python work/publish_challenges.py [--prepare-only] [--youtube] [--instagram]
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "coding_cinema_python_numpy_challenge_series"
OUTPUTS = ROOT / "data" / "output" / "uploading"
THUMBNAILS = PACKAGE / "videos" / "thumbnails"

ORDER = [f"P{index:02d}" for index in range(1, 26)] + [f"N{index:02d}" for index in range(1, 6)]
FIRST_NUMBER = 150

VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
THUMBNAIL_SECONDS = 2.0


def folder_for(video_id: str) -> Path:
    index = ORDER.index(video_id)
    return OUTPUTS / f"{FIRST_NUMBER + index}_{video_id.lower()}"


def read_sections(path: Path) -> dict[str, str]:
    """Read a package text file that uses uppercase section headings."""
    sections: dict[str, str] = {}
    current = None
    lines: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.isupper() and stripped and not stripped.startswith("#"):
            if current:
                sections[current] = "\n".join(lines).strip()
            current = stripped
            lines = []
        elif current is not None:
            lines.append(line)
    if current:
        sections[current] = "\n".join(lines).strip()
    return sections


def run(command: list[str], label: str) -> tuple[int, str]:
    process = subprocess.run(command, capture_output=True, text=True, cwd=ROOT)
    output = (process.stdout or "") + (process.stderr or "")
    if process.returncode != 0:
        print(f"    {label} FAILED")
        print("    " + "\n    ".join(output.strip().splitlines()[-6:]))
    return process.returncode, output


def background_colour(image) -> tuple[int, int, int]:
    """Find the colour the artwork is built on.

    The frame of the artwork is a red hairline, so the corner pixel is not a
    good sample. The most common colour in the picture is the background the
    artwork sits on.
    """
    from collections import Counter

    small = image.resize((180, 225))
    counter = Counter(small.getdata())
    return counter.most_common(1)[0][0]


def padded_thumbnail(source: Path, target: Path) -> Path:
    """Put the four by five artwork on a nine by sixteen background."""
    from PIL import Image

    image = Image.open(source).convert("RGB")
    edge = background_colour(image)
    canvas = Image.new("RGB", (VIDEO_WIDTH, VIDEO_HEIGHT), edge)
    canvas.paste(image, (0, (VIDEO_HEIGHT - image.height) // 2))
    canvas.save(target)
    print(f"    artwork padded to 1080x1920 with #%02X%02X%02X" % edge)
    return target


def duration_of(video: Path) -> float:
    process = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(video)],
        capture_output=True, text=True,
    )
    try:
        return float(process.stdout.strip())
    except ValueError:
        return 0.0


def prepare(video_id: str) -> tuple[Path, Path]:
    folder = folder_for(video_id)
    source = PACKAGE / "videos" / video_id
    report_path = folder / "report.json"
    if not report_path.is_file():
        raise SystemExit(f"{video_id}: no render report in {folder}")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    failures = [
        key for key, value in report.get("qa", {}).items()
        if isinstance(value, dict) and value.get("passed") is not True and value.get("status") != "skipped"
    ]
    if failures:
        raise SystemExit(f"{video_id}: quality checks failed: {failures}")
    videos = list(folder.glob("*.mp4"))
    if not videos:
        raise SystemExit(f"{video_id}: no mp4 in {folder}")
    video = videos[0]

    artwork = THUMBNAILS / f"{video_id}.png"
    if not artwork.is_file():
        raise SystemExit(f"{video_id}: missing artwork {artwork}")
    cover = padded_thumbnail(artwork, folder / f"{video_id}_cover_9x16.png")

    metadata = json.loads((source / "metadata.json").read_text(encoding="utf-8"))
    youtube = read_sections(source / "youtube.txt")
    instagram = read_sections(source / "instagram.txt")
    title = youtube.get("TITLE", metadata.get("youtube_title", ""))
    description = youtube.get("DESCRIPTION", "")
    if ">" in description:
        raise SystemExit(f"{video_id}: the description contains a greater than sign")
    tags = [str(tag) for tag in metadata.get("youtube_tags", [])]
    (folder / "youtube_metadata.json").write_text(
        json.dumps({"title": title, "description": description, "tags": tags}, indent=2) + "\n",
        encoding="utf-8",
    )
    caption = instagram.get("CAPTION", "")
    (folder / "instagram_caption.txt").write_text(caption + "\n", encoding="utf-8")
    print(f"    title: {title}")
    print(f"    duration: {report['duration_seconds']:.1f}s  captions: {report['qa']['Q12_subtitles']['cue_count']}")
    return video, cover


def post_pinned_comment(video_id: str, merged: dict) -> None:
    """Post the pinned comment the package supplies for this video."""
    metadata = json.loads(
        (PACKAGE / "videos" / video_id / "metadata.json").read_text(encoding="utf-8")
    )
    text = str(metadata.get("pinned_comment") or "").strip()
    youtube_id = (merged.get("youtube") or {}).get("video_id")
    if not text or not youtube_id:
        return
    script = (
        "import sys; sys.path.insert(0, %r)\n"
        "from videoforge.publishing import post_youtube_comment\n"
        "print(post_youtube_comment(%r, %r))\n"
        % (str(ROOT), str(youtube_id), text)
    )
    code, output = run([sys.executable, "-c", script], "pinned comment")
    if code == 0:
        print("    pinned comment posted")
    else:
        print("    pinned comment not posted")


def publish(video_id: str, do_youtube: bool, do_instagram: bool) -> dict:
    folder = folder_for(video_id)
    video, cover = prepare(video_id)
    merged: dict[str, dict] = {}
    results_file = video.with_name(f"{video.stem}_upload_results.json")
    if results_file.is_file():
        merged = json.loads(results_file.read_text(encoding="utf-8"))

    if do_youtube:
        code, output = run(
            [
                sys.executable, str(ROOT / "main.py"), "upload", str(video),
                "--platform", "youtube", "--privacy", "private",
                "--thumbnail", str(cover),
            ],
            "youtube",
        )
        if code == 0:
            merged.update(json.loads(results_file.read_text(encoding="utf-8")))
            # post_pinned_comment(video_id, merged)  # needs the youtube.force-ssl scope
        else:
            print("    youtube upload failed, moving on to instagram")

    if do_instagram:
        code, output = run(
            [sys.executable, str(ROOT / "main.py"), "upload", str(video), "--platform", "instagram"],
            "instagram",
        )
        if code == 0:
            merged.update(json.loads(results_file.read_text(encoding="utf-8")))
        else:
            print("    instagram upload failed")

    results_file.write_text(json.dumps(merged, indent=2) + "\n", encoding="utf-8")
    return merged


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--youtube", action="store_true")
    parser.add_argument("--instagram", action="store_true")
    parser.add_argument("--only", default="", help="single video id, e.g. P01")
    parser.add_argument("--skip", default="", help="comma separated video ids to leave alone")
    args = parser.parse_args()
    do_youtube = args.youtube or not args.instagram
    do_instagram = args.instagram or not args.youtube

    skipped = {item.strip() for item in args.skip.split(",") if item.strip()}
    videos = [args.only] if args.only else ORDER
    summary: list[tuple[str, str]] = []
    for video_id in videos:
        if video_id in skipped:
            print(f"=== {video_id} (skipped)")
            continue
        folder = folder_for(video_id)
        results_file = None
        try:
            results_file = list(folder.glob("*_upload_results.json"))[0]
        except IndexError:
            results_file = None
        if results_file and results_file.is_file():
            merged = json.loads(results_file.read_text(encoding="utf-8"))
            if do_youtube and (merged.get("youtube") or {}).get("url"):
                print(f"=== {video_id} (youtube already uploaded, skipping)")
                continue
            if do_instagram and (merged.get("instagram") or {}).get("media_id"):
                print(f"=== {video_id} (instagram already uploaded, skipping)")
                continue
        try:
            if args.prepare_only:
                video, cover = prepare(video_id)
                print(f"    prepared {video.name}")
                summary.append((video_id, "prepared"))
            else:
                merged = publish(video_id, do_youtube, do_instagram)
                youtube = (merged.get("youtube") or {}).get("url", "-")
                instagram = (merged.get("instagram") or {}).get("media_id", "-")
                print(f"    youtube {youtube}  instagram {instagram}")
                summary.append((video_id, f"{youtube} ig:{instagram}"))
        except SystemExit as exc:
            print(f"    SKIPPED: {exc}")
            summary.append((video_id, "skipped"))
        except Exception as exc:  # keep going with the rest of the series
            print(f"    FAILED: {exc}")
            summary.append((video_id, "failed"))
        sys.stdout.flush()

    print("\n=== summary")
    for video_id, state in summary:
        print(f"  {video_id}: {state}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
