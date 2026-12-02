"""Cropping helpers."""
from __future__ import annotations
from PIL import Image


def center_crop(img: Image.Image, w: int, h: int) -> Image.Image:
    iw, ih = img.size
    scale = max(w/iw, h/ih)
    nw, nh = int(iw*scale), int(ih*scale)
    img = img.resize((nw, nh), Image.LANCZOS)
    left = (nw-w)//2
    top = (nh-h)//2
    return img.crop((left, top, left+w, top+h))
