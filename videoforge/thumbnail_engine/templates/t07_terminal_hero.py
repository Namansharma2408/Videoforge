"""Template terminal_hero."""
from __future__ import annotations
from PIL import Image, ImageDraw
from ..templates.base import BaseThumbnailTemplate
from ..registry import register
from ..core import color as C
from ..core import typography as T
from ..templates._helpers import *


@register
class Template_terminal_hero(BaseThumbnailTemplate):
    template_id = "terminal_hero"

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

        draw_headline_block(draw, canvas, headline, 60, 60, 1160, 180, size=80, fill="#FFFFFF", accent=accent)
        # terminal panel
        layer = Image.new("RGBA", (W-120, H-280), (10,13,29,240))
        d2 = ImageDraw.Draw(layer)
        d2.rounded_rectangle([0,0,W-121,H-281], radius=16, outline=C.to_rgb("#38D9FF"), width=2)
        font = T.load_font("DejaVuSansMono", 28)
        d2.text((20,20), "$ " + v.get("command", "python script.py"), font=font, fill=C.to_rgb("#39D98A"))
        canvas.rgba.alpha_composite(layer, (60, 260))

