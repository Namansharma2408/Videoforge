from __future__ import annotations
import hashlib, json, os, platform, shutil, subprocess, sys, uuid
from pathlib import Path
import typer
from rich.console import Console
from rich.table import Table
from engine.spec.catalog import TEMPLATES
from engine.spec.validate import validate_file
from engine.timeline.compiler import compile_timeline
from engine.render.pipeline import QualityPreset, RenderConfig, render_video
app=typer.Typer(help="VideoForge — local-first spec-driven video generation",no_args_is_help=True,pretty_exceptions_show_locals=False)
console=Console(); ROOT=Path.cwd()
from engine.documentary.cli import app as documentary_app
app.add_typer(documentary_app, name="documentary")
from engine.components.assets import assets_app
from engine.components.cli import components_app, scene_app, studio
app.add_typer(components_app, name="components")
app.add_typer(assets_app, name="assets")
app.add_typer(scene_app, name="scene")
app.command("studio")(studio)

def _json(value): console.print_json(json.dumps(value,indent=2))
def _mask_key(key: str): return f"{key[:8]}…{key[-4:]}" if len(key)>14 else "set"

def _record_asset_manifest(manifest: dict):
    try:
        os.environ.setdefault("DJANGO_SETTINGS_MODULE","videoforge.settings")
        import django; django.setup()
        from django.db import transaction
        from videoforge.models import AssetPack, Asset
        data=manifest["manifest"]
        with transaction.atomic():
            pack,_=AssetPack.objects.update_or_create(slug=data["pack"],defaults={
                "name":data["pack"].replace("_"," ").title(),"version":data["version"],
                "license_spdx":data["license_spdx"],"source_url":data.get("source_url","https://example.invalid"),
                "attribution_required":bool(data.get("attribution_required",False)),"attribution_text":data.get("attribution_text","")})
            for entry in data.get("entries",[]):
                Asset.objects.update_or_create(asset_id=entry["id"],defaults={
                    "pack":pack,"kind":entry["kind"],"file_path":entry["file"],"tags":entry.get("tags",[]),
                    "synonyms":entry.get("synonyms",[]),"alt":entry.get("alt",""),"viewbox":entry.get("viewbox") or "",
                    "colorable":bool(entry.get("colorable",False)),"width":entry.get("width"),"height":entry.get("height"),"sha256":entry["sha256"]})
    except Exception:
        # Manifest files remain the source of truth if Django has not been initialized.
        return

def _record_orm_job(job_id: str, spec_path: Path, report: dict, job_dir: Path):
    """Persist the operational report in the optional Django/SQLite ledger."""
    try:
        os.environ.setdefault("DJANGO_SETTINGS_MODULE","videoforge.settings")
        import django
        django.setup()
        from django.db import transaction
        from videoforge.models import VideoJob, JobEvent, Artifact, SceneRender, AudioClip
        raw=spec_path.read_bytes(); spec=json.loads(raw); resolution=spec.get("output",{}).get("resolution","1920x1080")
        if report.get("quality")=="preview": resolution="854x480"
        elif report.get("quality")=="draft": resolution="1280x720"
        elif report.get("quality")=="ultra": resolution="3840x2160"
        width,height=map(int,resolution.split("x")); job_uuid=uuid.UUID(job_id)
        with transaction.atomic():
            job,_=VideoJob.objects.get_or_create(id=job_uuid,defaults={
                "title":spec["meta"]["title"],"spec_sha256":hashlib.sha256(raw).hexdigest(),
                "spec_version":spec["spec_version"],"quality":report.get("quality","draft"),
                "width":width,"height":height,"fps":report.get("fps",30),"total_frames":report.get("frames"),
                "status":"done" if report.get("status")=="done" else "failed_qa",
                "engine_version":"1.0.0","job_dir":str(job_dir.resolve())})
            JobEvent.objects.create(job=job,stage="qa",level="info",message="Video render and QA completed",data={"status":report.get("status"),"checks":report.get("qa",{})})
            for position,scene in enumerate(report.get("scenes",[])):
                SceneRender.objects.get_or_create(job=job,scene_id=scene["scene_id"],defaults={
                    "position":position,"start_frame":scene.get("start_frame",0),"frames":scene.get("frames",0),
                    "cache_key":scene.get("cache_key","0"*64),"status":"cached" if scene.get("cached") else "done",
                    "attempt":1,"intermediate_path":scene.get("intermediate_path","")})
                clip_path=Path(scene.get("audio_clip_path",""))
                if scene.get("audio_cache_key") and clip_path.is_file():
                    source_scene=next((x for x in spec.get("scenes",[]) if x["id"]==scene["scene_id"]),{})
                    AudioClip.objects.get_or_create(cache_key=scene["audio_cache_key"],defaults={
                        "text":source_scene.get("narration",""),"voice":spec.get("voice",{}).get("voice_id","af_heart"),
                        "speed":spec.get("voice",{}).get("speed",.95),"tts_engine":scene.get("tts_backend","unknown"),
                        "wav_path":str(clip_path),"sample_rate":48000,"duration_samples":round(scene.get("audio_duration",0)*48000),
                        "alignment":scene.get("word_alignment",[]),"alignment_score":scene.get("alignment_score",0)})
            artifact_root=Path(report.get("video",".")).parent
            artifact_map={"mp4":report.get("video"),"srt":str(Path(report.get("video",".")).with_suffix(".srt")),
                          "vtt":str(Path(report.get("video",".")).with_suffix(".vtt")),"thumb":str(artifact_root/"thumbnail.png"),
                          "report":str(artifact_root/"report.json"),"narration":str(artifact_root/"narration.wav"),
                          "master":str(artifact_root/"mix.wav"),"chapters":str(artifact_root/"chapters.txt"),
                          "events":str(artifact_root/"events.jsonl")}
            for kind,path in artifact_map.items():
                file=Path(path)
                if file.is_file():
                    digest=hashlib.sha256(file.read_bytes()).hexdigest()
                    Artifact.objects.get_or_create(job=job,kind=kind,path=str(file.resolve()),defaults={"size_bytes":file.stat().st_size,"sha256":digest})
    except Exception as exc:
        # The JSON job folder remains the operational source if Django is not installed or migrated.
        (job_dir/"orm-ledger-warning.txt").write_text(str(exc),encoding="utf-8")
