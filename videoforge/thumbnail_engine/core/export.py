"""Export helpers."""
from __future__ import annotations
from pathlib import Path
from PIL import Image


def export_image(img: Image.Image, path: str | Path, fmt: str = "png", quality: int = 95):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fmt = fmt.lower()
    if fmt in ("jpg", "jpeg"):
        if img.mode != "RGB":
            img = img.convert("RGB")
        img.save(path, "JPEG", quality=quality, optimize=True)
    else:
        if img.mode != "RGB":
            # ensure no accidental alpha in final png? keep RGB
            img = img.convert("RGB")
        img.save(path, "PNG", optimize=True)
    return path
