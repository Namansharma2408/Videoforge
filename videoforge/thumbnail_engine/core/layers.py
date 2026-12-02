"""Layer helpers."""
from __future__ import annotations
from PIL import Image


def new_layer(w, h):
    return Image.new("RGBA", (w, h), (0, 0, 0, 0))


def paste_centered(base, layer, cx, cy):
    x = cx - layer.width // 2
    y = cy - layer.height // 2
    base.alpha_composite(layer, (x, y))
