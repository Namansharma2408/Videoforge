"""Reusable, original Blender reconstructions for documentary hardware shots."""
from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path
from typing import Any

from engine.documentary.renderers.base import ShotRenderer

ROOT = Path(__file__).resolve().parent
CATALOG = ROOT / "blender_catalog.json"


def _catalog() -> dict[str, dict[str, Any]]:
    return {item["id"]: item for item in json.loads(CATALOG.read_text(encoding="utf-8"))}


class BlenderAssetsRenderer(ShotRenderer):
    """Render one of the catalogued hardware/infrastructure reconstructions."""

    engine = "blender_assets"

    def validate(self, shot: dict[str, Any]) -> list[str]:
        if not shutil.which("blender"):
            return ["Blender executable not found"]
        item = _catalog().get(str(shot.get("template", "")))
        if item is None:
            return [f"unsupported Blender asset component: {shot.get('template')}"]
        params = shot.get("params", {})
        if not isinstance(params, dict):
            return ["params must be an object"]
        errors = []
        for key, rule in item["parameters"].items():
            value = params.get(key, rule["default"])
            if rule["type"] == "string":
                if not isinstance(value, str):
                    errors.append(f"{key} must be a string")
                elif value not in rule["enum"]:
                    errors.append(f"{key} must be one of: {', '.join(rule['enum'])}")
                continue
            if (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
                    or (rule["type"] == "integer" and not isinstance(value, int))):
                errors.append(f"{key} must be an integer" if rule["type"] == "integer" else f"{key} must be numeric")
            elif value < rule["min"] or value > rule["max"]:
                errors.append(f"{key} must be between {rule['min']} and {rule['max']}")
        if "visible_label" in params and (not isinstance(params["visible_label"], str) or not params["visible_label"].strip()):
            errors.append("visible_label must be a non-empty string")
        unknown = set(params) - set(item["parameters"]) - {"visible_label"}
        if unknown:
            errors.append("unknown params: " + ", ".join(sorted(unknown)))
        return errors

    def prepare(self, shot: dict[str, Any], work: Path, width: int, height: int, fps: int) -> dict[str, Any]:
        errors = self.validate(shot)
        if width < 320 or width > 3840 or height < 180 or height > 2160 or width % 2 or height % 2:
            errors.append("render dimensions must be even and within 320x180–3840x2160")
        if fps < 12 or fps > 60:
            errors.append("fps must be between 12 and 60")
        if float(shot.get("target_seconds", 0)) <= 0:
            errors.append("target_seconds must be positive")
        if errors:
            raise ValueError("Blender asset shot validation failed: " + "; ".join(errors))
        work.mkdir(parents=True, exist_ok=True)
        template = shot["template"]
        item = _catalog()[template]
        params = {key: shot.get("params", {}).get(key, rule["default"])
                  for key, rule in item["parameters"].items()}
        params.update({"label": item["label"], "visible_label": shot.get("params", {}).get("visible_label", item["label"]),
                       })
        params_path = work / "params.json"
        params_path.write_text(json.dumps(params, sort_keys=True), encoding="utf-8")
        return {"shot": shot, "work": work, "scene": ROOT / "_blender_assets_scene.py",
                "params": params_path, "width": width, "height": height, "fps": fps,
                "duration": float(shot["target_seconds"]), "output": work / "shot.mp4",
                "template": template}

    def render(self, job: dict[str, Any]) -> Path:
        errors = self.validate(job["shot"])
        if errors:
            raise RuntimeError("Blender asset shot validation failed: " + "; ".join(errors))
        out = Path(job["output"]).resolve()
        frames = out.with_name(out.stem + "_frames")
        frames.mkdir(parents=True, exist_ok=True)
        for stale in frames.glob("[0-9][0-9][0-9][0-9].png"):
            stale.unlink()
        cmd = ["blender", "-b", "--factory-startup", "--disable-autoexec", "--python", str(job["scene"]), "--",
               "--template", job["template"], "--params", str(job["params"]), "--frames", str(frames),
               "--width", str(job["width"]), "--height", str(job["height"]), "--fps", str(job["fps"]),
               "--seconds", str(job["duration"])]
        try:
            from engine.viz3d.render import _gpu_slot
            slot = _gpu_slot()
        except ImportError:
            from contextlib import nullcontext
            slot = nullcontext()
        with (Path(job["work"]) / "blender_assets.log").open("w", encoding="utf-8") as log, slot:
            subprocess.run(cmd, cwd=job["work"], stdout=log, stderr=subprocess.STDOUT, check=True, timeout=1200)
        expected = round(job["duration"] * job["fps"])
        actual = len(list(frames.glob("[0-9][0-9][0-9][0-9].png")))
        if actual != expected:
            raise RuntimeError(f"Blender generated {actual} frames; expected {expected}; see {job['work']}/blender_assets.log")
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-framerate", str(job["fps"]),
                        "-i", str(frames / "%04d.png"), "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20",
                        "-pix_fmt", "yuv420p", str(out)], check=True, timeout=600)
        return out


__all__ = ["BlenderAssetsRenderer"]
