"""Command groups for the local library and component scene workflow."""

from __future__ import annotations

import errno
import json
import subprocess
import time
from pathlib import Path

import typer

from .registry import catalog, get, search
from .scene import ROOT, SceneSpec, compile_layers, render_scene

components_app = typer.Typer(help="Discover, validate, preview and benchmark reusable components.", no_args_is_help=True)
scene_app = typer.Typer(help="Validate and render reusable component compositions.", no_args_is_help=True)


def _json(value) -> None:
    typer.echo(json.dumps(value, ensure_ascii=False, indent=2))


@components_app.command("list")
def list_components(category: str | None = None, engine: str | None = None):
    _json([entry.model_dump(mode="json") for entry in search(category=category, engine=engine)])


@components_app.command("search")
def search_components(query: str, category: str | None = None, engine: str | None = None):
    _json([entry.model_dump(mode="json") for entry in search(query, category, engine)])


@components_app.command("inspect")
def inspect_component(component_id: str):
    _json(get(component_id).model_dump(mode="json"))


@components_app.command("validate")
def validate_components(component_id: str | None = typer.Argument(None), all_components: bool = typer.Option(False, "--all")):
    from engine.documentary.workflow import RENDERERS
    from engine.audio.sfx import SOUNDS
    from .registry import resolve
    from .blender_assets import BlenderAssetsRenderer

    renderers = RENDERERS | {"blender_assets": BlenderAssetsRenderer()}

    if not component_id and not all_components:
        raise typer.BadParameter("provide a component ID or --all")
    entries = [get(component_id)] if component_id else catalog()
    errors = []
    for entry in entries:
        for engine in entry.implementations:
            _, template, params = resolve(entry.id, engine, {})
            if engine in renderers:
                errors.extend(f"{entry.id}: {message}" for message in renderers[engine].validate(
                    {"id": entry.id, "template": template, "params": params, "target_seconds": 7}))
            elif engine == "audio":
                if template not in SOUNDS:
                    errors.append(f"{entry.id}: unknown audio template {template}")
            elif engine == "browser":
                from .browser.page import build_page
                build_page([{"id": "preview", "template": template, "params": params,
                             "start_frame": 0, "duration_frames": 48}], 640, 360, 12, 42, "#070e18")
            else:
                errors.append(f"{entry.id}: unsupported engine {engine}")
    _json({"validated": len(entries), "errors": errors})
    if errors:
        raise typer.Exit(1)


def _preview_spec(component_id: str, engine: str | None, seconds: float | None, width: int, height: int) -> SceneSpec:
    entry = get(component_id)
    selected = engine or next(iter(entry.implementations))
    default_duration = 7 if selected in ("manim", "html") else 3
    return SceneSpec(id="preview", width=width, height=height, fps=12,
                     duration=default_duration if seconds is None else seconds,
                     components=[{"id": "sample", "component": entry.id, "engine": selected}])


@components_app.command("preview")
def preview_component(component_id: str, engine: str | None = None, seconds: float | None = None,
                      out: Path | None = None, width: int = 960, height: int = 540):
    spec = _preview_spec(component_id, engine, seconds, width, height)
    out = out or ROOT / "data/output/components" / component_id
    typer.echo(str(render_scene(spec, out)))


@components_app.command("benchmark")
def benchmark_components(component_id: str | None = typer.Argument(None), all_components: bool = typer.Option(False, "--all"),
                         out: Path = ROOT / "data/output/component-benchmarks"):
    from engine.documentary.artifacts import atomic_json

    if not component_id and not all_components:
        raise typer.BadParameter("provide a component ID or --all")
    entries = [get(component_id)] if component_id else catalog()
    results = []
    for entry in entries:
        spec = _preview_spec(entry.id, None, None, 640, 360)
        dest = out / entry.id
        started = time.perf_counter()
        try:
            video = render_scene(spec, dest)
            report = json.loads((dest / "render.json").read_text())
            probe = subprocess.check_output(
                ["ffprobe", "-v", "error", "-select_streams", "v:0",
                 "-show_entries", "stream=nb_frames,avg_frame_rate,width,height",
                 "-of", "json", str(video)], text=True)
            stream = json.loads(probe)["streams"][0]
            if int(stream["nb_frames"]) != report["frames"]:
                raise ValueError("rendered frame count differs from the scene timeline")
            results.append({"id": entry.id, "wall_seconds": round(time.perf_counter() - started, 3),
                            "clip_seconds": report["duration_seconds"], "video_bytes": video.stat().st_size,
                            "video": stream, "lanes": report["lanes"]})
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            results.append({"id": entry.id, "error": str(error)[:800]})
        atomic_json(out / "benchmarks.json", results)
        typer.echo(f"{entry.id}: {'failed' if 'error' in results[-1] else 'verified'}")
    typer.echo(str(out / "benchmarks.json"))
    if any("error" in result for result in results):
        raise typer.Exit(1)


@scene_app.command("validate")
def scene_validate(spec: Path):
    loaded = SceneSpec.model_validate_json(spec.read_text(encoding="utf-8"))
    _json({"id": loaded.id, "frames": round(loaded.duration * loaded.fps), "layers": compile_layers(loaded)})


@scene_app.command("render")
def scene_render(spec: Path, out: Path | None = None):
    loaded = SceneSpec.model_validate_json(spec.read_text(encoding="utf-8"))
    typer.echo(str(render_scene(loaded, out or ROOT / "data/output/component-scenes" / loaded.id)))


def studio(host: str = "127.0.0.1", port: int = 8765):
    from .studio import serve

    try:
        serve(host=host, port=port)
    except OSError as exc:
        if exc.errno != errno.EADDRINUSE:
            raise
        url_host = f"[{host}]" if ":" in host else host
        typer.echo(f"Port {port} on {host} is already in use.", err=True)
        typer.echo(f"If Studio is already running, open http://{url_host}:{port}/.", err=True)
        typer.echo("To start another instance, pass --port with a free port number.", err=True)
        raise typer.Exit(1) from None
