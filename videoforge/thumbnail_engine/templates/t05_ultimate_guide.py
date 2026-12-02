"""Template ultimate_guide."""
from __future__ import annotations
from PIL import Image, ImageDraw
from ..templates.base import BaseThumbnailTemplate
from ..registry import register
from ..core import color as C
from ..core import typography as T
from ..templates._helpers import *


@register
class Template_ultimate_guide(BaseThumbnailTemplate):
    template_id = "ultimate_guide"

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

        # central headline
        draw_headline_block(draw, canvas, headline, 100, 200, 1080, 260, size=110, fill="#FFFFFF", accent=accent, align="center")
        draw_badge(draw, (W-200)//2, 500, c.get("badge", "COMPLETE GUIDE"), accent=accent)

