"""Template numpy_masterclass."""
from __future__ import annotations
from PIL import Image, ImageDraw
from ..templates.base import BaseThumbnailTemplate
from ..registry import register
from ..core import color as C
from ..core import typography as T
from ..templates._helpers import *


@register
class Template_numpy_masterclass(BaseThumbnailTemplate):
    template_id = "numpy_masterclass"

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

        draw_headline_block(draw, canvas, headline, 60, 100, 560, 260, size=95, fill="#FFFFFF", accent=accent)
        matrix = v.get("matrix", [[1,2,3],[4,5,6],[7,8,9]])
        draw_matrix(canvas, 700, 180, matrix, cell=70, accent=accent)
        for i, t in enumerate(c.get("topics", ["ARRAYS","VECTORIZATION","BROADCASTING"])):
            draw_badge(draw, 60, 420+i*50, t, accent=accent)

