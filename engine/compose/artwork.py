"""Pillow artwork for compose specs: the 16:9 segment backdrop and YouTube thumbnail layouts.
Every colour, font file and word comes from the spec (brand + thumbnail blocks)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from engine.compose import syntax
from engine.compose.schema import ComposeSpec

rgb = syntax.rgb
ROOT = Path(__file__).resolve().parents[2]


@lru_cache(maxsize=None)
def font(path: str, size: int):
    return ImageFont.truetype(path, size)


def radial(size, center, radius, color, alpha):
    yy, xx = np.mgrid[0: size[1], 0: size[0]]
    d = np.sqrt((xx - center[0]) ** 2 + (yy - center[1]) ** 2) / radius
    arr = np.zeros((size[1], size[0], 4), dtype=np.uint8)
    arr[..., 0], arr[..., 1], arr[..., 2] = color
    arr[..., 3] = (np.clip(1 - d, 0, 1) ** 2.2 * alpha * 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def grid(size, step, alpha, width=1):
    g = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(g)
    for x in range(0, size[0], step):
        d.line([(x, 0), (x, size[1])], fill=(255, 255, 255, alpha), width=width)
    for y in range(0, size[1], step):
        d.line([(0, y), (size[0], y)], fill=(255, 255, 255, alpha), width=width)
    return g


def background(spec: ComposeSpec, W=1920, H=1080) -> Image.Image:
    c, bgc = spec.brand.palette(), spec.brand.background
    img = Image.new("RGBA", (W, H), rgb(c["bg"]) + (255,))
    if bgc.grid:
        img.alpha_composite(grid((W, H), 64, 7))
    if bgc.glow:
        img.alpha_composite(radial((W, H), (W + 120, -160), 1100, rgb(c["accent_deep"]), 0.42))
        img.alpha_composite(radial((W, H), (-220, H + 160), 900, rgb(c["accent_deep"]), 0.22))
    if bgc.edge:
        edge = Image.new("RGBA", (W, 8), rgb(c["accent"]) + (255,))
        img.paste(edge, (0, 0), Image.fromarray((np.linspace(255, 30, W)[None, :].repeat(8, 0)).astype(np.uint8)))
    return img.convert("RGB")


def _code_card(lines, filename, language, spec, S, max_w):
    c, f = spec.brand.palette(), spec.brand.font_files()
    syn = spec.brand.syntax_palette()
    cf = font(f["mono"], 30 * S)
    tmp = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    cw = max(tmp.textlength(l, font=cf) for l in lines)
    w, h = int(cw + 90 * S), int(110 * S + 50 * S * len(lines))
    card = Image.new("RGBA", (w + 120 * S, h + 120 * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    ox = oy = 60 * S
    d.rounded_rectangle((ox, oy, ox + w, oy + h), 26 * S, fill=rgb(c["panel"]) + (255,), outline=(110, 30, 42, 255), width=3 * S)
    for k, dot in enumerate([(255, 95, 87), (254, 188, 46), (40, 200, 64)]):
        d.ellipse((ox + 28 * S + k * 30 * S, oy + 24 * S, ox + 46 * S + k * 30 * S, oy + 42 * S), fill=dot)
    if filename:
        d.text((ox + w - 30 * S, oy + 33 * S), filename, font=font(f["mono"], 20 * S), fill=rgb(c["muted"]), anchor="rm")
    d.line((ox, oy + 64 * S, ox + w, oy + 64 * S), fill=(48, 26, 30), width=2 * S)
    y = oy + 88 * S
    for line in lines:
        x = ox + 40 * S
        for tok, colr in syntax.tokens(line, language, syn):
            d.text((x, y), tok, font=cf, fill=rgb(colr))
            x += d.textlength(tok, font=cf)
        y += 50 * S
    card = card.rotate(4, resample=Image.BICUBIC, expand=True)
    if card.width > max_w:
        card = card.resize((int(max_w), int(card.height * max_w / card.width)), Image.LANCZOS)
    return card


def _thumbnail_portrait(img, portrait, colors, fonts, scale):
    with Image.open(ROOT / portrait.photo) as original:
        photo = original.convert("RGBA")
    size = 510 * scale
    photo = photo.resize((size, round(photo.height * size / photo.width)), Image.LANCZOS)
    x, y = 716 * scale, 58 * scale
    halo = Image.new("RGBA", photo.size, (*rgb(colors["accent"]), 0))
    halo.putalpha(photo.getchannel("A").filter(ImageFilter.GaussianBlur(15 * scale))
                  .point(lambda alpha: alpha * 0.62))
    img.alpha_composite(halo, (x, y))
    img.alpha_composite(photo, (x, y))

    # Fade the lower torso so the creator credit reads cleanly at thumbnail size.
    fade_top = 460 * scale
    fade = Image.new("RGBA", (img.width - 630 * scale, img.height - fade_top), (8, 8, 10, 0))
    alpha = Image.linear_gradient("L").resize(fade.size)
    fade.putalpha(alpha.point(lambda value: min(243, round(value * 1.25))))
    img.alpha_composite(fade, (630 * scale, fade_top))
    draw = ImageDraw.Draw(img)
    center = 973 * scale
    draw.text((center, 618 * scale), portrait.name, fill=rgb(colors["text"]),
              font=font(fonts["black"], 44 * scale), anchor="mm",
              stroke_width=2 * scale, stroke_fill=(8, 8, 10))
    draw.text((center, 663 * scale), portrait.role, fill=rgb(colors["warm"]),
              font=font(fonts["bold"], 23 * scale), anchor="mm",
              stroke_width=scale, stroke_fill=(8, 8, 10))


def thumbnail(spec: ComposeSpec, out_png: Path, out_jpg: Path) -> None:
    """Create the landscape headline thumbnail with a code card or a credited portrait."""
    th = spec.thumbnail
    if th.layout == "lesson_portrait":
        return lesson_portrait(spec, out_png, out_jpg)
    c, f = spec.brand.palette(), spec.brand.font_files()
    S = 2
    TW, TH = 1280 * S, 720 * S
    accent, deep, white = rgb(c["accent"]), rgb(c["accent_deep"]), rgb(c["text"])
    img = Image.new("RGBA", (TW, TH), (8, 8, 10, 255))
    img.alpha_composite(radial((TW, TH), (int(TW * 0.8), int(TH * 0.45)), 1500, deep, 0.9))
    img.alpha_composite(radial((TW, TH), (int(TW * 0.05), TH + 200), 1100, deep, 0.35))
    img.alpha_composite(grid((TW, TH), 80, 10, 2))
    M_ = 70 * S

    sx = sy = None
    if th.portrait:
        _thumbnail_portrait(img, th.portrait, c, f, S)
    elif th.code:
        card = _code_card(th.code, th.code_file, th.language, spec, S, TW * 0.52)
        sh = Image.new("RGBA", card.size, (0, 0, 0, 0))
        sh.putalpha(card.getchannel("A").point(lambda a: int(a * 0.8)))
        sx, sy = TW - card.width + 20 * S, int(TH * 0.56 - card.height / 2)
        img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(30 * S)), (sx + 16 * S, sy + 26 * S))
        img.alpha_composite(card, (sx, sy))
    d = ImageDraw.Draw(img)
    if th.badge:
        if th.portrait:
            bx, by, br = TW - 86 * S, 100 * S, 57 * S
            number_size, series_size = 46 * S, 13 * S
            number_y, series_y = by - 9 * S, by + 30 * S
        else:
            bx = (sx + card.width - 170 * S) if sx is not None else TW - 220 * S
            by, br = (sy if sy is not None else 200 * S), 92 * S
            number_size, series_size = 74 * S, 20 * S
            number_y, series_y = by - 14 * S, by + 48 * S
        d.ellipse((bx - br - 8 * S, by - br - 8 * S, bx + br + 8 * S, by + br + 8 * S), fill=(8, 8, 10))
        d.ellipse((bx - br, by - br, bx + br, by + br), fill=accent)
        d.text((bx, number_y), th.badge.get("big", ""), font=font(f["black"], number_size),
               fill=white, anchor="mm")
        d.text((bx, series_y), th.badge.get("small", ""), font=font(f["bold"], series_size),
               fill=white, anchor="mm")

    y = 70 * S
    pf = font(f["bold"], 30 * S)
    pw = d.textlength(th.pill, font=pf)
    d.rounded_rectangle((M_, y, M_ + pw + 48 * S, y + 58 * S), 29 * S, fill=accent)
    d.text((M_ + 24 * S, y + 29 * S), th.pill, font=pf, fill=white, anchor="lm")
    y += 96 * S

    def big(text, size, colr, y):
        fnt = font(f["black"], size * S)
        while d.textlength(text, font=fnt) > TW * 0.52 and size > 40:
            size -= 4
            fnt = font(f["black"], size * S)
        d.text((M_ - 6 * S, y), text, font=fnt, fill=colr, stroke_width=3 * S, stroke_fill=(0, 0, 0))
        return y + int(size * S)

    y = big(th.line1, 150, white, y)
    if th.line2:
        y = big(th.line2, 130, accent, y + 4 * S)
    if th.stamp:
        y += 40 * S
        sf_ = font(f["black"], 44 * S)
        sw = d.textlength(th.stamp, font=sf_)
        d.rounded_rectangle((M_, y, M_ + sw + 44 * S, y + 74 * S), 14 * S, fill=white)
        d.text((M_ + 22 * S, y + 37 * S), th.stamp, font=sf_, fill=(10, 10, 12), anchor="lm")

    out = img.convert("RGB").resize((1280, 720), Image.LANCZOS)
    out.save(out_png, optimize=True)
    out.save(out_jpg, quality=93, optimize=True, progressive=True)
    if out_jpg.stat().st_size >= 2_000_000:
        raise ValueError("thumbnail is over YouTube's 2 MB limit")


def lesson_portrait(spec: ComposeSpec, out_png: Path, out_jpg: Path) -> None:
    """layout "lesson_portrait" (16:9): kicker, two-line headline in a bold-not-black weight, the example
    array before -> after, a quiet takeaway line, and a cut-out portrait popping out of an accent panel.
    Fields: kicker, tag, line1, line2, array {before, after, hot}, takeaway [strong, rest...], portrait.photo."""
    th, c, f = spec.thumbnail, spec.brand.palette(), spec.brand.font_files()
    S = 2
    TW, TH = 1280 * S, 720 * S
    accent, deep, white = rgb(c["accent"]), rgb(c["accent_deep"]), rgb(c["text"])
    muted, good = rgb(c["muted"]), rgb(c["good"])
    bg = (10, 10, 13)
    img = Image.new("RGBA", (TW, TH), bg + (255,))
    img.alpha_composite(radial((TW, TH), (int(TW * 0.25), int(TH * 0.55)), 1300, (40, 12, 18), 0.8))
    dots = Image.new("RGBA", (TW, TH), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dots)
    for gx in range(40 * S, 640 * S, 32 * S):
        for gy in range(40 * S, TH, 32 * S):
            dd.ellipse((gx - 2, gy - 2, gx + 2, gy + 2), fill=(255, 255, 255, 16))
    img.alpha_composite(dots)

    # ---- right: accent panel with rings, portrait pops out of its top edge
    px0, py0, px1, py1, pr = 742 * S, 118 * S, 1236 * S, 676 * S, 40 * S
    panel = Image.new("RGBA", (px1 - px0, py1 - py0))
    grad = np.linspace(0, 1, panel.width + panel.height)
    yy, xx = np.mgrid[0:panel.height, 0:panel.width]
    t = grad[xx + yy][..., None]
    top, bot = np.array(accent, float), np.array(deep, float) * 0.55
    arr = (top * (1 - t) + bot * t).astype(np.uint8)
    panel = Image.fromarray(np.dstack([arr, np.full(arr.shape[:2], 255, np.uint8)]), "RGBA")
    pd = ImageDraw.Draw(panel)
    cx, cy = panel.width // 2 + 10 * S, 40 * S
    for k, r in enumerate(range(90 * S, 900 * S, 70 * S)):
        pd.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 255, 255, max(10, 46 - k * 4)), width=2 * S)
    for k in range(7):
        x0 = panel.width - 210 * S + k * 34 * S
        pd.line([(x0, panel.height), (x0 + 260 * S, panel.height - 260 * S)], fill=(0, 0, 0, 40), width=10 * S)
    pmask = Image.new("L", panel.size, 0)
    ImageDraw.Draw(pmask).rounded_rectangle((0, 0, panel.width - 1, panel.height - 1), pr, fill=255)
    shadow = Image.new("RGBA", (TW, TH), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((px0 + 18 * S, py0 + 30 * S, px1 + 18 * S, py1 + 30 * S), pr,
                                             fill=(0, 0, 0, 170))
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(30 * S)))
    img.paste(panel, (px0, py0), pmask)

    with Image.open(ROOT / th.portrait.photo) as original:
        photo = original.convert("RGBA")
    pw_ = 452 * S
    photo = photo.resize((pw_, round(photo.height * pw_ / photo.width)), Image.LANCZOS)
    ox, oy = (px0 + px1) // 2 - pw_ // 2 + 6 * S, 30 * S
    layer = Image.new("RGBA", (TW, TH), (0, 0, 0, 0))
    layer.alpha_composite(photo, (ox, oy))
    clip = Image.new("L", (TW, TH), 0)
    cd = ImageDraw.Draw(clip)
    cd.rounded_rectangle((px0, py0, px1, py1), pr, fill=255)
    cd.rectangle((px0, 0, px1, py0 + pr), fill=255)
    full = layer.getchannel("A")
    a = Image.composite(full, Image.new("L", (TW, TH), 0), clip)
    layer.putalpha(a)
    soft = Image.new("RGBA", (TW, TH), (0, 0, 0, 0))
    soft.putalpha(a.filter(ImageFilter.GaussianBlur(22 * S)).point(lambda v: v * 0.7))
    img.alpha_composite(soft, (-14 * S, 14 * S))
    rim = Image.new("RGBA", (TW, TH), (255, 255, 255, 0))
    # Rim from the unclipped cut-out, then clipped, so the panel edge never gets a white line.
    rim_a = full.filter(ImageFilter.MaxFilter(9)).point(lambda v: 255 if v > 90 else 0).filter(ImageFilter.GaussianBlur(1))
    rim.putalpha(Image.composite(rim_a, Image.new("L", (TW, TH), 0), clip))
    img.alpha_composite(rim)
    img.alpha_composite(layer)

    d = ImageDraw.Draw(img)

    # ---- left column
    M_ = 72 * S
    y = 78 * S
    kf = font(f["semi"], 24 * S)
    d.rounded_rectangle((M_, y, M_ + 6 * S, y + 30 * S), 3 * S, fill=accent)
    kx = M_ + 22 * S
    for ch in th.get("kicker", th.pill):
        d.text((kx, y + 15 * S), ch, font=kf, fill=white, anchor="lm")
        kx += d.textlength(ch, font=kf) + 3 * S
    tag = th.get("tag")
    if tag:
        tc = rgb(c.get(tag.get("color", "good"), tag.get("color", "good")))
        tf = font(f["semi"], 20 * S)
        tx = kx + 20 * S
        tw_ = d.textlength(tag["text"], font=tf)
        d.rounded_rectangle((tx, y, tx + tw_ + 28 * S, y + 30 * S), 15 * S, outline=tc, width=2 * S)
        d.text((tx + 14 * S + tw_ / 2, y + 15 * S), tag["text"], font=tf, fill=tc, anchor="mm")

    y += 52 * S
    for text, colr in ((th.line1, white), (th.line2, accent)):
        if not text:
            continue
        size = 128
        hf = font(f["bold"], size * S)
        while d.textlength(text, font=hf) > 620 * S and size > 60:
            size -= 4
            hf = font(f["bold"], size * S)
        d.text((M_ - 5 * S, y), text, font=hf, fill=colr)
        y += int(size * 1.02 * S)

    array = th.get("array")
    if array:
        y += 26 * S
        cell, gap = 66 * S, 10 * S
        vf = font(f["semi"], 30 * S)
        lf = font(f["med"], 17 * S)
        hot = array.get("hot", 0)
        for k, (label, values) in enumerate((("BEFORE", array["before"]), ("AFTER", array["after"]))):
            d.text((M_, y + cell / 2), label, font=lf, fill=muted, anchor="lm")
            x = M_ + 92 * S
            for v in values:
                box = (x, y, x + cell, y + cell)
                if v == hot:
                    glow = Image.new("RGBA", (TW, TH), (0, 0, 0, 0))
                    ImageDraw.Draw(glow).rounded_rectangle(box, 14 * S, fill=accent + (120,))
                    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(12 * S)))
                    d = ImageDraw.Draw(img)
                    d.rounded_rectangle(box, 14 * S, fill=accent)
                    ink = white
                elif k:
                    d.rounded_rectangle(box, 14 * S, fill=(16, 38, 28), outline=good, width=2 * S)
                    ink = white
                else:
                    d.rounded_rectangle(box, 14 * S, fill=(24, 24, 30), outline=(62, 62, 72), width=2 * S)
                    ink = (225, 225, 232)
                d.text((x + cell / 2, y + cell / 2), str(v), font=vf, fill=ink, anchor="mm")
                x += cell + gap
            if not k:
                y += cell + 8 * S
                ax = M_ + 92 * S + (cell + gap) * len(values) / 2 - gap / 2
                d.line([(ax - 14 * S, y + 4 * S), (ax, y + 18 * S), (ax + 14 * S, y + 4 * S)],
                       fill=muted, width=3 * S, joint="curve")
                y += 26 * S
            else:
                y += cell

    takeaway = th.get("takeaway") or []
    if takeaway:
        y += 40 * S
        sf, rf = font(f["semi"], 30 * S), font(f["reg"], 30 * S)
        x = M_
        for k, part in enumerate(takeaway):
            if k:
                d.text((x + 14 * S, y), "·", font=rf, fill=accent, anchor="lm")
                x += 40 * S
            d.text((x, y), part, font=sf if k == 0 else rf, fill=white if k == 0 else muted, anchor="lm")
            x += d.textlength(part, font=sf if k == 0 else rf)

    out = img.convert("RGB").resize((1280, 720), Image.LANCZOS)
    out.save(out_png, optimize=True)
    out.save(out_jpg, quality=93, optimize=True, progressive=True)
    if out_jpg.stat().st_size >= 2_000_000:
        raise ValueError("thumbnail is over YouTube's 2 MB limit")


# ------------------------------------------------------------------ 9:16 reel backdrop + quiz layouts
def reel_background(spec: ComposeSpec, strong: bool = False, W: int = 1080, H: int = 1920) -> Image.Image:
    """Dark grid with accent glows, diagonal slashes bottom-right and a fading top edge."""
    c = spec.brand.palette()
    accent, deep = rgb(c["accent"]), rgb(c["accent_deep"])
    img = Image.new("RGBA", (W, H), rgb(c["bg"]) + (255,))
    img.alpha_composite(grid((W, H), 60, 9))
    img.alpha_composite(radial((W, H), (W + 60, -120), 1150, deep, 0.85 if strong else 0.55))
    img.alpha_composite(radial((W, H), (-200, H + 150), 900, deep, 0.45 if strong else 0.28))
    sl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    s = ImageDraw.Draw(sl)
    for k in range(6):
        x0 = W - 320 + k * 46
        s.line([(x0, H), (x0 + 420, H - 420)], fill=accent + (34 if strong else 22,), width=14)
    img.alpha_composite(sl)
    edge = Image.new("RGBA", (W, 10), accent + (255,))
    img.paste(edge, (0, 0), Image.fromarray((np.linspace(255, 40, W)[None, :].repeat(10, 0)).astype(np.uint8)))
    return img


def quiz_cover_9x16(spec: ComposeSpec, quiz: dict, paths: list[Path]) -> None:
    """Quiz reel cover: pill + side tag, big headline (lines from `red_from` in the accent colour),
    code window, the four options without the answer, and a comment prompt."""
    th, c, f = spec.thumbnail, spec.brand.palette(), spec.brand.font_files()
    syn, lang = spec.brand.syntax_palette(), quiz.get("language", "auto")
    W, H = 1080, 1920
    RED, WHITE, MUTED, PANEL = rgb(c["accent"]), rgb(c["text"]), rgb(c["muted"]), rgb(c["panel"])
    img = reel_background(spec, strong=True)
    wm = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(wm).text((W - 520, 160), "?", font=font(f["black"], 900), fill=(0, 0, 0, 0),
                            stroke_width=6, stroke_fill=RED + (70,))
    img.alpha_composite(wm)
    d = ImageDraw.Draw(img)
    M = 72
    pf = font(f["bold"], 34)
    pw = d.textlength(th.pill, font=pf)
    y = 330
    d.rounded_rectangle((M, y, M + pw + 56, y + 64), 32, fill=RED)
    d.text((M + 28, y + 32), th.pill, font=pf, fill=WHITE, anchor="lm")
    d.text((W - M, y + 32), th.get("tag", ""), font=font(f["bold"], 28), fill=MUTED, anchor="rm")
    y += 100
    for i, line in enumerate(th.get("lines")):
        fh = font(f["black"], 138)
        while d.textlength(line, font=fh) > W - 2 * M:
            fh = font(f["black"], fh.size - 6)
        d.text((M - 4, y), line, font=fh, fill=RED if i >= th.get("red_from", 99) else WHITE)
        y += int(fh.size * 1.02)
    y += 40
    lines = quiz["code"]
    cf = font(f["mono"], 40)
    while max(d.textlength(l, font=cf) for l in lines) > W - 2 * M - 80:
        cf = font(f["mono"], cf.size - 2)
    lh = int(cf.size * 1.45)
    box_h = 76 + lh * len(lines) + 40
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((M, y + 18, W - M, y + box_h + 18), 26, fill=(0, 0, 0, 170))
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(18)))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((M, y, W - M, y + box_h), 26, fill=PANEL, outline=(60, 24, 30), width=3)
    for k, dot in enumerate([(255, 95, 87), (254, 188, 46), (40, 200, 64)]):
        d.ellipse((M + 30 + k * 34, y + 28, M + 50 + k * 34, y + 48), fill=dot)
    d.text((W - M - 30, y + 38), quiz["filename"], font=font(f["mono"], 26), fill=MUTED, anchor="rm")
    d.line((M, y + 70, W - M, y + 70), fill=(42, 26, 29), width=2)
    cy = y + 96
    for line in lines:
        x = M + 40
        for tok, colr in syntax.tokens(line, lang, syn):
            d.text((x, cy), tok, font=cf, fill=rgb(colr))
            x += d.textlength(tok, font=cf)
        cy += lh
    y += box_h + 36
    of, omf = font(f["semi"], 34), font(f["mono"], 30)
    cw, ch = (W - 2 * M - 24) // 2, 92
    for i, opt in enumerate(quiz["options"]):
        r, col_ = divmod(i, 2)
        x0, y0 = M + col_ * (cw + 24), y + r * (ch + 20)
        d.rounded_rectangle((x0, y0, x0 + cw, y0 + ch), 20, fill=(22, 22, 26), outline=(58, 58, 66), width=2)
        d.rounded_rectangle((x0 + 18, y0 + 18, x0 + 74, y0 + 74), 14, fill=(40, 40, 46))
        d.text((x0 + 46, y0 + 46), "ABCD"[i], font=font(f["black"], 32), fill=WHITE, anchor="mm")
        fo = omf if (any(ch_ in opt for ch_ in "<>") or "  " in opt) else of
        txt = opt
        while d.textlength(txt, font=fo) > cw - 110 and len(txt) > 3:
            txt = txt[:-2].rstrip() + "…" if not txt.endswith("…") else txt[:-2] + "…"
        d.text((x0 + 92, y0 + 46), txt, font=fo, fill=WHITE, anchor="lm")
    y += 2 * ch + 20 + 50
    d.line((M, y, M + 90, y), fill=RED, width=6)
    d.text((M, y + 26), th.get("footer", ""), font=font(f["bold"], 32), fill=WHITE)
    d.text((W - M, y + 26), spec.brand.handle, font=font(f["mono"], 28), fill=MUTED, anchor="ra")
    out = img.convert("RGB")
    for p in paths:
        out.save(p, optimize=True)


def quiz_score_16x9(spec: ComposeSpec, code: list[str], language: str, out_png: Path, out_jpg: Path) -> None:
    """Long-form quiz thumbnail: topic pill, "20 <TOPIC>" / "QUESTIONS" headline, stamp, tilted code card
    with two open answer chips and a "?/N YOUR SCORE" badge."""
    th, c, f = spec.thumbnail, spec.brand.palette(), spec.brand.font_files()
    syn = spec.brand.syntax_palette()
    RED, DEEP, WHITE = rgb(c["accent"]), rgb(c["accent_deep"]), rgb(c["text"])
    S = 2
    TW, TH = 1280 * S, 720 * S
    img = Image.new("RGBA", (TW, TH), (8, 8, 10, 255))
    img.alpha_composite(radial((TW, TH), (int(TW * 0.78), int(TH * 0.42)), 1500, DEEP, 0.95))
    img.alpha_composite(radial((TW, TH), (int(TW * 0.05), TH + 200), 1100, DEEP, 0.35))
    img.alpha_composite(grid((TW, TH), 80, 10, 2))
    M = 70 * S
    card_w, card_h = 540 * S, 440 * S
    card = Image.new("RGBA", (card_w + 120 * S, card_h + 120 * S), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    ox, oy = 60 * S, 60 * S
    cd.rounded_rectangle((ox, oy, ox + card_w, oy + card_h), 26 * S, fill=(18, 18, 21, 255), outline=(90, 30, 40, 255), width=3 * S)
    for k, dot in enumerate([(255, 95, 87), (254, 188, 46), (40, 200, 64)]):
        cd.ellipse((ox + 28 * S + k * 30 * S, oy + 24 * S, ox + 46 * S + k * 30 * S, oy + 42 * S), fill=dot)
    cd.line((ox, oy + 64 * S, ox + card_w, oy + 64 * S), fill=(48, 26, 30), width=2 * S)
    cf = font(f["mono"], 30 * S)
    cy = oy + 92 * S
    for line in code:
        x = ox + 34 * S
        for tok, colr in syntax.tokens(line, language, syn):
            cd.text((x, cy), tok, font=cf, fill=rgb(colr))
            x += cd.textlength(tok, font=cf)
        cy += 46 * S
    chip_y = oy + card_h - 196 * S
    for i, (letter, txt) in enumerate(th.get("chips")):
        y0 = chip_y + i * 92 * S
        cd.rounded_rectangle((ox + 30 * S, y0, ox + card_w - 30 * S, y0 + 76 * S), 16 * S, fill=(26, 26, 30, 255),
                             outline=(64, 64, 72), width=3 * S)
        cd.rounded_rectangle((ox + 44 * S, y0 + 12 * S, ox + 96 * S, y0 + 64 * S), 12 * S, fill=(46, 46, 52))
        cd.text((ox + 70 * S, y0 + 38 * S), letter, font=font(f["black"], 30 * S), fill=WHITE, anchor="mm")
        cd.text((ox + 118 * S, y0 + 38 * S), txt, font=font(f["semi"], 34 * S), fill=WHITE, anchor="lm")
        mx, my = ox + card_w - 80 * S, y0 + 38 * S
        cd.ellipse((mx - 24 * S, my - 24 * S, mx + 24 * S, my + 24 * S), fill=RED)
        cd.text((mx, my), "?", font=font(f["black"], 34 * S), fill=WHITE, anchor="mm")
    card = card.rotate(4, resample=Image.BICUBIC, expand=True)
    sh = Image.new("RGBA", card.size, (0, 0, 0, 0))
    sh.putalpha(card.getchannel("A").point(lambda a: int(a * 0.8)))
    sx, sy = TW - card.width + 10 * S, int(TH * 0.5 - card.height / 2) + 40 * S
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(30 * S)), (sx + 16 * S, sy + 26 * S))
    img.alpha_composite(card, (sx, sy))
    d = ImageDraw.Draw(img)
    bx, by, br = sx + card.width - 150 * S, sy + 10 * S, 88 * S
    d.ellipse((bx - br - 8 * S, by - br - 8 * S, bx + br + 8 * S, by + br + 8 * S), fill=(8, 8, 10))
    d.ellipse((bx - br, by - br, bx + br, by + br), fill=RED)
    d.text((bx, by - 16 * S), th.get("badge_big", "?/20"), font=font(f["black"], 58 * S), fill=WHITE, anchor="mm")
    d.text((bx, by + 40 * S), th.get("badge_small", "YOUR SCORE"), font=font(f["bold"], 19 * S), fill=WHITE, anchor="mm")
    pf = font(f["bold"], 30 * S)
    pw = d.textlength(th.pill, font=pf)
    y = 70 * S
    d.rounded_rectangle((M, y, M + pw + 48 * S, y + 58 * S), 29 * S, fill=RED)
    d.text((M + 24 * S, y + 29 * S), th.pill, font=pf, fill=WHITE, anchor="lm")
    y += 92 * S
    for text, size, colr in ((th.line1, 150, WHITE), (th.line2, 104, RED)):
        fb = font(f["black"], size * S)
        d.text((M - 6 * S, y), text, font=fb, fill=colr, stroke_width=3 * S, stroke_fill=(0, 0, 0))
        y += int(size * S * 0.98) + (4 * S if colr == WHITE else 0)
    y += 34 * S
    sf_ = font(f["black"], 44 * S)
    sw = d.textlength(th.stamp, font=sf_)
    d.rounded_rectangle((M, y, M + sw + 44 * S, y + 74 * S), 14 * S, fill=WHITE)
    d.text((M + 22 * S, y + 37 * S), th.stamp, font=sf_, fill=(10, 10, 12), anchor="lm")
    out = img.convert("RGB").resize((1280, 720), Image.LANCZOS)
    out.save(out_png, optimize=True)
    out.save(out_jpg, quality=93, optimize=True, progressive=True)


def cover_code_9x16(spec: ComposeSpec, paths: list[Path]) -> None:
    """layout "headline_code_9x16" (reel cover): pill + tag, two-line headline, a stamp, a straight code
    window and a round badge. Fields: pill, tag, line1, line2, stamp, badge {big, small}, code, code_file,
    language, footer. Keeps the middle of the frame busy for the 1:1 grid crop on Instagram."""
    th, c, f = spec.thumbnail, spec.brand.palette(), spec.brand.font_files()
    syn = spec.brand.syntax_palette()
    W, H, M = 1080, 1920, 72
    RED, WHITE, MUTED, PANEL = rgb(c["accent"]), rgb(c["text"]), rgb(c["muted"]), rgb(c["panel"])
    img = reel_background(spec, strong=True)
    d = ImageDraw.Draw(img)
    y = 300
    pf = font(f["bold"], 34)
    pw = d.textlength(th.pill, font=pf)
    d.rounded_rectangle((M, y, M + pw + 56, y + 64), 32, fill=RED)
    d.text((M + 28, y + 32), th.pill, font=pf, fill=WHITE, anchor="lm")
    if th.get("tag"):
        d.text((W - M, y + 32), th.get("tag"), font=font(f["bold"], 30), fill=MUTED, anchor="rm")
    y += 110
    for text, colr, size in ((th.line1, WHITE, 190), (th.line2, RED, 150)):
        if not text:
            continue
        fh = font(f["black"], size)
        while d.textlength(text, font=fh) > W - 2 * M:
            fh = font(f["black"], fh.size - 6)
        d.text((M - 6, y), text, font=fh, fill=colr, stroke_width=4, stroke_fill=(0, 0, 0))
        y += int(fh.size * 1.04)
    if th.stamp:
        y += 26
        sf_ = font(f["black"], 50)
        sw = d.textlength(th.stamp, font=sf_)
        d.rounded_rectangle((M, y, M + sw + 50, y + 86), 16, fill=WHITE)
        d.text((M + 25, y + 43), th.stamp, font=sf_, fill=(10, 10, 12), anchor="lm")
        y += 86
    y += 70
    lines, lang = th.code, th.language
    if lines:
        cf = font(f["mono"], 40)
        while max(d.textlength(l, font=cf) for l in lines) > W - 2 * M - 90:
            cf = font(f["mono"], cf.size - 2)
        lh = int(cf.size * 1.5)
        box_h = 76 + lh * len(lines) + 40
        shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rounded_rectangle((M, y + 18, W - M, y + box_h + 18), 26, fill=(0, 0, 0, 170))
        img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(18)))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((M, y, W - M, y + box_h), 26, fill=PANEL, outline=(60, 24, 30), width=3)
        for k, dot in enumerate([(255, 95, 87), (254, 188, 46), (40, 200, 64)]):
            d.ellipse((M + 30 + k * 34, y + 28, M + 50 + k * 34, y + 48), fill=dot)
        d.text((W - M - 30, y + 38), th.code_file, font=font(f["mono"], 26), fill=MUTED, anchor="rm")
        d.line((M, y + 70, W - M, y + 70), fill=(42, 26, 29), width=2)
        cy = y + 96
        for line in lines:
            x = M + 40
            for tok, colr in syntax.tokens(line, lang, syn):
                d.text((x, cy), tok, font=cf, fill=rgb(colr))
                x += d.textlength(tok, font=cf)
            cy += lh
        if th.badge:
            bx, by, br = W - M - 110, y - 20, 110
            d.ellipse((bx - br - 10, by - br - 10, bx + br + 10, by + br + 10), fill=(8, 8, 10))
            d.ellipse((bx - br, by - br, bx + br, by + br), fill=RED)
            d.text((bx, by - 16), th.badge.get("big", ""), font=font(f["black"], 80), fill=WHITE, anchor="mm")
            d.text((bx, by + 54), th.badge.get("small", ""), font=font(f["bold"], 24), fill=WHITE, anchor="mm")
        y += box_h
    y += 60
    d.line((M, y, M + 90, y), fill=RED, width=6)
    d.text((M, y + 26), th.get("footer", ""), font=font(f["bold"], 34), fill=WHITE)
    d.text((W - M, y + 26), spec.brand.handle, font=font(f["mono"], 28), fill=MUTED, anchor="ra")
    out = img.convert("RGB")
    for p in paths:
        out.save(p, optimize=True)
