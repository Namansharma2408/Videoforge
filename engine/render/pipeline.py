"""
VideoForge Render Pipeline v2.0

Professional-grade rendering pipeline with:
- 1080p/60fps native rendering (configurable: 720p/1080p/1440p/4K, 24/30/48/60 FPS)
- Design system integration (themes, typography, layout, colors)
- Mathematical rendering via LaTeX
- Semantic icon system
- Frame-based animation engine
- Professional templates (25 educational visual templates)
- Multi-backend rendering (Pillow, Cairo, Manim-ready)
- Content-addressed caching
- Parallel scene rendering with memory-aware workers
"""

from __future__ import annotations
import json
import hashlib
import time
import os
import shutil
import subprocess
import multiprocessing
import re
from pathlib import Path
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Tuple, Union
from concurrent.futures import ProcessPoolExecutor, as_completed
from enum import Enum

import numpy as np
import soundfile as sf

# Design system imports
from engine.design import (
    ThemeName, VisualDensity,
)

# Animation system imports

# Math system imports
from engine.math import (
    get_math_renderer, get_latex_renderer
)

# Icon system imports
from engine.icons import get_icon_registry

# Data visualization

# Transitions

# Audio imports
from engine.audio.pipeline import synthesize, clean_narration, SR
from engine.audio.mix import mix_optional_stems

# Timeline
from engine.timeline.compiler import compile_timeline, frames_round, frames_ceil

# Subtitles
from engine.assemble.subtitles import write_subtitles, group_word_cues

# QA
from engine.qa.checks import run_qa

# Assets

# Config
from engine.config import load_config


class QualityPreset(str, Enum):
    PREVIEW = "preview"
    DRAFT = "draft"
    FINAL = "final"
    ULTRA = "ultra"


# Quality presets with resolution/FPS/preset/CRF
QUALITY_PRESETS = {
    QualityPreset.PREVIEW: ("540x960", 15, "veryfast", 28),
    QualityPreset.DRAFT: ("720x1280", 30, "medium", 20),
    QualityPreset.FINAL: ("1080x1920", 30, "slow", 18),
    QualityPreset.ULTRA: ("2160x3840", 30, "slow", 17),
}

# Resolution options
RESOLUTIONS = {
    "reel": (1080, 1920),
    "reel_720": (720, 1280),
    "480p": (854, 480),
    "720p": (1280, 720),
    "1080p": (1920, 1080),
    "1440p": (2560, 1440),
    "4k": (3840, 2160),
}

# FPS options
FPS_OPTIONS = [15, 24, 30, 48, 60]


@dataclass
class RenderConfig:
    """Complete render configuration."""
    quality: QualityPreset = QualityPreset.FINAL
    resolution: Optional[str] = None
    fps: Optional[int] = None
    preset: Optional[str] = None
    crf: Optional[int] = None
    theme: ThemeName = "midnight_technology"
    density: VisualDensity = VisualDensity.BALANCED
    workers: int = 0  # 0 = auto
    max_retries: int = 1
    scene_timeout_seconds: int = 1800
    enable_math: bool = True
    enable_icons: bool = True
    enable_animations: bool = True
    enable_transitions: bool = True
    burn_captions: bool = False
    keep_intermediates: bool = False
    no_cache: bool = False
    tts_provider: Optional[str] = None


@dataclass
class SceneRenderTask:
    """Task for rendering a single scene."""
    scene_index: int
    scene_id: str
    image_path: str
    actions: List[Dict]
    total_frames: int
    fps: int
    width: int
    height: int
    segment_path: str
    cache_path: str
    preset: str
    crf: int
    theme_name: str
    design_tokens: Dict
    no_cache: bool
    force: bool = False
    theme_overrides: Dict[str, str] = field(default_factory=dict)
    math_step_count: int = 0
    render3d: Optional[Dict[str, Any]] = None  # resolved plan for scene3d templates
    code_layout: Optional[Dict[str, Any]] = None  # code line geometry for the live highlight


@dataclass
class SceneRenderResult:
    """Result of scene rendering."""
    scene_index: int
    scene_id: str
    segment_path: str
    cache_path: str
    actual_frames: int
    cached: bool
    duration_seconds: float
    render_time_seconds: float
    warnings: List[Dict] = field(default_factory=list)


def _probe_scene_video(path: str | Path) -> Optional[Dict[str, Any]]:
    """Return validated stream metadata, or None for an unreadable segment."""
    probe = subprocess.run(
        [
            "ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
            "-show_entries", "stream=codec_name,width,height,r_frame_rate,nb_read_frames",
            "-of", "json", str(path),
        ],
        capture_output=True, text=True,
    )
    if probe.returncode:
        return None
    try:
        streams = json.loads(probe.stdout).get("streams", [])
        return streams[0] if streams else None
    except (json.JSONDecodeError, TypeError, IndexError):
        return None


def collect_asset_ids(value: Any) -> List[str]:
    """Recursively collect asset IDs from spec."""
    found = []
    if isinstance(value, dict):
        for v in value.values():
            found.extend(collect_asset_ids(v))
    elif isinstance(value, list):
        for v in value:
            found.extend(collect_asset_ids(v))
    elif isinstance(value, str) and __import__("re").match(r"^(icon|illus|img|emoji|mascot|music|sfx):", value):
        found.append(value)
    return found


def _run_cmd(cmd: List[str]) -> subprocess.CompletedProcess:
    """Run command with error handling."""
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode:
        raise RuntimeError(f"Command failed ({p.returncode}): {' '.join(map(str, cmd))}\n{p.stderr[-3000:]}")
    return p


def _concat_video(parts: List[Path], dest: Path):
    """Concatenate videos without re-encoding."""
    listing = dest.parent / "video_concat.txt"
    listing.write_text("".join(f"file '{p.resolve()}'\n" for p in parts), encoding="utf-8")
    _run_cmd(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(dest)])
    listing.unlink(missing_ok=True)


