"""Template guess_output."""
from __future__ import annotations
from PIL import Image, ImageDraw
from ..templates.base import BaseThumbnailTemplate
from ..registry import register
from ..core import color as C
from ..core import typography as T
from ..templates._helpers import *


@register
class Template_guess_output(BaseThumbnailTemplate):
    template_id = "guess_output"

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

        # Left headline, right code editor
        draw_headline_block(draw, canvas, headline, 60, 120, 560, 260, size=100, fill="#FFFFFF", accent=accent)
        code = v.get("code", ["x = 1", "print(x)"])
        draw_code_editor(canvas, 660, 150, 560, 360, code, accent=accent, highlight=v.get("highlight_lines", []))
        draw_badge(draw, 60, 420, c.get("badge", "CAN YOU SOLVE IT?"), accent=accent)
        # question mark
        font = T.load_font("Anton", 180)
        draw.text((500, 380), "?", font=font, fill=C.to_rgb(accent))

