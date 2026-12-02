"""Template floating_cards."""
from __future__ import annotations
from PIL import Image, ImageDraw
from ..templates.base import BaseThumbnailTemplate
from ..registry import register
from ..core import color as C
from ..core import typography as T
from ..templates._helpers import *


@register
class Template_floating_cards(BaseThumbnailTemplate):
    template_id = "floating_cards"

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

        draw_headline_block(draw, canvas, headline, 60, 120, 500, 240, size=85, fill="#FFFFFF", accent=accent)
        cards = v.get("cards", ["NumPy","Pandas","SciPy"])
        for i, card in enumerate(cards[:4]):
            x = 620 + (i%2)*200
            y = 160 + (i//2)*180
            draw.rounded_rectangle([x,y,x+170,y+140], radius=14, fill=C.to_rgb("#171B27"), outline=C.to_rgb(accent))
            font = T.load_font("Montserrat", 22)
            draw.text((x+20, y+55), card, font=font, fill=(255,255,255))

