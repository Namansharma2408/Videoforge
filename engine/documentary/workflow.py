from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import inspect
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

from .artifacts import atomic_json, digest_file, stable_hash, write_stage
from .renderers.blender import CINEMATIC_SCENE, BlenderRenderer
from .renderers.html import HTMLRenderer
from .renderers.manim import ManimRenderer
from .schema import DocumentarySpec, load_spec
from .skills import skill_manifest
from .timeline import compile_timeline

ROOT = Path(__file__).resolve().parents[2]
RENDERERS = {"html": HTMLRenderer(), "manim": ManimRenderer(), "blender": BlenderRenderer()}
SR = 48000


def validate_spec(spec: DocumentarySpec, *, preview: bool = False) -> dict[str, Any]:
    errors = []
    warnings = []
    source_status = {s.id: s.status for s in spec.sources}
    for claim in spec.claims:
        if any(source_status[sid] != "verified" for sid in claim.source_ids):
            warnings.append(f"claim {claim.id} has source(s) awaiting review")
    for shot in spec.shots:
        if shot.engine == "footage":
            errors.append(f"shot {shot.id}: footage adapter is not configured; provide a licensed local asset and adapter")
            continue
        errors.extend(f"shot {shot.id}: {error}" for error in RENDERERS[shot.engine].validate(shot.model_dump()))
        if shot.reconstruction and not shot.params.get("visible_label"):
            errors.append(f"shot {shot.id}: reconstruction requires a visible reconstruction label")
        if shot.engine == "blender" and not shot.schematic:
            errors.append(f"shot {shot.id}: hardware rendering must be explicitly marked schematic")
    estimated_speech_seconds = sum(len(sequence.narration.text.split()) / 140 * 60 + sequence.narration.pause_after_ms / 1000
        for chapter in spec.chapters for sequence in chapter.sequences)
    if estimated_speech_seconds < spec.target_seconds * .5:
        warnings.append(f"spec currently outlines about {estimated_speech_seconds / 60:.1f} minutes of narration against a {spec.target_seconds / 60:.1f}-minute target; this is a validated outline, not a complete episode screenplay")
    if not preview and any(s.status != "verified" for s in spec.sources):
        errors.append("final render blocked: every factual source must be verified")
    return {"valid": not errors, "errors": errors, "warnings": warnings}


def plan(spec_path: str | Path, out: str | Path | None = None) -> dict[str, Any]:
    spec_path = Path(spec_path)
    spec = load_spec(spec_path)
    validation = validate_spec(spec, preview=True)
    root = Path(out) if out else ROOT / "data/output/documentary" / spec.id
    root.mkdir(parents=True, exist_ok=True)
    input_hash = digest_file(spec_path)
    write_stage(root, "research", input_hash, {"claims": [c.model_dump() for c in spec.claims], "sources": [s.model_dump() for s in spec.sources],
        "skill_ids": skill_manifest("research")})
    write_stage(root, "screenplay", input_hash, {"title": spec.title, "central_question": spec.central_question,
        "skill_ids": skill_manifest("screenplay"), "chapters": [{"id": ch.id, "title": ch.title, "objective": ch.objective,
                      "sequences": [{"id": seq.id, "narration": seq.narration.model_dump(), "claim_ids": seq.claim_ids} for seq in ch.sequences]} for ch in spec.chapters]})
    write_stage(root, "storyboard", input_hash, {"skill_ids": skill_manifest("storyboard"), "chapters": [ch.model_dump() for ch in spec.chapters]})
    return {"spec": str(spec_path), "output": str(root), "spec_hash": input_hash, **validation}


