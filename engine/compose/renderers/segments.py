"""segments renderer: Manim components on a shared 16:9 chrome (lessons, LeetCode explainers).

Each segment is rendered by engine/compose/scene.py in its own process (cached by plan +
engine sources), then concatenated and muxed with the narration, SFX and music bed.
"""
from __future__ import annotations

import concurrent.futures as cf
import fnmatch
import json
import math

from engine.compose import artwork, audio, publish, verify, voice
from engine.compose.components import REGISTRY
from engine.compose.manim_run import probe_seconds, render_scene, sources_digest
from engine.compose.schema import ComposeSpec

SR = voice.SR


def log(msg):
    print(msg, flush=True)


# ------------------------------------------------------------------ timing
def frames(t, fps):
    return math.ceil(t * fps) / fps


def resolve(ref: str, starts: dict) -> float:
    lid, _, off = ref.partition("+")
    return starts[lid] + (float(off) if off else 0.0)


def timeline(spec: ComposeSpec, seg, fps):
    reg = REGISTRY[seg.kind]
    tm = spec.timing
    t, lines = tm.lead, []
    for ln in seg.lines:
        a = voice.tts(ln.say, spec.voice.id, spec.voice.speed, spec.voice.pronounce)
        d = len(a) / SR
        lines.append({"id": ln.id, "text": ln.say, "audio": a, "start": t, "end": t + d})
        t += max(d, reg.get("min_line", 0), ln.hold) + tm.gap
    starts = {l["id"]: l["start"] for l in lines}
    moments = {"start": lines[0]["start"], **{k: round(v, 3) for k, v in starts.items()}}
    if seg.kind == "code_show":   # code.N shows on the Nth line unless an item names its line
        for k, item in enumerate(seg.model_extra["codes"]):
            moments[f"code.{k}"] = round(starts[item.get("line") or lines[min(k, len(lines) - 1)]["id"]], 3)
    for m, ref in seg.cues.items():
        moments[m] = round(resolve(ref, starts), 3)
    total = max(lines[-1]["end"], lines[-1]["start"] + seg.lines[-1].hold) + tm.tail
    if reg.get("hold") and reg["hold"][0] in moments:
        total = max(total, moments[reg["hold"][0]] + reg["hold"][1])
    events = [("whoosh_s", 0.05, 0.18)]
    for pattern, name, gain, off in reg.get("sfx", []):
        events += [(name, moments[m] + off, gain) for m in moments if fnmatch.fnmatchcase(m, pattern)]
    return {"lines": lines, "moments": moments, "line_ends": {l["id"]: round(l["end"], 3) for l in lines},
            "total": frames(total, fps), "sfx": events}


def thumbnail(spec, folder, ctx):
    if spec.thumbnail.layout == "headline_code_9x16":
        artwork.cover_code_9x16(spec, [folder / f"{spec.output.file_title}_cover_9x16.png", folder / "youtube_thumbnail_9x16.png"])
    else:
        artwork.thumbnail(spec, folder / "youtube_thumbnail_16x9.png", folder / "youtube_thumbnail_16x9.jpg")


