"""Build the YouTube metadata sidecar for the long-form NumPy video.

Reads the rendered chapter list so the published description carries the
real timestamps instead of the approximate ones in the source package.

Run:  python work/build_longform_metadata.py <render_folder>
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "numpy_13_minute_youtube_package"
DESCRIPTION = PACKAGE / "youtube_description.txt"


def build_description(chapters: list[tuple[str, str]]) -> str:
    text = DESCRIPTION.read_text(encoding="utf-8").strip()
    lines = text.splitlines()

    # The speed test runs on the recording machine, so the description says so.
    benchmark_note = (
        "Benchmark timings in this video come from the machine used for the "
        "recording. Your own numbers will differ, but the gap between the two "
        "lines is the same story."
    )
    lines = [line for line in lines]
    for index, line in enumerate(lines):
        if line.startswith("You'll learn:"):
            lines.insert(index, benchmark_note)
            lines.insert(index + 1, "")
            break

    start = next((index for index, line in enumerate(lines) if line.strip() == "CHAPTERS"), None)
    end = next((index for index, line in enumerate(lines)
                if start is not None and index > start and line.startswith("CHAPTER TIMESTAMPS")), None)
    if start is None or end is None:
        raise SystemExit("Could not find the chapter block in the source description.")

    chapter_lines = [f"{stamp} {name}" for stamp, name in chapters]
    replacement = ["CHAPTERS", *chapter_lines, ""]
    text = "\n".join(lines[:start] + replacement + lines[end + 1:])

    # The notebook has not been published yet, so the placeholder is removed
    # rather than left in a public description.
    text = re.sub(
        r"CODE AND NOTEBOOK\n.*?\n\n",
        "",
        text,
        flags=re.S,
    )
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text


def main() -> int:
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else
                  ROOT / "data/output/uploading/149_numpy_longform_13min")
    chapters: list[tuple[str, str]] = []
    chapter_file = folder / "chapters.txt"
    for line in chapter_file.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^(\d\d:\d\d)\s+(.*)$", line.strip())
        if match:
            chapters.append((match.group(1), match.group(2).strip()))

    description = build_description(chapters)
    tags = []
    seen = set()
    for tag in re.findall(r"#\w+", description):
        name = tag.lstrip("#")
        if name.lower() not in seen:
            seen.add(name.lower())
            tags.append(name)

    title = description.splitlines()[0].strip()
    metadata = {"title": title, "description": description, "tags": tags}
    (folder / "youtube_metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
    )
    print(f"wrote {folder/'youtube_metadata.json'}")
    print(f"title: {title}")
    print(f"chapters: {len(chapters)}")
    print(f"tags: {tags}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