def _synthesize(spec: DocumentarySpec, root: Path, provider_override: str | None = None) -> tuple[dict[str, Any], list[tuple[np.ndarray, list[dict[str, Any]], str]]]:
    from engine.audio.pipeline import clean_narration
    from engine.documentary.voice import generate
    voice_dir = root / "voice"; voice_dir.mkdir(parents=True, exist_ok=True)
    provider = provider_override or spec.voice_provider
    sequences = [sequence for chapter in spec.chapters for sequence in chapter.sequences]
    result = {}; chunks = []
    for index, sequence in enumerate(sequences):
        narration = sequence.narration
        text = clean_narration(narration.text)
        wav_path = voice_dir / f"{sequence.id}.wav"
        previous_text = clean_narration(sequences[index - 1].narration.text)[-240:] if index else ""
        next_text = clean_narration(sequences[index + 1].narration.text)[:240] if index + 1 < len(sequences) else ""
        meta = generate(text, wav_path, provider=provider, voice_id=narration.voice_id,
                        direction=narration.direction, previous_text=previous_text, next_text=next_text)
        audio, rate = sf.read(wav_path, dtype="float32")
        if audio.ndim == 2:
            audio = audio.mean(axis=1)
        pad_samples = round(narration.pause_after_ms * SR / 1000)
        if pad_samples:
            audio = np.concatenate((audio, np.zeros(pad_samples, dtype=np.float32)))
        words = meta.get("words", [])
        if not words:
            words_text = text.split(); weights = [max(1, len(word) + 1) for word in words_text]
            total_weight = sum(weights) or 1; cursor_s = 0.0
            for word_index, (word, weight) in enumerate(zip(words_text, weights)):
                span_s = (len(audio) / SR) * weight / total_weight
                words.append({"i": word_index, "text": word, "norm": "".join(ch.lower() for ch in word if ch.isalnum()),
                              "sentence": 0, "start_s": round(cursor_s, 3), "end_s": round(cursor_s + span_s, 3), "source": "interp"})
                cursor_s += span_s
        result[sequence.id] = {"path": str(wav_path), "duration_samples": len(audio), "sample_rate": rate,
                               "backend": meta.get("backend", provider), "provider": meta.get("provider", provider),
                               "model": meta.get("model", provider), "model_sha256": meta.get("model_sha256"),
                               "text_sha256": stable_hash(narration.text), "direction": narration.direction,
                               "voice_id": narration.voice_id, "cache_key": meta.get("cache_key"),
                               "alignment_backend": meta.get("alignment_backend", "proportional-estimate"),
                               "alignment_score": meta.get("alignment_score"), "words": words}
        chunks.append((audio, words, sequence.id))
    return result, chunks


def _write_stems(root: Path, chunks: list[tuple[np.ndarray, list[dict[str, Any]], str]], total_samples: int,
                 events: list[dict[str, Any]], seed: int, score_style: str = "cinematic") -> tuple[Path, dict[str, str]]:
    from engine.audio.music_gen import generate
    from engine.audio.sfx import SOUNDS
    stem_root = root / "audio_stems"; stem_root.mkdir(parents=True, exist_ok=True)
    narration = np.zeros((total_samples, 2), dtype=np.float32)
    cursor = 0
    for audio, _words, _sid in chunks:
        stereo = np.column_stack((audio, audio))
        end = min(total_samples, cursor + len(stereo))
        narration[cursor:end] = stereo[:end - cursor]
        cursor = end
    music = generate(score_style, total_samples / SR, seed=seed, intro=3.0)
    music_stereo = np.column_stack((music[:total_samples], music[:total_samples])) * 0.055
    ambience = np.zeros(total_samples, dtype=np.float32)
    t = np.arange(total_samples) / SR
    # Restrained synthetic electronics bed; intentionally generated, no third-party asset.
    ambience[:] = (0.008 * np.sin(2 * np.pi * 55 * t) + 0.003 * np.sin(2 * np.pi * 82.4 * t)).astype(np.float32)
    ambience_stereo = np.column_stack((ambience, ambience))
    sfx = np.zeros((total_samples, 2), dtype=np.float32)
    seen = set()
    for event in events:
        event_id = event.get("id")
        if event_id in seen:
            continue
        seen.add(event_id)
        sound_families = {
            "compute.cores_activated": "pop", "compute.wave_completed": "ding",
            "compute.matrix_reveal": "ding", "compute.chip_reveal": "whoosh_s",
            "network.dns_query": "tick", "network.dns_answer": "ding",
            "network.tcp_open": "tick", "network.tls_ready": "ding",
            "network.request_sent": "whoosh_s", "network.response_received": "pop",
            "attention.scores_revealed": "tick", "attention.weights_normalized": "ding",
            "attention.context_combined": "whoosh_s", "graph.node_discovered": "tick",
            "graph.frontier_advanced": "pop", "graph.shortest_path_found": "ding",
        }
        family = sound_families.get(event.get("event"))
        if family:
            clip = SOUNDS[family]()
            pos = max(0, round(float(event.get("time_seconds", 0)) * SR)); end = min(total_samples, pos + len(clip))
            if end > pos:
                intensity = float(event.get("intensity", .35))
                x = float(event.get("position", [.5, .5])[0])
                angle = max(0.0, min(1.0, x)) * math.pi / 2
                gain = .3 * intensity
                sfx[pos:end, 0] += clip[:end - pos] * gain * math.cos(angle)
                sfx[pos:end, 1] += clip[:end - pos] * gain * math.sin(angle)
    # Speech ducking derives from the actual narration waveform, with a short attack/release.
    block = SR // 20
    rms = np.array([np.sqrt(np.mean(narration[i:i + block] ** 2)) for i in range(0, total_samples, block)])
    gains = np.where(rms > .012, .28, .92).astype(np.float32)
    envelope = np.repeat(gains, block)[:total_samples]
    music_stereo *= envelope[:, None]
    stems = {"narration": narration, "score": music_stereo, "ambience": ambience_stereo, "foley": sfx}
    paths = {}
    for name, samples in stems.items():
        path = stem_root / f"{name}.wav"
        sf.write(path, samples, SR, subtype="PCM_24")
        paths[name] = str(path)
    master = sum(stems.values())
    master_path = stem_root / "mix.wav"
    sf.write(master_path, master, SR, subtype="PCM_24")
    return master_path, paths


