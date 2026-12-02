"""Glow helpers."""
from __future__ import annotations
from PIL import Image, ImageFilter
from .color import to_rgba


def glow_layer(layer: Image.Image, color, radius=20, intensity=0.6) -> Image.Image:
    alpha = layer.split()[3]
    g = Image.new("RGBA", layer.size, to_rgba(color, 0))
    g.paste(to_rgba(color, int(255*intensity)), mask=alpha)
    g = g.filter(ImageFilter.GaussianBlur(radius))
    out = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    out.alpha_composite(g)
    out.alpha_composite(layer)
    return out