def _assemble_video(parts: List[Path], timeline: Dict, spec: Dict, dest: Path, preset: str, crf: int):
    """Assemble final video with transitions."""
    overlaps = timeline["overlap_frames"]
    fps = timeline["fps"]

    if not any(overlaps):
        _concat_video(parts, dest)
        return

    # Transition mapping for xfade
    transitions = {
        "crossfade": "fade",
        "slide_push": "slideleft",
        "wipe": "wipeleft",
        "zoom_through": "zoomin",
        "fade": "fade",
        "slide": "slideleft",
        "push": "slideleft",
        "zoom": "zoomin",
        "rotate": "zoomin",
        "blur": "fade",
        "color_fade": "fade",
        "dissolve": "fade",
    }

    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    for part in parts:
        cmd += ["-i", str(part)]

    graph = []
    for i in range(len(parts)):
        graph.append(f"[{i}:v]settb=AVTB,setpts=PTS-STARTPTS,fps={fps},format=yuv420p[v{i}]")

    current = "v0"
    for i in range(1, len(parts)):
        overlap = overlaps[i - 1]
        nxt = f"vx{i}"
        if overlap <= 0:
            # concat outputs the AV_TIME_BASE timebase; xfade needs both inputs
            # on the same 1/fps timebase, so normalise it after every cut.
            graph.append(f"[{current}][v{i}]concat=n=2:v=1:a=0,settb=1/{fps}[{nxt}]")
        else:
            scene_spec = spec["scenes"][i - 1]
            trans_config = scene_spec.get("transition_out", {})
            typ = trans_config.get("type", "crossfade")
            transition = transitions.get(typ, "fade")
            dur = overlap / fps
            offset = timeline["start_frames"][i] / fps
            graph.append(f"[{current}][v{i}]xfade=transition={transition}:duration={dur:.6f}:offset={offset:.6f}[{nxt}]")
        current = nxt

    cmd += ["-filter_complex", ";".join(graph), "-map", f"[{current}]",
            "-frames:v", str(timeline["total_frames"]), "-an",
            "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
            "-pix_fmt", "yuv420p", "-r", str(fps), str(dest)]
    _run_cmd(cmd)


def _mix_scene_audio(audio_parts: List[Tuple[str, int, int]], overlaps: List[int], fps: int, total_frames: int) -> np.ndarray:
    """Mix scene audio with crossfades at transitions."""
    samples_per_frame = SR // fps
    clips = []

    for wav_path, lead_frames, scene_frames in audio_parts:
        count = scene_frames * samples_per_frame
        clip = np.zeros((count, 2), dtype=np.float32)
        samples, _ = sf.read(wav_path, dtype="float32")
        if samples.ndim == 1:
            samples = np.column_stack([samples, samples])
        elif samples.shape[1] == 1:
            samples = np.repeat(samples, 2, axis=1)
        start = lead_frames * samples_per_frame
        end = min(count, start + len(samples))
        if end > start:
            clip[start:end] = samples[:end - start]
        clips.append(clip)

    if not clips:
        return np.zeros((0, 2), dtype=np.float32)

    mixed = clips[0]
    for i, clip in enumerate(clips[1:]):
        n = overlaps[i] * samples_per_frame
        if n:
            n = min(n, len(mixed), len(clip))
            theta = np.linspace(0, np.pi / 2, n, dtype=np.float32)
            blend = mixed[-n:] * np.cos(theta)[:, None] + clip[:n] * np.sin(theta)[:, None]
            mixed = np.concatenate([mixed[:-n], blend, clip[n:]], axis=0)
        else:
            mixed = np.concatenate([mixed, clip], axis=0)

    expected = total_frames * samples_per_frame
    if len(mixed) > expected:
        mixed = mixed[:expected]
    elif len(mixed) < expected:
        mixed = np.pad(mixed, ((0, expected - len(mixed)), (0, 0)))

    peak = float(np.max(np.abs(mixed))) if mixed.size else 0
    if peak > 0.891:
        mixed *= 0.891 / peak
    return mixed


