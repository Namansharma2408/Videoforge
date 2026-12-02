"""Compile and render component scenes against a shared frame clock."""

from __future__ import annotations

import inspect
import json
import math
import os
import shutil
import subprocess
import tempfile
import time
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from engine.documentary.artifacts import atomic_json, digest_file, stable_hash

from .registry import get, resolve
from .style import THEMES

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data/cache/components"
SLUG = r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$"


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Instance(StrictModel):
    id: str = Field(pattern=SLUG)
    component: str
    engine: str | None = None
    params: dict = Field(default_factory=dict)
    start: float = Field(default=0, ge=0)
    duration: float | None = Field(default=None, gt=0)
    z: int = 0
    x: float = Field(default=.5, ge=-2, le=3)
    y: float = Field(default=.5, ge=-2, le=3)
    scale: float = Field(default=1, gt=0, le=4)
    opacity: float = Field(default=1, ge=0, le=1)
    parent: str | None = None


class AudioBed(StrictModel):
    text: str = Field(min_length=1, max_length=5000)
    voice_id: str = Field(default="af_heart", pattern=SLUG)
    direction: str = Field(default="clear, curious documentary delivery", max_length=300)
    start: float = Field(default=0, ge=0)


class SceneSpec(StrictModel):
    version: Literal["1.0"] = "1.0"
    id: str = Field(pattern=SLUG)
    width: int = Field(default=1280, ge=320, le=3840, multiple_of=2)
    height: int = Field(default=720, ge=180, le=2160, multiple_of=2)
    fps: int = Field(default=24, ge=12, le=60)
    duration: float = Field(default=6, gt=0, le=120)
    seed: int = Field(default=42, ge=0, le=2**32 - 1)
    background: str = Field(default="#070e18", pattern=r"^#[0-9a-fA-F]{6}$")
    theme: str | None = None
    narration: AudioBed | list[AudioBed] | None = None
    score: Literal["cinematic", "synthwave", "house", "trap"] | None = None
    components: list[Instance] = Field(min_length=1, max_length=64)

    @model_validator(mode="before")
    @classmethod
    def apply_theme(cls, data):
        if not isinstance(data, dict) or data.get("theme") is None:
            return data
        theme = data["theme"]
        if not isinstance(theme, str) or theme not in THEMES:
            raise ValueError("unknown theme")
        return {"background": THEMES[theme]["base"], **data}

    @model_validator(mode="after")
    def validate_placement(self):
        compile_layers(self)
        return self


def compile_layers(spec: SceneSpec) -> list[dict]:
    instances = {instance.id: instance for instance in spec.components}
    if len(instances) != len(spec.components):
        raise ValueError("component instance IDs must be unique")
    total = round(spec.duration * spec.fps)
    layers = {}
    visiting = set()

    def visit(instance: Instance) -> dict:
        if instance.id in layers:
            return layers[instance.id]
        if instance.id in visiting:
            raise ValueError(f"component parent cycle at {instance.id}")
        visiting.add(instance.id)
        overrides = instance.params
        if spec.theme:
            supported = get(instance.component).parameters["properties"]
            colors = {key: value for key, value in THEMES[spec.theme].items() if key in supported}
            overrides = colors | overrides
        engine, template, params = resolve(instance.component, instance.engine, overrides)
        parent = None
        if instance.parent:
            if instance.parent not in instances:
                raise ValueError(f"unknown parent {instance.parent}")
            parent = visit(instances[instance.parent])
        start = round(instance.start * spec.fps) + (parent["start_frame"] if parent else 0)
        bound = parent["start_frame"] + parent["duration_frames"] if parent else total
        end = round((instance.start + instance.duration) * spec.fps) + (parent["start_frame"] if parent else 0) if instance.duration is not None else bound
        if not 0 <= start < end <= bound:
            raise ValueError(f"{instance.id} does not fit its timeline")
        x, y, scale, opacity, z = instance.x, instance.y, instance.scale, instance.opacity, instance.z
        if parent:
            x = parent["x"] + (x - .5) * parent["scale"]
            y = parent["y"] + (y - .5) * parent["scale"]
            scale *= parent["scale"]
            opacity *= parent["opacity"]
            z += parent["z"]
        if scale > 4:
            raise ValueError(f"{instance.id} exceeds maximum combined scale of 4")
        layers[instance.id] = {"id": instance.id, "component": instance.component, "engine": engine,
                               "template": template, "params": params, "start_frame": start, "duration_frames": end - start,
                               "z": z, "x": x, "y": y, "scale": scale, "opacity": opacity}
        visiting.remove(instance.id)
        return layers[instance.id]

    return sorted((visit(instance) for instance in spec.components), key=lambda layer: layer["z"])


