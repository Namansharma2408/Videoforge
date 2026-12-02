"""Renderer: orchestrates canvas + template + export."""
from __future__ import annotations
from PIL import Image
from .config import ThumbnailConfig
from .core.canvas import Canvas
from .core.background import build_background
from .registry import get


class Renderer:
    def render(self, config: ThumbnailConfig) -> Image.Image:
        config.validate()
        canvas = Canvas(config.output.width, config.output.height, config.style.get("background", "#080A10"))
        # background
        bg = build_background(
            config.output.width, config.output.height,
            bg=config.style.get("background", "#080A10"),
            accent=config.style.get("accent", "#FF244F"),
            grid=config.style.get("grid", True),
            particles=config.style.get("particles", False),
            glow=config.style.get("glow", True),
        )
        canvas.rgba = bg.convert("RGBA")
        from PIL import ImageDraw as _ID; canvas.draw = _ID.Draw(canvas.rgba)
        tpl_cls = get(config.template)
        tpl = tpl_cls()
        tpl.render(canvas, config)
        return canvas.to_image()
