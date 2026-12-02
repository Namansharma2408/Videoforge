"""quiz_long renderer (16:9): intro, N timed questions, results, end card.

quiz block:
  topic ("HTML"), brand (header pill), language ("auto"/"python"/...), countdown_seconds (5)
  intro[4]   lines: welcome, rules (cards appear), score prompt, "go" (pill appears)
  outro[5]   lines: wrap-up, tiers appear, more tiers, comment prompt (bubble), subscribe (end card)
  questions: [{topic, question, code[], filename, options[], answer, rule, fix[], hook[], reveal[]}]
  labels:    overrides for every word on screen (see LABELS; {n} {total} {topic} are filled in)
Every segment renders in its own Manim process (cached), then everything is concatenated.
Thumbnail layout: quiz_score_16x9. The last ~13 s stay on the end card for YouTube end screens.
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import math

from engine.compose import artwork, audio, publish, voice
from engine.compose.manim_run import probe_seconds, render_scene, sources_digest
from engine.compose.schema import ComposeSpec

SR = voice.SR
LABELS = {
    "header_sub": "{total} QUESTIONS", "intro_kicker": "THE ULTIMATE", "intro_line1": "{total} {topic}",
    "intro_line2": "QUESTIONS", "intro_sub": "Most developers miss at least five. Can you score {total}/{total}?",
    "intro_cards": [["5", "SECONDS", "for each question"], ["A–D", "PICK ONE", "before the timer ends"],
                    ["#", "KEEP SCORE", "comment it at the end"]],
    "go": "LET'S GO", "question": "QUESTION {n:02d}", "lock_in": "LOCK IN YOUR ANSWER", "pause": "PAUSE IF YOU NEED MORE TIME",
    "why": "WHY?", "fix": "FIX / USE", "results_kicker": "RESULTS", "results_title": "How did you do?",
    "tiers": [["20", "{topic} MASTER", "accent"], ["15–19", "PRO", "#FF6B7D"], ["10–14", "SOLID", "#C8C8D0"],
              ["0–9", "KEEP PRACTISING", "muted"]],
    "tier_score": "{score} / {total}", "comment": "COMMENT YOUR SCORE", "comment_big": "__ / {total}",
    "end_kicker": "THANKS FOR PLAYING", "end_line1": "Subscribe for", "end_line2": "more quizzes", "button": "SUBSCRIBE",
    "status_intro": "GET READY", "status_question": "QUESTION {n:02d} / {total}", "status_outro": "RESULTS",
    "section_intro": "INTRO", "section_outro": "YOUR SCORE",
    "chapter_intro": "Intro and how to play", "chapter_question": "Q{n}. {title}", "chapter_outro": "Results: what is your score?",
}


def _fmt(v, total, topic):
    """Fill {total} and {topic}; per-use placeholders ({n}, {score}) stay for the scene."""
    if isinstance(v, str):
        return v.replace("{total}", str(total)).replace("{topic}", topic)
    if isinstance(v, list):
        return [_fmt(x, total, topic) for x in v]
    return v


def frames(t, fps):
    return math.ceil(t * fps) / fps


def lay(spec, segs, section, sentences, t, gap=0.24):
    for s in sentences:
        a = voice.tts(s, spec.voice.id, spec.voice.speed, spec.voice.pronounce)
        segs.append({"section": section, "text": s, "audio": a, "start": t, "end": t + len(a) / SR})
        t += len(a) / SR + gap
    return t - gap


def intro_tl(spec, q, fps):
    segs = []
    end = lay(spec, segs, "intro", q["intro"], 0.6)
    return {"kind": "intro", "segments": segs, "t_rules": round(segs[1]["start"], 3), "t_go": round(segs[3]["start"] - 0.1, 3),
            "total": frames(end + 0.9, fps), "sfx": [("whoosh", 0.2, 0.3)]}


def question_tl(spec, qq, cd, fps):
    segs = []
    t_question = 0.35
    hook_end = lay(spec, segs, "hook", qq["hook"], 0.45)
    code_done = t_question + 0.5 + 0.4 + min(1.6, 0.35 + 0.3 * len(qq["code"]))
    t_options = max(code_done + 0.1, hook_end - 1.4)
    t_countdown = max(hook_end + 0.35, t_options + 1.1)
    t_reveal = t_countdown + cd + 0.4
    reveal_end = lay(spec, segs, "reveal", qq["reveal"], t_reveal + 0.2)
    rs = [s for s in segs if s["section"] == "reveal"]
    t_explain = rs[1]["start"] - 0.1 if len(rs) > 1 else t_reveal + 1.2
    total = frames(reveal_end + 1.25, fps)
    cd0 = t_countdown + 0.2
    step = (t_reveal - 0.4 - cd0) / cd
    sfx = [("whoosh_s", t_options - 0.05, 0.3)] + [("tick", cd0 + k * step, 0.45) for k in range(cd)]
    sfx += [("ding", t_reveal, 0.42), ("pop", t_explain, 0.3), ("whoosh_s", total - 0.45, 0.22)]
    return {"kind": "question", "segments": segs, "t_question": t_question, "t_options": round(t_options, 3),
            "t_countdown": round(t_countdown, 3), "t_reveal": round(t_reveal, 3), "t_explain": round(t_explain, 3),
            "total": total, "sfx": sfx}


def outro_tl(spec, q, fps):
    segs = []
    end = lay(spec, segs, "outro", q["outro"], 0.5)
    t_end = segs[4]["start"] - 0.2
    return {"kind": "outro", "segments": segs, "t_tiers": round(segs[1]["start"] - 0.1, 3),
            "t_comment": round(segs[3]["start"] - 0.1, 3), "t_end": round(t_end, 3),
            "total": frames(max(end + 1.0, t_end + 13.0), fps), "sfx": [("whoosh", 0.15, 0.3), ("ding", segs[3]["start"], 0.25)]}


def thumbnail(spec, folder, ctx):
    q = spec.quiz
    code = spec.thumbnail.code or q["questions"][int(spec.thumbnail.get("sample", 1)) - 1]["code"]
    artwork.quiz_score_16x9(spec, code, q.get("language", "auto"), folder / "youtube_thumbnail_16x9.png",
                            folder / "youtube_thumbnail_16x9.jpg")


def run(spec: ComposeSpec, ctx):
    q, folder, work = spec.quiz, ctx.folder, ctx.work
    qs, n = q["questions"], len(q["questions"])
    width, fps = (854, 15) if ctx.preview else (1920, spec.output.fps)
    cd = int(q.get("countdown_seconds", 5))
    lb = {k: _fmt(v, n, q["topic"]) for k, v in {**LABELS, **q.get("labels", {})}.items()}
    if spec.thumbnail and "thumbnail" in ctx.what:
        thumbnail(spec, folder, ctx)

    tls = [("00_intro", intro_tl(spec, q, fps), None)]
    for k, qq in enumerate(qs, 1):
        tls.append((f"q{k:02d}", question_tl(spec, qq, cd, fps), k))
    tls.append(("99_outro", outro_tl(spec, q, fps), None))
    grand = sum(t["total"] for _, t, _ in tls)
    print(f"planned length {grand / 60:.2f} min", flush=True)

    def chapters_of(info):
        out = []
        for s in info:
            kind = s["tl"]["kind"]
            name = lb["chapter_intro"] if kind == "intro" else lb["chapter_outro"] if kind == "outro" else \
                lb["chapter_question"].format(n=s["n"], title=qs[s["n"] - 1]["topic"])
            out.append((s["offset"], name))
        return out

    def texts(info):
        cues = [(s["offset"] + v["start"], s["offset"] + v["end"], v["text"]) for s in info for v in s["tl"]["segments"]]
        publish.write_texts(spec, folder, cues, chapters_of(info))

    if "video" not in ctx.what:
        info, o = [], 0.0
        for name, tl, k in tls:
            info.append({"name": name, "tl": tl, "n": k, "offset": o})
            o += tl["total"]
        if "metadata" in ctx.what:
            texts(info)
        return folder

    bg = work / "bg.png"
    artwork.background(spec).save(bg)
    common = {"palette": spec.brand.palette(), "syntax": spec.brand.syntax_palette(), "handle": spec.brand.handle,
              "fonts": {"sans": spec.brand.fonts.sans, "mono": spec.brand.fonts.mono}, "labels": lb,
              "language": q.get("language", "auto"), "bg_path": str(bg), "grand_total": round(grand, 3),
              "n_questions": n, "brand": q.get("brand", f"{q['topic']} QUIZ"), "topic": q["topic"]}
    plans, o = {}, 0.0
    for name, tl, k in tls:
        plan = {**common, **{a: b for a, b in tl.items() if a not in ("segments", "sfx")}, "offset": round(o, 3),
                "current": k or (0 if tl["kind"] == "intro" else n + 1)}
        if tl["kind"] == "question":
            qq = qs[k - 1]
            plan.update({"status": lb["status_question"].format(n=k), "section_label": qq["topic"].upper(),
                         **{f: qq[f] for f in ("question", "code", "filename", "options", "answer", "rule", "fix")},
                         "countdown_seconds": cd})
        elif tl["kind"] == "intro":
            plan.update({"status": lb["status_intro"], "section_label": lb["section_intro"]})
        else:
            plan.update({"status": lb["status_outro"], "section_label": lb["section_outro"]})
        plans[name] = plan
        o += tl["total"]

    src, results = sources_digest(), {}
    with cf.ThreadPoolExecutor(max_workers=ctx.jobs) as ex:
        futs = {ex.submit(render_scene, work / name, "quiz_long_scene.py", "LongSegment", p, width, 16 / 9, fps, src): name
                for name, p in plans.items()}
        for f in cf.as_completed(futs):
            path, status = f.result()
            results[futs[f]] = path
            print(f"segment {futs[f]}: {status} ({len(results)}/{len(plans)})", flush=True)

    info, o = [], 0.0
    for name, tl, k in tls:
        dur = probe_seconds(results[name], fps)
        info.append({"name": name, "tl": tl, "n": k, "offset": o, "dur": dur})
        o += dur
    (work / "concat.txt").write_text("".join(f"file '{results[s['name']]}'\n" for s in info))
    wav = work / "mix.wav"
    audio.mix(spec, o, [(s["offset"] + v["start"], v["audio"]) for s in info for v in s["tl"]["segments"]],
              [(nm, s["offset"] + t, g) for s in info for nm, t, g in s["tl"]["sfx"]], wav)
    out = (work / "preview.mp4") if ctx.preview else folder / f"{spec.output.file_title}.mp4"
    publish.mux(["-f", "concat", "-safe", "0", "-i", str(work / "concat.txt")], wav, out, fps, ctx.preview)
    if ctx.preview:
        return out
    if "metadata" in ctx.what:
        texts(info)
    (folder / "timeline.json").write_text(json.dumps([{"name": s["name"], "offset": round(s["offset"], 3),
                                                       "duration": round(s["dur"], 3)} for s in info], indent=2))
    publish.append_index(spec, folder, out)
    return out
