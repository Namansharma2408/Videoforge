"""Gradient helpers."""
from __future__ import annotations
import numpy as np
from PIL import Image
from .color import to_rgb


def linear_gradient(width, height, c1, c2, direction="vertical"):
    c1 = to_rgb(c1); c2 = to_rgb(c2)
    arr = np.zeros((height, width, 3), dtype=np.uint8)
    if direction == "vertical":
        for y in range(height):
            t = y / max(1, height-1)
            arr[y, :] = (int(c1[0]*(1-t)+c2[0]*t), int(c1[1]*(1-t)+c2[1]*t), int(c1[2]*(1-t)+c2[2]*t))
    else:
        for x in range(width):
            t = x / max(1, width-1)
            arr[:, x] = (int(c1[0]*(1-t)+c2[0]*t), int(c1[1]*(1-t)+c2[1]*t), int(c1[2]*(1-t)+c2[2]*t))
    return Image.fromarray(arr, "RGB")


def radial_gradient(width, height, center, radius, c1, c2):
    c1 = to_rgb(c1); c2 = to_rgb(c2)
    cx, cy = center
    ys, xs = np.ogrid[:height, :width]
    dist = np.sqrt((xs-cx)**2 + (ys-cy)**2)
    t = np.clip(dist / max(1, radius), 0, 1)
    r = (c1[0]*(1-t)+c2[0]*t).astype(np.uint8)
    g = (c1[1]*(1-t)+c2[1]*t).astype(np.uint8)
    b = (c1[2]*(1-t)+c2[2]*t).astype(np.uint8)
    arr = np.stack([r, g, b], axis=-1)
    return Image.fromarray(arr, "RGB")
