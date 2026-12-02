"""Render one frame through the Blender component's normal scene builder."""

from functools import lru_cache
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from engine.components.scene import SceneSpec, compile_layers


def blender_still(scene: SceneSpec, seconds: float) -> bytes:
    layers = compile_layers(scene)
    if len(layers) != 1 or layers[0]["engine"] not in {"blender", "blender_assets"}:
        raise ValueError("A still preview requires one Blender component.")
    layer = layers[0]
    frame = max(1, min(layer["duration_frames"], round(seconds * scene.fps) - layer["start_frame"] + 1))
    shot = {"id": layer["id"], "template": layer["template"], "params": layer["params"],
            "target_seconds": layer["duration_frames"] / scene.fps}
    # Bound preview resolution without changing the aspect ratio.
    scale = min(1, 960 / scene.width, 540 / scene.height)
    width, height = max(320, round(scene.width * scale / 2) * 2), max(180, round(scene.height * scale / 2) * 2)
    return _still(layer["engine"], json.dumps(shot, sort_keys=True), width, height, scene.fps, frame)


@lru_cache(maxsize=32)
def _still(engine: str, shot_json: str, width: int, height: int, fps: int, frame: int) -> bytes:
    from engine.components.blender_assets import BlenderAssetsRenderer
    from engine.documentary.renderers.blender import BlenderRenderer
    from engine.viz3d.render import _gpu_slot

    renderer = BlenderAssetsRenderer() if engine == "blender_assets" else BlenderRenderer()
    shot = json.loads(shot_json)
    errors = renderer.validate(shot)
    if errors:
        raise ValueError("; ".join(errors))
    with TemporaryDirectory(prefix="vf-blender-still-") as directory:
        work = Path(directory)
        job = renderer.prepare(shot, work, width, height, fps)
        image = work / "still.png"
        if engine == "blender_assets":
            arguments = ["--template", job["template"], "--params", str(job["params"]),
                         "--frames", directory]
        else:
            arguments = ["--out", str(job["output"]), *job.get("extra_args", [])]
        command = ["blender", "-b", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1",
                   "--python", str(job["scene"]), "--", *arguments, "--width", str(width),
                   "--height", str(height), "--fps", str(fps), "--seconds", str(job["duration"]),
                   "--still-frame", str(frame), "--still-path", str(image)]
        with _gpu_slot():
            result = subprocess.run(command, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, timeout=120)
        if result.returncode or not image.is_file():
            raise RuntimeError("Blender still failed: " + result.stdout[-400:].strip())
        return image.read_bytes()
