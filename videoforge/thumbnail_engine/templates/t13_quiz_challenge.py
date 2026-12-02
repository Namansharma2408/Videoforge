"""Template quiz_challenge."""
from __future__ import annotations
from PIL import Image, ImageDraw
from ..templates.base import BaseThumbnailTemplate
from ..registry import register
from ..core import color as C
from ..core import typography as T
from ..templates._helpers import *


@register
class Template_quiz_challenge(BaseThumbnailTemplate):
    template_id = "quiz_challenge"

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

        draw_headline_block(draw, canvas, headline, 60, 60, 560, 200, size=90, fill="#FFFFFF", accent=accent)
        draw_badge(draw, 60, 300, c.get("badge", "QUIZ"), accent=accent)
        # question card
        draw.rounded_rectangle([620,120,W-60,H-120], radius=20, fill=C.to_rgb("#171B27"), outline=C.to_rgb(accent), width=2)
        font = T.load_font("Anton", 60)
        draw.text((660, 160), c.get("question_number", "Q1"), font=font, fill=C.to_rgb(accent))
        # options
        opts = v.get("options", ["A","B","C","D"])
        for i, o in enumerate(opts[:4]):
            y = 260 + i*90
            draw.rounded_rectangle([660, y, W-100, y+70], radius=12, fill=C.to_rgb("#10131D"))
            font2 = T.load_font("Montserrat", 28)
            draw.text((680, y+20), f"{chr(65+i)}. {o}", font=font2, fill=(255,255,255))