def browser_preview(spec: SceneSpec, *, realtime: bool = True) -> str:
    from .browser.page import build_page

    layers = compile_layers(spec)
    visuals = []
    for layer in layers:
        engine = layer["engine"]
        if engine == "audio":
            continue
        if engine == "manim" and layer["template"] == "matrix_multiplication":
            layer = layer | {"template": "matrix_rehearsal"}
        elif engine != "browser":
            raise ValueError("This composition includes an offline visual layer. Use a solo preview or render the scene.")
        visuals.append(layer)
    return build_page(visuals, spec.width, spec.height, spec.fps, spec.seed, spec.background, compact=True, realtime=realtime)



def _ffmpeg(*args: str, timeout: int = 900) -> None:
    run = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args],
                         capture_output=True, text=True, timeout=timeout)
    if run.returncode:
        raise RuntimeError(run.stderr.strip() or "FFmpeg failed")


@lru_cache(maxsize=1)
def _nvenc_available() -> bool:
    try:
        _ffmpeg("-f", "lavfi", "-i", "color=s=320x180:r=24", "-frames:v", "1",
                "-c:v", "h264_nvenc", "-f", "null", "-", timeout=10)
    except (RuntimeError, OSError, subprocess.TimeoutExpired):
        return False
    return True


def _video_encoding() -> tuple[str, tuple[str, ...]]:
    mode = os.getenv("VF_COMPONENT_VIDEO_ENCODER", "cpu").strip().lower()
    if mode not in {"cpu", "nvenc", "auto"}:
        raise ValueError("VF_COMPONENT_VIDEO_ENCODER must be cpu, nvenc or auto")
    if mode == "nvenc" or (mode == "auto" and _nvenc_available()):
        return "h264_nvenc", ("-preset", "p4", "-tune", "hq", "-rc", "vbr", "-cq", "19", "-b:v", "0")
    return "libx264", ("-preset", "fast", "-crf", "19")


def _render_browser(layers: list[dict], width: int, height: int, fps: int, seed: int,
                    frames: int, target: Path) -> list[dict]:
    from playwright.sync_api import sync_playwright

    from .browser.page import build_page

    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "image2pipe",
           "-framerate", str(fps), "-vcodec", "png", "-i", "-", "-c:v", "qtrle", "-pix_fmt", "argb", str(target)]
    with sync_playwright() as playwright, tempfile.TemporaryFile() as errors:
        chrome = shutil.which("chromium") or shutil.which("google-chrome-stable")
        browser = playwright.chromium.launch(executable_path=chrome, args=["--disable-background-networking", "--use-gl=angle", "--use-angle=gl"])
        page = browser.new_page(viewport={"width": width, "height": height})
        page.route("**/*", lambda route: route.abort())
        page_errors = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        page.set_content(build_page(layers, width, height, fps, seed, "transparent", compact=True), timeout=15_000)
        if page_errors:
            raise RuntimeError(page_errors[0])
        page.wait_for_function("typeof window.vfRender === 'function'", timeout=15_000)
        page.evaluate("document.fonts.ready")
        animated = {"inventory_recipe", "matrix_rehearsal", "pendulum", "robot_mascot",
                    "transformer_layers", "neural_network", "token_sampler", "wipe_transition",
                    "light_leak", "rgb_glitch", "embedding_cloud", "orbital_lab", "globe_network"}
        static_backdrop = not any(layer["template"] in animated for layer in layers)
        evaluate_frame = "frame => window.vfRender(frame)"
        if static_backdrop:
            # These templates have fixed markup. Their only frame-dependent state is visibility
            # and the layer fade, so identical frames can reuse the previous PNG.
            evaluate_frame = """frame => {
                window.vfRender(frame);
                return Array.from(document.querySelectorAll('.vf-layer'), layer => layer.style.cssText).join('|');
            }"""
        previous = None
        png = None
        with subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=errors) as ffmpeg:
            try:
                for frame in range(frames):
                    signature = page.evaluate(evaluate_frame, frame)
                    if page_errors:
                        raise RuntimeError(page_errors[0])
                    if not static_backdrop or signature != previous or png is None:
                        png = page.screenshot(omit_background=True, timeout=15_000)
                    previous = signature
                    ffmpeg.stdin.write(png)
                ffmpeg.stdin.close()
                if ffmpeg.wait(timeout=120):
                    errors.seek(0)
                    raise RuntimeError(errors.read().decode(errors="replace"))
            except BaseException:
                ffmpeg.kill()
                raise
        events = page.evaluate("typeof vfEvents === 'function' ? vfEvents() : (window.vfEvents || [])")
        browser.close()
    return events


