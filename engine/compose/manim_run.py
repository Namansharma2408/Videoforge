"""Run one Manim scene of the compose engine in its own process, cached by plan + engine sources.

The scene module reads its plan from COMPOSE_PLAN and its pixel size / fps from COMPOSE_W,
COMPOSE_H and COMPOSE_FPS, so the same scene renders a 480p preview or the final picture.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def sources_digest() -> str:
    h = hashlib.sha1()
    for p in sorted(HERE.rglob("*.py")):
        h.update(p.read_bytes())
    return h.hexdigest()


def render_scene(work: Path, scene_file: str, cls: str, plan: dict, width: int, aspect: float, fps: int,
                 src_digest: str | None = None) -> tuple[Path, str]:
    """Render `cls` from engine/compose/<scene_file> into work/segment.mp4 (silent). Returns (path, status)."""
    work.mkdir(parents=True, exist_ok=True)
    height = int(round(width / aspect / 2)) * 2
    text = json.dumps(plan, indent=1, sort_keys=True, ensure_ascii=False)
    digest = hashlib.sha1(f"{text}|{src_digest or sources_digest()}|{width}x{height}@{fps}|{scene_file}".encode()).hexdigest()
    out, stamp = work / "segment.mp4", work / "segment.sha1"
    if out.exists() and stamp.exists() and stamp.read_text() == digest:
        return out, "cached"
    (work / "plan.json").write_text(text, encoding="utf-8")
    media = work / "media"
    shutil.rmtree(media, ignore_errors=True)
    env = {**os.environ, "COMPOSE_PLAN": str(work / "plan.json"), "COMPOSE_W": str(width), "COMPOSE_H": str(height),
           "COMPOSE_FPS": str(fps), "PYTHONPATH": str(ROOT)}
    with (work / "manim.log").open("w") as fh:
        r = subprocess.run([str(ROOT / ".venv/bin/manim"), "render", "--disable_caching", "--media_dir", str(media),
                            "-o", "segment.mp4", "--format", "mp4", str(HERE / scene_file), cls],
                           env=env, cwd=str(work), stdout=fh, stderr=subprocess.STDOUT)
    if r.returncode:
        raise RuntimeError(f"{work.name} failed; see {work / 'manim.log'}")
    next(media.rglob("segment.mp4")).replace(out)
    stamp.write_text(digest)
    return out, "rendered"


def probe_seconds(path: Path, fps: int) -> float:
    n = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                        "stream=nb_read_packets", "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True)
    return int(n.stdout.strip()) / fps
