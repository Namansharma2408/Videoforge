"""Typography helpers using Pillow font metrics."""
from __future__ import annotations
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"


def load_font(name: str, size: int) -> ImageFont.FreeTypeFont:
    # search assets/fonts then system
    candidates = []
    if FONT_DIR.exists():
        for p in FONT_DIR.rglob("*"):
            if p.is_file() and name.lower() in p.stem.lower():
                candidates.append(p)
    # system fallbacks
    system = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]
    for s in system:
        if Path(s).exists():
            candidates.append(Path(s))
    if not candidates:
        return ImageFont.load_default()
    try:
        return ImageFont.truetype(str(candidates[0]), size)
    except Exception:
        return ImageFont.load_default()


def measure_text(draw, text, font):
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2]-bbox[0], bbox[3]-bbox[1]


def wrap_text(draw, text, font, max_width):
    words = text.split()
    lines = []
    cur = ""
    for w in words:
        test = (cur + " " + w).strip()
        tw, _ = measure_text(draw, test, font)
        if tw <= max_width or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit_font(draw, text, font_name, max_width, max_height, max_size=120, min_size=24):
    for size in range(max_size, min_size-1, -2):
        font = load_font(font_name, size)
        lines = wrap_text(draw, text, font, max_width)
        total_h = 0
        for ln in lines:
            _, h = measure_text(draw, ln, font)
            total_h += h + 4
        if total_h <= max_height and all(measure_text(draw, ln, font)[0] <= max_width for ln in lines):
            return font, lines
    font = load_font(font_name, min_size)
    return font, wrap_text(draw, text, font, max_width)


def draw_text_with_stroke(draw, xy, text, font, fill, stroke_fill=None, stroke_width=0, anchor=None):
    draw.text(xy, text, font=font, fill=fill, stroke_width=stroke_width,
              stroke_fill=stroke_fill or fill, anchor=anchor)