@app.callback()
def main(): """Create educational videos from strict JSON specifications."""
@app.command()
def init(download_models: bool=typer.Option(False,"--download-models",help="Download Kokoro and Whisper model weights for offline use.")):
    for p in ["data/models/kokoro","data/models/whisper","data/cache/audio","data/cache/align","data/cache/scenes","data/jobs","assets/manifests"]: Path(p).mkdir(parents=True,exist_ok=True)
    from engine.audio.models import refresh_models_lock
    lock=refresh_models_lock("data"); console.print(f"Model manifest: {lock}")
    os.environ.setdefault("DJANGO_SETTINGS_MODULE","videoforge.settings")
    try:
        from django.core.management import call_command
        call_command("makemigrations","videoforge",verbosity=0); call_command("migrate",verbosity=0)
        console.print("[green]SQLite database initialized.[/green]")
    except ImportError: console.print("[yellow]Django not installed; run ./setup_venv.sh then `python main.py init` again.[/yellow]")
    if download_models: console.print("[yellow]Model downloads are intentionally not automatic in this build. See docs/MODELS.md for exact local model setup.[/yellow]")
    console.print("[green]Folders initialized.[/green]")
@app.command()
def doctor(fix: bool=False, as_json: bool=typer.Option(False,"--json")):
    if fix:
        for folder in ["data/models/kokoro","data/models/whisper","data/cache/audio","data/cache/align","data/cache/scenes","data/jobs"]: Path(folder).mkdir(parents=True,exist_ok=True)
        from engine.audio.models import refresh_models_lock
        refresh_models_lock("data")
        try:
            os.environ.setdefault("DJANGO_SETTINGS_MODULE","videoforge.settings")
            from django.core.management import call_command
            call_command("makemigrations","videoforge",verbosity=0); call_command("migrate",verbosity=0)
        except ImportError: pass
    checks=[]
    checks.append(("Python 3.12",sys.version_info[:2]==(3,12),platform.python_version()))
    for exe in ["ffmpeg","ffprobe"]: checks.append((exe,shutil.which(exe) is not None,shutil.which(exe) or "not found"))
    if shutil.which("ffmpeg"):
        version=subprocess.run(["ffmpeg","-version"],capture_output=True,text=True).stdout.splitlines()[0]
        enc=subprocess.run(["ffmpeg","-hide_banner","-encoders"],capture_output=True,text=True).stdout
        filt=subprocess.run(["ffmpeg","-hide_banner","-filters"],capture_output=True,text=True).stdout
        checks.append(("FFmpeg 7.1", "version 7.1" in version, version))
        checks.append(("FFmpeg libx264", "libx264" in enc, "required H.264 encoder"))
        checks.append(("FFmpeg FFV1", "ffv1" in enc, "lossless intermediate encoder"))
        for name in ["xfade","loudnorm","sidechaincompress","subtitles"]: checks.append((f"FFmpeg {name}",name in filt,f"{name} filter"))
    for exe in ["latex","dvisvgm"]: checks.append((exe,shutil.which(exe) is not None,shutil.which(exe) or "optional until maths/Manim backend is enabled"))
    checks.append(("Blender (scene3d)",shutil.which("blender") is not None,shutil.which("blender") or "optional; needed only for scene3d renders"))
    try:
        import django; checks.append(("Django",True,django.get_version()))
    except Exception: checks.append(("Django",False,"install with ./setup_venv.sh"))
    try:
        import manim; checks.append(("Manim",True,getattr(manim,"__version__","installed")))
    except Exception: checks.append(("Manim backend",False,"not installed; current tested backend uses Pillow + FFmpeg"))
    checks.append(("Local TTS",bool(shutil.which("espeak") or shutil.which("espeak-ng") or (Path("data/models/kokoro/kokoro-v1.0.onnx").exists() and Path("data/models/kokoro/voices-v1.0.bin").exists())),"Kokoro models or eSpeak fallback"))
    try:
        from engine.audio.models import verify_models_lock
        model_status=verify_models_lock("data")
        checks.append(("Model checksums",model_status["ok"],f"{model_status.get('files',0)} files; {model_status.get('errors',[])}"))
    except Exception as exc: checks.append(("Model checksums",False,str(exc)))
    checks.append(("Data directory",Path("data").exists(),str(Path("data").resolve())))
    try:
        from engine.assets import blendkit as _bk
        _binary=_bk.client_binary_path(Path("data")); _port=_bk.find_running_client()
        checks.append(("Blendkit client", _port is not None,
                       f"running on port {_port}" if _port else ("binary ready; starts on demand" if _binary else "not installed; run `python main.py blendkit setup`")))
    except Exception as exc: checks.append(("Blendkit client",False,str(exc)))
    try:
        from engine.assets import blendswap as _bs
        checks.append(("BlendSwap API key", True, f"configured ({_mask_key(_bs.load_key())})"))
    except Exception as exc: checks.append(("BlendSwap API key",False,str(exc)))
    try:
        import shutil as _shutil
        usage=_shutil.disk_usage(Path("data") if Path("data").exists() else Path.cwd())
        checks.append(("Free disk space",usage.free>=40*1024**3,f"{usage.free/1024**3:.1f} GiB free; 40 GiB recommended minimum"))
    except Exception as exc: checks.append(("Free disk space",False,str(exc)))
    db=Path("data/videoforge.sqlite3")
    if db.exists():
        try:
            import sqlite3
            con=sqlite3.connect(db); mode=con.execute("PRAGMA journal_mode").fetchone()[0]; migrations=con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='django_migrations'").fetchone(); con.close()
            checks.append(("SQLite WAL",mode.lower()=="wal",mode)); checks.append(("Django migrations",bool(migrations),"django_migrations table"))
        except Exception as exc: checks.append(("SQLite database",False,str(exc)))
    else: checks.append(("SQLite database",False,"run `python main.py init` to create and migrate the database"))
    if as_json: _json({"checks":[{"name":n,"ok":ok,"detail":d} for n,ok,d in checks]})
    else:
        t=Table("Check","Status","Detail")
        for n,ok,d in checks: t.add_row(n,"[green]PASS[/green]" if ok else "[yellow]WARN[/yellow]",d)
        console.print(t)
    # Manim/LaTeX are warnings for the tested FFmpeg fallback; Python 3.12 and core tools are mandatory.
    required={"Python 3.12","ffmpeg","ffprobe","FFmpeg 7.1","FFmpeg libx264","FFmpeg FFV1","FFmpeg xfade","FFmpeg loudnorm","FFmpeg sidechaincompress","FFmpeg subtitles","Django","Local TTS","SQLite WAL","Django migrations"}
    if not all(ok for n,ok,_ in checks if n in required): raise typer.Exit(70)
