"""Template glitch_tech."""
from __future__ import annotations
from PIL import Image, ImageDraw
from ..templates.base import BaseThumbnailTemplate
from ..registry import register
from ..core import color as C
from ..core import typography as T
from ..templates._helpers import *


@register
class Template_glitch_tech(BaseThumbnailTemplate):
    template_id = "glitch_tech"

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

        # glitch offset text
        for off, col in [((-4,0),"#38D9FF"), ((4,0),"#FF244F"), ((0,0),"#FFFFFF")]:
            draw_headline_block(draw, canvas, headline, 60+off[0], 160+off[1], 1160, 300, size=110, fill=col, accent=accent)
        # scanlines
        for y in range(0, H, 4):
            draw.line([(0,y),(W,y)], fill=(255,255,255,15), width=1)

