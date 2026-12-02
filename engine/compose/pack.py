"""Upload packages for finished renders (`python main.py pack SPEC`): used by v1 specs (`publish` block).

Copies the rendered MP4 (+ captions/chapters) from `publish.source` into `publish.folder` as
<file_title>.mp4, writes youtube_metadata.json and instagram_caption.txt (placeholders {youtube}
{instagram}), draws a 9:16 cover from a real frame (layout frame_headline) and appends an index row.
Safe to re-run: a renamed title renames the video and keeps the upload-results file in step.
"""
from __future__ import annotations

import csv
import io
import json
import re
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from engine.compose.publish import links
from engine.compose.schema import DEFAULT_FONT_FILES

ROOT = Path(__file__).resolve().parents[2]
W, H = 1080, 1920


def font(key, size):
    return ImageFont.truetype(DEFAULT_FONT_FILES[key], size)


def grab_frame(mp4: Path, t: float) -> Image.Image:
    png = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(mp4), "-frames:v", "1",
                          "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, check=True).stdout
    return Image.open(io.BytesIO(png)).convert("RGB")


def cover_crop(im, w, h):
    s = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def vgrad(w, h, color, a_top, a_bot):
    g = Image.new("L", (1, h))
    for y in range(h):
        g.putpixel((0, y), round(a_top + (a_bot - a_top) * y / max(1, h - 1)))
    layer = Image.new("RGBA", (w, h), tuple(color) + (0,))
    layer.putalpha(g.resize((w, h)))
    return layer


def feather_mask(w, h, edge, side_edge=0):
    def ramp(n, e):
        g = Image.new("L", (n, 1), 255)
        for i in range(min(e, n // 2)):
            a = round(255 * (i / e) ** 1.6)
            g.putpixel((i, 0), a)
            g.putpixel((n - 1 - i, 0), a)
        return g
    vert = ramp(h, edge).transpose(Image.Transpose.ROTATE_90).resize((w, h))
    return ImageChops.multiply(vert, ramp(w, side_edge).resize((w, h))) if side_edge else vert


def fit_lines(lines, max_w, max_size, min_size=70):
    size = max_size
    while size > min_size:
        f = font("black", size)
        if all(f.getlength(l) <= max_w for l in lines):
            return f, size
        size -= 4
    return font("black", min_size), min_size


def draw_headline(canvas, lines, accent_words, st, top):
    lines = [l.upper() for l in lines]
    f, size = fit_lines(lines, W - 110, 170 if len(lines) <= 2 else 150)
    lh = round(size * 1.02)
    layer, glow, shadow = (Image.new("RGBA", canvas.size, (0, 0, 0, 0)) for _ in range(3))
    d, dg, ds = ImageDraw.Draw(layer), ImageDraw.Draw(glow), ImageDraw.Draw(shadow)
    space = f.getlength(" ")
    y = top
    for line in lines:
        words = line.split(" ")
        x = (W - (sum(f.getlength(w) for w in words) + space * (len(words) - 1))) / 2
        for w in words:
            hot = re.sub(r"[^A-Z0-9]", "", w) in accent_words
            d.text((x, y), w, font=f, fill=tuple(st["accent"] if hot else st["text"]) + (255,))
            ds.text((x + 6, y + 8), w, font=f, fill=(0, 0, 0, 150 if st["dark"] else 22))
            if hot and st["glow"]:
                dg.text((x, y), w, font=f, fill=tuple(st["accent"]) + (255,))
            x += f.getlength(w) + space
        y += lh
    canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(10)))
    if st["glow"]:
        canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(28)))
        canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(10)))
    canvas.alpha_composite(layer)
    return y


