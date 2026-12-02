"""Template minimal_editorial."""
from __future__ import annotations
from PIL import Image, ImageDraw
from ..templates.base import BaseThumbnailTemplate
from ..registry import register
from ..core import color as C
from ..core import typography as T
from ..templates._helpers import *


@register
class Template_minimal_editorial(BaseThumbnailTemplate):
    template_id = "minimal_editorial"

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

        draw_headline_block(draw, canvas, headline, 120, 220, 1040, 280, size=90, fill="#FFFFFF", accent=accent, align="center")
        font = T.load_font("Montserrat", 26)
        draw.text((120, 520), c.get("subtitle", ""), font=font, fill=C.to_rgb("#A0A7B5"))

