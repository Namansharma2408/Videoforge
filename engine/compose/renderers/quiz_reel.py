"""quiz_reel renderer (9:16): one multiple-choice code question.

quiz block:
  pill, footer                       chrome text ("HTML QUIZ  ·  01/20", "HTML QUIZ IN 20 SECONDS  ·  @handle")
  question, code[], filename, language ("auto" = html if the line has "<", else css; or python)
  options[4], answer (0-3), rule, fix[], next
  hook[], reveal[], outro[]          narration lines; the first reveal line is captioned in the accent colour
  countdown_seconds (3), labels {hook, think, reveal, takeaway, lock_in, why, fix, save, up_next}
  chapter_names [4]                  chapters.txt names for hook / think / reveal / takeaway
Timing: options appear as the hook ends, then a countdown, the reveal, the explanation card and the
"up next" card. Thumbnail layout: quiz_cover_9x16.
"""
from __future__ import annotations

import json

from engine.compose import artwork, audio, publish, voice
from engine.compose.manim_run import render_scene
from engine.compose.schema import ComposeSpec

SR = voice.SR
LABELS = {"hook": "HOOK", "think": "THINK", "reveal": "REVEAL", "takeaway": "TAKEAWAY", "lock_in": "Lock in your answer",
          "why": "WHY?", "fix": "FIX / USE", "save": "SAVE THIS", "up_next": "UP NEXT"}
CHAPTERS = ["HOOK", "THINK", "REVEAL", "TAKEAWAY + NEXT"]


def timeline(spec: ComposeSpec, q: dict) -> dict:
    gap, segs = 0.22, []

    def lay(section, sentences, t):
        for s in sentences:
            a = voice.tts(s, spec.voice.id, spec.voice.speed, spec.voice.pronounce)
            segs.append({"section": section, "text": s, "audio": a, "start": t, "end": t + len(a) / SR})
            t += len(a) / SR + gap
        return t - gap

    t_question = 0.45
    hook_end = lay("hook", q["hook"], 0.5)
    code_done = t_question + 0.6 + 0.45 + min(1.8, 0.35 + 0.35 * len(q["code"]))
    t_options = max(code_done + 0.1, hook_end - 0.9)
    t_countdown = max(hook_end + 0.2, t_options + 1.2)
    t_reveal = t_countdown + q.get("countdown_seconds", 3) + 0.4
    reveal_end = lay("reveal", q["reveal"], t_reveal + 0.15)
    rs = [s for s in segs if s["section"] == "reveal"]
    t_explain = rs[1]["start"] - 0.1 if len(rs) > 1 else t_reveal + 1.2
    t_outro = reveal_end + 0.45
    outro_end = lay("outro", q["outro"], t_outro + 0.25)
    total = round(outro_end + 1.1, 2)
    captions = []
    for s in segs:
        parts = publish.chunk_caption(s["text"], s["start"], s["end"])
        if rs and s is rs[0]:
            for p in parts:
                p["accent"] = True
        captions += parts
    cd0 = t_countdown + 0.2
    step = (t_reveal - 0.4 - cd0) / q.get("countdown_seconds", 3)
    sfx = [("whoosh", t_options - 0.05, 0.35)] + [("tick", cd0 + k * step, 0.5) for k in range(q.get("countdown_seconds", 3))]
    sfx += [("ding", t_reveal, 0.45), ("pop", t_explain, 0.35), ("whoosh_l", t_outro - 0.05, 0.3)]
    return {"segments": segs, "captions": captions, "sfx": sfx, "t_question": t_question,
            "t_options": round(t_options, 3), "t_countdown": round(t_countdown, 3), "t_reveal": round(t_reveal, 3),
            "t_explain": round(t_explain, 3), "t_outro": round(t_outro, 3), "total": total}


def thumbnail(spec, folder, ctx):
    artwork.quiz_cover_9x16(spec, spec.quiz, [folder / f"{spec.output.file_title}_cover_9x16.png",
                                              folder / "youtube_thumbnail_9x16.png"])


def run(spec: ComposeSpec, ctx):
    q, folder, work = spec.quiz, ctx.folder, ctx.work
    if spec.thumbnail and "thumbnail" in ctx.what:
        thumbnail(spec, folder, ctx)
    tl = timeline(spec, q)
    print(f"reel length {tl['total']:.1f}s", flush=True)
    names = q.get("chapter_names", CHAPTERS)
    chapters = list(zip([1, tl["t_options"], tl["t_reveal"], tl["t_outro"]], names))
    cues = [(s["start"], s["end"], s["text"]) for s in tl["segments"]]
    if "video" not in ctx.what:
        if "metadata" in ctx.what:
            publish.write_texts(spec, folder, cues, chapters)
        return folder

    bg = work / "bg.png"
    artwork.reel_background(spec).convert("RGB").save(bg)
    plan = {"palette": spec.brand.palette(), "syntax": spec.brand.syntax_palette(), "handle": spec.brand.handle,
            "fonts": {"sans": spec.brand.fonts.sans, "mono": spec.brand.fonts.mono}, "bg_path": str(bg),
            "labels": {**LABELS, **q.get("labels", {})},
            **{k: q[k] for k in ("pill", "footer", "question", "code", "filename", "options", "answer", "rule", "fix", "next")},
            "language": q.get("language", "auto"), "countdown_seconds": q.get("countdown_seconds", 3),
            **{k: v for k, v in tl.items() if k not in ("segments", "sfx")}}
    width, fps = (540, 15) if ctx.preview else (1080, spec.output.fps)
    silent, status = render_scene(work / "scene", "quiz_reel_scene.py", "QuizReel", plan, width, 9 / 16, fps)
    print(f"scene {status}", flush=True)
    wav = work / "mix.wav"
    audio.mix(spec, tl["total"], [(s["start"], s["audio"]) for s in tl["segments"]], tl["sfx"], wav)
    out = (work / "preview.mp4") if ctx.preview else folder / f"{spec.output.file_title}.mp4"
    publish.mux(["-i", str(silent)], wav, out, fps, ctx.preview)
    if ctx.preview:
        return out
    if "metadata" in ctx.what:
        publish.write_texts(spec, folder, cues, chapters)
    (folder / "timeline.json").write_text(json.dumps({**plan, "segments": [
        {k: v for k, v in s.items() if k != "audio"} for s in tl["segments"]]}, indent=2), encoding="utf-8")
    publish.append_index(spec, folder, out)
    return out
