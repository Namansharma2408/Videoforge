"""Component placeholder."""
from __future__ import annotations
from PIL import Image, ImageDraw
from ..core import canvas as C
from ..core import color as CC
from ..core import typography as T


def draw_headline(draw, canvas, text, box, font_name="Anton", fill="#FFFFFF", stroke=None):
    x, y, w, h = box
    font, lines = T.fit_font(draw, text, font_name, w, h, max_size=int(h*0.9), min_size=24)
    cy = y
    for ln in lines:
        tw, th = T.measure_text(draw, ln, font)
        draw.text((x + (w-tw)//2, cy), ln, font=font, fill=CC.to_rgb(fill))
        cy += th + 6
