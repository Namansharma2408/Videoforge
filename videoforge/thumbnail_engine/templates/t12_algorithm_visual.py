"""Template algorithm_visual."""
from __future__ import annotations
from PIL import Image, ImageDraw
from ..templates.base import BaseThumbnailTemplate
from ..registry import register
from ..core import color as C
from ..core import typography as T
from ..templates._helpers import *


@register
class Template_algorithm_visual(BaseThumbnailTemplate):
    template_id = "algorithm_visual"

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

        draw_headline_block(draw, canvas, headline, 60, 80, 560, 200, size=80, fill="#FFFFFF", accent=accent)
        # array bars
        vals = v.get("values", [3,7,1,9,4,6,2,8])
        for i, val in enumerate(vals):
            x = 620 + i*70
            hbar = val*40
            draw.rectangle([x, 600-hbar, x+50, 600], fill=C.to_rgb(accent))
            font = T.load_font("DejaVuSansMono", 20)
            draw.text((x+12, 605), str(val), font=font, fill=(255,255,255))

