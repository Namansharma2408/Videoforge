"""Template ai_neural_network."""
from __future__ import annotations
from PIL import Image, ImageDraw
from ..templates.base import BaseThumbnailTemplate
from ..registry import register
from ..core import color as C
from ..core import typography as T
from ..templates._helpers import *


@register
class Template_ai_neural_network(BaseThumbnailTemplate):
    template_id = "ai_neural_network"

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

        draw_headline_block(draw, canvas, headline, 60, 100, 560, 260, size=85, fill="#FFFFFF", accent="#A78BFA")
        # nodes
        import random
        random.seed(1)
        for layer in range(4):
            for n in range(5):
                x = 700 + layer*130
                y = 150 + n*90
                draw.ellipse([x-12,y-12,x+12,y+12], fill=C.to_rgb("#A78BFA"))
        # connections
        for layer in range(3):
            for a in range(5):
                for b in range(5):
                    x1=700+layer*130; y1=150+a*90
                    x2=700+(layer+1)*130; y2=150+b*90
                    draw.line([(x1,y1),(x2,y2)], fill=(167,139,250,60), width=1)