@app.command()
def validate(spec: Path, strict: bool=False, as_json: bool=typer.Option(False,"--json")):
    result=validate_file(spec,strict)
    if as_json: _json(result)
    else:
        for kind in ("errors","warnings"):
            for item in result[kind]: console.print(f"[{ 'red' if kind=='errors' else 'yellow' }]{item['code']} {item['path']}: {item['message']}[/]")
        console.print("[green]Spec valid.[/green]" if result["ok"] else "[red]Validation failed.[/red]")
    if not result["ok"]: raise typer.Exit(10)
@app.command()
def timeline(spec: Path, format: str=typer.Option("table","--format")):
    validation=validate_file(spec)
    if not validation["ok"]: _json(validation); raise typer.Exit(10)
    data=json.loads(spec.read_text(encoding="utf-8")); ir=compile_timeline(data)
    if ir.get("errors"): _json({"errors":ir["errors"],"warnings":ir.get("warnings",[])}); raise typer.Exit(30)
    if format=="json": _json(ir); return
    t=Table("Scene","Beat","Cue","Anchor","Start frame","Duration","Target")
    for scene in ir["scenes"]:
        if not scene["actions"]: t.add_row(scene["scene_id"],"—","—","—","—","—","—")
        for action in scene["actions"]:
            marker=" *" if action.get("shortened") else ""
            t.add_row(scene["scene_id"],action["beat_id"],action["cue"],action.get("anchor_text",""),str(action["start_frame"]),f"{action['duration_frames']/ir['fps']:.2f}s{marker}",action.get("target") or "—")
    console.print(t); console.print(f"Estimated total: {ir['total_frames']} frames ({ir['total_frames']/ir['fps']:.2f}s) @ {ir['fps']} fps")
    console.print("Timeline uses estimated narration timing; `python main.py render` recompiles it from synthesized audio.")
    for warning in ir.get("warnings",[]): console.print(f"[yellow]{warning['code']}[/yellow] {warning['message']}")
@app.command()
def render(spec: Path, quality: str=typer.Option("draft", help="preview, draft, final, ultra"), out: Path=typer.Option(Path("data/output")), keep_intermediates: bool=typer.Option(False,"--keep-intermediates"), tts_provider: str=typer.Option("auto", help="auto, kokoro, or espeak"), scene: list[str]=typer.Option([],"--scene"), no_cache: bool=typer.Option(False,"--no-cache"), resolution: str=typer.Option("", help="Override output resolution, e.g. 1920x1080. Final and ultra renders use the spec resolution by default."), fps: int=typer.Option(0, help="Override frame rate. Final and ultra renders use the spec frame rate by default."), workers: int=typer.Option(0, help="Parallel scene workers. Zero picks a value from the available memory."), only: str=typer.Option("", "--only", help="Compose specs: comma list of video,thumbnail,metadata,story."), smoke: bool=typer.Option(False, "--smoke", help="Compose specs: quick end-to-end pipeline check where the renderer supports it."), stills: bool=typer.Option(False, "--stills", help="Compose specs: sample frames instead of a video where the renderer supports it.")):
    from engine.compose.schema import is_compose_spec
    if is_compose_spec(spec):
        _render_compose(spec, quality, scene, only, workers, smoke, stills)
        return
    result=validate_file(spec)
    if not result["ok"]: console.print_json(json.dumps(result)); raise typer.Exit(10)
    job_id=str(uuid.uuid4()); job_dir=Path("data/jobs")/job_id; job_dir.mkdir(parents=True,exist_ok=True)
    shutil.copy2(spec,job_dir/"spec.json")
    try:
        config = RenderConfig(
            quality=QualityPreset(quality),
            keep_intermediates=keep_intermediates,
            no_cache=no_cache,
            tts_provider=tts_provider,
            resolution=resolution or None,
            fps=fps or None,
            workers=workers or 0,
        )
        mp4=render_video(spec,out,config,scene_ids=scene or None)
        console.print(f"[green]Rendered narrated video:[/green] {mp4.resolve()}")
        console.print(f"[green]Artifacts:[/green] {out.resolve()}")
    except (subprocess.CalledProcessError,FileNotFoundError,RuntimeError,ValueError) as exc:
        console.print(f"[red]Render failed: {exc}[/red]")
        raise typer.Exit(50)
    finally:
        report_path=out/"report.json"
        if report_path.exists():
            report=json.loads(report_path.read_text(encoding="utf-8")); report.update({"job_id":job_id,"spec_path":str(job_dir/"spec.json"),"output_dir":str(out)})
            report_path.write_text(json.dumps(report,indent=2),encoding="utf-8")
            shutil.copy2(report_path,job_dir/"report.json")
            if (out/"events.jsonl").exists(): shutil.copy2(out/"events.jsonl",job_dir/"events.jsonl")
            _record_orm_job(job_id,spec,report,job_dir)
    console.print(f"[cyan]Job ID:[/cyan] {job_id}")
def _render_compose(spec: Path, quality: str, kinds: list[str], only: str, workers: int, smoke: bool=False, stills: bool=False):
    """spec_version 2.0: the JSON selects every part of the package (see engine/compose)."""
    from pydantic import ValidationError
    from engine.compose.build import PARTS, build
    what = {p.strip() for p in only.split(",") if p.strip()} or set(PARTS)
    if what - PARTS: console.print(f"[red]--only takes {', '.join(sorted(PARTS))}[/red]"); raise typer.Exit(10)
    try:
        out = build(spec, quality=quality, what=what, jobs=workers or 4, kinds=set(kinds) or None, smoke=smoke, stills=stills)
    except ValidationError as exc:
        console.print(f"[red]Invalid spec:[/red]\n{exc}"); raise typer.Exit(10)
    except (subprocess.CalledProcessError, FileNotFoundError, RuntimeError, ValueError, KeyError) as exc:
        console.print(f"[red]Render failed: {exc}[/red]"); raise typer.Exit(50)
    console.print(f"[green]Built:[/green] {out}")
