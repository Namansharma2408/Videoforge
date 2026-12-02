"""top5_reel renderer (9:16): ranked countdown #5 -> #1 with logos/flags, per-item backdrops, a tension
beat before #1 (music drop), final ranking and comment CTA.

top5 block:
  topic, theme (code|terminal|neural|circuit|game|speed|data...), accent (#hex), seed (backdrop RNG)
  hook[], outro[]   narration; items: [{rank, name, logo, color, tag, chips[], line, snippet[]?, photo?, place?}]
                    rank 1's line is split at the first ", " into the tension line and the reveal
  footer, confetti [#hex...], labels {top, five, wait, final, cta, thumb_top, thumb_wait}
Assets: logos/photos come from `python main.py fetch SPEC` (assets/images/top5). Thumbnail layout: top5_cover_9x16.
YouTube/Instagram templates may use {listing} ("#5 Go: Google, 2009" lines) and {credits} (photo credits).
"""
from __future__ import annotations

import json
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter

from engine.compose import audio, publish, voice
from engine.compose.artwork import font as _font
from engine.compose.assets import TOP5_DIR, TOP5_PHOTOS, logo, logo_path, safe_name
from engine.compose.manim_run import render_scene
from engine.compose.schema import ComposeSpec

SR = voice.SR
W, H = 1080, 1920
LOGO_CY = int(H / 2 - 1.55 * 120)  # logo centre in pixels (scene y = 1.55)
LABELS = {"top": "TOP", "five": "5", "wait": "WAIT FOR #1", "final": "FINAL RANKING", "cta": "COMMENT YOUR #1",
          "thumb_top": "TOP 5", "thumb_wait": "WAIT FOR IT", "chapter_hook": "HOOK", "chapter_final": "FINAL RANKING"}
FONTS: dict = {}


def font(name, size):
    return _font(FONTS[name], size)


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def lum(c):
    r, g, b = [x / 255 for x in c]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ui_color(hex_col, fallback):
    """Readable accent on dark backgrounds: lift dark brand colours, swap near-greys for the reel accent."""
    c = hexrgb(hex_col)
    if max(c) - min(c) < 30:
        c = hexrgb(fallback)
    while lum(c) < 0.42:
        c = tuple(int(x + (255 - x) * 0.18) for x in c)
    return "#%02X%02X%02X" % c


# --------------------------------------------------------------- timeline
def timeline(spec: ComposeSpec, reel: dict) -> dict:
    gap, segs, caps = 0.14, [], []

    def say(section, text, t, accent_first=False):
        a = voice.tts(text, spec.voice.id, spec.voice.speed, spec.voice.pronounce)
        seg = {"section": section, "text": text, "audio": a, "start": t, "end": t + len(a) / SR}
        segs.append(seg)
        parts = publish.chunk_caption(text, seg["start"], seg["end"], max_words=4)
        if accent_first:
            parts[0]["accent"] = True
        caps.extend(parts)
        return seg["end"]

    t = 0.3
    for line in reel["hook"]:
        t = say("hook", line, t) + gap
    t_items = []
    t += 0.35
    for it in sorted(reel["items"], key=lambda x: -x["rank"]):
        if it["rank"] == 1:
            pre, post = it["line"].split(", ", 1)
            t += 0.25
            t_tension = t + 0.5
            end = say("rank1_pre", pre + "...", t_tension)
            t_start = end + 0.55
            end = say("item", post, t_start + 0.2, accent_first=True)
            t_items.append({"rank": 1, "t_tension": round(t_tension, 3), "t_start": round(t_start, 3), "t_end": round(end, 3)})
        else:
            t_start = t
            end = say("item", it["line"], t_start + 0.25, accent_first=True)
            t_items.append({"rank": it["rank"], "t_start": round(t_start, 3), "t_end": round(end, 3)})
        t = end + 0.4
    t_outro = t + 0.1
    t = t_outro + 0.35
    for line in reel["outro"]:
        t = say("outro", line, t) + gap
    total = round(max(t + 1.0, t_outro + 4.2), 2)
    sfx = []
    for ti in t_items:
        sfx += [("whoosh_s", ti["t_start"] - 0.45, 0.22), ("pop", ti["t_start"] + 0.12, 0.25)]
        if ti["rank"] == 1:
            sfx.append(("ding", ti["t_start"] + 0.05, 0.3))
    sfx.append(("whoosh_l", t_outro - 0.45, 0.2))
    return {"segments": segs, "captions": caps, "items": t_items, "t_outro": round(t_outro, 3), "total": total, "sfx": sfx}