def _lane_cache(layers: list[dict], spec: SceneSpec, work: Path) -> tuple[Path, list[dict], bool]:
    engine = layers[0]["engine"]
    duration = max(layer["start_frame"] + layer["duration_frames"] for layer in layers)
    files = []
    if engine == "browser":
        browser_root = Path(__file__).with_name("browser")
        files.extend(sorted(p for p in browser_root.iterdir() if p.suffix in {".py", ".js", ".json"}))
        files.extend(sorted((browser_root / "vendor").glob("*.js")))
        renderer = None
    elif engine == "blender_assets":
        from .blender_assets import BlenderAssetsRenderer

        renderer = BlenderAssetsRenderer()
        files.extend(Path(__file__).with_name(name) for name in
                     ("blender_assets.py", "_blender_assets_scene.py", "blender_catalog.json"))
    else:
        from engine.documentary.workflow import RENDERERS

        renderer = RENDERERS[engine]
        files.append(Path(inspect.getfile(type(renderer))))
        if layers[0]["template"] == "gpu_cinematic":
            from engine.documentary.renderers.blender import CINEMATIC_SCENE

            files.append(CINEMATIC_SCENE)
    inputs = {"layers": layers, "width": spec.width, "height": spec.height, "fps": spec.fps, "seed": spec.seed,
              "sources": [digest_file(file) for file in files],
              "versions": [get(layer["component"]).version for layer in layers]}
    # The native lane encoding stayed unchanged when Chromium received new renderer flags.
    # Keep compatibility with the original native cache format to avoid recapturing approved frames.
    runtime = stable_hash(inspect.getsource(_render_browser)) if engine == "browser" else "native-v1"
    key = stable_hash(inputs | {"runtime": runtime})
    filename = "lane.mov" if engine == "browser" else "lane.mp4"
    path = CACHE / key / filename
    manifest = path.with_name("events.json")
    old_native = "ea0d674d08f24463b226a6d81d4fe18c7403a67805151ec2528b697872aea802"
    previous = CACHE / stable_hash(inputs | {"runtime": old_native}) / filename
    for candidate in [path] if engine == "browser" else [path, previous]:
        cached_events = candidate.with_name("events.json")
        if candidate.is_file() and cached_events.is_file():
            try:
                return candidate, json.loads(cached_events.read_text()), True
            except (OSError, ValueError):
                pass
    work.mkdir()
    target = work / path.name
    if engine == "browser":
        events = _render_browser(layers, spec.width, spec.height, spec.fps, spec.seed, duration, target)
    else:
        layer = layers[0]
        shot = {"id": layer["id"], "template": layer["template"], "params": layer["params"],
                "target_seconds": layer["duration_frames"] / spec.fps}
        errors = renderer.validate(shot)
        if errors:
            raise ValueError("; ".join(errors))
        job = renderer.prepare(shot, work, spec.width, spec.height, spec.fps)
        if engine == "blender":
            from engine.viz3d.render import _gpu_slot

            with _gpu_slot():
                rendered = renderer.render(job)
        else:
            rendered = renderer.render(job)
        events = renderer.collect_events(job)
        if not events and engine in {"blender", "blender_assets", "manim"}:
            event = "compute.chip_reveal" if engine in {"blender", "blender_assets"} else "compute.matrix_reveal"
            events = [{"id": f"{layer['id']}_reveal", "event": event,
                       "time_seconds": min(1.5, shot["target_seconds"] * .35), "intensity": .35}]
        vf = f"scale={spec.width}:{spec.height},setsar=1,fps={spec.fps}"
        if engine == "blender" and layer["template"] != "gpu_cinematic":
            vf += ",drawtext=text='ILLUSTRATIVE RECONSTRUCTION':fontcolor=white:fontsize=h/32:x=w*.05:y=h*.89"
        _ffmpeg("-i", str(rendered), "-vf", vf, "-frames:v", str(layer["duration_frames"]),
                "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p", str(target))
    path.parent.mkdir(parents=True, exist_ok=True)
    os.replace(target, path)
    atomic_json(manifest, events)
    return path, events, False