@app.command()
def story(target: Path, stills: bool=typer.Option(False, "--stills", help="Contact sheet of key frames instead of the MP4."), preview: bool=typer.Option(False, "--preview", help="Half-resolution MP4.")):
    """Build the Instagram Story for a compose spec, or for an output folder that holds source_spec.json."""
    from engine.compose.build import ROOT as CROOT
    from engine.compose.locate import find_spec
    from engine.compose.schema import load_spec
    from engine.compose.story import build_story
    spec_path = find_spec(target) if target.is_dir() else target
    if spec_path is None or not spec_path.exists(): console.print(f"[red]No spec with a story for {target}[/red]"); raise typer.Exit(2)
    out = build_story(load_spec(spec_path), CROOT, stills=stills, preview=preview)
    console.print(f"[green]Story:[/green] {out}")
@app.command()
def pack(spec: Path, thumbs_only: bool=typer.Option(False, "--thumbs-only", help="Only redraw the cover.")):
    """Build the upload folder for a finished v1 render from the spec's `publish` block."""
    from engine.compose.pack import pack as do_pack
    from engine.spec.models import VideoSpec
    pub = VideoSpec.model_validate(json.loads(spec.read_text(encoding="utf-8"))).publish
    if pub is None: console.print(f"[red]{spec} has no publish block[/red]"); raise typer.Exit(2)
    console.print(f"[green]Packed:[/green] {do_pack(pub, thumbs_only)}")
@app.command()
def verify(spec: Path):
    """Compose specs: run the Python solution and compile + run every C++/Java code_show item on the shown tests."""
    from engine.compose import verify as V
    from engine.compose.schema import load_spec
    try:
        V.all_code(load_spec(spec), console.print)
    except V.VerifyError as e:
        console.print(f"[red]{e}[/red]"); raise typer.Exit(1)
    console.print("[green]all code verified[/green]")
@app.command()
def fetch(spec: Path):
    """Download the logos / photos a compose spec references (top5 logos + photos, documentary Commons images)."""
    from engine.compose.assets import fetch_for_spec
    from engine.compose.schema import load_spec
    failed = fetch_for_spec(load_spec(spec))
    if failed: console.print(f"[red]failed: {failed}[/red]"); raise typer.Exit(1)
    console.print("[green]all assets ready[/green]")
@app.command()
def preview(spec: Path, out: Path=typer.Option(Path("data/preview")), scene: list[str]=typer.Option([],"--scene"), no_cache: bool=typer.Option(False,"--no-cache")): render(spec,"preview",out,False,"auto",scene,no_cache)
@app.command()
def audio(spec: Path, play: bool=False, tts_provider: str=typer.Option("auto",help="auto, kokoro, or espeak")):
    data=json.loads(spec.read_text(encoding="utf-8")); from engine.audio.pipeline import synthesize
    for i,scene in enumerate(data["scenes"]):
        scene_voice=scene.get("voice") or {}
        voice_id=scene_voice.get("voice_id",data.get("voice",{}).get("voice_id","af_heart")); speed=scene_voice.get("speed",data.get("voice",{}).get("speed",.95))
        key=hashlib.sha256((scene["narration"]+voice_id+str(speed)+tts_provider).encode()).hexdigest()
        dest=Path("data/cache/audio")/f"{key}.wav"
        from engine.config import load_config
        audio_cfg=load_config().get("audio",{})
        result=synthesize(scene["narration"],dest,voice_id,speed,provider=tts_provider,
                          sentence_gap_seconds=audio_cfg.get("sentence_gap_seconds",.25),paragraph_gap_seconds=audio_cfg.get("paragraph_gap_seconds",.5))
        console.print(f"[green]{dest}[/green]  {result['duration']:.2f}s  {result['backend']}  {'cached' if result.get('cached') else 'generated'}")
        if play:
            player=shutil.which("ffplay")
            if player: subprocess.run([player,"-nodisp","-autoexit",str(dest)],check=False)
@app.command()
def jobs(limit: int=10):
    root=Path("data/jobs"); reports=sorted(root.glob("*/report.json"),key=lambda p:p.stat().st_mtime,reverse=True)[:limit]
    table=Table("Job ID","Status","Quality","Video")
    for path in reports:
        data=json.loads(path.read_text(encoding="utf-8")); table.add_row(path.parent.name,data.get("status","unknown"),data.get("quality","-"),Path(data.get("video","-")).name)
    console.print(table)
@app.command()
def status(job_id: str, events: bool=False):
    p=Path("data/jobs")/job_id
    if not p.exists(): console.print("Job not found"); raise typer.Exit(2)
    report=p/"report.json"
    console.print_json(report.read_text(encoding="utf-8") if report.exists() else json.dumps({"job":job_id,"status":"unknown"}))
    if events and (p/"events.jsonl").exists():
        console.print("[bold]Timeline events[/bold]")
        for line in (p/"events.jsonl").read_text(encoding="utf-8").splitlines(): console.print(line)
@app.command()
def open(job_id: str):
    p=Path("data/jobs")/job_id; report=p/"report.json"
    if not report.exists(): raise typer.Exit(2)
    video=Path(json.loads(report.read_text(encoding="utf-8")).get("video",""))
    target=video if video.exists() else p
    opener=shutil.which("xdg-open") or shutil.which("open") or shutil.which("start")
    if opener: subprocess.run([opener,str(target)],check=False)
    else: console.print(target.resolve())
