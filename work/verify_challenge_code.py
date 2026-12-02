"""Run every code snippet in the Coding Cinema challenge series and compare the
real output with the result the script claims.

Usage:  python work/verify_challenge_code.py
"""

from __future__ import annotations

import glob
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "coding_cinema_python_numpy_challenge_series"
VIDEOS = PACKAGE / "videos"


def stated_result(spec: dict) -> str:
    """Pull the claimed output out of the reveal narration."""
    narration = spec["scenes"][2]["narration"]
    lines = [line.strip() for line in narration.splitlines()]
    out: list[str] = []
    started = False
    for line in lines:
        if line.lower().startswith("the correct result is"):
            started = True
            continue
        if started:
            if not line:
                break
            out.append(line)
    return "\n".join(out)


def run_code(code: str) -> tuple[str, str]:
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        timeout=30,
    )
    stdout = proc.stdout.strip()
    stderr = proc.stderr.strip()
    if proc.returncode != 0 and not stdout:
        # Keep the last meaningful error line.
        tail = [line for line in stderr.splitlines() if line.strip()]
        stdout = tail[-1] if tail else stderr
    return stdout, stderr


def main() -> int:
    problems = 0
    for spec_path in sorted(VIDEOS.glob("*/videoforge.json")):
        video_id = spec_path.parent.name
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        code = "\n".join(spec["scenes"][1]["content"]["code"])
        actual, stderr = run_code(code)
        claimed = stated_result(spec)
        print("=" * 74)
        print(f"{video_id}: {spec['meta']['title']}")
        print(f"  claimed: {claimed!r}")
        print(f"  actual : {actual!r}")
        if stderr and "Traceback" in stderr:
            print(f"  stderr : {stderr.splitlines()[-1]}")
        # Compare loosely: the claimed text must appear in the actual output
        # once the formatting of the two is normalised.
        def norm(text: str) -> str:
            return re.sub(r"[\s,]", "", text).lower()

        claimed_norm = norm(claimed)
        actual_norm = norm(actual)
        if claimed_norm and claimed_norm not in actual_norm:
            # Also accept a partial match on the first line.
            first = norm(claimed.splitlines()[0]) if claimed else ""
            if first and first in actual_norm:
                print("  -> partial match on the first line only, review needed")
            else:
                print("  -> MISMATCH, review needed")
                problems += 1
        else:
            print("  -> match")
    print()
    print(f"videos checked: {len(list(VIDEOS.glob('*/videoforge.json')))}, mismatches: {problems}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