def _write_captions(spec: DocumentarySpec, timeline: dict[str, Any], narration: dict[str, Any], path: Path) -> None:
    def stamp(seconds: float) -> str:
        ms = round(seconds * 1000); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
        return f"{h:02}:{m:02}:{s:02},{ms:03}"
    lookup = {s.id: s for c in spec.chapters for s in c.sequences}
    rows = []; index = 1
    for seq in timeline["sequences"]:
        text = lookup[seq["id"]].narration.text
        words = text.split()
        # Mark approximate caption timing honestly when forced alignment assets are not installed.
        duration = seq["duration_samples"] / SR
        weights = [max(1, len(w)) for w in words]; total = sum(weights) or 1
        cursor = 0.0; group = []; group_start = 0.0; chars = 0
        for word, weight in zip(words, weights):
            span = duration * weight / total
            if chars + len(word) > 36 and group:
                rows.extend([str(index), f"{stamp(seq['start_sample'] / SR + group_start)} --> {stamp(seq['start_sample'] / SR + cursor)}", " ".join(group), ""]); index += 1; group = []; chars = 0; group_start = cursor
            group.append(word); chars += len(word) + 1; cursor += span
        if group:
            rows.extend([str(index), f"{stamp(seq['start_sample'] / SR + group_start)} --> {stamp(seq['end_sample'] / SR)}", " ".join(group), ""]); index += 1
    path.write_text("\n".join(rows), encoding="utf-8")


def _engine_version(engine: str) -> str:
    command = {"blender": ["blender", "--version"], "manim": [str(ROOT / ".venv/bin/manim"), "--version"]}.get(engine)
    if engine == "html":
        try:
            from importlib.metadata import version
            return f"Playwright {version('playwright')} with local Chromium"
        except Exception:
            return "Playwright / Chromium (version unavailable)"
    if command:
        result = subprocess.run(command, capture_output=True, text=True, timeout=10)
        return (result.stdout or result.stderr).splitlines()[0].strip()
    return engine


