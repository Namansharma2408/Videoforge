from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.console import Console

from . import workflow
from .recipes import all_recipes, execution_plan, get_recipe
from .skills import load_skills

app = typer.Typer(help="Plan, preview, render and review long-form documentaries", no_args_is_help=True)
console = Console()


@app.command()
def skills(stage: str = typer.Argument(..., help="research, screenplay, storyboard, narration, timeline, render, sound, or qc")):
    """Load the progressive native production guidance for one pipeline stage."""
    try:
        context = load_skills(stage)
    except (ValueError, OSError) as exc:
        console.print(f"[red]Skill loading failed:[/red] {exc}")
        raise typer.Exit(10)
    console.print_json(json.dumps({"stage": stage, "loaded": [item["id"] for item in context], "context": context}, indent=2))


@app.command()
def recipes(recipe_id: str | None = typer.Argument(None), engine: str | None = typer.Option(None, "--engine")):
    """List the native shot library or inspect one renderer execution plan."""
    if recipe_id is None:
        console.print_json(json.dumps([{"id": r.id, "story_function": r.story_function, "engines": r.engines}
                                       for r in all_recipes()], indent=2))
        return
    try:
        recipe = get_recipe(recipe_id)
        result = execution_plan(recipe_id, engine) if engine else recipe.model_dump()
    except (KeyError, ValueError) as exc:
        console.print(f"[red]Recipe lookup failed:[/red] {exc}")
        raise typer.Exit(10)
    console.print_json(json.dumps(result, indent=2))


@app.command()
def plan(spec: Path, out: Path | None = typer.Option(None, "--out")):
    """Validate the documentary brief and write research, screenplay and storyboard artifacts."""
    try:
        result = workflow.plan(spec, out)
    except Exception as exc:
        console.print(f"[red]Planning failed:[/red] {exc}")
        raise typer.Exit(10)
    console.print_json(json.dumps(result, indent=2))
    if not result["valid"]:
        raise typer.Exit(10)


@app.command()
def preview(spec: Path, out: Path | None = typer.Option(None, "--out"),
            provider: str | None = typer.Option(None, "--tts-provider"),
            width: int = typer.Option(1280, min=640, max=1920), height: int = typer.Option(720, min=360, max=1080),
            fps: int = typer.Option(15, min=15, max=30), force: bool = typer.Option(False, "--force")):
    """Render an editorial preview; default output is 720p15 and 1–2 minutes or less."""
    try:
        result = workflow.render(spec, out, provider=provider, width=width, height=height, fps=fps, force=force, final=False)
    except Exception as exc:
        console.print(f"[red]Preview failed:[/red] {exc}")
        raise typer.Exit(50)
    console.print_json(json.dumps(result, indent=2))


@app.command()
def approve(spec: Path, note: str = typer.Option(..., "--note", help="Short human review note"),
            out: Path | None = typer.Option(None, "--out")):
    """Record an explicit human approval of the current preview."""
    spec_model = workflow.load_spec(spec)
    root = out or (workflow.ROOT / "data/output/documentary" / spec_model.id)
    preview_video = root / "preview" / f"{spec_model.id}_preview.mp4"
    if not preview_video.is_file():
        console.print("[red]Cannot approve: preview video is missing.[/red]")
        raise typer.Exit(10)
    from .artifacts import atomic_json, digest_file
    atomic_json(root / "preview_approval.json", {"status": "approved", "spec_hash": digest_file(spec),
        "preview_sha256": digest_file(preview_video), "note": note, "approved_by": "local_cli_user"})
    console.print(f"[green]Approval recorded for {preview_video}[/green]")


@app.command()
def render(spec: Path, out: Path | None = typer.Option(None, "--out"), quality: str = typer.Option("master", help="review or master"),
           provider: str | None = typer.Option(None, "--tts-provider"), force: bool = typer.Option(False, "--force")):
    """Render only after explicit preview approval; master means 4K30."""
    spec_model = workflow.load_spec(spec)
    root = out or (workflow.ROOT / "data/output/documentary" / spec_model.id)
    approval_path = root / "preview_approval.json"
    try:
        approval = json.loads(approval_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        console.print("[red]Final render blocked: run `documentary approve` after reviewing the preview.[/red]")
        raise typer.Exit(20)
    if approval.get("status") != "approved" or approval.get("spec_hash") != workflow.digest_file(spec):
        console.print("[red]Final render blocked: approval does not match this spec revision.[/red]")
        raise typer.Exit(20)
    preview_video = root / "preview" / f"{spec_model.id}_preview.mp4"
    if not preview_video.is_file() or approval.get("preview_sha256") != workflow.digest_file(preview_video):
        console.print("[red]Final render blocked: the approved preview is missing or has changed; review and approve the current preview.[/red]")
        raise typer.Exit(20)
    if quality not in {"review", "master"}:
        console.print("[red]quality must be review or master[/red]")
        raise typer.Exit(10)
    width, height, fps = (1920, 1080, 30) if quality == "review" else (3840, 2160, 30)
    try:
        result = workflow.render(spec, out, provider=provider, width=width, height=height, fps=fps, force=force, final=True)
    except Exception as exc:
        console.print(f"[red]Documentary render failed:[/red] {exc}")
        raise typer.Exit(50)
    console.print_json(json.dumps(result, indent=2))


@app.command()
def qc(target: Path):
    """Print the latest QC report for a documentary output folder or report JSON."""
    report = target if target.is_file() else target / "preview" / "qc_report.json"
    if not report.exists() and target.is_dir():
        report = target / "final" / "qc_report.json"
    if not report.is_file():
        console.print(f"[red]QC report not found: {report}[/red]")
        raise typer.Exit(10)
    value = json.loads(report.read_text(encoding="utf-8"))
    console.print_json(json.dumps(value, indent=2))
    if value.get("status") == "failed":
        raise typer.Exit(30)


@app.command()
def resume(project: Path):
    """Inspect cached shots and stage artifacts available to resume."""
    console.print_json(json.dumps(workflow.resume(project), indent=2))


@app.command()
def rerender(spec: Path, shot_id: str = typer.Argument(...), out: Path | None = typer.Option(None, "--out"),
             width: int = typer.Option(1280), height: int = typer.Option(720), fps: int = typer.Option(15)):
    """Rerender one failed shot without rebuilding approved unrelated shots."""
    try:
        path = workflow.rerender_shot(spec, shot_id, out, width=width, height=height, fps=fps)
    except Exception as exc:
        console.print(f"[red]Shot rerender failed:[/red] {exc}")
        raise typer.Exit(50)
    console.print(f"[green]Rerendered {shot_id}:[/green] {path}")
