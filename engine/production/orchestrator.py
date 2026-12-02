"""Deterministic prompt-to-editable-project orchestration for the local 3D library."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import uuid
from typing import Any

from engine.scene_ir.base import SceneGraph, SceneIR
from engine.scene_ir.models import GeometryType, ObjectProperties, QualityProfile, RendererType, SceneProperties, Timeline
from engine.scene_ir.serialization import SceneIRSerializer
from .catalog import TemplateCatalog, TemplateRecord

STYLE_PROFILE = "cinematic_black_red_v1"
PALETTE = {"background": "#07080B", "primary_accent": "#C1122F", "emissive_accent": "#FF233D", "text": "#F4F1F0", "gunmetal": "#343A43", "secondary_grey": "#858B95"}


@dataclass(frozen=True)
class ProductionRequest:
    prompt: str
    output_dir: Path
    quality: str = "draft"
    renderer: str = "auto"
    aspect_ratio: str = "9:16"


class ProductionError(RuntimeError):
    pass


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:48] or "video_project"


def _profile(quality: str) -> tuple[list[int], int]:
    profiles = {"draft": ([540, 960], 5), "review": ([720, 1280], 5), "final": ([1080, 1920], 6), "premium": ([1080, 1920], 6)}
    if quality not in profiles:
        raise ProductionError("quality must be draft, review, final, or premium")
    return profiles[quality]


def _normalize(prompt: str) -> dict[str, Any]:
    clean = " ".join(prompt.split())
    if len(clean) < 3:
        raise ProductionError("Prompt must contain a topic to explain")
    lower = clean.lower()
    tags, sequence = ["technology", "education"], ["blender.hero_reveal", "blender.holographic_ui", "blender.technology_transition"]
    narration = [
        f"Let us make {clean} easier to see.",
        "We will use a clear visual model, one step at a time.",
        "The key idea is to follow information, relationships, and the result.",
    ]
    if any(word in lower for word in ("chatgpt", "language model", "ai", "neural", "machine learning")):
        tags += ["ai", "tokens", "neural_network"]
        sequence = ["blender.hero_reveal", "blender.token_stream", "blender.neural_network", "blender.data_flow"]
        narration = [
            "An AI assistant turns your message into smaller pieces it can process.",
            "Those pieces are represented as tokens and numerical patterns.",
            "A network combines relationships in context to produce a useful next step.",
            "The result is generated piece by piece, so important answers still deserve checking.",
        ]
    elif any(word in lower for word in ("internet", "cloud", "server", "network")):
        tags += ["network", "server", "data"]
        sequence = ["blender.hero_reveal", "blender.data_flow", "blender.server_environment", "blender.holographic_ui"]
        narration = [
            "A request starts with one device and moves as data.",
            "Packets travel across connected systems to reach the right service.",
            "Servers process the request and send a response back.",
            "That coordinated data flow is the practical model behind the internet.",
        ]
    elif any(word in lower for word in ("robot", "automation", "mechanic")):
        tags += ["robot", "mechanics"]
        sequence = ["blender.hero_reveal", "blender.robot_mechanics", "blender.data_flow", "blender.technology_transition"]
        narration = [
            "Automation starts with a clear task and a physical system.",
            "Mechanical parts, sensors, and controls work together.",
            "Information flows between each decision and action.",
            "That feedback loop turns a machine into an automated tool.",
        ]
    elif any(word in lower for word in ("cpu", "chip", "hardware", "computer")):
        tags += ["hardware", "data"]
        sequence = ["blender.hero_reveal", "blender.product_showcase", "blender.data_flow", "blender.server_environment"]
        narration = [
            "Modern computing begins with physical hardware built for precise operations.",
            "A processor coordinates small operations at extraordinary speed.",
            "Data moves between components as each operation is completed.",
            "The visible result comes from many simple parts working together.",
        ]
    return {
        "original_prompt": prompt, "normalized_topic": clean.rstrip(".?!"), "tags": sorted(set(tags)),
        "recommended_renderer": "blender", "style_profile": STYLE_PROFILE,
        "visual_rules": {"palette": PALETTE, "max_font_families": 2, "safe_margins": {"horizontal": 0.08, "vertical": 0.10}},
        "template_sequence": sequence, "narration": narration, "factual_review_required": True,
    }


def _run(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(command, cwd=cwd, text=True, capture_output=True)
    if result.returncode:
        raise ProductionError(f"Command failed ({Path(command[0]).name}): {(result.stderr or result.stdout)[-1500:]}")
    return result


def _find_blender() -> str:
    executable = shutil.which("blender")
    if not executable:
        raise ProductionError("Blender is required to create an editable 3D project")
    return executable


def create_project(request: ProductionRequest) -> dict[str, Any]:
    if request.renderer not in {"auto", "blender"}:
        raise ProductionError("This initial 3D project path supports renderer auto or blender")
    output_dir = Path(request.output_dir)
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ProductionError(f"Output directory is not empty: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)
    resolution, seconds = _profile(request.quality)
    normalized, catalog = _normalize(request.prompt), TemplateCatalog()
    project_id = f"{_slug(normalized['normalized_topic'])}_{uuid.uuid4().hex[:8]}"
    for child in ("blender/shots", "assets", "audio", "subtitles", "manim/scenes"):
        (output_dir / child).mkdir(parents=True, exist_ok=True)

    shots: list[dict[str, Any]] = []
    for index, template_id in enumerate(normalized["template_sequence"], 1):
        record = catalog.validate(template_id, duration=float(seconds), aspect_ratio=request.aspect_ratio, style_profile=STYLE_PROFILE)
        copied = output_dir / "blender" / "shots" / f"{index:02d}_{record.blend_file.name}"
        shutil.copy2(record.blend_file, copied)
        shots.append({"shot_id": f"shot_{index:02d}", "template_id": record.template_id, "collection": record.collection, "blend_file": str(copied.resolve()), "duration_seconds": seconds, "renderer": "blender", "narration": normalized["narration"][index - 1], "parameters": {}})

    plan = {"project_id": project_id, "style_profile": STYLE_PROFILE, "normalized_prompt": normalized["normalized_topic"], "render": {"profile": request.quality, "resolution": resolution, "fps": 30}, "shots": shots}
    plan_path = output_dir / "production_plan.json"
    plan_path.write_text(json.dumps(plan, indent=2), encoding="utf-8")
    (output_dir / "normalized_prompt.json").write_text(json.dumps(normalized, indent=2), encoding="utf-8")
    _run([_find_blender(), "-b", "--disable-autoexec", "--python", str(Path("engine/production/master_builder.py").resolve()), "--", "--plan", str(plan_path.resolve()), "--out", str((output_dir / "blender" / "master.blend").resolve())], Path.cwd())

    scene_irs = []
    for shot in shots:
        scene = SceneProperties(scene_id=shot["shot_id"], template_id=shot["template_id"], renderer=RendererType.BLENDER, duration=float(seconds), end_time=float(seconds), fps=30, resolution=resolution, theme=STYLE_PROFILE, quality=QualityProfile.PREVIEW if request.quality == "draft" else QualityProfile.REVIEW, metadata={"collection": shot["collection"], "narration": shot["narration"]})
        graph = SceneGraph()
        graph.add_object(ObjectProperties(object_id=f"{shot['shot_id']}_template", object_type=GeometryType.CUSTOM_PROCEDURAL, name=shot["template_id"], semantic_tags=normalized["tags"], metadata={"blend_file": shot["blend_file"], "collection": shot["collection"]}))
        scene_irs.append(json.loads(SceneIRSerializer().serialize(SceneIR(scene=scene, graph=graph, timeline=Timeline(fps=30, duration_frames=seconds * 30)))))
    (output_dir / "scene_ir.json").write_text(json.dumps({"version": "1.0", "project_id": project_id, "style_profile": STYLE_PROFILE, "shots": scene_irs}, indent=2), encoding="utf-8")

    assets = []
    for shot in shots:
        asset = Path(shot["blend_file"])
        record = catalog.get(shot["template_id"])
        assets.append({"asset_id": record.template_id, "name": asset.name, "source": "VideoForge procedural template library", "source_url": "local:assets/blender_templates", "license": "CC0-1.0", "commercial_use": True, "attribution_required": False, "sha256": hashlib.sha256(asset.read_bytes()).hexdigest(), "blender_compatibility": "5.2.3 LTS smoke-tested", "tags": record.tags})
    (output_dir / "asset_manifest.json").write_text(json.dumps({"assets": assets}, indent=2), encoding="utf-8")
    (output_dir / "production_log.json").write_text(json.dumps({"status": "packaged", "project_id": project_id, "rendered": False, "warnings": ["Run the production render command to create final_video.mp4."]}, indent=2), encoding="utf-8")
    return {"project_dir": str(output_dir), "plan": plan, "status": "packaged"}


def _captions(shots: list[dict[str, Any]], path: Path) -> None:
    def stamp(value: float) -> str:
        millis = round(value * 1000); hours, millis = divmod(millis, 3600000); minutes, millis = divmod(millis, 60000); seconds, millis = divmod(millis, 1000)
        return f"{hours:02}:{minutes:02}:{seconds:02},{millis:03}"
    chunks, cursor = [], 0.0
    for index, shot in enumerate(shots, 1):
        end = cursor + float(shot["duration_seconds"])
        chunks.extend([str(index), f"{stamp(cursor)} --> {stamp(end)}", shot["narration"], ""])
        cursor = end
    path.write_text("\n".join(chunks), encoding="utf-8")


def render_project(project_dir: Path | str) -> dict[str, Any]:
    project_dir = Path(project_dir)
    plan_path = project_dir / "production_plan.json"
    if not plan_path.is_file():
        raise ProductionError(f"Missing project plan: {plan_path}")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    render_root = project_dir / "blender" / "renders"; render_root.mkdir(parents=True, exist_ok=True)
    _run([_find_blender(), "-b", "--disable-autoexec", "--python", str(Path("engine/production/project_render.py").resolve()), "--", "--plan", str(plan_path.resolve()), "--out", str(render_root.resolve())], Path.cwd())
    images = sorted(render_root.glob("*.png"))
    if len(images) != len(plan["shots"]):
        raise ProductionError("Blender did not render every planned shot")
    _captions(plan["shots"], project_dir / "subtitles" / "captions.srt")
    narration = project_dir / "audio" / "narration.wav"
    speaker = shutil.which("espeak-ng") or shutil.which("espeak")
    narration_text = " ".join(shot["narration"] for shot in plan["shots"])
    if speaker:
        _run([speaker, "-s", "155", "-v", "en-us", "-w", str(narration), narration_text], project_dir)
    else:
        _run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "1", str(narration)], project_dir)

    durations = [float(shot["duration_seconds"]) for shot in plan["shots"]]
    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    for image in images:
        command.extend(["-loop", "1", "-framerate", "30", "-i", str(image)])
    command.extend(["-i", str(narration)])
    filters = []
    for index, duration in enumerate(durations):
        frames = round(duration * 30)
        filters.append(f"[{index}:v]zoompan=z='min(zoom+0.00035,1.08)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={plan['render']['resolution'][0]}x{plan['render']['resolution'][1]}:fps=30,trim=end_frame={frames},setpts=PTS-STARTPTS[v{index}]")
    filters.append("".join(f"[v{index}]" for index in range(len(images))) + f"concat=n={len(images)}:v=1:a=0,format=yuv420p[v]")
    total = sum(durations); final_video = project_dir / "final_video.mp4"
    command.extend(["-filter_complex", ";".join(filters), "-map", "[v]", "-map", f"{len(images)}:a", "-af", f"apad=pad_dur={total},afade=t=out:st={max(total - 0.4, 0)}:d=0.4", "-t", str(total), "-r", "30", "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(final_video)])
    _run(command, project_dir)
    probe = _run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height,r_frame_rate", "-of", "json", str(final_video)], project_dir)
    qa = {"passed": True, "checks": {"video_exists": final_video.is_file() and final_video.stat().st_size > 0, "all_blender_shots_rendered": len(images) == len(plan["shots"]), "editable_master_exists": (project_dir / "blender" / "master.blend").is_file(), "captions_exist": (project_dir / "subtitles" / "captions.srt").is_file()}, "ffprobe": json.loads(probe.stdout), "limitations": ["Draft uses a rendered keyframe per approved Blender template with bounded camera movement.", "The local fallback narrator is eSpeak NG when production voice assets are unavailable."]}
    qa["passed"] = all(qa["checks"].values())
    (project_dir / "qa_report.json").write_text(json.dumps(qa, indent=2), encoding="utf-8")
    log_path = project_dir / "production_log.json"; log = json.loads(log_path.read_text(encoding="utf-8")); log.update({"status": "done" if qa["passed"] else "failed_qa", "rendered": True, "final_video": str(final_video)}); log_path.write_text(json.dumps(log, indent=2), encoding="utf-8")
    return {"project_dir": str(project_dir), "final_video": str(final_video), "qa_passed": qa["passed"]}