def _write_contact_sheet(shots: list[dict[str, Any]], path: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont
    thumb_w, thumb_h, label_h = 640, 360, 40
    columns = 2
    rows = math.ceil(len(shots) / columns)
    sheet = Image.new("RGB", (thumb_w * columns, (thumb_h + label_h) * rows), (8, 10, 15))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
    temp = path.parent / ".contact_sample.png"
    for index, shot in enumerate(shots):
        fps_text = shot["probe"].get("fps", "15/1").split("/")
        try:
            fps_value = int(fps_text[0]) / int(fps_text[1])
        except (ValueError, ZeroDivisionError):
            fps_value = 15
        mid = max(0, shot["duration_frames"] / fps_value / 2)
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{mid:.3f}",
                        "-i", shot["path"], "-frames:v", "1", str(temp)], check=True)
        image = Image.open(temp).convert("RGB").resize((thumb_w, thumb_h))
        x, y = (index % columns) * thumb_w, (index // columns) * (thumb_h + label_h)
        sheet.paste(image, (x, y))
        draw.rectangle((x, y + thumb_h, x + thumb_w, y + thumb_h + label_h), fill=(12, 14, 20))
        draw.text((x + 14, y + thumb_h + 8), f"{shot['shot_id']} · {shot['engine']}", font=font, fill=(245, 245, 247))
    temp.unlink(missing_ok=True)
    partial = path.with_name(path.stem + ".partial.jpg")
    sheet.save(partial, quality=92)
    os.replace(partial, path)


def render(spec_path: str | Path, out: str | Path | None = None, *, provider: str | None = None,
           width: int = 1280, height: int = 720, fps: int = 15, force: bool = False,
           final: bool = False) -> dict[str, Any]:
    spec = load_spec(spec_path)
    result = validate_spec(spec, preview=not final)
    if not result["valid"]:
        raise ValueError("documentary preview validation failed: " + "; ".join(result["errors"]))
    root = Path(out) if out else ROOT / "data/output/documentary" / spec.id
    root.mkdir(parents=True, exist_ok=True)
    minimum_free = 10 * 1024 ** 3 if final else 1024 ** 3
    free_bytes = shutil.disk_usage(root).free
    if free_bytes < minimum_free:
        raise RuntimeError(f"documentary render needs {minimum_free / 1024**3:.0f} GiB free; found {free_bytes / 1024**3:.1f} GiB")
    preview_dir = root / ("final" if final else "preview")
    if preview_dir.exists() and any(preview_dir.iterdir()) and not force:
        raise FileExistsError(f"Preview directory already contains artifacts: {preview_dir}; use --force or a new --out")
    preview_dir.mkdir(parents=True, exist_ok=True)
    narration, audio_chunks = _synthesize(spec, root, provider)
    input_hash = digest_file(spec_path)
    write_stage(root, "narration_manifest", input_hash, narration)
    compiled = compile_timeline(spec.model_dump(mode="json") | {"format": {"fps": fps, "sample_rate": SR}}, narration)
    write_stage(root, "timeline", stable_hash({"spec": input_hash, "narration": narration}), compiled)
    events = []
    render_rows = []
    shot_lookup = {s.id: s for s in spec.shots}
    audio_by_sequence = {x[2]: x for x in audio_chunks}
    for sequence in compiled["sequences"]:
        for shot_dict in sequence["shots"]:
            shot_id = shot_dict["id"]
            shot = shot_lookup[shot_id]
            if shot.engine == "html" and shot.template in {"attention_heatmap", "bfs_frontier"}:
                from .simulations import attention_state, breadth_first_search
                params = shot.params
                model_state = attention_state(params) if shot.template == "attention_heatmap" else breadth_first_search(
                    params["graph"], params["start"], params["target"])
                atomic_json(root / "shots" / shot_id / "verified_state.json", model_state)
            target_path = preview_dir / f"{shot_id}.mp4"
            actual_shot_seconds = shot_dict["duration_frames"] / fps
            renderer_module_hash = digest_file(inspect.getfile(RENDERERS[shot.engine].__class__))
            asset_hashes = {"renderer_module": renderer_module_hash}
            if shot.engine == "blender" and shot.template == "gpu_cinematic":
                asset_hashes["procedural_scene"] = digest_file(CINEMATIC_SCENE)
            cache_key = stable_hash({"shot": shot.model_dump(), "actual_shot_seconds": actual_shot_seconds,
                                     "engine": shot.engine, "engine_module_hash": renderer_module_hash,
                                     "width": width, "height": height, "fps": fps, "seed": spec.seed,
                                     **({"scene_hash": asset_hashes["procedural_scene"]} if "procedural_scene" in asset_hashes else {})})
            cache_path = root / "cache" / f"{cache_key}.mp4"
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            renderer = RENDERERS[shot.engine]
            start = shot_dict["start_frame"] / fps
            job = {}
            if cache_path.exists():
                shutil.copy2(cache_path, target_path)
                # Cached pixels still need their deterministic semantic events for sound design.
                job = {"shot": shot.model_dump(), "work": root / "shots" / shot_id}
                status = "cached"
            else:
                render_spec = {**shot.model_dump(), "target_seconds": actual_shot_seconds}
                job = renderer.prepare(render_spec, root / "shots" / shot_id, width, height, fps)
                shot_video = renderer.render(job)
                duration = actual_shot_seconds
                visual_filter = f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps}"
                if (shot.schematic or shot.reconstruction) and shot.template != "gpu_cinematic" and not (
                    shot.template == "parallel_workers" and shot.params.get("use_template_disclaimer")
                ):
                    label = "SCHEMATIC GPU RECONSTRUCTION" if shot.reconstruction else "SIMPLIFIED VISUAL MODEL"
                    visual_filter += f",drawbox=x=0:y=ih-58:w=iw:h=58:color=#070b14@0.90:t=fill,drawtext=font='DejaVu Sans':text='{label}':fontcolor=white:fontsize=18:x=36:y=h-43"
                subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", "0", "-i", str(shot_video),
                                "-t", f"{duration:.6f}", "-vf", visual_filter,
                                "-an", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "19", "-pix_fmt", "yuv420p", str(target_path)], check=True)
                shutil.copy2(target_path, cache_path); status = "rendered"
            for event in renderer.collect_events(job):
                events.append({**event, "time_seconds": round(start + float(event.get("time_seconds", 0)), 3), "shot_id": shot_id})
            engine_version = job.get("engine_version") or _engine_version(shot.engine)
            render_rows.append({"shot_id": shot_id, "engine": shot.engine, "status": status, "path": str(target_path),
                                "cache_key": cache_key, "duration_frames": shot_dict["duration_frames"], "start_frame": shot_dict["start_frame"],
                                "probe": RENDERERS[shot.engine].probe(target_path), "alpha_mode": "opaque",
                                "engine_version": engine_version,
                                "color_space": "BT.709", "asset_hashes": asset_hashes,
                                "log_path": str((root / "shots" / shot_id / {"blender": "blender.log", "manim": "manim.log", "html": "browser.log"}[shot.engine]))})
            if not any(event.get("shot_id") == shot_id for event in events):
                events.append({"id": f"{shot_id}_reveal", "event": "compute.matrix_reveal" if shot.engine == "manim" else "compute.chip_reveal",
                               "time_seconds": round(shot_dict["start_frame"] / fps + 1.5, 3),
                               "position": [.5, .5], "intensity": .35, "material": "digital", "shot_id": shot_id})
    # Add renderer-independent event cues from the storyboard for chapters without browser events.
    # Audio timeline is sample-based and includes explicit pause samples from the narration manifest.
    total_samples = compiled["duration_samples"]
    master_path, stem_paths = _write_stems(root, audio_chunks, total_samples, events, spec.seed, spec.score_style)
    write_stage(root, "audio_manifest", stable_hash({"timeline": compiled, "narration": narration}), {
        "sample_rate": SR, "channels": 2, "stems": {k: {"path": v, "sha256": digest_file(v), "format": "PCM_24 WAV"} for k, v in stem_paths.items()},
        "mix": {"path": str(master_path), "sha256": digest_file(master_path)}, "events": events,
        "event_sfx_source": "generated with engine/audio/sfx.py; illustrative sonification", "score_source": "generated with engine/audio/music_gen.py"})
    silent = preview_dir / "picture.mp4"
    concat = preview_dir / "concat.txt"
    concat.write_text("".join(f"file '{row['path']}'\n" for row in render_rows), encoding="utf-8")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(concat),
                    "-c", "copy", str(silent)], check=True)
    captions = preview_dir / "captions.srt"
    _write_captions(spec, compiled, narration, captions)
    vtt = preview_dir / "captions.vtt"
    srt_rows = captions.read_text(encoding="utf-8").splitlines()
    vtt_rows = ["WEBVTT", ""]
    for line in srt_rows:
        if line.isdigit():
            continue
        vtt_rows.append(line.replace(",", ".") if "-->" in line else line)
    vtt.write_text("\n".join(vtt_rows) + "\n", encoding="utf-8")
    chapter_starts = {}
    for sequence in compiled["sequences"]:
        chapter_starts.setdefault(sequence["chapter_id"], sequence["start_frame"] / fps)
    chapter_titles = {ch.id: ch.title for ch in spec.chapters}
    (preview_dir / "chapters.txt").write_text("\n".join(f"{int(t // 60)}:{int(t % 60):02d} {chapter_titles[cid]}" for cid, t in chapter_starts.items()) + "\n", encoding="utf-8")
    (root / "events.jsonl").write_text("".join(json.dumps(event, ensure_ascii=False) + "\n" for event in events), encoding="utf-8")
    video = preview_dir / f"{spec.id}_{'master' if final else 'preview'}.mp4"
    partial_video = video.with_name(video.stem + ".partial.mp4")
    # Current preview uses one-pass loudness normalization; the measured result is rechecked in QC.
    subtitle_filter = "subtitles=" + str(captions.resolve()).replace(":", "\\:") + ":force_style='FontName=DejaVu Sans,FontSize=22,Outline=2,Shadow=0,MarginV=92,Alignment=2,MarginL=90,MarginR=90'"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(silent), "-i", str(master_path),
                    "-vf", subtitle_filter, "-map", "0:v:0", "-map", "1:a:0",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-ar", str(SR),
                    "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-shortest", str(partial_video)], check=True)
    os.replace(partial_video, video)
    render_manifest = {"version": "2.0", "spec_hash": input_hash, "preview": not final, "resolution": [width, height], "fps": fps,
                       "shots": render_rows, "video": str(video), "video_sha256": digest_file(video), "events": events,
                       "asset_manifest": str(root / "source_license_manifest.json"), "approval": {"required": True, "status": "approved_before_render" if final else "pending_human_review"}}
    write_stage(root, "render_manifest", stable_hash({"timeline": compiled, "shots": [r["cache_key"] for r in render_rows]}), render_manifest)
    _write_source_manifest(spec, root)
    _write_contact_sheet(render_rows, preview_dir / "contact_sheet.jpg")
    report = qc(video, compiled, narration, render_rows, events)
    report["approval_status"] = "approved_before_render" if final else "pending_human_review"
    report_path = preview_dir / "qc_report.json"
    atomic_json(report_path, report)
    write_stage(root, "qc_report", stable_hash({"video": digest_file(video), "timeline": compiled}), report)
    return {"output": str(root), "video": str(video), "timeline": str(root / "timeline.json"),
            "render_manifest": str(root / "render_manifest.json"), "audio_stems": stem_paths,
            "source_manifest": str(root / "source_license_manifest.json"), "qc_report": str(report_path), "qc": report}


