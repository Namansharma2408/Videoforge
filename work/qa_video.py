"""Re-run the quality checks on a rendered video folder.

The render pipeline runs the checks itself, but a file that was fixed after
the render, for example when the loudness needed one more pass, has to be
checked again. This reads the chapter list and the render report and prints
the same gate results.

Usage:  python work/qa_video.py <render folder> [spec file]
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.qa.checks import run_qa  # noqa: E402


def chapters_from_file(path: Path) -> list[tuple[float, str]]:
    chapters: list[tuple[float, str]] = []
    if not path.is_file():
        return chapters
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^(\d+):(\d+)\s+(.*)$", line.strip())
        if match:
            minutes, seconds, name = match.groups()
            chapters.append((int(minutes) * 60 + int(seconds), name))
    return chapters


def main() -> int:
    folder = Path(sys.argv[1])
    spec_path = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    video = list(folder.glob("*.mp4"))[0]
    subtitle = next(iter(sorted(folder.glob("*.srt"))), None)
    thumbnail = folder / "thumbnail.png"

    qa = run_qa(
        video=video,
        subtitles=subtitle if subtitle and subtitle.is_file() else folder / "missing.srt",
        thumbnail=thumbnail if thumbnail.is_file() else folder / "missing.png",
        expected_frames=report["frames"],
        fps=report["fps"],
        scene_reports=report.get("scenes"),
        chapters=chapters_from_file(folder / "chapters.txt"),
        spec_path=spec_path,
    )
    failures = [
        (key, json.dumps(value)[:200])
        for key, value in qa.items()
        if isinstance(value, dict) and value.get("passed") is not True and value.get("status") != "skipped"
    ]
    print(f"{folder.name}: {video.name}")
    print(f"  duration {report['duration_seconds']:.1f}s  loudness {qa['Q06_loudness'].get('integrated_lufs')} LUFS")
    print(f"  failures: {failures if failures else 'NONE'}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
