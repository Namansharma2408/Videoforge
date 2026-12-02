"""documentary renderer (16:9): narrated photo documentary drawn frame by frame with Pillow.

documentary block: chapters -> scenes; each scene has "say" (narration sentences) and "v" (the visual).
Visual elements that land on a sentence take that sentence's index ("at"). Visual types: photo, title,
price, quote, numbers, engines, portraits, pagerank, googol, bullets, check, portal, cards, timeline, diagram, terminal,
fall, compare, end (+ automatic chapter cards and a closing animated subscribe slide; override with
"outro": {"say": [...], "handle": ..} or disable with "outro": null). Words on screen come from the
visual's own fields and the block's `labels`; photos from `images` (fetched by `python main.py fetch SPEC`) in
`photos_dir`. Colours: palette tokens bg, text, muted, gold, red, green, blue, panel.
YouTube description placeholders: {intro} {summary} {chapters} {sources} {credits} {series}.
Thumbnail layout: documentary_people (u2net cut-outs of `left`/`right` photo keys + big number).
"""
from __future__ import annotations

import json
import math
import multiprocessing as mp
import os
import re
import subprocess
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from engine.audio import music_gen
from engine.audio import sfx as SFX
from engine.compose import audio as AUDIO
from engine.compose import publish, voice
from engine.compose.schema import ComposeSpec

SR = voice.SR
W, H = 1920, 1080
FPS = 30
XF = 0.45  # crossfade between scenes (s)
IMG_DIR = Path("assets/images/history")

# palette (replaced from the spec in run())
BG = (10, 10, 14)
WHITE = (242, 242, 245)
MUTED = (165, 165, 175)
GOLD = (245, 184, 61)
RED = (255, 77, 77)
GREEN = (52, 211, 153)
BLUE = (96, 165, 250)
PANEL = (20, 20, 27)
FONT_FILES: dict = {}
LABELS = {"next_episode": "Next episode", "subscribe_line1": "Subscribe to my channel", "subscribe_line2": "for more amazing content",
          "subscribe": "SUBSCRIBE", "subscribed": "SUBSCRIBED", "compare_note": "(bar too small to see at this scale)",
          "chapter_tag": "{num:02d}  ·  {title}", "intro_chapter": "Intro",
          "default_outro": "Subscribe to my channel for more amazing content."}
LB: dict = dict(LABELS)
SPEC: ComposeSpec = None  # type: ignore


@lru_cache(maxsize=None)
def font(name, size):
    return ImageFont.truetype(str(FONT_FILES[name]), size)


# ======================================================================= small helpers
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def ease(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def ease_out(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def appear(t, t0, dur=0.5):
    return ease((t - t0) / dur)


def lerp(a, b, p):
    return a + (b - a) * p


def text_size(text, f, tracking=0):
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    l, t, r, b = d.textbbox((0, 0), text, font=f)
    return r - l + tracking * max(0, len(text) - 1), b - t, l, t


def text_sprite(text, f, fill=None, tracking=0, shadow=0.55, pad=14):
    """Tight RGBA sprite of a single text line, with an optional soft drop shadow."""
    fill = WHITE if fill is None else fill
    w, h, l, t = text_size(text, f, tracking)
    img = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if tracking:
        x = pad - l
        for ch in text:
            d.text((x, pad - t), ch, font=f, fill=fill)
            x += d.textlength(ch, font=f) + tracking
    else:
        d.text((pad - l, pad - t), text, font=f, fill=fill)
    if shadow:
        a = img.getchannel("A").filter(ImageFilter.GaussianBlur(6)).point(lambda v: int(v * shadow))
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        sh.putalpha(a)
        sh = Image.alpha_composite(sh, img)
        img = sh
    img.info["pad"] = pad
    return img


def wrap(text, f, width):
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    out, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) > width and cur:
            out.append(cur)
            cur = w
        else:
            cur = t
    return out + ([cur] if cur else [])


def block_sprite(text, f, width, fill=None, line_h=None, align="left", shadow=0.5):
    fill = WHITE if fill is None else fill
    lines = wrap(text, f, width)
    line_h = line_h or int(f.size * 1.32)
    sprites = [text_sprite(ln, f, fill, shadow=shadow) for ln in lines]
    pad = sprites[0].info["pad"] if sprites else 0
    bw = max(s.width for s in sprites) if sprites else 1
    img = Image.new("RGBA", (bw, line_h * (len(lines) - 1) + (sprites[-1].height if sprites else 1)), (0, 0, 0, 0))
    for i, s in enumerate(sprites):
        x = 0 if align == "left" else (bw - s.width) // 2
        img.alpha_composite(s, (x, i * line_h))
    img.info["pad"] = pad
    return img


def fade(spr, a):
    if a >= 0.999:
        return spr
    out = spr.copy()
    out.putalpha(spr.getchannel("A").point(lambda v: int(v * a)))
    return out


def put(frame, spr, x, y, a=1.0, anchor="lt", scale=1.0):
    """Alpha-composite `spr` onto `frame` with opacity, scale and anchor; clips at frame edges."""
    if a <= 0.004 or spr is None:
        return
    if abs(scale - 1) > 0.002:
        spr = spr.resize((max(1, int(spr.width * scale)), max(1, int(spr.height * scale))), Image.BILINEAR)
    w, h = spr.size
    if anchor[0] == "c":
        x -= w / 2
    elif anchor[0] == "r":
        x -= w
    if anchor[1] == "c":
        y -= h / 2
    elif anchor[1] == "b":
        y -= h
    x, y = int(round(x)), int(round(y))
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(frame.width, x + w), min(frame.height, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    if (x0, y0, x1, y1) != (x, y, x + w, y + h):
        spr = spr.crop((x0 - x, y0 - y, x1 - x, y1 - y))
    frame.alpha_composite(fade(spr, a), (x0, y0))


def rrect(size, radius, fill, outline=None, width=0):
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(img).rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], radius, fill=fill, outline=outline, width=width)
    return img


def shadowed(spr, radius=24, alpha=0.6, off=(0, 14)):
    pad = radius * 2
    img = Image.new("RGBA", (spr.width + pad * 2, spr.height + pad * 2), (0, 0, 0, 0))
    sh = Image.new("RGBA", spr.size, (0, 0, 0, 255))
    sh.putalpha(spr.getchannel("A").point(lambda v: int(v * alpha)))
    img.alpha_composite(sh, (pad + off[0], pad + off[1]))
    img = img.filter(ImageFilter.GaussianBlur(radius))
    img.alpha_composite(spr, (pad, pad))
    return img


def vgrad(w, h, a0, a1, color=(0, 0, 0)):
    g = np.linspace(a0, a1, h, dtype=np.float32)[:, None].repeat(w, 1)
    img = Image.new("RGBA", (w, h), (*color, 0))
    img.putalpha(Image.fromarray(g.astype(np.uint8)))
    return img


@lru_cache(maxsize=None)
def shades():
    return {"bottom": vgrad(W, 560, 0, 235), "top": vgrad(W, 260, 170, 0)}


@lru_cache(maxsize=None)
def vignette_layer():
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).ellipse([-W * 0.25, -H * 0.3, W * 1.25, H * 1.3], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(200))
    v = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    v.putalpha(m.point(lambda x: int((255 - x) * 0.75)))
    return v


@lru_cache(maxsize=None)
def plain_bg(tint=None):
    """Dark studio background: soft accent glow + dot grid."""
    tint = GOLD if tint is None else tint
    img = Image.new("RGBA", (W, H), (*BG, 255))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(glow)
    for i in range(30, 0, -1):
        r = 900 * i / 30
        d.ellipse([W / 2 - r, H * 0.42 - r * 0.7, W / 2 + r, H * 0.42 + r * 0.7], fill=(*tint, int(30 * (1 - i / 30) ** 1.5)))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(60)))
    d = ImageDraw.Draw(img)
    for y in range(30, H, 48):
        for x in range(30, W, 48):
            d.point((x, y), fill=(60, 60, 72, 255))
    img.alpha_composite(vignette_layer())
    return img


# ======================================================================= images
CREDITS = {}


@lru_cache(maxsize=64)
def photo(key):
    return Image.open(IMG_DIR / f"{key}.jpg").convert("RGB")


def cover(img, w, h, focus=(0.5, 0.45)):
    s = max(w / img.width, h / img.height)
    nw, nh = math.ceil(img.width * s), math.ceil(img.height * s)
    big = img.resize((nw, nh), Image.LANCZOS)
    x0 = int(clamp(focus[0] * nw - w / 2, 0, nw - w))
    y0 = int(clamp(focus[1] * nh - h / 2, 0, nh - h))
    return big.crop((x0, y0, x0 + w, y0 + h))


KB_PAD = 1.16


