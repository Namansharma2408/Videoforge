"""Plan and render viz3d scenes (native 3D templates) with headless Blender.

``plan_viz3d`` runs in plain Python: it normalizes content, lays the scene out
through the template's builder function and returns a JSON-safe plan.
``render_viz3d_segment`` writes the plan and a background image, runs Blender
with ``blender/vf_kit.py``, composites the 2D header (chapter, title, progress)
and encodes an FFV1 segment identical in format to the 2D pipeline's.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from .builder import Builder, Cue, Timing
from .style import build_style, paint_background

KIT_PATH = Path(__file__).resolve().parent / "blender" / "vf_kit.py"


class Viz3DError(RuntimeError):
    pass


def _fonts() -> Dict[str, str]:
    try:
        from engine.design.typography import FontFamily, FontStyle, get_font_manager
        fm = get_font_manager()
        return {
            "bold": str(fm.get_font(FontFamily.DISPLAY, FontStyle.BOLD, 40).path),
            "regular": str(fm.get_font(FontFamily.SANS, FontStyle.REGULAR, 40).path),
            "mono": str(fm.get_font(FontFamily.MONO, FontStyle.SEMIBOLD, 40).path),
        }
    except Exception:
        return {}


def _cues(actions: Optional[List[Dict[str, Any]]]) -> List[Cue]:
    out = []
    for a in actions or []:
        cue = a.get("cue")
        if cue:
            out.append(Cue(cue=cue, frame=int(a.get("start_frame", 0)) + 1, args=dict(a.get("args") or {})))
    return out


def regions(width: int, height: int, has_title: bool) -> Dict[str, Any]:
    """Safe area for the 3D subject (fractions of the frame), below the header
    and above burned-in captions / the progress bar."""
    if height > width:
        top = 0.33 if has_title else 0.2
        return {"region": [top, 0.775], "region_x": [0.07, 0.93]}
    top = 0.25 if has_title else 0.12
    return {"region": [top, 0.82], "region_x": [0.06, 0.94]}


def plan_viz3d(scene: Dict[str, Any], spec: Dict[str, Any], width: int, height: int, fps: int,
               total_frames: int, lead_in_frames: int = 12, narration_frames: Optional[int] = None,
               actions: Optional[List[Dict[str, Any]]] = None, quality: str = "final") -> Dict[str, Any]:
    from .templates import TEMPLATES_3D
    template = scene.get("template")
    if template not in TEMPLATES_3D:
        raise Viz3DError(f"{template!r} is not a viz3d template")
    content = dict(scene.get("content") or {})
    style = build_style(spec, str(content.get("look", "auto")))
    narration = narration_frames if narration_frames is not None else max(1, total_frames - lead_in_frames - int(0.6 * fps))
    timing = Timing(fps=fps, total=total_frames, lead_in=lead_in_frames, narration=narration)
    texture_limit = max(256, min(960, max(width, height))) if quality in {"preview", "draft"} else None
    b = Builder(style, timing, width, height, _cues(actions), texture_limit=texture_limit)
    TEMPLATES_3D[template]["build"](b, content)
    title = str(content.get("title") or "").strip()
    subtitle = str(content.get("subtitle") or "").strip()
    camera = {"lens": 42, "azimuth": -14, "elevation": 14, "move": "drift", "orbit": 12, "push": 0.07}
    camera.update(b.camera)
    camera.update(regions(width, height, bool(title)))
    move = content.get("camera")
    if isinstance(move, str) and move in {"drift", "orbit", "push_in", "pull_out", "static", "crane"}:
        camera["move"] = move
        if move == "orbit":
            camera["orbit"] = max(camera.get("orbit", 12), 50)
    samples = {"preview": 12, "draft": 16}.get(quality, 48)
    return {
        "kind": "viz3d",
        "template": template,
        "scene_id": scene.get("id", template),
        "width": int(width), "height": int(height), "fps": int(fps), "frames": int(total_frames),
        "samples": samples,
        "motion_blur": quality in ("final", "ultra"),
        "style": style,
        "fonts": _fonts(),
        "camera": camera,
        "objects": b.objects,
        "header": {"chapter": str(scene.get("chapter") or "").strip(), "title": title, "subtitle": subtitle},
        "notes": b.notes,
        "spec_theme": spec.get("theme"),
    }


def plan_fingerprint(plan: Dict[str, Any]) -> str:
    """Cache key part: the plan plus the kit/template sources."""
    digest = hashlib.sha256(json.dumps(plan, sort_keys=True, default=str).encode())
    for path in sorted(Path(__file__).resolve().parent.rglob("*.py")):
        digest.update(path.read_bytes())
    return digest.hexdigest()[:16]


# --------------------------------------------------------------- overlay
def _rgba(hex_color: str, alpha: int = 255):
    t = hex_color.lstrip("#")
    return int(t[0:2], 16), int(t[2:4], 16), int(t[4:6], 16), alpha


def header_layer(plan: Dict[str, Any]):
    """Chapter pill + title + accent rule, styled like the 2D reel cards."""
    from PIL import Image, ImageDraw
    from engine.design.typography import FontFamily, FontStyle, get_font_manager
    from engine.render.visual import _pillow_font, _wrap_text

    width, height = plan["width"], plan["height"]
    st = plan["style"]
    header = plan.get("header") or {}
    if not header.get("chapter") and not header.get("title"):
        return None
    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    fm = get_font_manager()
    portrait = height > width
    scale = width / 1080 if portrait else height / 1080
    margin = int(76 * scale) if portrait else int(width * 0.055)

    def font(family, style, size):
        return _pillow_font(fm.get_font(family, style, int(size)))

    y = int(height * (0.115 if portrait else 0.06))
    chapter = header.get("chapter")
    if chapter:
        label_font = font(FontFamily.SANS, FontStyle.SEMIBOLD, 27 * scale)
        text = chapter.upper()
        pill_h = int(58 * scale)
        if portrait:
            box = (margin, y, width - margin, y + pill_h)
        else:
            tw = draw.textbbox((0, 0), text, font=label_font)[2]
            box = ((width - tw) // 2 - int(30 * scale), y, (width + tw) // 2 + int(30 * scale), y + pill_h)
        draw.rounded_rectangle(box, radius=int(30 * scale), fill=_rgba(st["colors"]["surface"], 235),
                               outline=_rgba(st["primary"], 180), width=max(1, int(2 * scale)))
        bb = draw.textbbox((0, 0), text, font=label_font)
        draw.text(((width - (bb[2] - bb[0])) // 2, y + int(14 * scale)), text, font=label_font,
                  fill=_rgba(st["accent"]))
        y = box[3] + int((34 if portrait else 22) * scale)
    title = header.get("title")
    if title:
        size = (92 if len(title) < 16 else 76) * scale if portrait else (70 if len(title) < 28 else 58) * scale
        title_font = font(FontFamily.DISPLAY, FontStyle.BOLD, size)
        max_w = width - 2 * margin
        lines = _wrap_text(draw, title, title_font, max_w)
        while len(lines) > 2 and size > 40 * scale:
            size -= 4 * scale
            title_font = font(FontFamily.DISPLAY, FontStyle.BOLD, size)
            lines = _wrap_text(draw, title, title_font, max_w)
        line_h = draw.textbbox((0, 0), "Ag", font=title_font)[3] + int(8 * scale)
        for line in lines[:2]:
            bb = draw.textbbox((0, 0), line, font=title_font)
            draw.text(((width - (bb[2] - bb[0])) // 2, y), line, font=title_font, fill=_rgba(st["text"]))
            y += line_h
        subtitle = header.get("subtitle")
        if subtitle:
            sub_font = font(FontFamily.SANS, FontStyle.REGULAR, (38 if portrait else 30) * scale)
            for line in _wrap_text(draw, subtitle, sub_font, max_w)[:2]:
                bb = draw.textbbox((0, 0), line, font=sub_font)
                draw.text(((width - (bb[2] - bb[0])) // 2, y), line, font=sub_font, fill=_rgba(st["text_secondary"]))
                y += bb[3] + int(8 * scale)
        y += int(12 * scale)
        draw.rounded_rectangle((width * .4, y, width * .6, y + 8 * scale), radius=5 * scale, fill=_rgba(st["accent"]))
    return layer


def apply_header(frame_files: List[Path], plan: Dict[str, Any], animate: bool = True) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from PIL import Image, ImageDraw

    layer = header_layer(plan)
    width, height, fps = plan["width"], plan["height"], plan["fps"]
    total = len(frame_files)
    st = plan["style"]
    fade = max(1, int(0.35 * fps))

    def process(item):
        index, path = item
        frame = Image.open(path).convert("RGBA")
        if layer is not None:
            k = min(1.0, (index + 1) / fade) if animate else 1.0
            if k < 1.0:
                faded = layer.copy()
                faded.putalpha(layer.getchannel("A").point(lambda v: int(v * k)))
                frame.alpha_composite(faded)
            else:
                frame.alpha_composite(layer)
        if total > 1:
            draw = ImageDraw.Draw(frame)
            left, right = int(width * 0.055), int(width * 0.945)
            y = int(height * (0.93 if height > width else 0.975))
            bar_h = max(3, height // 240)
            radius = max(2, height // 360)
            progress = index / (total - 1)
            draw.rounded_rectangle((left, y, right, y + bar_h), radius=radius, fill=_rgba(st["colors"]["border"]))
            head = left + round((right - left) * progress)
            draw.rounded_rectangle((left, y, head, y + bar_h), radius=radius, fill=_rgba(st["primary"]))
            knob = max(6, int(height * 0.012))
            draw.ellipse((head - knob // 2, y + bar_h // 2 - knob // 2, head + knob // 2, y + bar_h // 2 + knob // 2),
                         fill=_rgba(st["accent"]))
        frame.convert("RGB").save(path, compress_level=1)

    workers = max(1, min(8, (os.cpu_count() or 2) // 2))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(process, enumerate(frame_files)))


# ----------------------------------------------------------------- render
def _lower_priority() -> None:
    """Run Blender at reduced CPU priority so the desktop stays responsive."""
    try:
        os.nice(10)
    except OSError:
        pass


@contextlib.contextmanager
def _gpu_slot():
    """Limit concurrent Blender renders across all worker processes.

    Several 4K EEVEE instances at once exhaust an 8 GB card and can freeze
    the machine; one at a time is about as fast because the GPU is the
    bottleneck. ``VF_GPU_JOBS`` (default 1) sets the number of slots.
    """
    import fcntl
    import tempfile
    try:
        slots = max(1, int(os.environ.get("VF_GPU_JOBS", "1") or 1))
    except ValueError:
        slots = 1
    lock_dir = Path(tempfile.gettempdir())
    while True:
        for i in range(slots):
            fh = open(lock_dir / f"videoforge_gpu_slot_{i}.lock", "w")
            try:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                fh.close()
                continue
            try:
                yield
            finally:
                fcntl.flock(fh, fcntl.LOCK_UN)
                fh.close()
            return
        time.sleep(1.0)


def run_blender(plan: Dict[str, Any], work_dir: Path, still_frame: Optional[int] = None,
                timeout: float = 3600.0) -> Path:
    from engine.render.render3d import _blender_env, find_blender_exe
    work_dir.mkdir(parents=True, exist_ok=True)
    frames_dir = work_dir / "frames"
    frames_dir.mkdir(exist_ok=True)
    for stale in frames_dir.glob("*.png"):
        stale.unlink()
    plan_path = work_dir / "plan.json"
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    bg = paint_background(plan["style"], {"theme": plan.get("spec_theme")}, plan["width"], plan["height"],
                          work_dir / "background.png")
    cmd = [find_blender_exe(), "--background", "--factory-startup", "--python", str(KIT_PATH), "--",
           str(plan_path), str(frames_dir), str(bg)]
    if still_frame is not None:
        cmd.append(str(int(still_frame)))
    log_path = work_dir / "blender.log"
    with open(log_path, "w", encoding="utf-8") as log, _gpu_slot():
        proc = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, timeout=timeout, env=_blender_env(),
                              preexec_fn=_lower_priority)
    text = log_path.read_text(encoding="utf-8", errors="replace")
    if proc.returncode != 0 or "Traceback (most recent call last)" in text:
        raise Viz3DError(f"Blender failed (code {proc.returncode}); log tail:\n{text[-2500:]}")
    return frames_dir


def render_still(plan: Dict[str, Any], out_png: Path, frame: Optional[int] = None, work_dir: Optional[Path] = None) -> Path:
    """Render one frame (with header) — fast look checks and thumbnails."""
    out_png = Path(out_png)
    work_dir = Path(work_dir) if work_dir else out_png.parent / (out_png.stem + "_work")
    frame = frame or max(1, int(plan["frames"] * 0.8))
    frames_dir = run_blender(plan, work_dir, still_frame=frame)
    still = frames_dir / "still.png"
    apply_header([still], {**plan, "frames": 1}, animate=False)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    still.replace(out_png)
    return out_png


def render_viz3d_segment(plan: Dict[str, Any], segment_path: Path, work_dir: Optional[Path] = None,
                         timeout: float = 3600.0) -> Path:
    segment_path = Path(segment_path)
    work_dir = Path(work_dir) if work_dir else segment_path.parent / "viz3d"
    frames_dir = run_blender(plan, work_dir, timeout=timeout)
    frame_files = sorted(frames_dir.glob("f*.png"))
    if len(frame_files) != plan["frames"]:
        raise Viz3DError(f"Blender produced {len(frame_files)} frames, expected {plan['frames']}")
    apply_header(frame_files, plan)
    from engine.render.frames import _encode_frames_to_video
    _encode_frames_to_video([str(p) for p in frame_files], str(segment_path), plan["fps"], "medium", 18,
                            plan["width"], plan["height"])
    return segment_path


__all__ = ["Viz3DError", "plan_viz3d", "plan_fingerprint", "render_viz3d_segment", "render_still",
           "run_blender", "header_layer"]