@app.command()
def rerender(job_id: str, scene: list[str]=typer.Option([],"--scene",help="Scene IDs to request; this build rebuilds the full timeline."), out: Path|None=typer.Option(None,"--out")):
    job=Path("data/jobs")/job_id; spec=job/"spec.json"; report_path=job/"report.json"
    if not spec.exists() or not report_path.exists(): console.print("Job or stored spec not found."); raise typer.Exit(2)
    report=json.loads(report_path.read_text(encoding="utf-8")); quality=report.get("quality","draft")
    if scene: console.print("[cyan]Rebuilding the full timeline; selected scenes will be rerendered and unchanged scenes reused from cache.[/cyan]")
    dest=out or (job/"rerender")
    try: mp4=render_video(spec,dest,quality,tts_provider="auto",force_scene_ids=scene or None)
    except Exception as exc: console.print(f"[red]Rerender failed: {exc}[/red]"); raise typer.Exit(50)
    console.print(f"[green]Rerendered:[/green] {mp4.resolve()}")
@app.command()
def templates(action: str=typer.Argument("list"), name: str=typer.Argument("")):
    if action in {"blender-list", "3d-list"}:
        from engine.production.catalog import TemplateCatalog
        table=Table("Template", "Duration", "Tags", "File")
        for item in TemplateCatalog().list():
            table.add_row(item.template_id, f"{item.duration_range[0]:g}–{item.duration_range[1]:g}s", ", ".join(item.tags), "ready" if item.exists else "missing")
        console.print(table)
    elif action in {"blender-inspect", "3d-inspect"}:
        from engine.production.catalog import TemplateCatalog
        if not name: raise typer.BadParameter("Template ID is required")
        item=TemplateCatalog().get(name)
        _json({"id":item.template_id,"version":item.version,"blend_file":str(item.blend_file),"collection":item.collection,"tags":item.tags,"duration_range":item.duration_range,"aspect_ratios":item.aspect_ratios,"style_profiles":item.style_profiles,"parameters":item.parameters,"license":item.license,"exists":item.exists})
    elif action in {"blender-validate", "3d-validate"}:
        from engine.production.catalog import TemplateCatalog, TemplateResolutionError
        failed=[]
        for item in TemplateCatalog().list():
            try: TemplateCatalog().validate(item.template_id,duration=item.duration_range[0],aspect_ratio="9:16",style_profile="cinematic_black_red_v1")
            except TemplateResolutionError as exc: failed.append(str(exc))
        if failed:
            for error in failed: console.print(f"[red]{error}[/red]")
            raise typer.Exit(1)
        console.print("[green]All approved Blender templates are present and catalog-valid.[/green]")
    elif action=="list":
        for key in sorted(TEMPLATES): console.print(key)
    elif action=="show" and name in TEMPLATES: _json(TEMPLATES[name])
    elif action=="schema" and name in TEMPLATES:
        from engine.spec.catalog import CONTENT_FIELDS, NESTED_FIELDS
        _json({"template":name,"required":TEMPLATES[name]["required"],"allowed_fields":sorted(CONTENT_FIELDS[name]),"nested_fields":{k:sorted(v) for k,v in NESTED_FIELDS.get(name,{}).items()},"cues":TEMPLATES[name]["cues"]})
    else: raise typer.Exit(2)
@app.command()
def create(
    prompt: str=typer.Option(...,"--prompt",help="Topic or rough educational request."),
    quality: str=typer.Option("draft",help="draft, review, final, or premium."),
    renderer: str=typer.Option("auto",help="auto or blender."),
    output: Path=typer.Option(Path("data/output/testing/production_project"),"--output"),
    render: bool=typer.Option(False,"--render",help="Render a playable draft after packaging."),
):
    """Create a constrained 3D project from a prompt using approved local templates."""
    from engine.production.orchestrator import ProductionRequest, ProductionError, create_project, render_project
    try:
        result=create_project(ProductionRequest(prompt=prompt,output_dir=output,quality=quality,renderer=renderer))
        console.print(f"[green]Editable 3D project packaged:[/green] {result['project_dir']}")
        if render:
            rendered=render_project(output)
            console.print(f"[green]Draft video:[/green] {rendered['final_video']}")
    except ProductionError as exc:
        console.print(f"[red]Production failed:[/red] {exc}")
        raise typer.Exit(50)
@app.command("production-render")
def production_render(project: Path=typer.Argument(...,exists=True,file_okay=False,readable=True)):
    """Render a packaged constrained 3D project into final_video.mp4."""
    from engine.production.orchestrator import ProductionError, render_project
    try:
        result=render_project(project)
        console.print(f"[green]Rendered:[/green] {result['final_video']}")
    except ProductionError as exc:
        console.print(f"[red]Production render failed:[/red] {exc}")
        raise typer.Exit(50)
@app.command("production-qa")
def production_qa(project: Path=typer.Argument(...,exists=True,file_okay=False,readable=True)):
    """Print the deterministic QA report for a packaged 3D project."""
    report=project/"qa_report.json"
    if not report.is_file():
        console.print("QA report not found; render the project first.")
        raise typer.Exit(2)
    _json(json.loads(report.read_text(encoding="utf-8")))
@app.command("spec")
def spec_command(action: str=typer.Argument("schema"), name: str=typer.Argument(""), out: Path=typer.Option(Path("schema.json"),"--out")):
    from engine.spec.schema import build_video_spec_schema
    if action=="schema": out.write_text(json.dumps(build_video_spec_schema(),indent=2)); console.print(out)
    elif action=="example":
        candidates=[Path("specs/basics")/f"{name}.json",Path("specs/templates")/f"{name}.json"]
        p=next((candidate for candidate in candidates if candidate.exists()),None)
        if p is None: raise typer.Exit(2)
        console.print(p.read_text())
    else: raise typer.Exit(2)
@app.command("docs")
def docs_command(action: str=typer.Argument("generate")):
    if action!="generate": raise typer.Exit(2)
    from scripts.generate_docs import generate
    generate(); console.print("[green]Generated docs/TEMPLATE_CATALOG.md, docs/SPEC_REFERENCE.md, and engine/spec/schema.json[/green]")
@app.command()
def test(golden: bool=False):
    cmd=[sys.executable,"-m","pytest","-q"]
    if golden: console.print("Golden-frame tests are not yet included in this MVP.")
    raise typer.Exit(subprocess.run(cmd).returncode)
