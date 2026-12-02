"""Generate a standalone Blender Python script from VideoForge Scene IR."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from engine.scene_ir.compiler import (
    SceneIRCompiler, CompileOptions, CompileTarget,
)
from engine.scene_ir.base import SceneIR


class BlenderSceneFactory:
    """Compile a SceneIR into an executable Blender background script."""

    def generate(self, scene_ir: SceneIR, job: Any = None) -> str:
        return generate_blender_script(scene_ir, job)


def generate_blender_script(scene_ir: SceneIR, job: Any = None) -> str:
    options = CompileOptions(
        target=CompileTarget.BLENDER_PYTHON,
        validate=True,
    )
    result = SceneIRCompiler(options).compile(scene_ir)
    if not result.success:
        details = "\n".join(result.errors) or "Unknown Scene IR validation error"
        raise ValueError(f"Cannot compile Scene IR for Blender:\n{details}")

    script = result.output
    if not script.strip():
        raise ValueError("Scene IR compiler returned an empty Blender script")

    # Apply the actual render-job settings immediately before the compiler's
    # render call, so the job specification controls output and quality.
    output_path = getattr(job, "output_path", "") if job is not None else ""
    settings = []
    if job is not None:
        settings.extend([
            f"scene.frame_start = {int(getattr(job, 'frame_start', 1))}",
            f"scene.frame_end = {int(getattr(job, 'frame_end', scene_ir.timeline.duration_frames))}",
            f"scene.render.fps = {int(getattr(job, 'fps', scene_ir.scene.fps))}",
        ])
        resolution = getattr(job, "resolution", None)
        if resolution and len(resolution) >= 2:
            settings.extend([
                f"scene.render.resolution_x = {int(resolution[0])}",
                f"scene.render.resolution_y = {int(resolution[1])}",
            ])
        samples = getattr(job, "samples", None)
        if samples is not None:
            settings.append(f"scene.cycles.samples = {int(samples)}")
        device = getattr(job, "device", None)
        if device:
            settings.append(f"scene.cycles.device = {str(device).upper()!r}")
        engine = getattr(job, "render_engine", None)
        if engine:
            settings.append(f"scene.render.engine = {str(engine)!r}")
        if output_path:
            settings.extend([
                "scene.render.image_settings.file_format = 'FFMPEG'",
                "scene.render.ffmpeg.format = 'MPEG4'",
                "scene.render.ffmpeg.codec = 'H264'",
                f"scene.render.filepath = {str(Path(output_path).expanduser())!r}",
            ])

    marker = "# Render\nbpy.ops.render.render(animation=True, write_still=False)"
    if marker not in script:
        raise ValueError("Generated Blender script is missing its render entry point")
    if settings:
        script = script.replace(marker, "# Render job overrides\n" + "\n".join(settings) + "\n\n" + marker, 1)
    return script


__all__ = ["BlenderSceneFactory", "generate_blender_script"]
