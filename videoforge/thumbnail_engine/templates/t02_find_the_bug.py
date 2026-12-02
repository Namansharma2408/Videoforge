"""Template find_the_bug."""
from __future__ import annotations
from PIL import Image, ImageDraw
from ..templates.base import BaseThumbnailTemplate
from ..registry import register
from ..core import color as C
from ..core import typography as T
from ..templates._helpers import *


@register
class Template_find_the_bug(BaseThumbnailTemplate):
    template_id = "find_the_bug"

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

        draw_headline_block(draw, canvas, headline, 60, 100, 560, 240, size=100, fill="#FFFFFF", accent=accent)
        code = v.get("code", ["for i in range(10):", "    pass"])
        draw_code_editor(canvas, 660, 120, 560, 400, code, accent="#FF244F", highlight=v.get("highlight_lines", [0]))
        draw_badge(draw, 60, 400, c.get("badge", "BUG DETECTED"), accent="#FF244F")
        # warning triangle
        pts = [(600, 420), (660, 540), (540, 540)]
        draw.polygon(pts, fill=C.to_rgb("#FFC857"))

