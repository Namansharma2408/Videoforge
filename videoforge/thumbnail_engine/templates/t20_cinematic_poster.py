"""Template cinematic_poster."""
from __future__ import annotations
from PIL import Image, ImageDraw
from ..templates.base import BaseThumbnailTemplate
from ..registry import register
from ..core import color as C
from ..core import typography as T
from ..templates._helpers import *


@register
class Template_cinematic_poster(BaseThumbnailTemplate):
    template_id = "cinematic_poster"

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

        draw_headline_block(draw, canvas, headline, 80, 260, 1120, 300, size=100, fill="#FFFFFF", accent=accent, align="center")
        draw_badge(draw, (W-220)//2, 580, c.get("badge", "SPECIAL"), accent=accent)

