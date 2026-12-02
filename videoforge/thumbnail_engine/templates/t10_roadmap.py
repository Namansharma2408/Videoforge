"""Template learning_roadmap."""
from __future__ import annotations
from PIL import Image, ImageDraw
from ..templates.base import BaseThumbnailTemplate
from ..registry import register
from ..core import color as C
from ..core import typography as T
from ..templates._helpers import *


@register
class Template_learning_roadmap(BaseThumbnailTemplate):
    template_id = "learning_roadmap"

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

        draw_headline_block(draw, canvas, headline, 60, 60, 500, 160, size=80, fill="#FFFFFF", accent=accent)
        steps = v.get("steps", ["1","2","3","4"])
        for i, st in enumerate(steps[:6]):
            x = 100 + i*190
            draw.rounded_rectangle([x, 300, x+150, 420], radius=12, fill=C.to_rgb("#171B27"), outline=C.to_rgb(accent))
            font = T.load_font("Anton", 40)
            draw.text((x+55, 340), str(i+1), font=font, fill=C.to_rgb(accent))

