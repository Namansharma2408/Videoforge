"""Template split_comparison."""
from __future__ import annotations
from PIL import Image, ImageDraw
from ..templates.base import BaseThumbnailTemplate
from ..registry import register
from ..core import color as C
from ..core import typography as T
from ..templates._helpers import *


@register
class Template_split_comparison(BaseThumbnailTemplate):
    template_id = "split_comparison"

    def render(self, canvas, config):
        c = config.content
        v = config.visual
        s = config.style
        accent = s.get("accent", "#FF244F")
        W, H = canvas.width, canvas.height
        draw = canvas.draw
        headline = c.get("headline", ["HEADLINE"])
        if isinstance(headline, str):
            headline = [headline]

        draw_headline_block(draw, canvas, headline, 400, 60, 480, 120, size=60, fill="#FFFFFF", accent=accent, align="center")
        # two halves
        font = T.load_font("Anton", 70)
        draw.text((120, 260), v.get("left", "PYTHON"), font=font, fill=C.to_rgb(accent))
        draw.text((W-260, 260), v.get("right", "C++"), font=font, fill=C.to_rgb("#38D9FF"))
        # VS
        vf = T.load_font("Anton", 90)
        draw.text((W//2-40, 240), "VS", font=vf, fill=C.to_rgb("#FFFFFF"))

