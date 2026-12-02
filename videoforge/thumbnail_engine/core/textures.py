"""Texture helpers."""
from __future__ import annotations
import numpy as np
from PIL import Image


def noise_texture(w, h, amount=20):
    arr = np.random.randint(0, amount, (h, w, 3), dtype=np.uint8)
    return Image.fromarray(arr, "RGB").convert("RGBA")