# --------------------------------------------------------------- backgrounds
def radial(img, center, radius, color, alpha):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    steps = 40
    for i in range(steps, 0, -1):
        r = radius * i / steps
        d.ellipse([center[0] - r, center[1] - r, center[0] + r, center[1] + r], fill=(*color, int(alpha * 255 * (1 - i / steps) ** 1.6)))
    return Image.alpha_composite(img, layer.filter(ImageFilter.GaussianBlur(radius / 10)))


def pattern(theme, color, rng, snippets):
    """Faint themed texture: code rain, terminal prompts, neural net, circuit traces, grid..."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    c = (*color, 34)
    if theme in ("code", "terminal"):
        f = font("mono", 30)
        words = snippets or ["const x = 42;"]
        pre = "$ " if theme == "terminal" else ""
        for y in range(40, H, 58):
            x = rng.randint(-200, 40)
            d.text((x, y), pre + "   ".join(rng.choice(words) for _ in range(4)), font=f, fill=(*color, rng.randint(14, 40)))
        layer = layer.rotate(-8 if theme == "code" else 0, resample=Image.BICUBIC)
    elif theme == "neural":
        pts = [(rng.randint(0, W), rng.randint(0, H)) for _ in range(70)]
        for p in pts:
            for q in pts:
                if p < q and math.dist(p, q) < 260:
                    d.line([p, q], fill=(*color, 26), width=2)
        for p in pts:
            d.ellipse([p[0] - 6, p[1] - 6, p[0] + 6, p[1] + 6], fill=(*color, 60))
    elif theme == "circuit":
        for _ in range(60):
            x, y = rng.randrange(0, W, 40), rng.randrange(0, H, 40)
            for _ in range(rng.randint(2, 5)):
                nx, ny = (x + rng.choice([-1, 1]) * rng.randint(2, 6) * 40, y) if rng.random() < 0.5 else (x, y + rng.choice([-1, 1]) * rng.randint(2, 6) * 40)
                d.line([(x, y), (nx, ny)], fill=c, width=4)
                x, y = nx, ny
            d.ellipse([x - 9, y - 9, x + 9, y + 9], outline=(*color, 70), width=4)
    elif theme == "game":
        for y in range(0, H, 90):
            for x in range(0, W, 90):
                if rng.random() < 0.22:
                    d.rectangle([x + 8, y + 8, x + 82, y + 82], outline=(*color, rng.randint(18, 50)), width=4)
    elif theme == "speed":
        for _ in range(90):
            x, y, ln = rng.randint(-300, W), rng.randint(0, H), rng.randint(120, 520)
            d.line([(x, y), (x + ln, y - ln * 0.35)], fill=(*color, rng.randint(15, 45)), width=rng.choice([2, 3, 5]))
    else:  # data, cloud, web, mobile: dot grid
        for y in range(30, H, 60):
            for x in range(30, W, 60):
                d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(*color, 40))
    return layer


def vignette(img, strength=0.75):
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).ellipse([-W * 0.35, -H * 0.2, W * 1.35, H * 1.2], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(220))
    dark = Image.new("RGBA", (W, H), (0, 0, 0, int(255 * strength)))
    return Image.composite(img, Image.alpha_composite(img, dark), m)


def snippets_of(reel, *, hide_winner=False):
    return [snippet for item in reel["items"] if not hide_winner or item["rank"] != 1
            for snippet in item.get("snippet", [])]


def tech_bg(it, reel, rng):
    col = hexrgb(it["ui"])
    base = Image.new("RGBA", (W, H), (6, 6, 8, 255))
    top = Image.new("RGBA", (W, H), (*[int(x * 0.16) for x in col], 255))
    base = Image.composite(base, top, Image.linear_gradient("L").resize((W, H)))
    base = Image.alpha_composite(base, pattern(reel["theme"], col, rng,
                                              snippets_of(reel, hide_winner=it["rank"] != 1)))
    lg = Image.open(it["logo_path"]).convert("RGBA")
    s = 1250 / max(lg.size)
    lg = lg.resize((int(lg.width * s), int(lg.height * s)), Image.LANCZOS).rotate(-14, expand=True, resample=Image.BICUBIC)
    lg.putalpha(lg.getchannel("A").point(lambda v: int(v * 0.15)))
    ghost = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ghost.paste(lg, (W - lg.width // 2 - 140, H - lg.height // 2 - 360), lg)
    base = Image.alpha_composite(base, ghost.filter(ImageFilter.GaussianBlur(3)))
    base = radial(base, (W // 2, LOGO_CY), 720, col, 0.62)
    return vignette(base, 0.6)


def photo_bg(it):
    ph = Image.open(TOP5_PHOTOS / f"{safe_name(it['photo'])}.jpg").convert("RGB")
    s = max(W / ph.width, H / ph.height) * 1.02
    ph = ph.resize((int(ph.width * s), int(ph.height * s)), Image.LANCZOS)
    x0, y0 = (ph.width - W) // 2, (ph.height - H) // 2
    img = ph.crop((x0, y0, x0 + W, y0 + H)).convert("RGBA")
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(shade)
    for y in range(H):
        p = y / H
        a = 0.62 - 0.32 * math.sin(math.pi * min(1, p * 1.35)) if p < 0.74 else 0.45 + (p - 0.74) * 1.6
        d.line([(0, y), (W, y)], fill=(4, 4, 8, int(255 * min(0.9, max(0.25, a)))))
    img = Image.alpha_composite(img, shade)
    return vignette(Image.alpha_composite(img, Image.new("RGBA", (W, H), (*hexrgb(it["ui"]), 30))), 0.45)


def collage_bg(reel, rng, accent, darken=0.0, mystery=False, *, hide_winner=False):
    col = hexrgb(accent)
    base = Image.new("RGBA", (W, H), (6, 6, 8, 255))
    base = Image.alpha_composite(base, pattern(reel["theme"], col, rng,
                                              snippets_of(reel, hide_winner=hide_winner or mystery)))
    if not mystery:
        spots = [(170, 330), (900, 560), (140, 1350), (920, 1500), (560, 1760)]
        for (x, y), it in zip(spots, reel["items"]):
            if hide_winner and it["rank"] == 1:
                continue
            lg = Image.open(it["logo_path"]).convert("RGBA")
            s = 300 / max(lg.size)
            lg = lg.resize((int(lg.width * s), int(lg.height * s)), Image.LANCZOS).rotate(rng.randint(-20, 20), expand=True)
            lg.putalpha(lg.getchannel("A").point(lambda v: int(v * 0.45)))
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            layer.paste(lg, (x - lg.width // 2, y - lg.height // 2), lg)
            base = Image.alpha_composite(base, layer.filter(ImageFilter.GaussianBlur(5)))
    base = radial(base, (W // 2, 820), 760, col, 0.55 if not mystery else 0.75)
    if darken:
        base = Image.alpha_composite(base, Image.new("RGBA", (W, H), (0, 0, 0, int(255 * darken))))
    return vignette(base, 0.65)


# --------------------------------------------------------------- thumbnail
def draw_center(d, y, text, f, fill, stroke=0, stroke_fill=None):
    d.text(((W - d.textlength(text, font=f)) / 2, y), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)


def wrap(d, text, f, width):
    out, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) > width and cur:
            out.append(cur)
            cur = w
        else:
            cur = t
    return out + [cur]


def make_cover(reel, accent, paths, rng, lb, gold, white):
    img = collage_bg(reel, rng, accent, mystery=True).convert("RGBA")
    d = ImageDraw.Draw(img)
    draw_center(d, 70, lb["thumb_top"], font("black", 250), gold, 6, (10, 10, 12))
    fy = 350
    for ln in wrap(d, reel["topic"], font("black", 92), 980):
        draw_center(d, fy, ln, font("black", 92), white, 4, (10, 10, 12))
        fy += 100
    y = max(fy + 40, 600)
    for it in sorted(reel["items"], key=lambda x: -x["rank"]):
        rank = it["rank"]
        h = 150 if rank > 1 else 250
        col = hexrgb(it["ui"]) if rank > 1 else gold
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(layer).rounded_rectangle([60, y, W - 60, y + h], 28, fill=(12, 12, 17, 225), outline=col, width=5 if rank == 1 else 3)
        img = Image.alpha_composite(img, layer)
        d = ImageDraw.Draw(img)
        d.text((100, y + h / 2), f"#{rank}", font=font("black", 84 if rank > 1 else 130), fill=col, anchor="lm")
        if rank == 1:
            draw_center(d, y + 40, "?", font("black", 170), white)
            d.text((W - 100, y + h / 2), lb["thumb_wait"], font=font("black", 40), fill=gold, anchor="rm")
        else:
            lg = Image.open(it["logo_path"]).convert("RGBA")
            s = min(150 / lg.width, 100 / lg.height)
            lg = lg.resize((int(lg.width * s), int(lg.height * s)), Image.LANCZOS)
            img.paste(lg, (300 - lg.width // 2, int(y + h / 2 - lg.height / 2)), lg)
            d = ImageDraw.Draw(img)
            nf = font("black", 64)
            name = it["name"]
            while d.textlength(name, font=nf) > 560 and nf.size > 36:
                nf = font("black", nf.size - 4)
            d.text((410, y + h / 2), name, font=nf, fill=white, anchor="lm")
        y += h + 26
    out = img.convert("RGB")
    for p in paths:
        out.save(p)


# --------------------------------------------------------------- run
def prepare(spec: ComposeSpec):
    reel = json.loads(json.dumps(spec.top5))
    FONTS.clear()
    FONTS.update(spec.brand.font_files())
    accent = ui_color(reel["accent"], reel["accent"])
    for it in reel["items"]:
        source = it["logo"]
        it["logo_path"] = str(logo(source) if source.startswith("lucide:") else logo_path(source))
        it["is_flag"] = it["logo"].startswith("flag:")
        it["ui"] = ui_color(it["color"], accent)
    missing = [it["logo"] for it in reel["items"] if not os.path.exists(it["logo_path"])]
    if missing:
        raise FileNotFoundError(f"missing logos {missing}: run `python main.py fetch SPEC` first")
    return reel, accent


def extras(reel) -> dict:
    ranked = sorted(reel["items"], key=lambda x: -x["rank"])
    credits_db = json.loads((TOP5_DIR / "credits.json").read_text()) if (TOP5_DIR / "credits.json").exists() else {}
    photos = [it for it in reel["items"] if it.get("photo") and it["photo"] in credits_db]
    credits = ("\n\nPhoto credits (Wikimedia Commons):\n" + "\n".join(
        f"{it['place']}: {credits_db[it['photo']]['author'] or 'unknown'}, {credits_db[it['photo']]['license']}, "
        f"{credits_db[it['photo']]['url']}" for it in photos)) if photos else ""
    return {"listing": "\n".join(f"#{it['rank']} {it['name']}: {it['tag']}" for it in ranked), "credits": credits,
            "photo_note": "\n\nPhotos: Wikimedia Commons (credits in the YouTube description)." if photos else ""}


def thumbnail(spec, folder, ctx):
    reel, accent = prepare(spec)
    c = spec.brand.palette()
    lb = {**LABELS, **reel.get("labels", {})}
    make_cover(reel, accent, [folder / f"{spec.output.file_title}_cover_9x16.png", folder / "youtube_thumbnail_9x16.png"],
               random.Random(reel["seed"]), lb, hexrgb(c["gold"]), hexrgb(c["text"]))


def run(spec: ComposeSpec, ctx):
    reel, accent = prepare(spec)
    folder, work = ctx.folder, ctx.work
    lb = {**LABELS, **reel.get("labels", {})}
    c = spec.brand.palette()
    rng = random.Random(reel["seed"])
    for it in reel["items"]:  # backdrops first: the RNG sequence matches the cover's
        p = work / f"bg_{it['rank']}.png"
        (photo_bg(it) if it.get("photo") else tech_bg(it, reel, rng)).convert("RGB").save(p)
        it["bg_path"] = str(p)
    collage_bg(reel, rng, accent, hide_winner=True).convert("RGB").save(work / "bg_hook.png")
    collage_bg(reel, rng, c["gold"], darken=0.25, mystery=True).convert("RGB").save(work / "bg_tension.png")
    collage_bg(reel, rng, accent, darken=0.35).convert("RGB").save(work / "bg_outro.png")
    if spec.thumbnail and "thumbnail" in ctx.what:
        make_cover(reel, accent, [folder / f"{spec.output.file_title}_cover_9x16.png", folder / "youtube_thumbnail_9x16.png"],
                   rng, lb, hexrgb(c["gold"]), hexrgb(c["text"]))

    tl = timeline(spec, reel)
    print(f"reel length {tl['total']:.1f}s", flush=True)
    chapters = [(0, lb["chapter_hook"])] + [(ti["t_start"], f"#{ti['rank']}") for ti in tl["items"]] + [(tl["t_outro"], lb["chapter_final"])]
    cues = [(s["start"], s["end"], s["text"]) for s in tl["segments"]]
    if "video" not in ctx.what:
        if "metadata" in ctx.what:
            publish.write_texts(spec, folder, cues, chapters, extras(reel))
        return folder

    by_rank = {ti["rank"]: ti for ti in tl["items"]}
    items = [{k: it[k] for k in ("rank", "name", "tag", "chips", "logo_path", "is_flag", "ui", "bg_path")}
             | {k: it[k] for k in ("snippet", "place") if k in it} | by_rank[it["rank"]]
             for it in sorted(reel["items"], key=lambda x: -x["rank"])]
    plan = {"palette": c, "fonts": {"sans": spec.brand.fonts.sans, "mono": spec.brand.fonts.mono}, "labels": lb,
            "confetti": reel.get("confetti", ["#FF4D6D", "#4DD4FF", "#7CFF6B", "#B983FF"]),
            "topic": reel["topic"], "accent_ui": accent, "footer": reel.get("footer", spec.brand.handle),
            "hook_bg": str(work / "bg_hook.png"), "tension_bg": str(work / "bg_tension.png"), "outro_bg": str(work / "bg_outro.png"),
            "items": items, "captions": tl["captions"], "t_outro": tl["t_outro"], "total": tl["total"]}
    width, fps = (540, 15) if ctx.preview else (1080, spec.output.fps)
    silent, status = render_scene(work / "scene", "top5_scene.py", "Top5Reel", plan, width, 9 / 16, fps)
    print(f"scene {status}", flush=True)
    drop = next(ti["t_start"] for ti in tl["items"] if ti["rank"] == 1)
    wav = work / "mix.wav"
    audio.mix(spec, tl["total"], [(s["start"], s["audio"]) for s in tl["segments"]], tl["sfx"], wav, drop_at=drop)
    out = (work / "preview.mp4") if ctx.preview else folder / f"{spec.output.file_title}.mp4"
    publish.mux(["-i", str(silent)], wav, out, fps, ctx.preview)
    if ctx.preview:
        return out
    if "metadata" in ctx.what:
        publish.write_texts(spec, folder, cues, chapters, extras(reel))
    (folder / "timeline.json").write_text(json.dumps({**plan, "segments": [
        {k: v for k, v in s.items() if k != "audio"} for s in tl["segments"]]}, indent=2), encoding="utf-8")
    publish.append_index(spec, folder, out)
    return out
