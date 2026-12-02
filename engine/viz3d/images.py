"""Image resolution for 3D image cards.

Accepts a file path (png/jpg/webp/svg), a typed asset id (``img:local/x``,
``illus:...``, ``icon:...``) or an icon name. SVGs and icons are rasterized
at high resolution with cairosvg so they stay crisp on a 3D card; other
formats are normalized to RGB(A) PNG. Returns the path plus pixel size so
the planner can size the card to the image's real aspect ratio.
"""

from __future__ import annotations

import hashlib
import os
from tempfile import NamedTemporaryFile
from pathlib import Path
from typing import Optional, Tuple

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data" / "cache" / "viz3d_images"


def _rasterize_svg(path: Path, size: int = 1024, color: Optional[str] = None) -> Path:
    import cairosvg
    text = path.read_text(encoding="utf-8")
    if color:
        text = text.replace("currentColor", color)
    key = hashlib.sha256((text + str(size)).encode()).hexdigest()[:16]
    out = CACHE / f"{path.stem}_{key}.png"
    if not out.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        cairosvg.svg2png(bytestring=text.encode(), write_to=str(out), output_width=size, output_height=size)
    return out


def _icon_tile(path: Path, color: str, size: int = 1024) -> Path:
    """Icon centered on a rounded gradient tile — icons used as pictures."""
    from io import BytesIO
    from PIL import Image, ImageDraw
    import cairosvg
    key = hashlib.sha256((path.read_text(encoding="utf-8") + color + str(size)).encode()).hexdigest()[:16]
    out = CACHE / f"tile_{path.stem}_{key}.png"
    if out.exists():
        return out
    CACHE.mkdir(parents=True, exist_ok=True)
    c = color.lstrip("#")
    rgb = tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
    dark = tuple(int(v * 0.55) for v in rgb)
    tile = Image.new("RGBA", (size, size))
    draw = ImageDraw.Draw(tile)
    for y in range(size):
        t = y / (size - 1)
        draw.line([(0, y), (size, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(rgb, dark)) + (255,))
    svg = path.read_text(encoding="utf-8").replace("currentColor", "#ffffff")
    icon_px = int(size * 0.56)
    png = cairosvg.svg2png(bytestring=svg.encode(), output_width=icon_px, output_height=icon_px)
    icon = Image.open(BytesIO(png)).convert("RGBA")
    tile.alpha_composite(icon, ((size - icon_px) // 2, (size - icon_px) // 2))
    tile.save(out)
    return out


def _normalize_raster(path: Path) -> Path:
    from PIL import Image
    if path.suffix.lower() in {".png", ".jpg", ".jpeg"}:
        return path
    key = hashlib.sha256(str(path.resolve()).encode() + str(path.stat().st_mtime_ns).encode()).hexdigest()[:16]
    out = CACHE / f"{path.stem}_{key}.png"
    if not out.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        Image.open(path).convert("RGBA").save(out)
    return out


def _preview_raster(path: Path, max_edge: int) -> Path:
    """Cache a small Blender texture alongside the source without rewriting it."""
    from PIL import Image, ImageOps

    with Image.open(path) as source:
        if max(source.size) <= max_edge:
            return path
        stat = path.stat()
        signature = f"proxy-v1|{path.resolve()}|{stat.st_mtime_ns}|{stat.st_size}|{max_edge}"
        key = hashlib.sha256(signature.encode()).hexdigest()[:20]
        alpha = "A" in source.getbands() or "transparency" in source.info
        icc = source.info.get("icc_profile")
        encoding = "PNG" if alpha else "JPEG"
        out = CACHE / f"preview_{key}{'.png' if alpha else '.jpg'}"
        if out.is_file():
            return out
        if source.format == "JPEG":
            # Pillow can decode a smaller JPEG directly when the source is oversized.
            source.draft(source.mode, (max_edge, max_edge))
        pixels = ImageOps.exif_transpose(source).convert("RGBA" if alpha else "RGB")
        pixels.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
        CACHE.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=CACHE, prefix=".proxy-", suffix=out.suffix, delete=False) as file:
            staged = Path(file.name)
        try:
            options = {"compress_level": 3} if alpha else {"quality": 85}
            if icc and source.mode in {"RGB", "RGBA"}:
                options["icc_profile"] = icc
            pixels.save(staged, format=encoding, **options)
            os.replace(staged, out)
        finally:
            staged.unlink(missing_ok=True)
    return out


def resolve_image(ref: Optional[str], icon_color: str = "#ffffff",
                  tile_color: Optional[str] = None, *, max_edge: int | None = None) -> Optional[Tuple[Path, int, int]]:
    """Return ``(png_path, width_px, height_px)`` or ``None``."""
    if not ref or not isinstance(ref, str):
        return None
    from PIL import Image
    text = ref.strip()
    path: Optional[Path] = None
    candidate = Path(text)
    for p in (candidate, ROOT / candidate):
        if p.suffix and p.exists():
            path = p
            break
    if path is None and ":" in text:
        try:
            from engine.assets.manifest import resolve_asset_file
            found = resolve_asset_file(text)
            if found and Path(found).exists():
                path = Path(found)
        except Exception:
            path = None
    is_icon = False
    if path is None:
        from .icons import resolve_icon
        icon = resolve_icon(text)
        if icon is not None:
            path, is_icon = icon, True
    if path is None:
        return None
    if is_icon or (path.suffix.lower() == ".svg" and "icons" in path.parts and tile_color):
        path = _icon_tile(path, tile_color or "#6366f1")
    elif path.suffix.lower() == ".svg":
        path = _rasterize_svg(path, color=icon_color)
    elif max_edge is not None:
        path = _normalize_raster(_preview_raster(path, max_edge))
    else:
        path = _normalize_raster(path)
    with Image.open(path) as im:
        w, h = im.size
    return path.resolve(), w, h


__all__ = ["resolve_image"]