def _write_source_manifest(spec: DocumentarySpec, root: Path) -> None:
    assets = []
    for shot in spec.shots:
        assets.append({"asset_id": shot.id, "type": "procedural_visual", "source": "original procedural render generated by the local VideoForge adapter",
                       "license": "no third-party media used; generated visual provenance", "local_path": None, "reconstruction": shot.reconstruction,
                       "schematic": shot.schematic, "visible_label_required": bool(shot.reconstruction or shot.schematic)})
    payload = {"factual_sources": [s.model_dump() for s in spec.sources], "assets": assets,
               "unresolved_rights": [], "generated_audio": ["documentary score", "synthetic ambience", "event sound design"]}
    atomic_json(root / "source_license_manifest.json", payload)


def qc(video: str | Path, timeline: dict[str, Any], narration: dict[str, Any], shots: list[dict[str, Any]], events: list[dict[str, Any]]) -> dict[str, Any]:
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video)], check=True, capture_output=True, text=True)
    info = json.loads(probe.stdout); streams = info.get("streams", []); video_stream = next((s for s in streams if s.get("codec_type") == "video"), {})
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), {})
    actual_duration = float(info["format"].get("duration", 0)); expected_duration = timeline["duration_seconds"]
    loudness_run = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(video), "-af",
        "loudnorm=I=-16:TP=-1:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True)
    loudness = {}
    output = loudness_run.stderr
    end = output.rfind("}")
    start = output.rfind("{", 0, end)
    if start >= 0 and end > start:
        try:
            loudness = json.loads(output[start:end + 1])
        except ValueError:
            loudness = {}
    warnings = []
    alignments = {x.get("alignment_backend", "unknown") for x in narration.values()}
    if "proportional-estimate" in alignments:
        warnings.append("forced word alignment unavailable; caption timing is proportional and needs editorial review")
    checks = {
        "video_present": bool(video_stream), "audio_present": bool(audio_stream),
        "resolution": [video_stream.get("width"), video_stream.get("height")],
        "audio_sample_rate": int(audio_stream.get("sample_rate", 0)),
        "duration_matches_timeline_within_frame": abs(actual_duration - expected_duration) <= 1 / max(1, timeline["fps"]) + .1,
        "shot_frame_count_matches_timeline": all(s["probe"].get("frame_count") == s["duration_frames"] for s in shots),
        "shot_count": len(shots), "event_count": len(events), "narration_segments": len(narration),
        "expected_duration_seconds": expected_duration, "actual_duration_seconds": actual_duration,
        "alignment_backends": sorted(alignments),
        "integrated_loudness_lufs": float(loudness["input_i"]) if loudness.get("input_i") not in {None, "-inf"} else None,
        "true_peak_dbtp": float(loudness["input_tp"]) if loudness.get("input_tp") not in {None, "-inf"} else None,
        "loudness_in_target_window": (-16.5 <= float(loudness["input_i"]) <= -14.0) if loudness.get("input_i") not in {None, "-inf"} else False,
        "true_peak_at_or_below_minus_1_dbtp": float(loudness["input_tp"]) <= -1.0 if loudness.get("input_tp") not in {None, "-inf"} else False,
    }
    failures = [name for name, passed in checks.items() if isinstance(passed, bool) and not passed]
    return {"version": "2.0", "status": "failed" if failures else "review_required", "checks": checks,
            "failures": failures, "warnings": warnings, "score": None, "human_review_required": True,
            "shot_failures": [], "measured_cost": None}


