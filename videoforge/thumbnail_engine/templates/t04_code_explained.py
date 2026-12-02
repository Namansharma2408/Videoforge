"""Template code_explained."""
from __future__ import annotations
from PIL import Image, ImageDraw
from ..templates.base import BaseThumbnailTemplate
from ..registry import register
from ..core import color as C
from ..core import typography as T
from ..templates._helpers import *


@register
class Template_code_explained(BaseThumbnailTemplate):
    template_id = "code_explained"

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

        draw_headline_block(draw, canvas, headline, 60, 80, 500, 200, size=80, fill="#FFFFFF", accent=accent)
        code = v.get("code", ["def f(x):", "    return x*2"])
        draw_code_editor(canvas, 600, 120, 620, 420, code, accent=accent, highlight=v.get("highlight_lines", []))
        draw_badge(draw, 60, 320, c.get("badge", "EXPLAINED"), accent=accent)