def run(spec: ComposeSpec, ctx):
    reel = spec.format == "reel_9x16"
    aspect = 9 / 16 if reel else 16 / 9
    width, fps = ((540 if reel else 854), 15) if ctx.preview else ((1080 if reel else 1920), spec.output.fps)
    folder = ctx.folder
    checks = verify.all_code(spec, log)
    if spec.thumbnail and "thumbnail" in ctx.what:
        thumbnail(spec, folder, ctx)
        log("thumbnail written")

    tls = []
    for k, seg in enumerate(spec.segments):
        tl = timeline(spec, seg, fps)
        tls.append((f"{k:02d}_{seg.kind}", seg, tl))
        log(f"timeline {k:02d} {seg.kind:<20} {tl['total']:6.1f}s")
    grand = sum(tl["total"] for _, _, tl in tls)
    log(f"planned length {grand / 60:.2f} min")

    def texts(info):
        cues = [(s["offset"] + v["start"], s["offset"] + v["end"], v["text"]) for s in info for v in s["tl"]["lines"]]
        chapters = [(0 if k == 0 else s["offset"], s["seg"].chapter) for k, s in enumerate(info)]
        publish.write_texts(spec, folder, cues, chapters)

    if "video" not in ctx.what:
        info, o = [], 0.0
        for name, seg, tl in tls:
            info.append({"name": name, "seg": seg, "tl": tl, "offset": o})
            o += tl["total"]
        if "metadata" in ctx.what:
            texts(info)
        return folder

    work = ctx.work
    bg = work / "bg.png"
    (artwork.reel_background(spec).convert("RGB") if reel else artwork.background(spec)).save(bg)
    fracs, o = [], 0.0
    for _, _, tl in tls:
        fracs.append(round(o / grand, 5))
        o += tl["total"]
    common = {"palette": spec.brand.palette(), "syntax": spec.brand.syntax_palette(),
              "fonts": {"sans": spec.brand.fonts.sans, "mono": spec.brand.fonts.mono},
              "header": spec.brand.header.model_dump(), "handle": spec.brand.handle, "bg_path": str(bg),
              "grand_total": round(grand, 3), "chapter_fracs": fracs,
              "solution_code": spec.solution.code if spec.solution else None, "format": spec.format}
    plans, o = {}, 0.0
    for k, (name, seg, tl) in enumerate(tls):
        plans[name] = {**common, **(seg.model_extra or {}), "checks": checks.get(k, {}), "kind": seg.kind, "label": seg.label, "chapter": seg.chapter,
                       "lines": [ln.model_dump() for ln in seg.lines], "moments": tl["moments"],
                       "line_ends": tl["line_ends"], "total": tl["total"], "offset": round(o, 3), "index": k,
                       "captions": [c for v in tl["lines"] for c in publish.chunk_caption(v["text"], v["start"], v["end"])]
                       if reel else []}
        o += tl["total"]

    src = sources_digest()
    todo = {n: p for n, p in plans.items() if not ctx.kinds or p["kind"] in ctx.kinds}
    results = {}
    with cf.ThreadPoolExecutor(max_workers=ctx.jobs) as ex:
        futs = [ex.submit(render_scene, work / n, "scene.py", "ComposeSegment", p, width, aspect, fps, src)
                for n, p in todo.items()]
        for f in cf.as_completed(futs):
            path, status = f.result()
            results[path.parent.name] = path
            log(f"segment {path.parent.name}: {status} ({len(results)}/{len(todo)})")
    if ctx.kinds:
        return work

    info, o = [], 0.0
    for name, seg, tl in tls:
        dur = probe_seconds(results[name], fps)
        info.append({"name": name, "seg": seg, "tl": tl, "offset": o, "dur": dur})
        o += dur
    log(f"actual length {o / 60:.2f} min")
    (work / "concat.txt").write_text("".join(f"file '{results[s['name']]}'\n" for s in info))
    wav = work / "mix.wav"
    audio.mix(spec, o, [(s["offset"] + v["start"], v["audio"]) for s in info for v in s["tl"]["lines"]],
              [(n, s["offset"] + t, g) for s in info for n, t, g in s["tl"]["sfx"]], wav)
    out = (work / "preview.mp4") if ctx.preview else (folder / f"{spec.output.file_title}.mp4")
    publish.mux(["-f", "concat", "-safe", "0", "-i", str(work / "concat.txt")], wav, out, fps, ctx.preview)
    if "metadata" in ctx.what:
        texts(info)
    if not ctx.preview:
        (folder / "timeline.json").write_text(json.dumps(
            [{"name": s["name"], "offset": round(s["offset"], 3), "duration": round(s["dur"], 3)} for s in info], indent=2))
        publish.append_index(spec, folder, out)
    return out
