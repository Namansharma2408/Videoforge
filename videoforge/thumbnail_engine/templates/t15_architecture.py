"""Template system_architecture."""
from __future__ import annotations
from PIL import Image, ImageDraw
from ..templates.base import BaseThumbnailTemplate
from ..registry import register
from ..core import color as C
from ..core import typography as T
from ..templates._helpers import *


@register
class Template_system_architecture(BaseThumbnailTemplate):
    template_id = "system_architecture"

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

        draw_headline_block(draw, canvas, headline, 60, 60, 500, 180, size=70, fill="#FFFFFF", accent=accent)
        # boxes
        boxes = [("Client", 700, 120), ("API", 900, 120), ("DB", 700, 320), ("Cache", 900, 320)]
        for name, x, y in boxes:
            draw.rounded_rectangle([x,y,x+160,y+80], radius=10, fill=C.to_rgb("#171B27"), outline=C.to_rgb("#38D9FF"))
            font = T.load_font("Montserrat", 22)
            draw.text((x+40, y+28), name, font=font, fill=(255,255,255))
        # arrows
        draw.line([(860,160),(900,160)], fill=C.to_rgb("#38D9FF"), width=3)
        draw.line([(780,200),(780,320)], fill=C.to_rgb("#38D9FF"), width=3)