def _audio(spec: SceneSpec, audio_layers: list[dict], events: list[dict], root: Path, *, write_stems: bool = True) -> Path:
    import numpy as np
    import soundfile as sf

    from engine.audio.sfx import SOUNDS, SR
    from engine.documentary.voice import generate

    duration = round(spec.duration * spec.fps) / spec.fps
    samples = round(duration * SR)
    narration = np.zeros((samples, 2), dtype=np.float32)
    foley = np.zeros_like(narration)
    ambience = np.zeros_like(narration)

    def place(stem: np.ndarray, sound: str, start: float, end: float, gain: float, pan: float) -> None:
        offset = round(start * SR)
        clip = SOUNDS[sound]()[:max(0, min(samples, round(end * SR)) - offset)]
        angle = (max(-1, min(1, pan)) + 1) * math.pi / 4
        stem[offset:offset + len(clip)] += clip[:, None] * gain * np.array([math.cos(angle), math.sin(angle)])

    for layer in audio_layers:
        start = layer["start_frame"] / spec.fps
        stem = ambience if layer["component"].startswith("audio.ambience.") else foley
        place(stem, layer["template"], start, start + layer["duration_frames"] / spec.fps, **layer["params"])
    heard = set()
    for event in events:
        start = event["time_seconds"]
        if not 0 <= start < duration or event["id"] in heard:
            continue
        heard.add(event["id"])
        name = event["event"]
        sound = "whoosh_s" if name.startswith("compute.chip") else "ding" if name.endswith(("ready", "completed", "reveal", "answer")) else "tick"
        pan = float(event.get("position", [.5, .5])[0]) * 2 - 1
        place(foley, sound, start, duration, .20 * float(event.get("intensity", .35)), pan)
    voices = spec.narration if isinstance(spec.narration, list) else [spec.narration] if spec.narration else []
    last = 0
    for voice in sorted(voices, key=lambda item: item.start):
        settings = voice.model_dump(exclude={"start"})
        voice_cache = CACHE / "voice" / (stable_hash(settings) + ".wav")
        voice_cache.parent.mkdir(parents=True, exist_ok=True)
        generate(**settings, out_path=voice_cache, provider="kokoro")
        audio, rate = sf.read(voice_cache, dtype="float32", always_2d=True)
        if rate != SR:
            raise ValueError(f"expected narration at {SR} Hz")
        offset = round(voice.start * SR)
        end = offset + len(audio)
        if offset < last or end > samples:
            raise ValueError(f"narration at {voice.start:.2f}s ends at {end / SR:.2f}s and does not fit")
        narration[offset:end] = audio
        last = end
    score = np.zeros_like(narration)
    if spec.score:
        from engine.audio.music_gen import duck_under, generate as generate_music

        bed = generate_music(spec.score, duration, seed=spec.seed)
        score[:] = duck_under(narration.mean(axis=1), bed, level_db=-18, duck_db=7)[:, None]
    mix = narration + foley + ambience + score
    peak = float(np.max(np.abs(mix)))
    if peak > .85:
        mix *= .85 / peak
    for name, stem in (("narration", narration), ("foley", foley), ("ambience", ambience), ("score", score), ("mix", mix)):
        if write_stems or name == "mix":
            sf.write(root / f"{name}.wav", stem, SR, subtype="PCM_24")
    return root / "mix.wav"


def render_scene(spec: SceneSpec, out: Path) -> Path:
    """Render independently cached lanes and return the composed MP4 path."""
    import fcntl

    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    with (CACHE / "render.lock").open("a") as lock, tempfile.TemporaryDirectory(prefix=".vf-", dir=CACHE) as scratch:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return _compose(spec, out, Path(scratch))