@lru_cache(maxsize=24)
def kb_source(key, blur=0, dim=0.0, focus=(0.5, 0.42)):
    """Oversized (KB_PAD x frame) copy of a photo for Ken Burns moves; optionally blurred + dimmed."""
    img = cover(photo(key), int(W * KB_PAD), int(H * KB_PAD), focus)
    if blur:
        small = img.resize((img.width // 4, img.height // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(blur / 4))
        img = small.resize(img.size, Image.BILINEAR)
    if dim:
        img = Image.blend(img, Image.new("RGB", img.size, BG), dim)
    return img


def ken_burns(src, p, mode="in"):
    """Crop window over the oversized source: p in 0..1 across the scene."""
    p = ease(clamp(p)) * 0.85 + clamp(p) * 0.15
    sw, sh = src.size
    z0, z1 = {"in": (1.0, 0.88), "out": (0.88, 1.0)}.get(mode, (0.9, 0.9))
    c = lerp(z0, z1, p)
    cw, ch = sw * c, sh * c
    cx, cy = sw / 2, sh / 2
    span_x, span_y = (sw - cw) / 2, (sh - ch) / 2
    if mode == "left":
        cx += lerp(span_x, -span_x, p)
    elif mode == "right":
        cx += lerp(-span_x, span_x, p)
    elif mode == "up":
        cy += lerp(span_y, -span_y, p)
    box = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
    return src.transform((W, H), Image.EXTENT, box, Image.BILINEAR).convert("RGBA")


def credit_text(key):
    c = CREDITS.get(key)
    if not c:
        return None
    author = re.sub(r"\s*\(.*?\)|\s*from .*$|^Photographer:\s*", "", c["author"]).strip()[:48] or "unknown"
    provider = c.get("provider") or "Wikimedia Commons"
    author_parts = {name.strip().casefold() for name in author.split("/")}
    if provider.casefold() not in author_parts:
        author = f"{author} / {provider}"
    return f"Photo: {author}, {c['license']}"


def is_portrait(key):
    im = photo(key)
    return im.width / im.height < 1.2


# ======================================================================= story -> timeline
class Story:
    def __init__(self, spec: ComposeSpec, work: Path):
        self.d = spec.documentary
        self.work = work


def tts_cached(story, text):
    return voice.tts(text, SPEC.voice.id, SPEC.voice.speed, SPEC.voice.pronounce)


def build_timeline(story, estimate=False):
    """Scenes with absolute start/end and sentence marks; chapter cards inserted; captions chunked per sentence."""
    scenes, segs, caps, chapters, sfx = [], [], [], [], []
    t = 0.0
    lead, gap, tail = 0.35, 0.26, 0.42
    num = 0
    estimate_wpm = story.d.get("estimate_wpm", 159)
    for ci, ch in enumerate(story.d["chapters"]):
        first_img = next((s["v"].get("img") or s["v"].get("bg") for s in ch["scenes"] if s["v"].get("img") or s["v"].get("bg")), None)
        if ch.get("card", True):
            num += 1
            chapters.append((t, ch["title"]))
            scenes.append({"v": {"type": "chapter", "num": num, "title": ch["title"], "bg": first_img},
                           "start": t, "end": t + 2.0, "marks": [t], "chapter": None})
            sfx.append(("whoosh", t + 0.05, 0.22))
            t += 2.0
        else:
            chapters.append((t, LB["intro_chapter"] if ci == 0 else ch["title"]))
        for sc in ch["scenes"]:
            start = t
            t += lead
            marks = []
            for s in sc["say"]:
                if estimate:
                    dur = len(s.split()) * 60 / estimate_wpm + 0.2
                    audio = None
                else:
                    audio = tts_cached(story, s)
                    dur = len(audio) / SR
                marks.append(t)
                segs.append({"text": s, "start": t, "end": t + dur, "audio": audio})
                caps.extend(publish.chunk_caption(s, t, t + dur, max_words=7))
                t += dur + gap
            t += tail - gap + sc.get("hold_after", 0)
            scenes.append({"v": sc["v"], "start": start, "end": t, "marks": marks,
                           "chapter": (num, ch["title"]) if ch.get("card", True) else None})
            sfx.extend(scene_sfx(sc["v"], marks, start))
            for cue in sc.get("sfx", []):
                sfx.append((cue["sound"], marks[cue.get("at", 0)] + cue.get("offset", 0), cue.get("gain", 0.16)))
    outro = story.d.get("outro", {"say": [LB["default_outro"]], "handle": SPEC.brand.handle})
    if outro:  # closing "subscribe" slide; holds a few extra seconds for YouTube end-screen elements
        start = t
        t += 0.35
        marks = []
        for s in outro["say"]:
            dur = len(s.split()) * 60 / estimate_wpm + 0.2 if estimate else len(tts_cached(story, s)) / SR
            marks.append(t)
            segs.append({"text": s, "start": t, "end": t + dur, "audio": None if estimate else tts_cached(story, s)})
            caps.extend(publish.chunk_caption(s, t, t + dur, max_words=7))
            t += dur + gap
        t += outro.get("hold", 4.5)
        scenes.append({"v": {"type": "subscribe", "handle": outro.get("handle", "")}, "start": start, "end": t, "marks": marks, "chapter": None})
        sfx.append(("whoosh", start + 0.05, 0.2))
        sfx.append(("pop", marks[0] + 1.6, 0.35))
        sfx.append(("ding", marks[0] + 2.3, 0.25))
    total = t + 0.8
    scenes[-1]["end"] = total
    return {"scenes": scenes, "segments": segs, "captions": caps,
            "caption_ends": [c["end"] + 0.12 for c in caps],
            "chapters": chapters, "sfx": sfx, "total": total}


def mark(sc, i, default=0):
    m = sc["marks"]
    if not m:
        return sc["start"]
    i = default if i is None else i
    return m[min(max(i, 0), len(m) - 1)]


def scene_sfx(v, marks, start):
    out = []
    m = lambda i: marks[min(i, len(marks) - 1)] if marks else start  # noqa: E731
    ty = v["type"]
    if ty == "price":
        for _, i in v["steps"]:
            out.append(("pop", m(i) + 0.1, 0.25))
        out.append(("impact", m(v["stamp"][1]) + 0.25, 0.45))
    elif ty == "check":
        out.append(("whoosh", start + 0.2, 0.2))
        out.append(("pop", m(v["note"][1]) + 0.3, 0.2))
    elif ty == "compare":
        out.append(("ding", m(v["result"][1]) + 0.2, 0.22))
    elif ty == "timeline":
        for ev in v["events"]:
            out.append(("pop", m(ev[2]) + 0.05, 0.16))
    elif ty == "cards":
        for c in v["cards"]:
            out.append(("whoosh", m(c["at"]) - 0.1, 0.15))
    elif ty == "fall":
        for p in v["points"]:
            out.append(("pop", m(p[3]) + 0.05, 0.18))
    elif ty == "title":
        out.append(("impact", start + 0.2, 0.3))
    return out


# ======================================================================= visuals
class Ctx:
    """Per-process cache of sprites for the scene being drawn."""
    cache: dict = {}


def S(key, fn):
    c = Ctx.cache
    if key not in c:
        if len(c) > 400:
            c.clear()
        c[key] = fn()
    return c[key]


def bg_photo(sc, t, key, blur=0, dim=0.0, mode=None, focus=(0.5, 0.42)):
    p = (t - sc["start"]) / max(1.0, sc["end"] - sc["start"])
    src = kb_source(key, blur, dim, tuple(focus))
    return ken_burns(src, p, mode or "in")


def draw_photo(sc, t, f):
    v = sc["v"]
    key = v["img"]
    focus = tuple(v.get("focus", (0.5, 0.42)))
    if is_portrait(key):
        frame = bg_photo(sc, t, key, blur=40, dim=0.6, mode="in", focus=focus)
        frame.alpha_composite(vignette_layer())
        ph = photo(key)
        hgt = 740
        wid = min(620, int(ph.width * hgt / ph.height))
        card = S(("pcard", key, focus), lambda: framed(cover(ph, wid, hgt, (focus[0], min(focus[1], 0.4))), 22))
        a = appear(t, sc["start"], 0.7)
        s = lerp(1.0, 1.035, clamp((t - sc["start"]) / max(1, sc["end"] - sc["start"])))
        put(frame, card, W - 210 - card.width / 2 + 60, H / 2 - 45 + (1 - a) * 40, a, "cc", s)
        lab = v.get("label")
        ta = appear(t, mark(sc, v.get("label_at", 0)) + 0.1, 0.6) if lab else appear(t, sc["start"] + 0.4, 0.6)
        x = 170 - (1 - ta) * 40
        if lab:
            put(frame, S(("bar",), lambda: rrect((84, 7), 3, GOLD)), x, 400, ta)
            put(frame, S(("lname", lab[0]), lambda: text_sprite(lab[0], font("xbold", 64))), x - 14, 425, ta)
            put(frame, S(("lrole", lab[1]), lambda: block_sprite(lab[1], font("med", 32), 760, MUTED)), x - 14, 520, ta)
        elif v.get("kicker"):
            put(frame, S(("kick2", v["kicker"]), lambda: block_sprite(v["kicker"], font("bold", 44), 760)), x - 14, 460, ta)
        return frame, credit_text(key)
    frame = bg_photo(sc, t, key, mode=v.get("kb", "in"), focus=focus)
    sh = shades()
    frame.alpha_composite(sh["bottom"], (0, H - 560))
    frame.alpha_composite(sh["top"], (0, 0))
    if v.get("kicker"):
        a = appear(t, sc["start"] + 0.5, 0.6)
        put(frame, S(("kline",), lambda: rrect((54, 5), 2, GOLD)), 96, H - 228, a)
        put(frame, S(("kick", v["kicker"]), lambda: text_sprite(v["kicker"].upper(), font("semi", 27), WHITE, tracking=3)), 160 - (1 - a) * 30, H - 226, a, "lc")
        if v.get("note"):
            put(frame, S(("knote", v["note"]), lambda: text_sprite(v["note"], font("reg", 24), MUTED)), 160, H - 192, a * 0.9, "lc")
    lab = v.get("label")
    if lab:
        a = appear(t, mark(sc, v.get("label_at", 0)) + 0.15, 0.55)
        panel = S(("lpanel", lab[0], lab[1]), lambda: lower_third(lab))
        put(frame, panel, 80 - (1 - a) * 50, H - 330, a)
    return frame, credit_text(key)


def framed(img, radius):
    img = img.convert("RGBA")
    m = Image.new("L", img.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, img.width - 1, img.height - 1], radius, fill=255)
    img.putalpha(m)
    ImageDraw.Draw(img).rounded_rectangle([0, 0, img.width - 1, img.height - 1], radius, outline=(255, 255, 255, 70), width=3)
    return shadowed(img, 30, 0.7)


def lower_third(lab):
    n = text_sprite(lab[0], font("bold", 42), shadow=0)
    r = text_sprite(lab[1], font("med", 27), MUTED, shadow=0)
    w = max(n.width, r.width) + 60
    img = rrect((w, 128), 14, (12, 12, 16, 215))
    ImageDraw.Draw(img).rounded_rectangle([0, 0, 7, 127], 3, fill=GOLD)
    img.alpha_composite(n, (24, 8))
    img.alpha_composite(r, (24, 66))
    return img


def draw_chapter(sc, t, f):
    v = sc["v"]
    frame = bg_photo(sc, t, v["bg"], blur=36, dim=0.72) if v.get("bg") else plain_bg().copy()
    frame.alpha_composite(vignette_layer())
    a = appear(t, sc["start"] + 0.15, 0.5)
    put(frame, S(("chn", v["num"]), lambda: text_sprite(f"CHAPTER {v['num']:02d}", font("semi", 26), GOLD, tracking=6)), W / 2, 430 - (1 - a) * 20, a, "cc")
    ttl = S(("cht", v["title"]), lambda: block_sprite(v["title"], font("xbold", 62), 1400, align="center"))
    put(frame, ttl, W / 2, 470 + (1 - a) * 20, appear(t, sc["start"] + 0.3, 0.55), "ct")
    lw = int(220 * ease_out((t - sc["start"] - 0.4) / 0.8))
    if lw > 2:
        put(frame, rrect((lw, 4), 2, GOLD), W / 2, 470 + ttl.height + 26, 1, "cc")
    return frame, None


def draw_title(sc, t, f):
    v = sc["v"]
    frame = bg_photo(sc, t, v["bg"], blur=10, dim=0.62, mode="in")
    frame.alpha_composite(vignette_layer())
    a = appear(t, sc["start"] + 0.2, 0.7)
    ttl = S(("tt", v["title"]), lambda: block_sprite(v["title"], font("xbold", 68), 1300, align="center"))
    put(frame, ttl, W / 2, 400 + (1 - a) * 30, a, "ct")
    put(frame, S(("tsub", v["sub"]), lambda: text_sprite(v["sub"].upper(), font("semi", 28), GOLD, tracking=5)),
        W / 2, 400 + ttl.height + 50, appear(t, sc["start"] + 0.7, 0.6), "cc")
    put(frame, S(("tser",), lambda: text_sprite(STORY.d.get("series", "").upper(), font("semi", 22), MUTED, tracking=6)),
        W / 2, 330, appear(t, sc["start"] + 0.9, 0.6), "cc")
    return frame, credit_text(v["bg"])


def money_sprite(txt, color):
    return text_sprite(txt, font("black", 124), color, shadow=0.6)


def draw_price(sc, t, f):
    v = sc["v"]
    frame = plain_bg().copy()
    put(frame, S(("ptitle", v["title"]), lambda: text_sprite(v["title"].upper(), font("semi", 28), GOLD, tracking=6)),
        W / 2, 215, appear(t, sc["start"] + 0.2, 0.5), "cc")
    steps = v["steps"]
    for i, (val, at) in enumerate(steps):
        t0 = mark(sc, at)
        a = appear(t, t0, 0.45)
        if a <= 0:
            continue
        nxt = mark(sc, steps[i + 1][1]) if i + 1 < len(steps) else None
        old = appear(t, nxt, 0.6) if nxt is not None else 0.0
        col = GOLD if i == len(steps) - 1 else WHITE
        spr = S(("money", val, col), lambda: money_sprite(val, col))
        y = lerp(480, 330, old)
        s = lerp(1.0, 0.55, old) * lerp(1.12, 1.0, ease_out((t - t0) / 0.5))
        put(frame, spr, W / 2, y, a * lerp(1, 0.55, old), "cc", s)
        if old > 0:  # red strike-through draws across the old price
            sw = int(spr.width * 0.55 * ease_out((t - nxt) / 0.45))
            if sw > 4:
                put(frame, rrect((sw, 8), 3, RED), W / 2 - spr.width * 0.55 / 2 + 10, y, 1, "lc")
    st, at = v["stamp"]
    t0 = mark(sc, at) + 0.25
    if t >= t0:
        p = ease_out((t - t0) / 0.35)
        stamp = S(("stamp", st), lambda: stamp_sprite(st))
        put(frame, stamp, W / 2, 735, clamp((t - t0) / 0.15), "cc", lerp(1.7, 1.0, p))
        if v.get("by"):
            put(frame, S(("pby", v["by"]), lambda: text_sprite(v["by"], font("med", 28), MUTED)), W / 2, 850, appear(t, t0 + 0.4, 0.5), "cc")
    return frame, None


def stamp_sprite(text, fill=None):
    f = font("black", 72)
    tw, th, _, _ = text_size(text, f, 4)
    img = Image.new("RGBA", (tw + 90, th + 60), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([4, 4, img.width - 5, img.height - 5], 14, outline=RED, width=7, fill=fill)
    ts = text_sprite(text, f, RED, tracking=4, shadow=0)
    img.alpha_composite(ts, ((img.width - ts.width) // 2, (img.height - ts.height) // 2))
    return img.rotate(-7, expand=True, resample=Image.BICUBIC)


def browser(w, h, url, title=""):
    img = rrect((w, h), 14, (238, 238, 240, 255))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, 48], 14, fill=(200, 200, 206))
    d.rectangle([0, 30, w - 1, 48], fill=(200, 200, 206))
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse([18 + i * 26, 16, 34 + i * 26, 32], fill=c)
    d.rounded_rectangle([110, 10, w - 20, 40], 8, fill=(250, 250, 252))
    d.text((124, 13), url, font=font("reg", 20), fill=(90, 90, 100))
    if title:
        d.text((w - 30, 13), title, font=font("reg", 18), fill=(120, 120, 130), anchor="ra")
    return img


def engines_window(v):
    w, h = 1000, 700
    img = browser(w, h, v["url"])
    d = ImageDraw.Draw(img)
    d.text((40, 78), v["heading"], font=font("bold", 30), fill=(30, 30, 40))
    d.rectangle([40, 128, 640, 176], fill=(255, 255, 255), outline=(140, 140, 150), width=2)
    d.text((54, 136), v["query"], font=font("reg", 28), fill=(20, 20, 20))
    d.rectangle([660, 128, 800, 176], fill=(225, 225, 230), outline=(140, 140, 150), width=2)
    d.text((730, 152), v["button"], font=font("med", 24), fill=(20, 20, 20), anchor="mm")
    return img


def result_sprite(v, i, spam):
    ttl, url, snip = v["results"][i]
    img = Image.new("RGBA", (920, 108), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if spam and i < 3:
        d.rounded_rectangle([0, 0, 919, 107], 8, fill=(255, 77, 77, 46))
    d.text((12, 6), f"{i + 1}. {ttl}", font=font("semi", 26), fill=(26, 60, 200))
    d.text((12, 42), url, font=font("reg", 20), fill=(20, 130, 50))
    d.text((12, 70), snip, font=font("reg", 21), fill=(70, 70, 80))
    return img


def directory_panel(v, n):
    w, h = 560, 640
    img = rrect((w, h), 14, (250, 248, 240, 255))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, 70], 14, fill=(235, 225, 190))
    d.rectangle([0, 50, w - 1, 70], fill=(235, 225, 190))
    d.text((24, 18), v["directory_title"], font=font("bold", 26), fill=(60, 50, 20))
    for i, name in enumerate(v["directory"][:n]):
        y = 100 + i * 74
        d.rounded_rectangle([28, y + 8, 70, y + 40], 4, fill=(230, 180, 60))
        d.rectangle([28, y + 2, 48, y + 10], fill=(230, 180, 60))
        d.text((88, y + 4), name, font=font("med", 28), fill=(40, 40, 50))
    return img


def page_swarm(t, density, seed=7):
    """Faint little page icons multiplying in the background."""
    rng = np.random.default_rng(seed)
    n = int(260 * density)
    pts = rng.uniform([0, 0], [W, H], size=(260, 2))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for i in range(n):
        x, y = pts[i]
        d.rectangle([x, y, x + 22, y + 28], outline=(150, 150, 170, 70), width=2)
        d.line([x + 5, y + 9, x + 17, y + 9], fill=(150, 150, 170, 60), width=2)
        d.line([x + 5, y + 16, x + 17, y + 16], fill=(150, 150, 170, 60), width=2)
    return layer


def draw_engines(sc, t, f):
    v = sc["v"]
    frame = plain_bg(BLUE).copy()
    dens = clamp((t - mark(sc, 1)) / 6) * 0.6 + clamp((t - mark(sc, 5)) / 2.5) * 0.4
    if dens > 0:
        frame.alpha_composite(S(("swarm", round(dens, 2)), lambda: page_swarm(t, dens)))
    a = appear(t, sc["start"] + 0.2, 0.6)
    win = S(("engwin",), lambda: shadowed(engines_window(v), 26, 0.7))
    yahoo = clamp((t - mark(sc, 4)) / 0.8)
    wx = lerp(W / 2, 640, ease(yahoo))
    put(frame, win, wx, 560 + (1 - a) * 40, a, "cc")
    ox, oy = wx - 500, 560 - 350
    spam = t >= mark(sc, 3) + 0.4
    for i in range(4):
        ra = appear(t, mark(sc, 2) + 0.6 + i * 0.35, 0.35)
        if ra > 0:
            put(frame, S(("res", i, spam), lambda: result_sprite(v, i, spam)), ox + 40, oy + 205 + i * 118, ra * a)
    if spam:
        put(frame, S(("spamtag",), lambda: tag_sprite(v["spam_tag"], RED)), ox + 800, oy + 96, appear(t, mark(sc, 3) + 0.4, 0.4), "cc")
    if yahoo > 0:
        n = min(len(v["directory"]), int((t - mark(sc, 4)) / 0.3) + 1)
        pan = S(("dir", n), lambda: shadowed(directory_panel(v, n), 26, 0.7))
        put(frame, pan, 1500, 560, ease(yahoo), "cc")
    if t >= mark(sc, 5):
        put(frame, S(("nokeep",), lambda: tag_sprite(v["end_tag"], GOLD)), W / 2, 130, appear(t, mark(sc, 5) + 0.3, 0.5), "cc")
    return frame, None


def tag_sprite(text, color):
    ts = text_sprite(text, font("bold", 28), (15, 15, 18), shadow=0)
    img = rrect((ts.width + 26, ts.height + 6), 12, (*color, 255))
    img.alpha_composite(ts, (13, 3))
    return shadowed(img, 10, 0.5, (0, 4))


def draw_portraits(sc, t, f):
    v = sc["v"]
    frame = bg_photo(sc, t, v["bg"], blur=40, dim=0.7) if v.get("bg") else plain_bg().copy()
    frame.alpha_composite(vignette_layer())
    for i, (key, nm) in enumerate(zip(v["imgs"], v["names"])):
        a = appear(t, sc["start"] + 0.3 + i * 0.5, 0.6)
        card = S(("por", key), lambda: framed(cover(photo(key), 470, 600, (0.5, 0.35)), 20))
        cx = W / 2 + (-330 if i == 0 else 330)
        put(frame, card, cx, 440 + (1 - a) * 40, a, "cc")
        put(frame, S(("pn", nm[0]), lambda: text_sprite(nm[0], font("bold", 44))), cx, 790, a, "cc")
        put(frame, S(("pr", nm[1]), lambda: text_sprite(nm[1], font("med", 27), GOLD)), cx, 845, a, "cc")
    if len(sc["marks"]) > 1:
        put(frame, S(("vs",), lambda: text_sprite("+", font("light", 90), MUTED)), W / 2, 440, appear(t, mark(sc, 2), 0.6), "cc")
    return frame, " · ".join(filter(None, [credit_text(k) for k in v["imgs"]]))


# ---------------------------------------------------------------- PageRank diagram
def pagerank(PR_NODES, PR_EDGES):
    nodes = list(PR_NODES)
    out = {n: [b for a, b in PR_EDGES if a == n] for n in nodes}
    pr = {n: 1 / len(nodes) for n in nodes}
    for _ in range(60):
        new = {n: 0.15 / len(nodes) for n in nodes}
        for n in nodes:
            targets = out[n] or nodes
            for m in targets:
                new[m] += 0.85 * pr[n] / len(targets)
        pr = new
    inl = {n: sum(1 for a, b in PR_EDGES if b == n) for n in nodes}
    return pr, inl


def draw_pagerank(sc, t, f):
    v = sc["v"]
    PR_NODES = {k: tuple(p) for k, p in v["nodes"].items()}
    PR_EDGES = [tuple(e) for e in v["edges"]]
    PR_GOLD_EDGE = tuple(v["gold_edge"])
    frame = plain_bg(BLUE).copy()
    pr, inl = pagerank(PR_NODES, PR_EDGES)
    mx_pr, mx_in = max(pr.values()), max(inl.values())
    p1 = ease((t - mark(sc, 1)) / 1.2)
    p2 = ease((t - mark(sc, 2) - 0.6) / 1.4)
    S2 = 2  # supersample for smooth lines
    layer = Image.new("RGBA", (W * S2, H * S2), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    def radius(n):
        r0 = 34
        r1 = 28 + 52 * inl[n] / mx_in
        r2 = 26 + 70 * (pr[n] / mx_pr) ** 0.8
        return lerp(lerp(r0, r1, p1), r2, p2)

    t0 = sc["start"] + 0.3
    for k, (a, b) in enumerate(PR_EDGES):
        ep = ease_out((t - t0 - 0.6 - k * 0.07) / 0.5)
        if ep <= 0:
            continue
        (x0, y0), (x1, y1) = PR_NODES[a], PR_NODES[b]
        ang = math.atan2(y1 - y0, x1 - x0)
        sx, sy = x0 + math.cos(ang) * radius(a), y0 + math.sin(ang) * radius(a)
        ex, ey = x1 - math.cos(ang) * (radius(b) + 8), y1 - math.sin(ang) * (radius(b) + 8)
        ex, ey = lerp(sx, ex, ep), lerp(sy, ey, ep)
        gold = (a, b) == PR_GOLD_EDGE and p2 > 0
        col = GOLD + (255,) if gold else (150, 160, 185, 200)
        wdt = 7 if gold else 4
        d.line([sx * S2, sy * S2, ex * S2, ey * S2], fill=col, width=wdt * S2)
        hl = 22
        for sgn in (-1, 1):
            hx = ex - math.cos(ang + sgn * 0.45) * hl
            hy = ey - math.sin(ang + sgn * 0.45) * hl
            d.line([ex * S2, ey * S2, hx * S2, hy * S2], fill=col, width=wdt * S2)
        if p1 > 0 and ep >= 1:  # votes travelling along links
            q = ((t - mark(sc, 1)) * 0.6 + k * 0.17) % 1.0
            vx, vy = lerp(sx, ex, q), lerp(sy, ey, q)
            d.ellipse([(vx - 7) * S2, (vy - 7) * S2, (vx + 7) * S2, (vy + 7) * S2], fill=GOLD + (230,))
    for k, n in enumerate(PR_NODES):
        na = appear(t, t0 + k * 0.06, 0.35)
        if na <= 0:
            continue
        x, y = PR_NODES[n]
        r = radius(n) * (0.6 + 0.4 * na)
        hi = n == PR_GOLD_EDGE[0] and p1 > 0 or n == PR_GOLD_EDGE[1] and p2 > 0
        fill = (40, 44, 58, int(255 * na)) if not hi else (*GOLD, int(255 * na))
        d.ellipse([(x - r) * S2, (y - r) * S2, (x + r) * S2, (y + r) * S2], fill=fill, outline=(220, 225, 240, int(200 * na)), width=3 * S2)
        fs = font("bold", int(max(18, r * 0.7)) * S2)
        d.text((x * S2, y * S2), n, font=fs, fill=(15, 15, 18) if hi else WHITE, anchor="mm")
    frame.alpha_composite(layer.reduce(S2))
    put(frame, S(("prt",), lambda: text_sprite(v["title"], font("semi", 28), GOLD, tracking=6)), W / 2, 110, appear(t, sc["start"] + 0.3, 0.5), "cc")
    fa = appear(t, mark(sc, 3) + 0.4, 0.6) if len(sc["marks"]) > 3 else 0.0
    if t >= mark(sc, 2):
        put(frame, S(("prnote",), lambda: tag_sprite(v["note"], GOLD)), W / 2, 170, appear(t, mark(sc, 2) + 0.3, 0.5) * (1 - fa), "cc")
    if fa > 0:
        put(frame, S(("prf",), lambda: formula_sprite(v["formula"], v["formula_label"])), 56, 100, fa, "lt")
    return frame, None


def formula_sprite(formula, label):
    ts = text_sprite(formula, font("mono", 30), WHITE, shadow=0)
    lb = text_sprite(label, font("med", 22), MUTED, shadow=0)
    img = rrect((ts.width + 40, ts.height + lb.height + 30), 14, (16, 16, 22, 230), (90, 90, 110, 255), 2)
    img.alpha_composite(lb, (20, 10))
    img.alpha_composite(ts, (20, 10 + lb.height))
    return img


def draw_googol(sc, t, f):
    v = sc["v"]
    frame = plain_bg().copy()
    a = appear(t, sc["start"] + 0.2, 0.5)
    put(frame, S(("gg",), lambda: text_sprite(v["word"], font("xbold", 80))), W / 2, 170, a, "cc")
    put(frame, S(("gg2",), lambda: text_sprite(v["meaning"], font("med", 30), MUTED)), W / 2, 245, appear(t, sc["start"] + 0.6, 0.5), "cc")
    digits = "1" + "0" * 100
    n = int(len(digits) * clamp((t - mark(sc, 1) - 0.5) / 3.0))
    if n > 0:
        rows = [digits[i:i + 34] for i in range(0, n, 34)]
        for r, row in enumerate(rows):
            put(frame, S(("gd", row), lambda: text_sprite(row, font("mono", 40), GOLD if r == 0 and row[0] == "1" else WHITE, tracking=2)),
                W / 2 - S(("gdw",), lambda: text_sprite("0" * 34, font("mono", 40), tracking=2)).width / 2, 330 + r * 62, 1, "lt")
    if t >= mark(sc, 2):
        a2 = appear(t, mark(sc, 2) + 0.3, 0.5)
        url_full = v["domain"]
        k = int(len(url_full) * clamp((t - mark(sc, 2) - 2.2) / 1.0)) if len(sc["marks"]) > 2 else len(url_full)
        bar = S(("urlbar", k), lambda: url_bar(url_full[:max(k, 0)]))
        put(frame, bar, W / 2, 680, a2, "cc")
        if k >= len(url_full):
            put(frame, S(("reg",), lambda: text_sprite(v["registered"], font("semi", 30), GOLD)), W / 2, 790,
                appear(t, mark(sc, 2) + 3.3, 0.5), "cc")
    return frame, None


def url_bar(txt):
    img = rrect((820, 86), 43, (245, 245, 248, 255))
    d = ImageDraw.Draw(img)
    d.ellipse([28, 25, 64, 61], outline=(120, 120, 130), width=4)
    d.line([58, 56, 72, 70], fill=(120, 120, 130), width=5)
    d.text((96, 43), "www." + txt + ("|" if len(txt) < 10 else ""), font=font("med", 38), fill=(30, 30, 40), anchor="lm")
    return shadowed(img, 18, 0.6, (0, 8))


def draw_bullets(sc, t, f):
    v = sc["v"]
    frame = bg_photo(sc, t, v["bg"], blur=36, dim=0.74) if v.get("bg") else plain_bg().copy()
    frame.alpha_composite(vignette_layer())
    a = appear(t, sc["start"] + 0.2, 0.5)
    put(frame, S(("btitle", v["title"]), lambda: text_sprite(v["title"], font("xbold", 56))), 300, 300, a, "lc")
    put(frame, rrect((84, 6), 3, GOLD), 314, 352, a)
    for i, (txt, at) in enumerate(v["items"]):
        ia = appear(t, mark(sc, at) + 0.3 + i * 0.45, 0.45)
        if ia <= 0:
            continue
        y = 450 + i * 96
        put(frame, S(("chk",), lambda: check_icon()), 300 - (1 - ia) * 30, y, ia, "lc")
        put(frame, S(("bi", txt), lambda: text_sprite(txt, font("med", 40))), 380 - (1 - ia) * 30, y, ia, "lc")
    return frame, credit_text(v.get("bg"))


def check_icon():
    img = Image.new("RGBA", (54, 54), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([0, 0, 53, 53], fill=GOLD)
    d.line([14, 28, 23, 37, 40, 18], fill=(15, 15, 18), width=6, joint="curve")
    return img


def check_sprite(v):
    w, h = 1180, 520
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], 16, fill=(246, 240, 222), outline=(190, 175, 140), width=3)
    for y in range(20, h - 20, 9):  # faint security pattern
        d.line([(20, y), (w - 20, y + 30)], fill=(236, 228, 206), width=2)
    ink, blue = (50, 45, 40), (25, 45, 110)
    d.text((40, 34), v["account"], font=font("bold", 26), fill=ink)
    d.text((w - 360, 40), "DATE", font=font("semi", 20), fill=ink)
    d.text((w - 290, 30), v["date"], font=font("serif_i", 34), fill=blue)
    d.line([(w - 290, 72), (w - 40, 72)], fill=ink, width=2)
    d.text((40, 150), "PAY TO THE", font=font("semi", 19), fill=ink)
    d.text((40, 172), "ORDER OF", font=font("semi", 19), fill=ink)
    d.text((170, 140), v["payee"], font=font("serif_bi", 60), fill=blue)
    d.line([(160, 214), (w - 300, 214)], fill=ink, width=2)
    d.rounded_rectangle([w - 270, 140, w - 40, 210], 6, outline=ink, width=3, fill=(252, 249, 238))
    d.text((w - 255, 152), "$ " + v["amount"], font=font("serif_b", 40), fill=blue)
    d.text((40, 262), v["words"], font=font("serif_i", 38), fill=blue)
    d.line([(40, 312), (w - 180, 312)], fill=ink, width=2)
    d.text((w - 165, 285), "DOLLARS", font=font("semi", 20), fill=ink)
    d.text((40, 420), "MEMO", font=font("semi", 20), fill=ink)
    d.text((120, 405), v["memo"], font=font("serif_i", 32), fill=blue)
    d.line([(110, 450), (480, 450)], fill=ink, width=2)
    d.text((w - 470, 385), v["signer"], font=font("serif_bi", 52), fill=blue)
    d.line([(w - 480, 450), (w - 40, 450)], fill=ink, width=2)
    d.text((w - 40, h - 30), v.get("watermark", "ILLUSTRATION"), font=font("semi", 16), fill=(150, 140, 120), anchor="rm")
    return img


def draw_check(sc, t, f):
    v = sc["v"]
    frame = plain_bg().copy()
    p = ease_out((t - sc["start"] - 0.2) / 0.8)
    chk = S(("check",), lambda: check_sprite(v).rotate(-2.5, expand=True, resample=Image.BICUBIC))
    chk_s = S(("checks",), lambda: shadowed(chk, 30, 0.7))
    cy = 500 + (1 - p) * 120
    put(frame, chk_s, W / 2, cy, clamp(p * 1.4), "cc")
    note, at = v["note"]
    t0 = mark(sc, at) + 0.3
    if t >= t0:
        q = clamp((t - t0) / 0.7)
        ring = Image.new("RGBA", (400 * 2, 120 * 2), (0, 0, 0, 0))
        ImageDraw.Draw(ring).arc([8, 8, 790, 230], -200, -200 + 360 * ease_out(q), fill=RED + (255,), width=12)
        ring = ring.resize((400, 120), Image.LANCZOS)
        put(frame, ring, W / 2 - 272, cy - 74, 1, "cc")
        put(frame, S(("cnote", note), lambda: tag_sprite(note, RED)), W / 2, cy + 330, appear(t, t0 + 0.4, 0.4), "cc")
    return frame, None


def portal_sprite(v, lit, ad_on):
    w, h = 1300, 700
    img = browser(w, h, v["url"])
    d = ImageDraw.Draw(img)
    d.rectangle([0, 49, w - 1, 120], fill=(60, 60, 140))
    d.text((40, 84), v["name"], font=font("black", 40), fill=(255, 210, 80), anchor="lm")
    d.rectangle([400, 66, 1000, 104], fill=(255, 255, 255))
    d.text((414, 85), v["search"], font=font("reg", 24), fill=(150, 150, 160), anchor="lm")
    d.rectangle([1020, 66, 1150, 104], fill=(255, 210, 80))
    d.text((1085, 85), v["go"], font=font("bold", 24), fill=(30, 30, 30), anchor="mm")
    ad = (255, 90, 70) if ad_on else (230, 120, 100)
    d.rectangle([40, 140, w - 40, 210], fill=ad)
    d.text((w / 2, 175), v["banner"], font=font("black", 30), fill=(255, 255, 255), anchor="mm")
    tiles = v["tiles"]
    for i, name in enumerate(tiles):
        x = 40 + (i % 4) * 310
        y = 240 + (i // 4) * 210
        on = i < lit
        d.rounded_rectangle([x, y, x + 290, y + 190], 10, fill=(255, 246, 214) if on else (226, 226, 234),
                            outline=(240, 180, 40) if on else (190, 190, 200), width=4 if on else 2)
        d.text((x + 20, y + 20), name, font=font("bold", 32), fill=(40, 40, 60))
        for k in range(3):
            d.rounded_rectangle([x + 20, y + 80 + k * 30, x + 250 - k * 40, y + 96 + k * 30], 4, fill=(200, 200, 212))
    return img


def draw_portal(sc, t, f):
    v = sc["v"]
    frame = plain_bg((120, 120, 255)).copy()
    a = appear(t, sc["start"] + 0.2, 0.6)
    lit = int(clamp((t - mark(sc, 1) - 0.4) / 0.3, 0, 8))
    ad_on = t >= mark(sc, 1) and int(t * 2.2) % 2 == 0
    spr = S(("portal", lit, ad_on), lambda: shadowed(portal_sprite(v, lit, ad_on), 26, 0.7))
    put(frame, spr, W / 2, 530 + (1 - a) * 40, a, "cc", 0.92)
    put(frame, S(("ptag",), lambda: tag_sprite(v["tag"], GOLD)), W / 2, 110, appear(t, mark(sc, 1) + 0.2, 0.5), "cc")
    return frame, None


def draw_cards(sc, t, f):
    v = sc["v"]
    frame = plain_bg().copy()
    put(frame, S(("ctitle", v["title"]), lambda: text_sprite(v["title"], font("xbold", 54))), W / 2, 200, appear(t, sc["start"] + 0.2, 0.5), "cc")
    cols = [GOLD, BLUE]
    for i, c in enumerate(v["cards"]):
        a = appear(t, mark(sc, c["at"]) + 0.05, 0.55)
        if a <= 0:
            continue
        card = S(("card", i, c["head"], c["body"]), lambda: info_card(c["head"], c["body"], cols[i % 2]))
        x = W / 2 + (-405 if i == 0 else 405)
        put(frame, card, x, 560 + (1 - a) * 50, a, "cc")
    return frame, None


def draw_diagram(sc, t, f):
    v = sc["v"]
    frame = plain_bg().copy()
    if heading := v.get("title"):
        title = S(("diagram_title", heading), lambda: block_sprite(heading, font("xbold", 56), 1380, align="center"))
        put(frame, title, W / 2, 230, appear(t, sc["start"], 0.5), "cc")

    width, spacing, y = 310, 378, 535
    left = (W - (len(v["nodes"]) - 1) * spacing) / 2
    draw = ImageDraw.Draw(frame)
    for i, node in enumerate(v["nodes"]):
        x = left + i * spacing
        start = mark(sc, node.get("at", 0)) + node.get("offset", 0)
        alpha = appear(t, start, 0.55)
        color = COLORS.get(node.get("color", "gold"), GOLD)
        if i and alpha:
            end = x - width / 2 - 8
            begin = x - spacing + width / 2 + 8
            tip = lerp(begin, end, alpha)
            draw.line((begin, y, tip, y), fill=color, width=4)
            if alpha > 0.75:
                draw.polygon([(tip, y), (tip - 10, y - 7), (tip - 10, y + 7)], fill=color)
        box = S(("diagram_box", color), lambda: rrect((width, 176), 20, (*PANEL, 255), (*color, 255), 3))
        label = S(("diagram_node", node["text"]), lambda: block_sprite(node["text"], font("bold", 32), width - 36,
                                                                       align="center"))
        put(frame, box, x, y, alpha, "cc")
        put(frame, label, x, y, alpha, "cc")
    return frame, None


def draw_terminal(sc, t, f):
    v = sc["v"]
    frame = plain_bg().copy()
    panel = S(("terminal_panel",), lambda: rrect((1300, 640), 24, (*PANEL, 255), (*MUTED, 255), 2))
    put(frame, panel, W / 2, 514, appear(t, sc["start"], 0.35), "cc")
    title = S(("terminal_title", v["title"]), lambda: text_sprite(v["title"], font("bold", 27), GOLD))
    put(frame, title, 355, 226)
    for i, line in enumerate(v["lines"]):
        start = mark(sc, line.get("at", 0)) + line.get("offset", 0)
        color = COLORS.get(line.get("color", "white"), WHITE)
        label = S(("terminal_line", line["text"], color), lambda: text_sprite(line["text"], font("mono", 32), color))
        put(frame, label, 355, 301 + i * 45, appear(t, start, 0.25))
    return frame, None


def info_card(head, body, col):
    w, h = 760, 330
    img = rrect((w, h), 22, (*PANEL, 238), (*col, 255), 3)
    hs = block_sprite(head, font("bold", 36), w - 80, col, shadow=0)
    img.alpha_composite(hs, (30, 26))
    bs = block_sprite(body, font("reg", 31), w - 80, WHITE, line_h=46, shadow=0)
    img.alpha_composite(bs, (30, 40 + hs.height))
    return shadowed(img, 22, 0.6)


def draw_timeline(sc, t, f):
    v = sc["v"]
    frame = bg_photo(sc, t, v["bg"], blur=36, dim=0.76) if v.get("bg") else plain_bg().copy()
    frame.alpha_composite(vignette_layer())
    evs = v["events"]
    x0, x1, y = 230, W - 230, 520
    n = len(evs)
    xs = [x0 + (x1 - x0) * (i + 0.5) / n for i in range(n)]
    last = max([i for i, ev in enumerate(evs) if t >= mark(sc, ev[2])], default=-1)
    prog_x = x0 + 40
    if last >= 0:
        prog_x = lerp(xs[last - 1] if last > 0 else x0, xs[last], ease_out((t - mark(sc, evs[last][2])) / 0.6))
    put(frame, rrect((x1 - x0, 6), 3, (255, 255, 255, 50)), x0, y, appear(t, sc["start"] + 0.2, 0.5), "lc")
    if prog_x > x0 + 4:
        put(frame, rrect((int(prog_x - x0), 6), 3, GOLD), x0, y, 1, "lc")
    for i, (yr, txt, at) in enumerate(evs):
        a = appear(t, mark(sc, at), 0.5)
        if a <= 0:
            continue
        put(frame, S(("tdot",), lambda: dot(30)), xs[i], y, a, "cc", lerp(1.6, 1.0, a))
        put(frame, S(("tyr", yr, n), lambda: text_sprite(yr, font("xbold", 56 if n < 5 else 46), GOLD)), xs[i], y - 80 - (1 - a) * 20, a, "cc")
        tw = int(min(330, (x1 - x0) / n - 34))
        put(frame, S(("ttx", txt, tw), lambda: block_sprite(txt, font("med", 30 if n < 5 else 27), tw, align="center")), xs[i], y + 50 + (1 - a) * 20, a, "ct")
    return frame, credit_text(v.get("bg"))


COLORS = {"gold": GOLD, "red": RED, "green": GREEN, "blue": BLUE, "white": WHITE}


def draw_quote(sc, t, f):
    """Pull quote: big quote mark, the line, attribution. Optional blurred photo background."""
    v = sc["v"]
    frame = bg_photo(sc, t, v["bg"], blur=36, dim=0.8) if v.get("bg") else plain_bg().copy()
    frame.alpha_composite(vignette_layer())
    t0 = mark(sc, v.get("at", 0))
    a = appear(t, t0 + 0.1, 0.6)
    q = S(("qtext", v["text"]), lambda: block_sprite(v["text"], font("semi", 50), 1300, line_h=70, align="center"))
    top = H / 2 - 40 - q.height / 2
    put(frame, S(("qmark",), lambda: text_sprite("\u201c", font("serif_b", 200), GOLD, shadow=0)), W / 2, top - 70, a, "cc")
    put(frame, q, W / 2, top + (1 - a) * 20, a, "ct")
    put(frame, S(("qby", v["by"]), lambda: text_sprite("\u2014 " + v["by"], font("med", 30), MUTED)), W / 2, top + q.height + 50,
        appear(t, t0 + 0.6, 0.5), "cc")
    return frame, credit_text(v.get("bg"))


def stat_card(value, label, col):
    w = 500
    vs = text_sprite(value, font("black", 86), col, shadow=0)
    ls = block_sprite(label, font("med", 30), w - 70, WHITE, align="center", shadow=0)
    h = vs.height + ls.height + 70
    img = rrect((w, h), 22, (*PANEL, 235), (*col, 255), 3)
    img.alpha_composite(vs, ((w - vs.width) // 2, 24))
    img.alpha_composite(ls, ((w - ls.width) // 2, 24 + vs.height + 6))
    return shadowed(img, 22, 0.6)


def draw_numbers(sc, t, f):
    """Row of up to 3 stat cards: items = [[value, label, at, color?], ...]."""
    v = sc["v"]
    frame = bg_photo(sc, t, v["bg"], blur=36, dim=0.8) if v.get("bg") else plain_bg().copy()
    frame.alpha_composite(vignette_layer())
    if v.get("title"):
        put(frame, S(("ntitle", v["title"]), lambda: text_sprite(v["title"].upper(), font("semi", 28), GOLD, tracking=6)),
            W / 2, 250, appear(t, sc["start"] + 0.2, 0.5), "cc")
    items = v["items"]
    n = len(items)
    for i, it in enumerate(items):
        val, lab, at = it[0], it[1], it[2]
        col = COLORS.get(it[3] if len(it) > 3 else "gold", GOLD)
        a = appear(t, mark(sc, at) + 0.05, 0.5)
        if a <= 0:
            continue
        x = W / 2 + (i - (n - 1) / 2) * 560
        put(frame, S(("ncard", val, lab, col), lambda: stat_card(val, lab, col)), x, 520 + (1 - a) * 40, a, "cc", lerp(1.08, 1.0, a))
    return frame, credit_text(v.get("bg"))


def dot(r):
    img = Image.new("RGBA", (r * 2 + 8, r * 2 + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([4, 4, r * 2 + 3, r * 2 + 3], fill=GOLD, outline=(15, 15, 18), width=5)
    return img


def draw_fall(sc, t, f):
    v = sc["v"]
    frame = plain_bg((255, 77, 77)).copy()
    put(frame, S(("ftitle", v["title"]), lambda: text_sprite(v["title"], font("xbold", 54))), W / 2, 170, appear(t, sc["start"] + 0.2, 0.5), "cc")
    xs, ys = [380, 960, 1540], [380, 520, 660]
    pts = []
    for i, (yr, val, desc, at) in enumerate(v["points"]):
        a = appear(t, mark(sc, at) + 0.1, 0.5)
        if a <= 0:
            continue
        col = WHITE if i == 0 else RED
        put(frame, S(("fy", yr, i), lambda: text_sprite(yr, font("semi", 28), MUTED, tracking=3)), xs[i], ys[i] - 95, a, "cc")
        put(frame, S(("fv", val, col), lambda: text_sprite(val, font("black", 84), col)), xs[i], ys[i] - 10 + (1 - a) * 20, a, "cc")
        put(frame, S(("fd", desc), lambda: text_sprite(desc, font("med", 30), WHITE)), xs[i], ys[i] + 70, a, "cc")
        pts.append((i, a))
    for i, a in pts[1:]:  # descending connector
        q = ease_out((t - mark(sc, v["points"][i][3])) / 0.6)
        ax, ay, bx, by = xs[i - 1] + 170, ys[i - 1] + 10, xs[i] - 170, ys[i] - 10
        ex, ey = lerp(ax, bx, q), lerp(ay, by, q)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dd = ImageDraw.Draw(lay)
        dd.line([ax, ay, ex, ey], fill=RED + (200,), width=6)
        if q > 0.95:
            ang = math.atan2(by - ay, bx - ax)
            for sgn in (-1, 1):
                dd.line([ex, ey, ex - 22 * math.cos(ang + sgn * 0.5), ey - 22 * math.sin(ang + sgn * 0.5)], fill=RED + (220,), width=6)
        frame.alpha_composite(lay)
    return frame, None


def draw_compare(sc, t, f):
    v = sc["v"]
    frame = bg_photo(sc, t, v["bg"], blur=36, dim=0.78) if v.get("bg") else plain_bg().copy()
    frame.alpha_composite(vignette_layer())
    base = 800
    a = appear(t, sc["start"] + 0.3, 0.5)
    put(frame, rrect((1300, 4), 2, (255, 255, 255, 90)), W / 2, base, a, "cc")
    # left: $750K is ~0.00002% of $4T -> a sliver
    lx, rx = 640, 1280
    put(frame, rrect((180, 4), 1, GOLD), lx, base - 2, a, "cb")
    put(frame, S(("cva", v["a"][0]), lambda: text_sprite(v["a"][0], font("xbold", 60), GOLD)), lx, base - 80, a, "cc")
    put(frame, S(("cla", v["a"][1]), lambda: block_sprite(v["a"][1], font("med", 27), 380, MUTED, align="center")), lx, base + 22, a, "ct")
    put(frame, S(("cpt",), lambda: text_sprite(v.get("note", LB["compare_note"]), font("reg", 22), MUTED)), lx, base - 140, a * 0.8, "cc")
    g = ease_out((t - sc["start"] - 0.9) / 2.2)
    bh = int(470 * g)
    if bh > 2:
        put(frame, rrect((180, bh), 8, GREEN), rx, base - 2, 1, "cb")
    if g > 0.2:
        ga = clamp((g - 0.2) / 0.4)
        put(frame, S(("cvb", v["b"][0]), lambda: text_sprite(v["b"][0], font("xbold", 60), GREEN)), rx, base - bh - 60, ga, "cc")
        put(frame, S(("clb", v["b"][1]), lambda: block_sprite(v["b"][1], font("med", 27), 380, MUTED, align="center")), rx, base + 22, ga, "ct")
    res, at = v["result"]
    if t >= mark(sc, at):
        ra = appear(t, mark(sc, at) + 0.2, 0.5)
        put(frame, S(("cres", res), lambda: tag_sprite(res.upper(), GOLD)), W / 2, 150, ra, "cc", lerp(1.3, 1.0, ra))
    return frame, credit_text(v.get("bg"))


def draw_end(sc, t, f):
    v = sc["v"]
    frame = bg_photo(sc, t, v["bg"], blur=40, dim=0.78) if v.get("bg") else plain_bg().copy()
    frame.alpha_composite(vignette_layer())
    a = appear(t, sc["start"] + 0.2, 0.6)
    put(frame, S(("eser",), lambda: text_sprite(STORY.d.get("series", "").upper(), font("semi", 26), GOLD, tracking=6)), 150, 300, a, "lc")
    put(frame, rrect((84, 6), 3, GOLD), 150, 345, a)
    put(frame, S(("enx",), lambda: text_sprite(LB["next_episode"], font("med", 32), MUTED)), 150, 410, appear(t, mark(sc, 1), 0.5), "lc")
    put(frame, S(("ent", v["next"]), lambda: block_sprite(v["next"], font("xbold", 56), 820)), 136, 440, appear(t, mark(sc, 1) + 0.2, 0.5))
    return frame, credit_text(v.get("bg"))


def bell_icon(color):
    img = Image.new("RGBA", (120, 120), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.pieslice([22, 12, 98, 96], 180, 360, fill=color)
    d.rectangle([22, 54, 98, 84], fill=color)
    d.polygon([(14, 92), (106, 92), (98, 80), (22, 80)], fill=color)
    d.ellipse([48, 92, 72, 112], fill=color)
    d.ellipse([52, 2, 68, 18], fill=color)
    return img


def sub_button(done):
    label = LB["subscribed"] if done else LB["subscribe"]
    ts = text_sprite(label, font("bold", 44), (40, 40, 44) if done else WHITE, tracking=2, shadow=0)
    img = rrect((ts.width + 90, ts.height + 34), 40, (225, 225, 230, 255) if done else (220, 38, 38, 255))
    img.alpha_composite(ts, (45, 17))
    return shadowed(img, 16, 0.55, (0, 6))


def cursor_sprite():
    img = Image.new("RGBA", (60, 80), (0, 0, 0, 0))
    ImageDraw.Draw(img).polygon([(4, 4), (4, 64), (20, 50), (32, 76), (42, 71), (30, 46), (52, 46)], fill=WHITE, outline=(15, 15, 18), width=4)
    return img


def draw_subscribe(sc, t, f):
    v = sc["v"]
    frame = plain_bg((220, 38, 38)).copy()
    t0 = mark(sc, 0)
    a = appear(t, sc["start"] + 0.15, 0.5)
    put(frame, S(("subt",), lambda: text_sprite(LB["subscribe_line1"], font("xbold", 66))), W / 2, 330 + (1 - a) * 20, a, "cc")
    put(frame, S(("subt2",), lambda: text_sprite(LB["subscribe_line2"], font("semi", 36), GOLD)), W / 2, 410 + (1 - a) * 20, appear(t, sc["start"] + 0.4, 0.5), "cc")
    click = t0 + 1.6
    done = t >= click
    bt = S(("subbtn", done), lambda: sub_button(done))
    press = 1 - 0.08 * math.exp(-((t - click) / 0.08) ** 2) if t > click - 0.3 else 1.0
    put(frame, bt, W / 2 - 60, 560, appear(t, sc["start"] + 0.5, 0.5), "cc", press)
    ring = t - (t0 + 2.3)
    ang = 14 * math.sin(ring * 22) * math.exp(-ring * 2.5) if ring > 0 else 0
    bell = S(("bell", done), lambda: bell_icon(GOLD if done else (200, 200, 210)))
    put(frame, bell.rotate(ang, resample=Image.BICUBIC), W / 2 + bt.width / 2 - 20, 560, appear(t, sc["start"] + 0.6, 0.5), "cc", 0.6)
    # cursor glides in, clicks the button, then moves to the bell
    cp = ease((t - (t0 + 0.6)) / 0.9)
    cx, cy = lerp(W / 2 + 420, W / 2 - 40, cp), lerp(820, 585, cp)
    if t > t0 + 1.9:
        q = ease((t - (t0 + 1.9)) / 0.45)
        cx, cy = lerp(cx, W / 2 + bt.width / 2 - 20, q), lerp(cy, 575, q)
    ca = clamp((t - (t0 + 0.5)) / 0.3) * (1 - clamp((t - (t0 + 3.2)) / 0.4))
    put(frame, S(("cursor",), cursor_sprite), cx, cy, ca, "lt")
    if v.get("handle"):
        put(frame, S(("handle", v["handle"]), lambda: text_sprite(v["handle"], font("med", 30), MUTED)), W / 2, 700, appear(t, t0 + 0.8, 0.5), "cc")
    return frame, None


DRAW = {"photo": draw_photo, "chapter": draw_chapter, "title": draw_title, "price": draw_price, "engines": draw_engines,
        "portraits": draw_portraits, "pagerank": draw_pagerank, "googol": draw_googol, "bullets": draw_bullets,
        "check": draw_check, "portal": draw_portal, "cards": draw_cards, "timeline": draw_timeline, "fall": draw_fall,
        "diagram": draw_diagram, "terminal": draw_terminal,
        "compare": draw_compare, "end": draw_end, "subscribe": draw_subscribe, "quote": draw_quote, "numbers": draw_numbers}


# ======================================================================= frame composer
TL: dict = {}
STORY: Story = None  # type: ignore


def scene_at(t):
    sc = TL["scenes"]
    lo, hi = 0, len(sc) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if sc[mid]["start"] <= t:
            lo = mid
        else:
            hi = mid - 1
    return lo


def caption_at(t):
    index = bisect_right(TL["caption_ends"], t)
    if index < len(TL["captions"]):
        c = TL["captions"][index]
        if c["start"] - 0.05 <= t:
            return c["text"]
    return None


def caption_sprite(text):
    ts = text_sprite(text, font("semi", 36), WHITE, shadow=0)
    img = rrect((ts.width + 26, ts.height + 4), 12, (0, 0, 0, 165))
    img.alpha_composite(ts, (13, 2))
    return img


def overlays(frame, sc, t, credit):
    ch = sc.get("chapter")
    if ch and sc["v"]["type"] not in ("title", "end"):
        label = LB["chapter_tag"].format(num=ch[0], title=ch[1].upper())
        put(frame, S(("chtag", label), lambda: text_sprite(label, font("semi", 21), (215, 215, 222), tracking=3, shadow=0.8)), 56, 52, 0.85, "lc")
    if credit:
        put(frame, S(("cred", credit), lambda: text_sprite(credit, font("reg", 18), (200, 200, 208), shadow=0.9)), W - 30, H - 26, 0.75, "rc")
    if source := sc["v"].get("source"):
        put(frame, S(("source", source), lambda: text_sprite(source, font("semi", 21), WHITE)), 56, H - 28, 0.9, "lc")
    cap = caption_at(t) if sc["v"]["type"] != "subscribe" else None
    if cap:
        put(frame, S(("cap", cap), lambda: caption_sprite(cap)), W / 2, H - 70, 1, "cb")


def render_scene(i, t):
    sc = TL["scenes"][i]
    return DRAW[sc["v"]["type"]](sc, t, None)


def render_frame(t, mode="RGB"):
    i = scene_at(t)
    sc = TL["scenes"][i]
    frame, credit = render_scene(i, t)
    if i > 0 and t < sc["start"] + XF:  # crossfade in from the previous scene
        prev, _ = render_scene(i - 1, t)
        frame = Image.blend(prev, frame, ease((t - sc["start"]) / XF))
    if t < 0.6:
        frame = Image.blend(Image.new("RGBA", (W, H), (0, 0, 0, 255)), frame, ease(t / 0.6))
    if t > TL["total"] - 0.8:
        frame = Image.blend(frame, Image.new("RGBA", (W, H), (0, 0, 0, 255)), ease((t - TL["total"] + 0.8) / 0.8))
    overlays(frame, sc, t, credit)
    return frame if mode == "RGBA" else frame.convert(mode)


def render_chunk(args):
    i0, i1, path, fps, size, nvenc_rate = args
    nvenc = nvenc_rate is not None
    mode, pixel_format = ("RGBA", "rgba") if nvenc else ("RGB", "rgb24")
    encoder = publish.nvenc_args(fps, packed_rgb=True) if nvenc else [
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-threads", "3"]
    tmp = path.with_suffix(".part.mp4")
    pacing = ["-readrate", str(nvenc_rate)] if nvenc else []
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", pixel_format, "-s", f"{W}x{H}",
           "-r", str(fps), *pacing, "-i", "-",
           *(["-vf", f"scale={size[0]}:{size[1]}"] if size != (W, H) else []),
           *encoder, str(tmp)]
    try:
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as p:
            for k in range(i0, i1):
                p.stdin.write(render_frame(k / fps, mode).tobytes())
                if (k - i0) % 300 == 0:
                    print(f"  chunk {path.stem}: {k - i0}/{i1 - i0}", flush=True)
            p.stdin.close()
            if p.wait():
                raise RuntimeError(f"ffmpeg failed on {path}")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
    return str(path)


def lower_worker_priority():
    os.nice(5)


# ======================================================================= audio
def build_audio(path):
    total = TL["total"]
    n = int(total * SR) + SR
    voice = np.zeros(n, np.float32)
    fx = np.zeros(n, np.float32)
    for s in TL["segments"]:
        SFX.place(voice, s["audio"], s["start"])
    gen = {"whoosh": lambda: SFX.whoosh(0.45), "pop": SFX.pop, "ding": SFX.ding, "impact": music_gen.impact, "tick": SFX.tick}
    for name, t, g in TL["sfx"]:
        SFX.place(fx, gen[name]().astype(np.float32), max(0.0, t), g)
    bed = AUDIO.bed(SPEC, voice)
    mix = (voice + fx + bed)[: int(total * SR)]
    peak = float(np.max(np.abs(mix)))
    if peak > 0.89:
        mix *= 0.89 / peak
    sf.write(path, np.column_stack([mix, mix]), SR, subtype="PCM_24")


# ======================================================================= thumbnail
def u2net_cutout(img):
    import onnxruntime as ort
    sess = ort.InferenceSession(str(Path.home() / ".u2net/u2net.onnx"), providers=["CPUExecutionProvider"])
    x = np.asarray(img.convert("RGB").resize((320, 320), Image.LANCZOS)).astype(np.float32)
    x = x / max(1.0, x.max())
    x = (x - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
    out = sess.run(None, {sess.get_inputs()[0].name: x.transpose(2, 0, 1)[None].astype(np.float32)})[0][0, 0]
    m = (out - out.min()) / (out.max() - out.min() + 1e-8)
    mask = Image.fromarray((m * 255).astype(np.uint8)).resize(img.size, Image.LANCZOS)
    mask = mask.point(lambda v: 0 if v < 30 else min(255, int((v - 30) * 1.25)))
    rgba = img.convert("RGBA")
    rgba.putalpha(mask)
    return rgba.crop(rgba.getbbox())


def cutout(key):
    p = STORY.work / f"cut_{key}.png"
    if p.exists():
        return Image.open(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    c = u2net_cutout(photo(key))
    c.save(p)
    return c


def rim(cut, color=(255, 255, 255), width=6):
    a = cut.getchannel("A")
    grown = a.filter(ImageFilter.MaxFilter(width * 2 + 1)).filter(ImageFilter.GaussianBlur(2))
    edge = Image.new("RGBA", cut.size, (*color, 0))
    edge.putalpha(grown)
    edge.alpha_composite(cut)
    return edge


def make_thumbnail(out_dir):
    th = {**SPEC.thumbnail.model_dump(), **(SPEC.thumbnail.model_extra or {})}
    img = Image.new("RGBA", (W, H), (8, 8, 12, 255))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(glow)
    for i in range(40, 0, -1):
        r = 760 * i / 40
        d.ellipse([W / 2 - r, 470 - r * 0.8, W / 2 + r, 470 + r * 0.8], fill=(*GOLD, int(70 * (1 - i / 40) ** 1.4)))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(40)))
    d = ImageDraw.Draw(img)
    for y in range(20, H, 44):  # faint zeros texture (googol)
        d.text((-(y % 88), y), "0 " * 90, font=font("mono", 22), fill=(40, 40, 52))
    img.alpha_composite(vignette_layer())

    def place_person(key, h, cx, bottom=H):
        c = rim(cutout(key), (255, 255, 255), 5)
        s = h / c.height
        c = c.resize((int(c.width * s), h), Image.LANCZOS)
        img.alpha_composite(shadowed(c, 26, 0.8, (0, 0)), (int(cx - c.width / 2) - 52, bottom - h - 52 + 52))

    left = th.get("left", [])
    if len(left) >= 2:
        place_person(left[1], 760, 470)
        place_person(left[0], 860, 210)
    elif left:
        place_person(left[0], 900, 300)
    if th.get("right"):
        place_person(th["right"], 900, W - 250)
    elif th.get("right_photo"):
        ph = framed(cover(photo(th["right_photo"]), 560, 700, tuple(th.get("photo_focus", (0.5, 0.45)))), 20)
        ph = ph.rotate(-4, expand=True, resample=Image.BICUBIC)
        img.alpha_composite(ph, (W - ph.width + 40, H - ph.height + 60))
    d = ImageDraw.Draw(img)
    k = text_sprite(th["kicker"], font("black", 64), WHITE, tracking=2, shadow=0.9)
    img.alpha_composite(k, (int(W / 2 + 60 - k.width / 2), 70))
    bsz = 250
    while text_size(th["big"], font("black", bsz))[0] > 1080 and bsz > 120:
        bsz -= 10
    big = text_sprite(th["big"], font("black", bsz), GOLD, shadow=0)
    stroke = Image.new("RGBA", (big.width + 40, big.height + 40), (0, 0, 0, 0))
    ImageDraw.Draw(stroke).text((20 + big.info["pad"], 20 + big.info["pad"]), th["big"], font=font("black", bsz), fill=GOLD,
                                stroke_width=12, stroke_fill=(10, 10, 12), anchor="lt")
    stroke = shadowed(stroke, 20, 0.8, (0, 10))
    img.alpha_composite(stroke, (int(W / 2 + 60 - stroke.width / 2), 150))
    st = stamp_sprite(th["line"], fill=(12, 12, 16, 225))
    st = st.resize((int(st.width * 1.12), int(st.height * 1.12)), Image.LANCZOS)
    img.alpha_composite(shadowed(st, 16, 0.7, (0, 6)), (int(W / 2 + 80 - st.width / 2) - 32, 540 - 32))
    tg = text_sprite(th["tag"], font("black", 58), (10, 10, 12), shadow=0)
    tp = rrect((tg.width + 50, tg.height + 16), 18, (*COLORS.get(th.get("tag_color", "green"), GREEN), 255))
    tp.alpha_composite(tg, (25, 8))
    img.alpha_composite(shadowed(tp, 14, 0.7, (0, 6)), (int(W / 2 + 60 - tp.width / 2) - 28, 820))
    out = img.convert("RGB").resize((1280, 720), Image.LANCZOS)
    out.save(out_dir / "youtube_thumbnail_16x9.png")
    out.save(out_dir / "youtube_thumbnail_16x9.jpg", quality=92)
    return out


# ======================================================================= metadata + run
def extras() -> dict:
    d = STORY.d
    used = []
    for sc in TL["scenes"]:
        v = sc["v"]
        for k in [v.get("img"), v.get("bg"), *v.get("imgs", [])]:
            if k and k in CREDITS and k not in used:
                used.append(k)
    credits = "\n".join(f"- {CREDITS[k]['file'].removeprefix('File:')}: {credit_text(k).removeprefix('Photo: ')} ({CREDITS[k]['url']})"
                        for k in used)
    return {"intro": " ".join(s["text"] for s in TL["segments"][:4]), "summary": d.get("summary", ""),
            "series": d.get("series", ""), "sources": "\n".join(f"- {s}" for s in d.get("sources", [])), "credits": credits}


def write_outputs(out_dir):
    cues = [(s["start"], s["end"], s["text"]) for s in TL["segments"]]
    publish.write_texts(SPEC, out_dir, cues, TL["chapters"], extras())
    (out_dir / "timeline.json").write_text(json.dumps({
        "total": TL["total"], "chapters": TL["chapters"],
        "scenes": [{"type": s["v"]["type"], "start": round(s["start"], 3), "end": round(s["end"], 3)} for s in TL["scenes"]],
        "segments": [{k: v for k, v in s.items() if k != "audio"} for s in TL["segments"]]}, indent=1), encoding="utf-8")


def setup(spec: ComposeSpec, ctx):
    """Load palette, fonts, labels, photo folder and credits from the spec into module state (forked workers inherit it)."""
    global SPEC, STORY, IMG_DIR, BG, WHITE, MUTED, GOLD, RED, GREEN, BLUE, PANEL
    SPEC = spec
    c = spec.brand.palette()
    rgb = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))  # noqa: E731
    BG, WHITE, MUTED, GOLD = rgb(c["bg"]), rgb(c["text"]), rgb(c["muted"]), rgb(c["gold"])
    RED, GREEN, BLUE, PANEL = rgb(c["red"]), rgb(c["green"]), rgb(c["blue"]), rgb(c["panel"])
    COLORS.update({"gold": GOLD, "red": RED, "green": GREEN, "blue": BLUE, "white": WHITE})
    FONT_FILES.clear()
    FONT_FILES.update(spec.brand.font_files())
    FONT_FILES["mono"] = FONT_FILES["mono_bold"]
    font.cache_clear()
    LB.clear()
    LB.update({**LABELS, **spec.documentary.get("labels", {})})
    IMG_DIR = ctx.root / spec.documentary.get("photos_dir", "assets/images/history")
    STORY = Story(spec, ctx.work)
    Ctx.cache.clear()
    plain_bg.cache_clear()
    photo.cache_clear()
    kb_source.cache_clear()
    CREDITS.clear()
    if (IMG_DIR / "credits.json").exists():
        CREDITS.update(json.loads((IMG_DIR / "credits.json").read_text()))
    missing = [k for k in STORY.d["images"] if not (IMG_DIR / f"{k}.jpg").exists()]
    if missing:
        raise FileNotFoundError(f"missing images {missing}: run `python main.py fetch SPEC` first")


def thumbnail(spec, folder, ctx):
    global TL
    setup(spec, ctx)
    TL = build_timeline(STORY, estimate=True)
    make_thumbnail(folder)


def run(spec: ComposeSpec, ctx):
    """ctx.stills: sample frames + thumbnail (estimated timing, no TTS); ctx.smoke: 2 s per chunk end-to-end check."""
    global TL
    setup(spec, ctx)
    STORY.work.mkdir(parents=True, exist_ok=True)
    if ctx.stills:
        TL = build_timeline(STORY, estimate=True)
        sd = STORY.work / "stills"
        sd.mkdir(exist_ok=True)
        for old in sd.glob("*.jpg"):
            old.unlink()
        for i, sc in enumerate(TL["scenes"]):
            ts = [sc["end"] - 0.6] if sc["v"]["type"] == "chapter" else [lerp(sc["start"], sc["end"], 0.35), sc["end"] - 0.3]
            for j, t in enumerate(ts):
                render_frame(t).save(sd / f"{i:02d}_{j}_{sc['v']['type']}.jpg", quality=85)
        make_thumbnail(sd)
        print(f"stills: {sd}  (estimated length {TL['total'] / 60:.1f} min)", flush=True)
        return sd

    TL = build_timeline(STORY)
    out_dir = ctx.folder
    print(f"timeline: {len(TL['scenes'])} scenes, {TL['total'] / 60:.2f} min", flush=True)
    if "thumbnail" in ctx.what and spec.thumbnail:
        make_thumbnail(out_dir)
    if "metadata" in ctx.what and not ctx.preview and not ctx.smoke:
        write_outputs(out_dir)
    if "video" not in ctx.what:
        return out_dir

    wav = STORY.work / "mix.wav"
    build_audio(wav)
    fps = 15 if ctx.preview else spec.output.fps
    size = (960, 540) if ctx.preview else (W, H)
    nframes = int(TL["total"] * fps)
    jobs = min(ctx.jobs, nframes)
    chunk_folder = "chunks_smoke" if ctx.smoke else "chunks_preview" if ctx.preview else "chunks"
    chunks_dir = STORY.work / chunk_folder
    chunks_dir.mkdir(exist_ok=True)
    nvenc = publish.use_nvenc(ctx.preview)
    print(f"video encoding: {'NVIDIA NVENC (RGBA input)' if nvenc else 'libx264'} · {jobs} workers", flush=True)
    nvenc_rate = None
    if nvenc:
        # Spread the input across workers to avoid flooding the shared hardware encoder.
        nvenc_fps = float(os.environ.get("VF_DOCUMENTARY_NVENC_FPS", "180"))
        if nvenc_fps <= 0 or not math.isfinite(nvenc_fps):
            raise ValueError("VF_DOCUMENTARY_NVENC_FPS must be a positive number")
        nvenc_rate = nvenc_fps / (jobs * fps)
        print(f"NVENC input budget: {nvenc_fps:g} frames/s across {jobs} workers", flush=True)
    # Moving archive photos cost more than diagrams. Shorter tasks keep the
    # pool busy even when some parts of a documentary take longer to draw.
    chunks = max(jobs, math.ceil(nframes / (30 * fps))) if nvenc and not ctx.smoke else jobs
    bounds = np.linspace(0, nframes, chunks + 1).astype(int).tolist()
    work = [(start, min(end, start + 2 * fps) if ctx.smoke else end, chunks_dir / f"c{k:02d}.mp4",
             fps, size, nvenc_rate) for k, (start, end) in enumerate(zip(bounds, bounds[1:]))]
    with mp.get_context("fork").Pool(jobs, initializer=lower_worker_priority) as pool:
        parts = pool.map(render_chunk, work, chunksize=1)
    concat = chunks_dir / "concat.txt"
    concat.write_text("".join(f"file '{p}'\n" for p in parts))
    out_mp4 = (STORY.work / ("smoke.mp4" if ctx.smoke else "preview.mp4")) if ctx.preview or ctx.smoke \
        else out_dir / f"{spec.output.file_title}.mp4"
    publish.mux(["-f", "concat", "-safe", "0", "-i", str(concat)], wav, out_mp4, fps, ctx.preview, copy_video=True)
    if not ctx.preview and not ctx.smoke:
        publish.append_index(spec, out_dir, out_mp4)
    print(f"done: {out_mp4}  ({TL['total'] / 60:.2f} min)", flush=True)
    return out_mp4
