"""Template 3d_concept."""
from __future__ import annotations
from PIL import Image, ImageDraw
from ..templates.base import BaseThumbnailTemplate
from ..registry import register
from ..core import color as C
from ..core import typography as T
from ..templates._helpers import *


@register
class Template_3d_concept(BaseThumbnailTemplate):
    template_id = "3d_concept"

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

        draw_headline_block(draw, canvas, headline, 60, 120, 560, 260, size=90, fill="#FFFFFF", accent=accent)
        # pseudo-3d sphere
        for r in range(200, 0, -20):
            draw.ellipse([W-420-r, H//2-r, W-220+r, H//2+r], outline=C.to_rgb(accent), width=2)