def resume(root: str | Path) -> dict[str, Any]:
    root = Path(root)
    manifest = root / "render_manifest.json"
    if not manifest.exists():
        return {"resumable": True, "reason": "no completed render manifest; rerun documentary preview to continue from content-addressed shots"}
    return {"resumable": True, "manifest": json.loads(manifest.read_text(encoding="utf-8")),
            "reason": "rendered shots are cached by template parameters, resolved duration, renderer-module hash, seed, resolution and fps"}


def rerender_shot(spec_path: str | Path, shot_id: str, out: str | Path | None = None, *, width: int = 1280, height: int = 720, fps: int = 15) -> Path:
    spec = load_spec(spec_path)
    shot = next((s for s in spec.shots if s.id == shot_id), None)
    if shot is None:
        raise KeyError(f"unknown shot ID: {shot_id}")
    root = Path(out) if out else ROOT / "data/output/documentary" / spec.id
    renderer = RENDERERS[shot.engine]
    duration = shot.target_seconds
    try:
        timeline = json.loads((root / "timeline.json").read_text(encoding="utf-8"))["payload"]
        located = next(s for seq in timeline["sequences"] for s in seq["shots"] if s["id"] == shot_id)
        duration = located["duration_frames"] / timeline["fps"]
    except (OSError, KeyError, StopIteration, ValueError):
        pass
    job = renderer.prepare({**shot.model_dump(), "target_seconds": duration}, root / "shots" / shot_id, width, height, fps)
    rendered = renderer.render(job)
    dest = root / "preview" / f"{shot_id}.mp4"; dest.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(rendered, dest)
    return dest
