"""Relative coordinate conversion."""
from __future__ import annotations

def rel_to_px(canvas_w, canvas_h, box):
    x = int(box.get("x", 0) * canvas_w)
    y = int(box.get("y", 0) * canvas_h)
    w = int(box.get("width", 1) * canvas_w)
    h = int(box.get("height", 1) * canvas_h)
    return x, y, w, h
