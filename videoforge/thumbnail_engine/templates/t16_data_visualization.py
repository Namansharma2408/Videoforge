"""Template data_visualization."""
from __future__ import annotations
from PIL import Image, ImageDraw
from ..templates.base import BaseThumbnailTemplate
from ..registry import register
from ..core import color as C
from ..core import typography as T
from ..templates._helpers import *


@register
class Template_data_visualization(BaseThumbnailTemplate):
    template_id = "data_visualization"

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
        # bar chart
        vals = v.get("values", [40,70,55,90,60])
        for i, val in enumerate(vals):
            x = 680 + i*100
            hbar = int(val*3)
            draw.rectangle([x, 560-hbar, x+70, 560], fill=C.to_rgb(accent))