@app.command()
def assets(action: str=typer.Argument("index"), query: str=typer.Argument(""), out: Path=typer.Option(Path("asset_index.txt"),"--out"), kind: str=typer.Option("","--kind"), kinds: str=typer.Option("","--kinds"), compact: bool=typer.Option(False,"--compact"), all_packs: bool=typer.Option(False,"--all")):
    from engine.assets.manifest import ingest_manifest, search_assets, build_asset_index
    selected=[x.strip() for x in kinds.split(",") if x.strip()] or ([kind] if kind else None)
    if action=="index":
        dest=build_asset_index("assets",compact,selected,out); console.print(f"Indexed assets → {dest}")
    elif action=="search":
        hits=search_assets(query,"assets",kind or None)
        for item in hits: console.print(f"{item['id']}  {', '.join(item.get('tags',[]))}")
        if not hits: console.print("No matching assets.")
    elif action=="ingest":
        manifests=sorted(Path("assets/manifests").glob("*.json")) if all_packs else [Path(query) if Path(query).exists() else Path("assets/manifests")/f"{query}.json"]
        if not manifests or any(not p.exists() for p in manifests): raise typer.BadParameter(f"Manifest not found: {query}")
        failed=False
        for manifest in manifests:
            result=ingest_manifest(manifest,"assets"); _json(result); failed=failed or bool(result["rejected"])
            if not result["rejected"]: _record_asset_manifest(result)
        if failed: raise typer.Exit(1)
    elif action=="show":
        hits=search_assets(query,"assets")
        item=next((x for x in hits if x["id"]==query),None)
        if not item: console.print("Asset not found."); raise typer.Exit(2)
        source=(Path("assets")/item["file"]).resolve(); preview=Path("data/asset_previews")/(item["id"].replace(":","_").replace("/","_")+".png"); preview.parent.mkdir(parents=True,exist_ok=True)
        if source.suffix.lower()==".svg":
            try:
                import cairosvg; cairosvg.svg2png(url=str(source),write_to=str(preview),output_width=512,output_height=512)
            except Exception as exc: console.print(f"Could not render SVG preview: {exc}"); raise typer.Exit(1)
        else:
            from PIL import Image
            with Image.open(source) as im: im.thumbnail((1024,1024)); im.convert("RGB").save(preview)
        console.print(f"{item['id']} → {preview}")
    elif action=="licenses":
        for p in sorted(Path("assets").glob("**/LICENSE")): console.print(p)
        console.print("SPDX and attribution metadata are recorded in each pack manifest.")
    else: raise typer.Exit(2)
@app.command()
def voices(action: str=typer.Argument("list"), voice: str=typer.Argument("af_heart"), play: bool=typer.Option(False,"--play")):
    known=["af_heart","af_bella","am_adam","am_michael","bf_emma","bm_george"]
    if action=="list": console.print(", ".join(known))
    elif action=="sample":
        from engine.audio.pipeline import synthesize
        dest=Path("data/voice_samples")/f"{voice}.wav"
        try: result=synthesize("Hello. This is a local VideoForge voice sample.",dest,voice=voice,provider="auto")
        except Exception as exc: console.print(f"[red]{exc}[/red]"); raise typer.Exit(20)
        console.print(f"[green]Voice sample:[/green] {dest} ({result['backend']})")
        if play:
            player=shutil.which("ffplay")
            if player: subprocess.run([player,"-nodisp","-autoexit",str(dest)],check=False)
    else: raise typer.Exit(2)
@app.command("capabilities")
def capabilities(as_json: bool=typer.Option(False,"--json")):
    """Print everything VideoForge can do in a video: voices, 3D, colors, templates."""
    from engine.design.themes import THEMES
    from engine.render.render3d import CAMERA_SHOTS, LIGHTING_PRESETS, list_cache_assets
    from engine.spec.catalog import TEMPLATES

    voices_known=["af_heart","af_bella","am_adam","am_michael","bf_emma","bm_george"]
    themes={name.value:{"background":theme.colors.background,"accent":theme.colors.accent,
                        "text":theme.colors.text_primary} for name,theme in THEMES.items()}
    cached=list_cache_assets(Path("data"))
    info={
        "templates": {"count": len(TEMPLATES), "names": sorted(TEMPLATES),
                      "scene3d": "3D scene rendered headlessly with Blender (community .blend assets)"},
        "themes": themes,
        "voices": {"engine": "kokoro (local ONNX), eSpeak fallback", "multi_voice": "per-scene voice override",
                   "ids": voices_known},
        "transitions": ["cut","crossfade","slide_push","wipe","zoom_through"],
        "render3d": {
            "asset_sources": ["blendkit (blenderkit.com)", "blendswap (blendswap.com)", "file (local .blend)"],
            "engines": ["eevee","cycles","workbench"],
            "camera_shots": list(CAMERA_SHOTS),
            "lighting_presets": list(LIGHTING_PRESETS),
            "motion": {"turntable_degrees": "rotate the asset over the scene",
                       "intro": ["none","rise","pop"]},
            "cached_assets": len(cached),
            "cached_list": [{"ref": f"{a['source']}:{a.get('base_id') or a.get('asset_id')}",
                             "name": a.get("name"), "license": a.get("license")} for a in cached],
        },
        "audio": {"music": "background music with sidechain ducking", "sfx": "per-beat sound effects",
                  "captions": ["burned-in","srt","vtt"]},
        "assets_2d": {"kinds": ["icon","illus","img","emoji","mascot","music","sfx"],
                      "cli": "python main.py assets search / index / show"},
        "quality_presets": {"preview": "540x960@15", "draft": "720x1280@30",
                            "final": "1080x1920@30", "ultra": "2160x3840@30"},
        "qa": "22 deterministic checks (frames, A/V sync, loudness, contrast, icons, animation)",
        "publishing": ["youtube","instagram"],
    }
    if as_json: _json(info); return
    console.print("[bold]Templates[/bold] (" + str(info["templates"]["count"]) + "): " + ", ".join(info["templates"]["names"]))
    console.print("\n[bold]Themes[/bold]")
    t=Table("Theme","Background","Accent","Text")
    for name,c in themes.items(): t.add_row(name,c["background"],c["accent"],c["text"])
    console.print(t)
    console.print("\n[bold]Voices[/bold]: " + ", ".join(voices_known) + "  (per-scene overrides supported)")
    console.print("[bold]Transitions[/bold]: " + ", ".join(info["transitions"]))
    console.print("\n[bold]3D scenes (scene3d template)[/bold]")
    t3=Table("Setting","Options")
    t3.add_row("Asset sources", "blendkit:<id|name|#n>, blendswap:<id|name>, file:<path>")
    t3.add_row("Cached assets", str(info["render3d"]["cached_assets"]))
    t3.add_row("Render engines", ", ".join(info["render3d"]["engines"]))
    t3.add_row("Camera shots", ", ".join(info["render3d"]["camera_shots"]))
    t3.add_row("Lighting presets", ", ".join(info["render3d"]["lighting_presets"]))
    t3.add_row("Motion", "turntable_degrees, intro: none|rise|pop")
    console.print(t3)
    if cached:
        ta=Table("Ref","Name","Licence")
        for a in info["render3d"]["cached_list"]: ta.add_row(str(a["ref"]),str(a["name"]),str(a["license"]))
        console.print(ta)
    console.print("\n[bold]Audio[/bold]: music with ducking, per-beat SFX, burned-in + srt/vtt captions")
    console.print("[bold]Quality[/bold]: " + " | ".join(f"{k} {v}" for k,v in info["quality_presets"].items()))
    console.print("[bold]QA[/bold]: " + info["qa"])
    console.print("[bold]Publishing[/bold]: " + ", ".join(info["publishing"]))
    console.print("\n[dim]Full guide: docs/CAPABILITIES.md — pass --json for machine-readable output[/dim]")