def _render_scene_worker(task: SceneRenderTask) -> SceneRenderResult:
    """Worker function for rendering a scene in a separate process."""
    import os
    os.environ["OMP_NUM_THREADS"] = "1"

    start_time = time.time()

    # Check cache
    cache_path = Path(task.cache_path)
    if cache_path.exists() and not task.no_cache and not task.force:
        metadata = _probe_scene_video(cache_path)
        if (
            metadata
            and int(metadata.get("nb_read_frames", -1)) == task.total_frames
            and metadata.get("codec_name") == "ffv1"
            and int(metadata.get("width", 0)) == task.width
            and int(metadata.get("height", 0)) == task.height
            and metadata.get("r_frame_rate") == f"{task.fps}/1"
        ):
            shutil.copy2(cache_path, task.segment_path)
            return SceneRenderResult(
                scene_index=task.scene_index,
                scene_id=task.scene_id,
                segment_path=task.segment_path,
                cache_path=task.cache_path,
                actual_frames=task.total_frames,
                cached=True,
                duration_seconds=task.total_frames / task.fps,
                render_time_seconds=time.time() - start_time
            )
        cache_path.unlink(missing_ok=True)

    # Render frames
    if task.render3d is not None and task.render3d.get("kind") == "viz3d":
        from engine.viz3d import render_viz3d_segment
        render_viz3d_segment(
            task.render3d, Path(task.segment_path),
            work_dir=Path(task.segment_path).parent / f"viz3d_{task.scene_index:03d}",
            timeout=3600.0,
        )
    elif task.render3d is not None:
        from engine.render.render3d import render_blender_segment
        render_blender_segment(
            task.render3d, Path(task.segment_path),
            work_dir=Path(task.segment_path).parent / f"render3d_{task.scene_index:03d}",
            timeout=max(60.0, float(task.render3d.get("timeout_seconds", 3600.0))),
        )
    else:
        from engine.render.frames import render_segment_frames
        render_segment_frames(
            task.image_path, task.actions, task.total_frames, task.fps,
            task.width, task.height, task.segment_path, task.preset, task.crf,
            task.theme_name, task.theme_overrides, task.math_step_count,
            task.code_layout,
        )

    # Verify
    metadata = _probe_scene_video(task.segment_path)
    try:
        actual_frames = int(metadata.get("nb_read_frames", -1)) if metadata else 0
    except (TypeError, ValueError):
        actual_frames = 0
    if (
        actual_frames != task.total_frames
        or metadata is None
        or metadata.get("codec_name") != "ffv1"
        or int(metadata.get("width", 0)) != task.width
        or int(metadata.get("height", 0)) != task.height
        or metadata.get("r_frame_rate") != f"{task.fps}/1"
    ):
        Path(task.segment_path).unlink(missing_ok=True)
        raise RuntimeError(
            f"Invalid encoded scene {task.scene_id}: frames {actual_frames}/{task.total_frames}, "
            f"stream metadata={metadata}"
        )

    # Publish only a fully verified segment. A worker crash or interrupted
    # copy must never leave a cache file that another process can reuse.
    if not task.no_cache:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_cache = cache_path.with_name(f".{cache_path.name}.{os.getpid()}.tmp")
        try:
            shutil.copy2(task.segment_path, temporary_cache)
            os.replace(temporary_cache, cache_path)
        finally:
            temporary_cache.unlink(missing_ok=True)

    return SceneRenderResult(
        scene_index=task.scene_index,
        scene_id=task.scene_id,
        segment_path=task.segment_path,
        cache_path=task.cache_path,
        actual_frames=actual_frames,
        cached=False,
        duration_seconds=actual_frames / task.fps,
        render_time_seconds=time.time() - start_time
    )


def _measure_loudness(video: Path) -> float | None:
    """Return the integrated loudness of a file in LUFS."""
    process = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostdin", "-i", str(video), "-vn", "-af",
         "ebur128=framelog=verbose", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    values = re.findall(r"\bI:\s*(-?\d+(?:\.\d+)?)\s*LUFS", process.stderr or "")
    return float(values[-1]) if values else None


def _correct_loudness(video: Path, audio_cfg: dict) -> float | None:
    """Bring the finished file inside the loudness window.

    The single pass loudnorm filter is dynamic, so the result can land a
    little outside the window the quality gate accepts. When that happens the
    audio is corrected with a static gain and a limiter that keeps the true
    peak in place.
    """
    measured = _measure_loudness(video)
    if measured is None:
        return measured
    target = float(audio_cfg.get("loudnorm_target", -14))
    low = float(audio_cfg.get("loudnorm_window_low", -15))
    high = float(audio_cfg.get("loudnorm_window_high", -13))
    if low <= measured <= high:
        return measured
    gain = max(-3.0, min(3.0, target - measured))
    peak = float(audio_cfg.get("loudnorm_tp", -1.5))
    limiter = 10 ** (peak / 20)
    corrected = video.with_suffix(".loud.mp4")
    process = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(video),
         "-c:v", "copy", "-af",
         f"volume={gain:.2f}dB,alimiter=limit={limiter:.4f}:level=disabled",
         "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-ac", "2",
         "-movflags", "+faststart", str(corrected)],
        capture_output=True, text=True,
    )
    if process.returncode == 0 and corrected.is_file():
        shutil.move(str(corrected), str(video))
        return _measure_loudness(video)
    corrected.unlink(missing_ok=True)
    return measured