def pill(canvas, text, cx, y, st, size=40):
    f = font("bold", size)
    tw = f.getlength(text)
    pad_x, h = 34, size + 30
    x0 = round(cx - tw / 2 - pad_x)
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle((x0, y, x0 + tw + 2 * pad_x, y + h), radius=h // 2, fill=tuple(st["pill_bg"]) + (255,))
    d.text((cx, y + h / 2), text, font=f, fill=tuple(st["pill_fg"]), anchor="mm")
    return y + h


def frame_cover(mp4: Path, cv, dest: Path) -> None:
    st = cv.style
    frame = grab_frame(mp4, cv.frame_t)
    text = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    y = pill(text, cv.badge, W // 2, 120, st)
    y = draw_headline(text, cv.headline, {a.upper() for a in cv.accent}, st, y + 40)
    if cv.kicker:
        ImageDraw.Draw(text).text((W // 2, y + 22), cv.kicker, font=font("semi", 50), fill=tuple(st["sub"]), anchor="ma")
        y += 22 + 60
    d = ImageDraw.Draw(text)
    footer_top = H - 250
    d.rounded_rectangle((W // 2 - 70, footer_top, W // 2 + 70, footer_top + 8), radius=4, fill=tuple(st["accent"]))
    d.text((W // 2, H - 205), cv.footer, font=font("bold", 44), fill=tuple(st["text"]), anchor="ma")
    d.text((W // 2, H - 140), cv.handle, font=font("semi", 38), fill=tuple(st["sub"]), anchor="ma")
    bg = cover_crop(frame, W, H).filter(ImageFilter.GaussianBlur(60)).convert("RGBA")
    bg.alpha_composite(Image.new("RGBA", (W, H), tuple(st["shade"]) + (150 if st["dark"] else 170,)))
    b0, b1 = cv.hero_band
    band = frame.crop((0, round(frame.height * b0), frame.width, round(frame.height * b1)))
    top, bottom = max(y - 20, 560), footer_top - 10
    s = min((W + 40) / band.width, (bottom - top + 140) / band.height)
    band = band.resize((round(band.width * s), round(band.height * s)), Image.LANCZOS)
    bg.paste(band, ((W - band.width) // 2, top + max(0, (bottom - top - band.height) // 2) - 40),
             feather_mask(*band.size, 140, 0 if band.width >= W else 110))
    bg.alpha_composite(vgrad(W, max(top, 600), st["shade"], 250, 0), (0, 0))
    bg.alpha_composite(vgrad(W, 560, st["shade"], 0, 255), (0, H - 560))
    bg.alpha_composite(text)
    bg.convert("RGB").save(dest, optimize=True)


def _fill(s: str) -> str:
    lk = links()
    return s.format_map({"youtube": lk.get("youtube", ""), "instagram": lk.get("instagram", "")})


def pack(pub, thumbs_only: bool = False) -> Path:
    dest = ROOT / pub.folder
    src = ROOT / pub.source if pub.source else dest
    name = pub.file_title
    if not src.is_dir():
        src = dest  # raw render already cleaned up: refresh in place
    mp4s = [p for p in src.glob("*.mp4") if not p.name.startswith("instagram_story")]
    if len(mp4s) != 1:
        raise ValueError(f"{src}: expected one mp4, found {len(mp4s)}")
    if not thumbs_only and src != dest:
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True)
        shutil.copy2(mp4s[0], dest / f"{name}.mp4")
        for pat in ("*.srt", "*.vtt", "chapters.txt"):
            for f in src.glob(pat):
                shutil.copy2(f, dest / f.name)
        mp4s = [dest / f"{name}.mp4"]
    elif not thumbs_only and mp4s[0].name != f"{name}.mp4":
        for old in dest.glob("*_cover_9x16.png"):
            old.unlink()
        results = mp4s[0].with_name(mp4s[0].stem + "_upload_results.json")
        if results.exists():
            results.rename(dest / f"{name}_upload_results.json")
        mp4s = [mp4s[0].rename(dest / f"{name}.mp4")]
    if not thumbs_only:
        yt, ig = pub.youtube, pub.instagram
        meta = {"title": yt.title, "description": _fill(yt.description), "tags": list(dict.fromkeys(yt.tags))}
        caption = _fill(ig.caption)
        for field in (meta["title"], meta["description"], caption):
            if "<" in field or ">" in field:
                raise ValueError("'<' or '>' not allowed (YouTube rejects them)")
        if sum(len(t) for t in meta["tags"]) + len(meta["tags"]) > 480:
            raise ValueError("tags exceed YouTube's 500-char budget")
        if len(caption) > 2200 or caption.count("#") > 30:
            raise ValueError("Instagram caption too long or too many hashtags")
        (dest / "youtube_metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (dest / "instagram_caption.txt").write_text(caption, encoding="utf-8")
    thumb = dest / "youtube_thumbnail_9x16.png"
    frame_cover(mp4s[0], pub.cover, thumb)
    shutil.copy2(thumb, dest / f"{name}_cover_9x16.png")
    if pub.index and not thumbs_only:
        path = ROOT / pub.index.path
        rows = list(csv.reader(path.open(encoding="utf-8"))) if path.exists() else [["folder", "video", "source_collection", "topic"]]
        row = [dest.name, str((dest / f"{name}.mp4").relative_to(ROOT)), pub.index.category, pub.index.slug]
        hit = [i for i, r in enumerate(rows) if r and r[0] == dest.name]
        if hit:
            rows[hit[0]] = row
        else:
            rows.append(row)
        with path.open("w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(rows)
    return dest