@app.command()
def cache(action: str=typer.Argument("stats"), days: int=30):
    root=Path("data/cache"); files=[p for p in root.glob("**/*") if p.is_file()]; size=sum(p.stat().st_size for p in files)
    console.print(f"{len(files)} files, {size/1024/1024:.1f} MiB")
    if action=="clean":
        import time
        cutoff=__import__('time').time()-days*86400
        for p in files:
            if p.stat().st_mtime<cutoff: p.unlink(missing_ok=True)
        console.print(f"Removed cache files older than {days} days")

@app.command()
def upload(
    video: Path | None = typer.Argument(None, exists=True, dir_okay=False, readable=True),
    metadata: Path | None = typer.Option(None, "--metadata", help="YouTube metadata JSON."),
    caption_file: Path | None = typer.Option(None, "--caption-file", help="Instagram caption text."),
    platform: list[str] = typer.Option(["youtube", "instagram"], "--platform", help="youtube and/or instagram; repeat to select both."),
    privacy: str = typer.Option("private", help="YouTube privacy for safer test uploads."),
    instagram_video_url: str = typer.Option("", envvar="INSTAGRAM_VIDEO_URL", help="Publicly reachable URL for Meta to fetch the Reel."),
    instagram_photo_url: str = typer.Option("", "--instagram-photo-url", help="Publicly reachable image URL to publish as an Instagram photo."),
    instagram_cover_url: str = typer.Option("", "--instagram-cover-url", envvar="INSTAGRAM_COVER_URL", help="Public HTTPS image URL for the Instagram Reel cover."),
    instagram_cover_file: Path | None = typer.Option(None, "--instagram-cover-file", exists=True, dir_okay=False, readable=True, help="Use this local image as the Instagram Reel cover."),
    caption_override: str = typer.Option("", "--caption", help="Override the adjacent Instagram caption."),
    thumbnail: Path | None = typer.Option(None, "--thumbnail", help="Custom YouTube thumbnail image."),
):
    """Upload one MP4 to YouTube and/or Instagram Reels."""
    from videoforge.publishing import (
        PublishingError,
        publish_instagram_photo,
        set_youtube_thumbnail,
        upload_instagram_reel,
        upload_youtube,
    )

    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass

    selected = {item.lower() for item in platform}
    if not selected or selected - {"youtube", "instagram"}:
        raise typer.BadParameter("--platform must be youtube and/or instagram")
    if privacy not in {"private", "unlisted", "public"}:
        raise typer.BadParameter("--privacy must be private, unlisted, or public")
    if video is None and ("youtube" in selected or ("instagram" in selected and not instagram_photo_url)):
        raise typer.BadParameter("A video file is required unless you are publishing --instagram-photo-url.")
    meta_path = metadata or (video.parent / "youtube_metadata.json" if video else Path("missing-metadata.json"))
    caption_path = caption_file or (video.parent / "instagram_caption.txt" if video else Path("missing-caption.txt"))
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else {}
        caption = caption_override or (
            caption_path.read_text(encoding="utf-8").strip()
            if caption_path.is_file()
            else str(meta.get("description", ""))
        )
        results = {}
        if "youtube" in selected:
            if video is None:
                raise PublishingError("YouTube upload requires a local video file.")
            title = str(meta.get("title") or video.stem)
            description = str(meta.get("description") or "")
            result = upload_youtube(
                video,
                title=title,
                description=description,
                tags=meta.get("tags", []),
                privacy=privacy,
            )
            results["youtube"] = {"video_id": result, "url": f"https://youtu.be/{result}"}
            console.print(f"[green]YouTube upload complete:[/green] https://youtu.be/{result}")
            if thumbnail is not None:
                try:
                    console.print("Waiting for YouTube video processing before setting the Shorts thumbnail...")
                    thumbnail_result = set_youtube_thumbnail(result, thumbnail)
                    results["youtube"]["thumbnail"] = str(thumbnail)
                    results["youtube"]["thumbnail_status"] = "applied"
                    results["youtube"]["thumbnail_response"] = thumbnail_result
                    console.print(f"[green]YouTube thumbnail set:[/green] {thumbnail}")
                except PublishingError as exc:
                    results["youtube"]["thumbnail_status"] = "failed"
                    results["youtube"]["thumbnail_error"] = str(exc)
                    console.print(f"[yellow]YouTube thumbnail was not applied:[/yellow] {exc}")
        if "instagram" in selected:
            if instagram_photo_url:
                photo = publish_instagram_photo(
                    instagram_photo_url,
                    caption=caption or "VideoForge API integration test photo.",
                )
                results["instagram"] = photo
                console.print(f"[green]Instagram photo published:[/green] {photo.get('permalink') or photo['id']}")
            else:
                if video is None:
                    raise PublishingError("Instagram Reel upload requires a local video file or public video URL.")
                result = upload_instagram_reel(
                    video_path=video if not instagram_video_url else None,
                    video_url=instagram_video_url,
                    caption=caption,
                    cover_url=instagram_cover_url,
                    cover_path=instagram_cover_file or (thumbnail if not instagram_cover_url else None),
                )
                results["instagram"] = {"media_id": result}
                console.print(f"[green]Instagram Reel published.[/green] Media ID: {result}")
        report = (
            video.with_name(f"{video.stem}_upload_results.json")
            if video
            else Path("data/instagram_photo_upload_results.json")
        )
        report.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
        console.print(f"Results saved to {report}")
    except (OSError, ValueError, PublishingError) as exc:
        console.print(f"[red]Upload failed:[/red] {exc}")
        raise typer.Exit(1) from exc

