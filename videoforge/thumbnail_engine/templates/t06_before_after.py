"""Template before_after."""
from __future__ import annotations
from PIL import Image, ImageDraw
from ..templates.base import BaseThumbnailTemplate
from ..registry import register
from ..core import color as C
from ..core import typography as T
from ..templates._helpers import *


@register
class Template_before_after(BaseThumbnailTemplate):
    template_id = "before_after"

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

        # split screen
        draw.rectangle([0,0,W//2,H], fill=C.to_rgb("#10131D"))
        draw.rectangle([W//2,0,W,H], fill=C.to_rgb("#171B27"))
        draw.line([(W//2,0),(W//2,H)], fill=C.to_rgb(accent), width=4)
        font = T.load_font("Anton", 60)
        draw.text((60, 80), "BEFORE", font=font, fill=C.to_rgb("#A0A7B5"))
        draw.text((W//2+60, 80), "AFTER", font=font, fill=C.to_rgb("#39D98A"))
        code1 = v.get("before_code", ["slow()"])
        code2 = v.get("after_code", ["fast()"])
        draw_code_editor(canvas, 40, 180, W//2-60, 360, code1, accent="#A0A7B5")
        draw_code_editor(canvas, W//2+20, 180, W//2-60, 360, code2, accent="#39D98A")