def _compose(spec: SceneSpec, out: Path, scratch: Path) -> Path:
    started = time.perf_counter()
    layers = compile_layers(spec)
    lanes: list[list[dict]] = []
    for layer in layers:
        if layer["engine"] == "audio":
            continue
        previous = lanes[-1] if lanes else []
        start = layer["start_frame"]
        end = start + layer["duration_frames"]
        if previous and previous[0]["engine"] == layer["engine"] == "browser" and (
            min(item["start_frame"] for item in previous) <= end
            and max(item["start_frame"] + item["duration_frames"] for item in previous) >= start
        ):
            previous.append(layer)
        else:
            lanes.append([layer])
    frames = round(spec.duration * spec.fps)
    duration = frames / spec.fps
    inputs = ["-f", "lavfi", "-i", f"color=c=0x{spec.background[1:]}:size={spec.width}x{spec.height}:rate={spec.fps}:duration={duration:.9f}"]
    chain = ["[0:v]format=yuv420p[base]"]
    head = "base"
    events = []
    reports = []
    for index, lane in enumerate(lanes, 1):
        layer = lane[0]
        start_frame = min(item["start_frame"] for item in lane)
        normalized = [item | {"start_frame": item["start_frame"] - start_frame} for item in lane]
        if layer["engine"] != "browser":
            # Compositor transforms can change without invalidating native shot pixels.
            normalized[0] |= {"x": .5, "y": .5, "scale": 1, "opacity": 1, "z": 0}
        path, lane_events, cached = _lane_cache(normalized, spec, scratch / f"lane{index}")
        inputs += ["-i", str(path)]
        start = start_frame / spec.fps
        for event in lane_events:
            events.append({**event, "id": f"{index}:{event['id']}", "time_seconds": start + event["time_seconds"]})
        browser = layer["engine"] == "browser"
        scale = 1 if browser else layer["scale"]
        opacity = 1 if browser else layer["opacity"]
        x, y = (.5, .5) if browser else (layer["x"], layer["y"])
        chain.append(f"[{index}:v]format=rgba,scale={round(spec.width * scale / 2) * 2 or 2}:"
                     f"{round(spec.height * scale / 2) * 2 or 2},colorchannelmixer=aa={opacity},"
                     f"setpts=PTS-STARTPTS+{start_frame}/{spec.fps}/TB[lane{index}]")
        chain.append(f"[{head}][lane{index}]overlay=x={x}*W-w/2:y={y}*H-h/2:eof_action=pass:"
                     f"enable='gte(t,{start:.9f})'[v{index}]")
        head = f"v{index}"
        reports.append({"components": [item["id"] for item in lane], "engine": layer["engine"], "cache_hit": cached, "bytes": path.stat().st_size})
    audio = _audio(spec, [layer for layer in layers if layer["engine"] == "audio"], events, scratch)
    inputs += ["-i", str(audio)]
    if not lanes:
        chain.extend([
            f"[1:a]showwaves=s={spec.width}x{spec.height // 3}:mode=cline:rate={spec.fps}:colors=0x63d9e7[wave]",
            "[base][wave]overlay=x=0:y=(H-h)/2[waveform]",
        ])
        head = "waveform"
    target = out / f"{spec.id}.mp4"
    partial = scratch / "result.mp4"
    encoder, encoder_options = _video_encoding()
    _ffmpeg("-filter_complex_threads", "1", *inputs, "-filter_complex", ";".join(chain),
            "-map", f"[{head}]", "-map", f"{len(lanes) + 1}:a", "-frames:v", str(frames),
            "-c:v", encoder, *encoder_options, "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart",
            *(("-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000") if spec.narration or spec.score else ()), str(partial))
    # Copy into an adjacent temporary file so the final rename also works across filesystems.
    with tempfile.TemporaryDirectory(prefix=".publish-", dir=out) as publish:
        staged = Path(publish)
        for file in (partial, audio, scratch / "foley.wav", scratch / "narration.wav", scratch / "score.wav", scratch / "ambience.wav"):
            shutil.copy2(file, staged / file.name)
        for name in ("mix.wav", "foley.wav", "narration.wav", "score.wav", "ambience.wav"):
            os.replace(staged / name, out / name)
        os.replace(staged / partial.name, target)
    atomic_json(out / "render.json", {"spec": spec.model_dump(mode="json"), "layers": layers, "lanes": reports,
                                    "events": events, "frames": frames, "duration_seconds": duration, "video_encoder": encoder,
                                    "render_seconds": round(time.perf_counter() - started, 3),
                                    "video_bytes": target.stat().st_size, "sha256": digest_file(target)})
    return target