@app.command("upload-story")
def upload_story_command(
    video: Path = typer.Argument(..., exists=True, dir_okay=False, readable=True),
    force: bool = typer.Option(False, "--force", help="Publish again even if a result file says it was already posted."),
):
    """Publish a vertical video (<= 60 s) as an Instagram Story. Results go next to the video."""
    from videoforge.publishing import PublishingError, upload_instagram_story
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    report = video.with_name(f"{video.stem}_upload_results.json")
    if report.exists() and not force:
        console.print(f"[yellow]Already published[/yellow] (see {report}); pass --force to post it again.")
        raise typer.Exit(0)
    try:
        media_id = upload_instagram_story(video_path=video)
    except (OSError, ValueError, PublishingError) as exc:
        console.print(f"[red]Story upload failed:[/red] {exc}")
        raise typer.Exit(1) from exc
    import datetime as _dt
    report.write_text(json.dumps({"instagram_story": {
        "media_id": media_id, "published_at": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
    }}, indent=2) + "\n", encoding="utf-8")
    console.print(f"[green]Instagram Story published.[/green] Media ID: {media_id}  (results: {report})")

@app.command("set-thumbnail")
def set_thumbnail_command(
    video_id: str = typer.Argument(..., help="YouTube video ID."),
    image: Path = typer.Argument(..., exists=True, dir_okay=False, readable=True),
):
    """Apply a custom thumbnail after YouTube reports processing complete."""
    from videoforge.publishing import PublishingError, set_youtube_thumbnail
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    try:
        console.print("Waiting for YouTube video processing before setting the Shorts thumbnail...")
        result = set_youtube_thumbnail(video_id, image)
        console.print_json(json.dumps(result, indent=2))
    except (OSError, PublishingError) as exc:
        console.print(f"[red]YouTube thumbnail was not applied:[/red] {exc}")
        raise typer.Exit(1) from exc

from videoforge.blend_assets import blendkit_app, blendswap_app
app.add_typer(blendkit_app, name="blendkit", help="Blendkit online asset library (search + download)")
app.add_typer(blendswap_app, name="blendswap", help="BlendSwap catalog via REST API (search + download)")

if __name__ == "__main__":
    app()

@app.command("thumbnail")
def thumbnail(action: str = typer.Argument("generate"), config: Path = typer.Option(Path("thumbnail.json"), "--config"), out: Path = typer.Option(Path("thumbnail.png"), "--out"), template: str = typer.Option("", "--template")):
    """Generate a YouTube thumbnail (1280x720) from JSON config."""
    import sys
    sys.path.insert(0, str(ROOT))
    from videoforge.thumbnail_engine.config import ThumbnailConfig
    from videoforge.thumbnail_engine.renderer import Renderer
    from videoforge.thumbnail_engine.core.export import export_image
    if action == "templates":
        from videoforge.thumbnail_engine import registry
        print("\n".join(registry.list_templates()))
        return
    if action == "validate":
        import json
        data = json.loads(Path(config).read_text())
        cfg = ThumbnailConfig.from_dict(data)
        cfg.validate()
        print("valid")
        return
    import json
    if template:
        data = {"template": template, "content": {"headline": ["HEADLINE"]}}
    else:
        data = json.loads(Path(config).read_text())
    cfg = ThumbnailConfig.from_dict(data)
    cfg.validate()
    img = Renderer().render(cfg)
    export_image(img, out, cfg.output.format, cfg.output.quality)
    print(f"saved {out} ({img.size[0]}x{img.size[1]})")
@app.command("analytics")
def analytics_command(
    action: str = typer.Argument("report", help="sync, report or check"),
    platform: list[str] = typer.Option(["youtube", "instagram"], "--platform", help="sync only: which platform to pull."),
):
    """View analytics: `sync` pulls fresh counts and records a snapshot, `report` rebuilds
    data/analytics/report.html, `check` fails if a spec or a published video has no analytics tags."""
    from videoforge.analytics import catalog, report
    if action == "sync":
        from dotenv import load_dotenv
        load_dotenv()                     # platform credentials live in .env, as for `python main.py upload`
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "videoforge.settings")
        import django
        django.setup()
        from videoforge.dashboard.media_stats import sync_platform
        for p in platform:
            sync = sync_platform(p, force=True)
            if sync is None: console.print(f"[yellow]{p}: another sync is running[/yellow]")
            elif sync.error: console.print(f"[red]{p}: {sync.error}[/red]")
            else: console.print(f"[green]{p}: synced {sync.verified_at:%Y-%m-%d %H:%M}[/green]")
        action = "report"
    if action == "report":
        catalog.seed_snapshot_from_db()
        built = catalog.build_catalog()
        data, html = report.write_report(built)
        for line in json.loads(data.read_text(encoding="utf-8"))["findings"]: console.print(f"• {line}")
        if built["untagged"]: console.print(f"[yellow]{len(built['untagged'])} published videos have no tags; run python main.py analytics check[/yellow]")
        console.print(f"[green]Report:[/green] {html}")
        return
    if action == "check":
        from videoforge.analytics.check import check_all
        problems = check_all()
        for line in problems: console.print(f"[red]{line}[/red]")
        if problems: raise typer.Exit(10)
        console.print("[green]Every spec and every published video carries valid analytics tags.[/green]")
        return
    console.print("[red]action must be sync, report or check[/red]"); raise typer.Exit(2)
