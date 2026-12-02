"""Canvas creation and layer compositing."""
from __future__ import annotations
from PIL import Image, ImageDraw
from .color import to_rgb


class Canvas:
    def __init__(self, width: int = 1280, height: int = 720, bg: str = "#080A10"):
        self.width = width
        self.height = height
        self.image = Image.new("RGB", (width, height), to_rgb(bg))
        self.rgba = self.image.convert("RGBA")
        self.draw = ImageDraw.Draw(self.rgba)

    def paste_layer(self, layer: Image.Image, x: int = 0, y: int = 0, alpha: bool = True):
        if layer.mode != "RGBA":
            layer = layer.convert("RGBA")
        self.rgba.alpha_composite(layer, (x, y))

    def to_image(self) -> Image.Image:
        # flatten onto RGB
        bg = Image.new("RGB", (self.width, self.height), (0, 0, 0))
        bg.paste(self.rgba, mask=self.rgba.split()[3])
        return bg

    def to_rgba_image(self) -> Image.Image:
        return self.rgba.copy()

    @property
    def cx(self):
        return self.width // 2

    @property
    def cy(self):
        return self.height // 2

    def safe_margin(self, pct: float = 0.05):
        m = int(self.width * pct)
        return m, m, self.width - m, self.height - m


def make_layer(width: int, height: int) -> Image.Image:
    return Image.new("RGBA", (width, height), (0, 0, 0, 0))
