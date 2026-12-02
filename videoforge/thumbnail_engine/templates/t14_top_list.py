"""Template top_list."""
from __future__ import annotations
from PIL import Image, ImageDraw
from ..templates.base import BaseThumbnailTemplate
from ..registry import register
from ..core import color as C
from ..core import typography as T
from ..templates._helpers import *


@register
class Template_top_list(BaseThumbnailTemplate):
    template_id = "top_list"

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

        # big number
        num = c.get("number", "7")
        font = T.load_font("Anton", 300)
        draw.text((40, 80), str(num), font=font, fill=C.to_rgb(accent))
        draw_headline_block(draw, canvas, headline, 420, 140, 800, 260, size=90, fill="#FFFFFF", accent=accent)