def _write_poster_artwork(source: Path, target: Path, size: Tuple[int, int]) -> None:
    """Fit a prepared cover image onto the output canvas.

    The artwork is scaled to fit and the rest of the canvas is filled with
    the colour the artwork is built on, so a four by five design sits on a
    nine by sixteen video without a visible edge.
    """
    from collections import Counter

    from PIL import Image

    width, height = size
    image = Image.open(source).convert("RGB")
    scale = min(width / image.width, height / image.height)
    resized = image.resize((max(1, round(image.width * scale)),
                            max(1, round(image.height * scale))),
                           Image.LANCZOS)
    # The most common colour in the picture is the background it is built on.
    # The corner pixel is the edge of the frame, not the background.
    background = Counter(resized.resize((120, 150)).getdata()).most_common(1)[0][0]
    canvas = Image.new("RGB", (width, height), background)
    canvas.paste(resized, ((width - resized.width) // 2, (height - resized.height) // 2))
    target.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(target)


def _render3d_fingerprint(plan: Dict[str, Any]) -> str:
    """Cache key for 3D segments: viz3d plans hash plan + kit sources,
    scene3d plans hash their downloaded asset files."""
    if plan.get("kind") == "viz3d":
        from engine.viz3d import plan_fingerprint
        return plan_fingerprint(plan)
    from engine.render.render3d import asset_fingerprint
    return asset_fingerprint(plan)


def _renderer_fingerprint() -> str:
    """Fingerprint the rendering code so cached segments are not reused after
    the renderer changes.

    The scene cache is content addressed, so a change to the card renderer or
    the frame renderer has to change the key as well. Otherwise an edited
    renderer silently keeps serving the old video.
    """
    digest = hashlib.sha256()
    root = Path(__file__).resolve().parent.parent
    for folder in ("render", "design", "animation"):
        for source in sorted((root / folder).glob("*.py")):
            digest.update(source.name.encode())
            digest.update(source.read_bytes())
    return digest.hexdigest()[:16]


def _build_scene_image(
    scene: Dict, spec: Dict, config: RenderConfig, job_dir: Path,
    scene_index: int, theme_name: Optional[str] = None, resolution: Optional[str] = None,
) -> Path:
    """Build the base image for a scene using the design system."""
    from engine.render.visual import render_card

    image_path = job_dir / f"scene_{scene_index:03d}.png"
    w, h = RESOLUTIONS[config.resolution] if config.resolution in RESOLUTIONS else tuple(
        map(int, (resolution or "1080x1920").split("x"))
    )

    resolved_theme = theme_name or getattr(config.theme, "value", config.theme)

    # Render base card
    render_card(
        scene,
        spec.get("theme") if isinstance(spec.get("theme"), dict) else {"preset": resolved_theme},
        w, h, image_path, scene_index,
    )

    # The card renderer publishes the geometry of the code lines it drew, so
    # the frame renderer can highlight the line the narration is on.
    layout_path = Path(str(image_path) + ".layout.json")
    if layout_path.exists():
        try:
            code_layout = json.loads(layout_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            code_layout = None
        layout_path.unlink(missing_ok=True)
    else:
        code_layout = None
    return image_path, code_layout


def render_video(
    spec_path: Union[str, Path],
    out_dir: Union[str, Path],
    config: Optional[Union[RenderConfig, str]] = None,
    scene_ids: Optional[List[str]] = None,
    force_scene_ids: Optional[List[str]] = None,
    tts_provider: Optional[str] = None,
) -> Path:
    """
    Render a video from specification.

    Args:
        spec_path: Path to video specification JSON
        out_dir: Output directory
        config: Render configuration
        scene_ids: Optional list of scene IDs to render
        force_scene_ids: Optional list of scene IDs to force re-render

    Returns:
        Path to rendered MP4
    """
    # Backward-compatible shorthand:
    # render_video(spec, output, "preview", tts_provider="espeak")
    if isinstance(config, str):
        config = RenderConfig(
            quality=QualityPreset(config),
            resolution=None,
            fps=15,
            preset="veryfast",
            crf=28,
        )
    elif config is None:
        config = RenderConfig()

    if isinstance(config.quality, str):
        config.quality = QualityPreset(config.quality)

    if tts_provider is not None:
        config.tts_provider = tts_provider

    spec_path = Path(spec_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Load and validate spec
    from engine.spec.validate import validate_file
    validation = validate_file(spec_path)
    if not validation["ok"]:
        raise ValueError(json.dumps(validation["errors"], indent=2))

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    if not config.keep_intermediates:
        # Remove only the pipeline's known legacy stem outputs so a rerender
        # into an older output directory still delivers one audio/video file.
        (out_dir / "narration.wav").unlink(missing_ok=True)
        (out_dir / "mix.wav").unlink(missing_ok=True)
        shutil.rmtree(out_dir / "audio_clips", ignore_errors=True)
    # Resolve the theme once for the entire render pipeline.
    theme_spec = spec.get("theme") or {}

    if isinstance(theme_spec, dict):
        theme_name = theme_spec.get("preset", config.theme)
    else:
        theme_name = theme_spec or config.theme

    theme_name = getattr(theme_name, "value", theme_name)
    theme_name = str(theme_name)

    density_name = getattr(config.density, "value", config.density)
    density_name = str(density_name)
    # Filter scenes if requested
    known_ids = {scene["id"] for scene in spec["scenes"]}
    if scene_ids:
        missing = set(scene_ids) - known_ids
        if missing:
            raise ValueError(f"Unknown scene IDs: {sorted(missing)}")
        spec["scenes"] = [scene for scene in spec["scenes"] if scene["id"] in set(scene_ids)]

    if force_scene_ids and set(force_scene_ids) - known_ids:
        raise ValueError(f"Unknown scene IDs to force: {sorted(set(force_scene_ids) - known_ids)}")

    # Resolve quality preset
    if config.quality in QUALITY_PRESETS:
        res, fps, preset, crf = QUALITY_PRESETS[config.quality]
    else:
        res, fps, preset, crf = QUALITY_PRESETS[QualityPreset.FINAL]

    # The spec declares the delivery geometry. Quality presets are encoder
    # settings first: preview and draft stay small proxies, while the final
    # and ultra deliverables must match the resolution written in the spec.
    # Without this the pipeline always rendered the preset geometry, so a
    # landscape 1920x1080 long-form spec silently came out as a vertical reel.
    spec_output = spec.get("output") or {}
    spec_resolution = str(spec_output.get("resolution") or "").strip()
    spec_fps = spec_output.get("fps")

    def _geometry(value: str) -> Optional[Tuple[int, int]]:
        """Resolve a resolution token to pixel dimensions."""
        if not value:
            return None
        if value in RESOLUTIONS:
            return RESOLUTIONS[value]
        if "x" in value:
            try:
                width, height = (int(part) for part in value.lower().split("x", 1))
            except ValueError:
                return None
            if width > 0 and height > 0:
                return (width, height)
        return None

    if config.quality in (QualityPreset.FINAL, QualityPreset.ULTRA):
        geometry = _geometry(spec_resolution)
        if geometry:
            w, h = geometry
            res = f"{w}x{h}"
        else:
            w, h = map(int, res.split("x"))
        if spec_fps in FPS_OPTIONS:
            fps = spec_fps
    else:
        w, h = map(int, res.split("x"))

    # Explicit caller overrides always win over both the preset and the spec.
    geometry = _geometry(str(config.resolution or ""))
    if geometry:
        w, h = geometry
        res = f"{w}x{h}"

    if config.fps in FPS_OPTIONS:
        fps = config.fps

    if config.preset:
        preset = config.preset

    if config.crf:
        crf = config.crf

    # Load config
    cfg = load_config()
    audio_cfg = cfg.get("audio", {})
    timing_cfg = cfg.get("timing", {})
    render_cfg = cfg.get("render", {})

    # Setup job directory
    job_dir = out_dir / ".work"
    job_dir.mkdir(exist_ok=True)

    # Initialize math renderer if enabled
    if config.enable_math:
        math_renderer = get_math_renderer()
        latex_renderer = get_latex_renderer()

    # Initialize icon registry if enabled
    if config.enable_icons:
        icon_registry = get_icon_registry()

    # Process each scene
    video_parts = []
    audio_parts = []
    cues = []
    chapters = []
    scene_reports = []
    local_sfx = []
    render_warnings = []
    pending_renders = []

    # Events log
    events_path = job_dir / "events.jsonl"
    events_path.unlink(missing_ok=True)

    for i, scene in enumerate(spec["scenes"]):
        scene_start = time.time()

        # TTS synthesis
        scene_voice = scene.get("voice") or {}
        voice_id = scene_voice.get("voice_id",
                                   spec.get("voice", {}).get("voice_id", audio_cfg.get("default_voice", "af_heart")))
        speed = scene_voice.get("speed",
                                spec.get("voice", {}).get("speed", audio_cfg.get("default_speed", 0.95)))

        voice_settings = spec.get("voice", {})
        selected_tts_provider = (
            config.tts_provider
            or voice_settings.get("provider")
            or "auto"
        )

        cache_key = hashlib.sha256(
            (
                scene["narration"]
                + voice_id
                + str(speed)
                + selected_tts_provider
            ).encode()
        ).hexdigest()

        audio_path = (job_dir / f"scene_{i:03d}_audio.wav") if config.no_cache else (Path("data/cache/audio") / f"{cache_key}.wav")
        audio_path.parent.mkdir(parents=True, exist_ok=True)

        tts = synthesize(
            scene["narration"], audio_path, voice_id, speed,
            provider=selected_tts_provider,
            sentence_gap_seconds=audio_cfg.get("sentence_gap_seconds", 0.25),
            paragraph_gap_seconds=audio_cfg.get("paragraph_gap_seconds", 0.5)
        )

        # Calculate frames
        lead = scene.get("lead_in", timing_cfg.get("lead_in_seconds", 0.4))
        tail = scene.get("tail", timing_cfg.get("tail_seconds", 0.6))
        lead_frames = frames_round(lead, fps)
        tail_frames = frames_round(tail, fps)
        narration_frames = frames_ceil(tts["duration"], fps)
        total_frames = lead_frames + narration_frames + tail_frames
        duration = total_frames / fps

        # Compile timeline for scene (3D planners need the beat frames).
        scene_spec = {
            "output": {"fps": fps, "resolution": res},
            "scenes": [scene],
        }
        scene_ir = compile_timeline(scene_spec, fps, res, [tts["duration"]])["scenes"][0]

        # Build scene image (2D templates) or resolved 3D plan (scene3d / *_3d)
        render3d_plan = None
        code_layout = None
        from engine.viz3d import is_viz3d
        if is_viz3d(scene.get("template", "")):
            from engine.viz3d import plan_viz3d
            quality = {QualityPreset.PREVIEW: "preview", QualityPreset.DRAFT: "draft"}.get(config.quality, "final")
            render3d_plan = plan_viz3d(scene, spec, w, h, fps, total_frames, lead_in_frames=lead_frames,
                                       narration_frames=narration_frames, actions=scene_ir["actions"],
                                       quality=quality)
            image_path = None
        elif scene.get("template") == "scene3d":
            from engine.render.render3d import asset_fingerprint, plan_scene3d
            render3d_plan = plan_scene3d(scene, spec, w, h, fps, total_frames)
            # Proxy renders do not need full anti-aliasing / path-tracing.
            if config.quality in (QualityPreset.PREVIEW, QualityPreset.DRAFT):
                cap = 16 if render3d_plan["engine"] == "cycles" else 24
                render3d_plan["samples"] = min(render3d_plan["samples"], cap)
            image_path = None
        else:
            image_path, code_layout = _build_scene_image(scene, spec, config, job_dir, i, theme_name, res)

        # Collect SFX
        for action in scene_ir["actions"]:
            beat = next((b for b in scene.get("beats", []) if b["id"] == action.get("beat_id")), None)
            if beat and beat.get("sfx"):
                local_sfx.append((i, action["start_frame"], beat["sfx"]))

        # Create render task
        segment_path = job_dir / f"scene_{i:03d}.mkv"
        cache_payload = {
            'scene_json': scene,
            'theme': spec.get('theme', {}),
                'resolved_theme': theme_name,
                'density': density_name,
            'timeline_ir': scene_ir,
            'width': w,
            'height': h,
            'fps': fps,
                'preset': preset,
                'crf': crf,
                'scene_image_sha256': (hashlib.sha256(image_path.read_bytes()).hexdigest()
                                       if image_path else None),
                'render3d_fingerprint': (_render3d_fingerprint(render3d_plan)
                                         if render3d_plan else None),
                'render3d_samples': render3d_plan["samples"] if render3d_plan else None,
                'engine_version': '2.1.0',
                'renderer_fingerprint': _renderer_fingerprint(),
        }
        scene_cache = Path("data/cache/scenes") / f"{hashlib.sha256(json.dumps(cache_payload, sort_keys=True, separators=(',', ':')).encode()).hexdigest()}.mkv"
        scene_cache.parent.mkdir(parents=True, exist_ok=True)

        force = bool(force_scene_ids and scene["id"] in force_scene_ids)

        task = SceneRenderTask(
            scene_index=i,
            scene_id=scene["id"],
            image_path=str(image_path),
            actions=scene_ir["actions"],
            total_frames=total_frames,
            fps=fps,
            width=w,
            height=h,
            segment_path=str(segment_path),
            cache_path=str(scene_cache),
            preset=preset,
            crf=crf,
            theme_name=theme_name,
            design_tokens={},
            no_cache=config.no_cache,
                force=force,
                theme_overrides=(spec.get("theme", {}).get("overrides", {})
                                 if isinstance(spec.get("theme"), dict) else {}),
            math_step_count=(len(scene.get("content", {}).get("steps", []))
                             if scene.get("template") == "equation_steps" else 0),
            render3d=render3d_plan,
            code_layout=code_layout,
        )

        # Log events
        event_bbox = [0.07, 0.375, 0.93, 0.795] if h > w else [0.055, 0.32, 0.945, 0.89]
        for action in scene_ir["actions"]:
            with events_path.open("a", encoding="utf-8") as ef:
                ef.write(json.dumps({
                    "scene_id": scene["id"],
                    "action_id": action["id"],
                    "target": action.get("target"),
                    "cue": action.get("cue"),
                    "animation": action.get("animation"),
                    "args": action.get("args", {}),
                    "easing": "linear",
                    "frame": action["start_frame"],
                    "local_frame": action["start_frame"],
                    "duration_frames": action["duration_frames"],
                    "bbox": event_bbox
                }) + "\n")

        pending_renders.append(task)
        video_parts.append(segment_path)
        audio_parts.append((str(audio_path), lead_frames, total_frames))

        if scene.get("chapter") and (not chapters or chapters[-1][1] != scene["chapter"]):
            chapters.append((i, scene["chapter"]))

        # Captions
        words = tts["words"]
        if scene.get("captions", True):
            local_cues = group_word_cues(words, lead_frames / fps, (lead_frames + narration_frames) / fps)
            for st, en, caption_text in local_cues:
                cues.append((i, st, en, caption_text))

        # Keep separate stems only when explicitly requested for diagnostics.
        clip_out = out_dir / "audio_clips" / f"{scene['id']}.wav"
        if config.keep_intermediates:
            clip_out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(audio_path, clip_out)

        # WPM check
        word_count = len(clean_narration(scene["narration"]).split())
        wpm = word_count / max(0.001, tts["duration"]) * 60
        # Kokoro v1 reads fast (~170-250 WPM at speed 0.95); the gate only
        # catches degenerate audio (silence, truncation, wrong text).
        kokoro_lo, kokoro_hi = (110, 280)
        if tts["backend"] == "kokoro-onnx" and not kokoro_lo <= wpm <= kokoro_hi:
            raise RuntimeError(f"E501: scene {scene['id']} narration speed is {wpm:.1f} WPM; expected {kokoro_lo}–{kokoro_hi}")
        if tts["backend"] != "kokoro-onnx" and not 120 <= wpm <= 155:
            render_warnings.append({
                "code": "W501",
                "scene_id": scene["id"],
                "message": f"fallback TTS timing estimates {wpm:.1f} WPM; verify with the final Kokoro voice"
            })

        scene_reports.append({
            "scene_id": scene["id"],
            "template": scene.get("template"),
            "voice_id": voice_id,
            "frames": total_frames,
            "actual_frames": None,
            "audio_duration": tts["duration"],
            "words_per_minute": round(wpm, 1),
            "tts_backend": tts["backend"],
            "alignment_backend": tts.get("alignment_backend", "proportional-estimate"),
            "alignment_score": tts["alignment_score"],
            "tts_model_sha256": tts.get("model_sha256"),
            "cache_key": cache_key,
            "cached": False,
            "audio_cache_key": tts.get("cache_key"),
            "audio_clip_path": str(clip_out) if config.keep_intermediates else None,
            "word_alignment": tts.get("words", []),
            "render3d_assets": (render3d_plan and [
                {k: a[k] for k in ("ref", "source", "name", "license", "author", "source_url")}
                for a in render3d_plan.get("assets", [])]) or None,
            "viz3d_template": render3d_plan.get("template") if render3d_plan and render3d_plan.get("kind") == "viz3d" else None,
            "segment_path": str(segment_path),
            "scene_cache_path": str(scene_cache),
        })

    # Render scenes in parallel
    if pending_renders:
        cpu = max(1, (os.cpu_count() or 2) - 1)
        try:
            page = os.sysconf("SC_PAGE_SIZE")
            pages = os.sysconf("SC_PHYS_PAGES")
            ram_gb = (page * pages) / (1024 ** 3)
        except (ValueError, OSError, AttributeError):
            ram_gb = 4

        configured = int(render_cfg.get("workers", 0) or 0)
        max_workers = max(1, min(
            configured if configured > 0 else cpu,
            max(1, int(ram_gb // (4 if max(w, h) >= 3840 else 2)))
        ))
        max_workers = min(max_workers, config.workers) if config.workers > 0 else max_workers

        retries = int(render_cfg.get("max_retries", config.max_retries))
        timeout = int(render_cfg.get("scene_timeout_seconds", config.scene_timeout_seconds))

        if max_workers > 1:
            with ProcessPoolExecutor(max_workers=max_workers, mp_context=multiprocessing.get_context("spawn")) as pool:
                futures = {pool.submit(_render_scene_worker, task): task for task in pending_renders}
                for future in as_completed(futures):
                    task = futures[future]
                    attempts = 0
                    while True:
                        try:
                            result = future.result(timeout=timeout)
                            break
                        except Exception:
                            attempts += 1
                            if attempts > retries:
                                raise
                            future = pool.submit(_render_scene_worker, task)

                    # Update scene report
                    for report in scene_reports:
                        if report["scene_id"] == task.scene_id:
                            report["actual_frames"] = result.actual_frames
                            report["cached"] = result.cached
                            report["render_time_seconds"] = result.render_time_seconds
                            break
        else:
            for task in pending_renders:
                attempts = 0
                while True:
                    try:
                        result = _render_scene_worker(task)
                        break
                    except Exception:
                        attempts += 1
                        if attempts > retries:
                            raise

                for report in scene_reports:
                    if report["scene_id"] == task.scene_id:
                        report["actual_frames"] = result.actual_frames
                        report["cached"] = result.cached
                        report["render_time_seconds"] = result.render_time_seconds
                        break

    # Verify frame counts
    for scene_report in scene_reports:
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
             "-show_entries", "stream=nb_read_frames", "-of", "default=nw=1:nk=1",
             scene_report["segment_path"]],
            capture_output=True, text=True, check=True
        )
        scene_report["actual_frames"] = int(probe.stdout.strip())
        if scene_report["actual_frames"] != scene_report["frames"]:
            raise RuntimeError(f"Q01 frame mismatch in {scene_report['scene_id']}: {scene_report['actual_frames']} != {scene_report['frames']}")

    # Compile final timeline
    timeline = compile_timeline(spec, fps, res, [x["audio_duration"] for x in scene_reports])
    if timeline.get("errors"):
        raise RuntimeError(json.dumps(timeline["errors"], indent=2))

    frame_cursor = timeline["total_frames"]

    # Update scene reports with timeline info
    for idx, scene_report in enumerate(scene_reports):
        scene_report["start_frame"] = timeline["start_frames"][idx]
        cached_path = Path(scene_report["scene_cache_path"])
        scene_report["intermediate_path"] = str(cached_path) if cached_path.exists() else ""
        scene_report.pop("segment_path", None)
        scene_report.pop("scene_cache_path", None)

    # Adjust events and captions to final timeline
    adjusted = []
    if events_path.exists():
        for line in events_path.read_text(encoding="utf-8").splitlines():
            event = json.loads(line)
            idx = next(j for j, sc in enumerate(spec["scenes"]) if sc["id"] == event["scene_id"])
            event["frame"] = timeline["start_frames"][idx] + event["local_frame"]
            adjusted.append(json.dumps(event))
        events_path.write_text("\n".join(adjusted) + ("\n" if adjusted else ""), encoding="utf-8")

    cues = [((timeline["start_frames"][i] / fps) + a, (timeline["start_frames"][i] / fps) + b, t) for i, a, b, t in cues]
    chapters = [(timeline["start_frames"][i] / fps, name) for i, name in chapters]

    # Mix audio
    narration_stem = _mix_scene_audio(audio_parts, timeline["overlap_frames"], fps, frame_cursor)
    sfx_events = [(timeline["start_frames"][i] + frame, asset_id) for i, frame, asset_id in local_sfx]
    mixed, mix_info = mix_optional_stems(narration_stem, spec, sfx_events, fps)

    total_samples = len(mixed)
    peak = float(np.max(np.abs(mixed))) if mixed.size else 0

    # Write audio files
    narration_path = job_dir / "narration.wav"
    mixed_path = job_dir / "mix.wav"
    sf.write(narration_path, narration_stem, SR, subtype="PCM_24")
    sf.write(mixed_path, mixed, SR, subtype="PCM_24")
    if config.keep_intermediates:
        shutil.copy2(narration_path, out_dir / "narration.wav")
        shutil.copy2(mixed_path, out_dir / "mix.wav")

    # Assemble video
    video_only = job_dir / "video_only.mkv"
    _assemble_video(video_parts, timeline, spec, video_only, preset, crf)

    # Generate the poster before muxing so it can be the opening shot. A still
    # matching the saved thumbnail makes the first video frame usable for
    # platform thumbnail selection and keeps the actual lesson intact after it.
    slug = spec["meta"]["slug"]
    srt_path = out_dir / f"{slug}.srt"
    vtt_path = out_dir / f"{slug}.vtt"
    thumb = out_dir / "thumbnail.png"
    from engine.render.visual import render_thumbnail
    video_title = str(spec.get("meta", {}).get("title", slug)).strip()
    artwork = str(spec.get("thumbnail", {}).get("image") or "").strip()
    if artwork and Path(artwork).is_file():
        # A prepared cover image is used as the poster and the platform
        # thumbnail, so the first frame of the video is the supplied design.
        _write_poster_artwork(Path(artwork), thumb, (w, h))
    else:
        render_thumbnail(spec.get("thumbnail", {}), spec.get("theme", {}), thumb,
                         video_title or slug, (w, h))
    poster_frames = max(1, frames_round(1.0, fps))
    poster_duration = poster_frames / fps
    poster_samples = round(poster_duration * SR)

    # Give the poster its own second in the video. Keep captions, chapters,
    # event frames, and scene sample positions aligned to the new start time.
    cues = [(a + poster_duration, b + poster_duration, text) for a, b, text in cues]
    chapters = [(t + poster_duration, name) for t, name in chapters]
    final_frames = frame_cursor + poster_frames
    for scene_report in scene_reports:
        if scene_report.get("start_frame") is not None:
            scene_report["start_frame"] += poster_frames
    if events_path.exists():
        shifted_events = []
        for line in events_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            event = json.loads(line)
            if event.get("frame") is not None:
                event["frame"] += poster_frames
            shifted_events.append(json.dumps(event))
        events_path.write_text("\n".join(shifted_events) + ("\n" if shifted_events else ""), encoding="utf-8")
    for key in ("start_frames",):
        if key in timeline:
            timeline[key] = [frame + poster_frames for frame in timeline[key]]
    timeline["total_frames"] = int(timeline.get("total_frames", frame_cursor)) + poster_frames
    timeline["poster_frames"] = poster_frames
    timeline["poster_duration_seconds"] = poster_duration
    timeline["rendered_total_frames"] = final_frames
    timeline["rendered_duration_seconds"] = final_frames / fps

    write_subtitles(cues, srt_path, vtt_path)

    title_stem = video_title.replace(":", " - ")
    title_stem = re.sub(r'[\x00-\x1f<>"/\\|?*]+', " ", title_stem)
    title_stem = re.sub(r"\s+", " ", title_stem).strip(" .") or slug
    mp4 = out_dir / f"{title_stem}.mp4"
    mux_cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-loop", "1", "-framerate", str(fps), "-t", f"{poster_duration:.6f}", "-i", str(thumb),
        "-i", str(video_only), "-i", str(mixed_path),
    ]
    filter_parts = [
        f"[0:v]scale={w}:{h}:flags=lanczos,setsar=1,fps={fps},format=yuv420p[poster]",
        f"[1:v]fps={fps},setpts=PTS-STARTPTS,setsar=1,format=yuv420p[lesson]",
        "[poster][lesson]concat=n=2:v=1:a=0[joined]",
    ]
    if config.burn_captions or spec.get("output", {}).get("burn_captions", False):
        subtitle_path = str(srt_path.resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
        if h > w:
            # libass scales its 288px reference canvas to the portrait video;
            # using landscape pixel sizes pushed captions off-screen and made
            # them enormous. These style values map to about 80px at 1080x1920.
            caption_size, caption_margin = 12, 36
        else:
            # Landscape captions are scaled against the frame height, so the
            # same reference size keeps them near forty pixels tall at 1080p.
            # A larger size overlaps the code panel.
            caption_size, caption_margin = 9, 10
        filter_parts.append(
            f"[joined]subtitles=filename='{subtitle_path}':force_style='FontName=DejaVu Sans,FontSize={caption_size},Outline=1,Shadow=0,MarginV={caption_margin},Alignment=2'[v]"
        )
    else:
        filter_parts.append("[joined]null[v]")
    filter_parts.append(
        f"[2:a]adelay={round(poster_duration * 1000)}:all=1,loudnorm=I={audio_cfg.get('loudnorm_target', -13)}:TP={audio_cfg.get('loudnorm_tp', -1.5)}:LRA={audio_cfg.get('loudnorm_lra', 11)}[a]"
    )
    # Meta's publishing pipeline accepts H.264 level 4.0 and below. Letting
    # x264 pick the level produced level 5.0 files that Instagram rejected
    # with a processing error, so the level is pinned for normal deliveries.
    level_flags = ["-level", "4.0"] if w * h <= 1920 * 1080 else []
    mux_cmd += [
        "-filter_complex", ";".join(filter_parts), "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
        "-profile:v", "high", *level_flags,
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", "-fps_mode", "cfr",
        "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-ac", "2",
        "-metadata", f"title={video_title}",
        "-movflags", "+faststart", "-shortest", str(mp4),
    ]
    _run_cmd(mux_cmd)
    _correct_loudness(mp4, audio_cfg)

    jpg = out_dir / "thumbnail.jpg"
    _run_cmd(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(thumb), "-q:v", "3", str(jpg)])

    # Chapters
    (out_dir / "chapters.txt").write_text("\n".join(f"{int(t // 60):02d}:{int(t % 60):02d} {name}" for t, name in chapters), encoding="utf-8")

    (out_dir / "timeline.json").write_text(json.dumps(timeline, indent=2), encoding="utf-8")

    if config.keep_intermediates:
        shutil.copy2(narration_path, out_dir / "narration.wav")
        shutil.copy2(mixed_path, out_dir / "mix.wav")

    # Manim version check
    try:
        import manim as _manim
        manim_version = getattr(_manim, "__version__", "installed")
    except Exception:
        manim_version = None

    # Build report
    report = {
        "status": "rendered",
        "quality": config.quality.value,
        "video": str(mp4),
        "title_filename_stem": title_stem,
        "poster_duration_seconds": poster_duration,
        "frames": final_frames,
        "fps": fps,
        "duration_seconds": final_frames / fps,
        "resolution": res,
        "ir_sha256": timeline["ir_sha256"],
        "assets_used": sorted(set(collect_asset_ids(spec))),
        "warnings": render_warnings,
        "audio": {
            "narration_path": str(out_dir / "narration.wav") if config.keep_intermediates else "embedded in video",
            "mix_path": str(out_dir / "mix.wav") if config.keep_intermediates else "embedded in video",
            "sample_rate": SR,
            "samples": total_samples + poster_samples,
            "peak": peak,
            "mix_details": mix_info
        },
        "scenes": scene_reports,
        "engine_version": "2.1.0",
        "python_version": __import__("platform").python_version(),
        "ffmpeg_version": subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.splitlines()[0],
        "manim_version": manim_version,
        "theme": theme_name,
        "density": density_name,
    }

    if events_path.exists():
        shutil.copy2(events_path, out_dir / "events.jsonl")

    report["qa"] = run_qa(
        mp4, srt_path, thumb, expected_frames=final_frames, fps=fps,
        events_path=events_path, scene_reports=scene_reports, chapters=chapters,
        spec_path=spec_path,
    )

    report["status"] = (
        "done"
        if all(check.get("status") == "skipped" or check.get("passed") is True
               for check in report["qa"].values())
        else "failed_qa"
    )

    (out_dir / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    if not config.keep_intermediates:
        shutil.rmtree(job_dir, ignore_errors=True)

    if report["status"] != "done":
        raise RuntimeError(f"QA failed: {report['qa']}")

    return mp4


__all__ = [
    "QualityPreset", "RenderConfig", "SceneRenderTask", "SceneRenderResult",
    "QUALITY_PRESETS", "RESOLUTIONS", "FPS_OPTIONS",
    "render_video", "_render_scene_worker", "_build_scene_image",
]
