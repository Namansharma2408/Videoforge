"""
VideoForge Shadow System

Layered shadow system for depth and elevation.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Tuple, List, Optional

from PIL import Image

from .tokens import SHADOWS, ShadowTokens, get_scaled_tokens


@dataclass(frozen=True)
class ShadowLayer:
    """A single shadow layer."""
    offset_x: int
    offset_y: int
    blur: int
    spread: int
    color: Tuple[int, int, int, int]  # RGBA

    def scale(self, factor: float) -> 'ShadowLayer':
        return ShadowLayer(
            offset_x=round(self.offset_x * factor),
            offset_y=round(self.offset_y * factor),
            blur=round(self.blur * factor),
            spread=round(self.spread * factor),
            color=self.color,
        )


@dataclass(frozen=True)
class ShadowStyle:
    """Complete shadow style with multiple layers."""
    name: str
    layers: List[ShadowLayer]

    def scale(self, factor: float) -> 'ShadowStyle':
        return ShadowStyle(
            name=self.name,
            layers=[layer.scale(factor) for layer in self.layers],
        )


# Default shadow styles (at 1080p)
DEFAULT_SHADOWS = {
    "none": ShadowStyle("none", []),

    "xs": ShadowStyle("xs", [
        ShadowLayer(0, 1, 2, 0, (0, 0, 0, 13)),  # 0.05 * 255 ≈ 13
    ]),

    "sm": ShadowStyle("sm", [
        ShadowLayer(0, 2, 4, -1, (0, 0, 0, 26)),  # 0.1 * 255 ≈ 26
    ]),

    "md": ShadowStyle("md", [
        ShadowLayer(0, 4, 8, -2, (0, 0, 0, 31)),  # 0.12 * 255 ≈ 31
    ]),

    "lg": ShadowStyle("lg", [
        ShadowLayer(0, 8, 16, -4, (0, 0, 0, 38)),  # 0.15 * 255 ≈ 38
    ]),

    "xl": ShadowStyle("xl", [
        ShadowLayer(0, 16, 32, -8, (0, 0, 0, 46)),  # 0.18 * 255 ≈ 46
    ]),

    "inner": ShadowStyle("inner", [
        ShadowLayer(0, 2, 4, 0, (0, 0, 0, 15)),  # 0.06 * 255 ≈ 15
    ]),

    # Colored shadows for brand accents
    "primary_glow": ShadowStyle("primary_glow", [
        ShadowLayer(0, 0, 20, 0, (0, 212, 255, 80)),
        ShadowLayer(0, 4, 12, -2, (0, 212, 255, 40)),
    ]),

    "accent_glow": ShadowStyle("accent_glow", [
        ShadowLayer(0, 0, 20, 0, (167, 139, 250, 80)),
        ShadowLayer(0, 4, 12, -2, (167, 139, 250, 40)),
    ]),

    "warm_glow": ShadowStyle("warm_glow", [
        ShadowLayer(0, 0, 20, 0, (232, 108, 0, 80)),
        ShadowLayer(0, 4, 12, -2, (232, 108, 0, 40)),
    ]),

    "success_glow": ShadowStyle("success_glow", [
        ShadowLayer(0, 0, 16, 0, (16, 185, 129, 80)),
    ]),

    "danger_glow": ShadowStyle("danger_glow", [
        ShadowLayer(0, 0, 16, 0, (239, 68, 68, 80)),
    ]),

    # Elevated surfaces
    "card": ShadowStyle("card", [
        ShadowLayer(0, 2, 8, -2, (0, 0, 0, 30)),
        ShadowLayer(0, 4, 16, -4, (0, 0, 0, 20)),
    ]),

    "card_hover": ShadowStyle("card_hover", [
        ShadowLayer(0, 4, 16, -4, (0, 0, 0, 35)),
        ShadowLayer(0, 8, 24, -8, (0, 0, 0, 25)),
    ]),

    "modal": ShadowStyle("modal", [
        ShadowLayer(0, 8, 32, -8, (0, 0, 0, 40)),
        ShadowLayer(0, 16, 48, -16, (0, 0, 0, 30)),
    ]),

    "tooltip": ShadowStyle("tooltip", [
        ShadowLayer(0, 4, 12, -2, (0, 0, 0, 35)),
    ]),

    "dropdown": ShadowStyle("dropdown", [
        ShadowLayer(0, 4, 12, -2, (0, 0, 0, 30)),
        ShadowLayer(0, 8, 24, -8, (0, 0, 0, 20)),
    ]),
}


def get_shadow_style(name: str, resolution: Tuple[int, int] = (1920, 1080)) -> ShadowStyle:
    """Get shadow style scaled for resolution."""
    style = DEFAULT_SHADOWS.get(name, DEFAULT_SHADOWS["none"])
    scaled_tokens = get_scaled_tokens(resolution)
    return style.scale(scaled_tokens["scale_factor"])


def draw_shadow(draw, rect, style: ShadowStyle, border_radius: int = 0):
    """Draw shadow for a rectangle (Pillow implementation)."""
    # Pillow doesn't have native shadow, so we approximate
    # This is a placeholder - real implementation would use ImageFilter.GaussianBlur
    # or render to a separate layer and blur
    pass


def create_shadow_layer(width: int, height: int, style: ShadowStyle,
                        border_radius: int = 0) -> 'Image':
    """Create a shadow layer as a separate image."""
    from PIL import Image, ImageDraw, ImageFilter

    # Calculate required size
    max_blur = max((layer.blur for layer in style.layers), default=0)
    max_offset_x = max((abs(layer.offset_x) for layer in style.layers), default=0)
    max_offset_y = max((abs(layer.offset_y) for layer in style.layers), default=0)
    max_spread = max((layer.spread for layer in style.layers), default=0)

    padding = max_blur + max(max_offset_x, max_offset_y) + max_spread + 10
    img_width = width + 2 * padding
    img_height = height + 2 * padding

    # Create shadow canvas
    shadow = Image.new("RGBA", (img_width, img_height), (0, 0, 0, 0))
    shadow_draw = ImageDraw.Draw(shadow)

    # Draw each layer
    for layer in style.layers:
        # Create layer image
        layer_img = Image.new("RGBA", (img_width, img_height), (0, 0, 0, 0))
        layer_draw = ImageDraw.Draw(layer_img)

        # Calculate rect for this layer
        x = padding + layer.offset_x - layer.spread
        y = padding + layer.offset_y - layer.spread
        w = width + 2 * layer.spread
        h = height + 2 * layer.spread

        if border_radius > 0:
            layer_draw.rounded_rectangle(
                (x, y, x + w, y + h),
                radius=border_radius + layer.spread,
                fill=layer.color
            )
        else:
            layer_draw.rectangle(
                (x, y, x + w, y + h),
                fill=layer.color
            )

        # Blur
        if layer.blur > 0:
            layer_img = layer_img.filter(ImageFilter.GaussianBlur(layer.blur))

        # Composite
        shadow = Image.alpha_composite(shadow, layer_img)

    return shadow


__all__ = [
    "ShadowLayer", "ShadowStyle", "DEFAULT_SHADOWS",
    "get_shadow_style", "draw_shadow", "create_shadow_layer",
]
