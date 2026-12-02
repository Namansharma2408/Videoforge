"""
VideoForge Gradient System

Gradient definitions and rendering utilities.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import List, Tuple, Optional, Literal
import math

from PIL import Image

from .colors import Color


GradientType = Literal["linear", "radial", "conic", "mesh"]


@dataclass(frozen=True)
class GradientStop:
    """A single gradient stop."""
    position: float  # 0.0 to 1.0
    color: Color

    def __post_init__(self):
        if not 0.0 <= self.position <= 1.0:
            raise ValueError("Gradient stop position must be between 0 and 1")


@dataclass(frozen=True)
class Gradient:
    """Complete gradient definition."""
    name: str
    type: GradientType = "linear"
    stops: List[GradientStop] = None
    angle: float = 135.0  # Degrees for linear gradients
    center_x: float = 0.5  # 0-1 for radial/conic
    center_y: float = 0.5
    radius: float = 0.5  # For radial

    def __post_init__(self):
        if self.stops is None:
            object.__setattr__(self, 'stops', [])

    def add_stop(self, position: float, color: Color) -> 'Gradient':
        """Return new gradient with added stop."""
        new_stops = self.stops + [GradientStop(position, color)]
        new_stops.sort(key=lambda s: s.position)
        return Gradient(self.name, self.type, new_stops, self.angle,
                        self.center_x, self.center_y, self.radius)

    def scale_stops(self, factor: float) -> 'Gradient':
        """Scale all stop positions by factor."""
        new_stops = [GradientStop(s.position * factor, s.color) for s in self.stops]
        return Gradient(self.name, self.type, new_stops, self.angle,
                        self.center_x, self.center_y, self.radius)


# ============================================================
# PREDEFINED GRADIENTS
# ============================================================

def linear_gradient(name: str, stops: List[Tuple[float, Color]], angle: float = 135.0) -> Gradient:
    """Create a linear gradient."""
    return Gradient(name, "linear", [GradientStop(p, c) for p, c in stops], angle)


def radial_gradient(name: str, stops: List[Tuple[float, Color]],
                    center_x: float = 0.5, center_y: float = 0.5, radius: float = 0.5) -> Gradient:
    """Create a radial gradient."""
    return Gradient(name, "radial", [GradientStop(p, c) for p, c in stops], 0.0,
                    center_x, center_y, radius)


# Theme-aware gradient factories
def create_brand_gradients(primary: Color, secondary: Color, accent: Color,
                           background: Color, surface: Color) -> dict:
    """Create a set of brand-consistent gradients."""
    return {
        "background": linear_gradient("background", [
            (0.0, background),
            (0.5, surface),
            (1.0, background.lighten(0.02)),
        ], 135),

        "surface": linear_gradient("surface", [
            (0.0, surface),
            (1.0, surface.darken(0.05)),
        ], 180),

        "primary": linear_gradient("primary", [
            (0.0, primary),
            (0.5, primary.saturate(0.1).lighten(0.1)),
            (1.0, secondary),
        ], 135),

        "accent": linear_gradient("accent", [
            (0.0, accent),
            (1.0, primary),
        ], 135),

        "hero": linear_gradient("hero", [
            (0.0, background),
            (0.3, background.mix(primary, 0.1)),
            (0.7, background.mix(secondary, 0.1)),
            (1.0, background),
        ], 135),

        "card": linear_gradient("card", [
            (0.0, surface),
            (1.0, surface.darken(0.03)),
        ], 180),

        "card_hover": linear_gradient("card_hover", [
            (0.0, surface.lighten(0.02)),
            (1.0, surface.mix(primary, 0.05)),
        ], 180),

        "button_primary": linear_gradient("button_primary", [
            (0.0, primary),
            (1.0, primary.darken(0.1)),
        ], 90),

        "button_secondary": linear_gradient("button_secondary", [
            (0.0, surface),
            (1.0, surface.darken(0.1)),
        ], 90),

        "glow_primary": radial_gradient("glow_primary", [
            (0.0, primary.with_alpha(100)),
            (0.5, primary.with_alpha(30)),
            (1.0, primary.with_alpha(0)),
        ], 0.5, 0.5, 0.7),

        "glow_accent": radial_gradient("glow_accent", [
            (0.0, accent.with_alpha(100)),
            (0.5, accent.with_alpha(30)),
            (1.0, accent.with_alpha(0)),
        ], 0.5, 0.5, 0.7),

        "overlay": linear_gradient("overlay", [
            (0.0, background.with_alpha(200)),
            (1.0, background.with_alpha(180)),
        ], 180),

        "text_gradient": linear_gradient("text_gradient", [
            (0.0, primary),
            (1.0, accent),
        ], 90),
    }


# Preset gradients for each theme
MIDNIGHT_GRADIENTS = create_brand_gradients(
    Color.from_hex("#00D4FF"),  # primary
    Color.from_hex("#6366F1"),  # secondary
    Color.from_hex("#A78BFA"),  # accent
    Color.from_hex("#090B1A"),  # background
    Color.from_hex("#111425"),  # surface
)

WARM_GRADIENTS = create_brand_gradients(
    Color.from_hex("#E86C00"),
    Color.from_hex("#0D9488"),
    Color.from_hex("#D97706"),
    Color.from_hex("#FDF8F3"),
    Color.from_hex("#FFFFFF"),
)

SCIENCE_GRADIENTS = create_brand_gradients(
    Color.from_hex("#06B6D4"),
    Color.from_hex("#10B981"),
    Color.from_hex("#22D3EE"),
    Color.from_hex("#06142E"),
    Color.from_hex("#0A1F44"),
)

MINIMAL_GRADIENTS = create_brand_gradients(
    Color.from_hex("#1C1917"),
    Color.from_hex("#78716C"),
    Color.from_hex("#E11D48"),
    Color.from_hex("#FAFAF9"),
    Color.from_hex("#FFFFFF"),
)

VIBRANT_GRADIENTS = create_brand_gradients(
    Color.from_hex("#F97316"),
    Color.from_hex("#EAB308"),
    Color.from_hex("#06B6D4"),
    Color.from_hex("#0A0F1A"),
    Color.from_hex("#111827"),
)

PREMIUM_GRADIENTS = create_brand_gradients(
    Color.from_hex("#60A5FA"),
    Color.from_hex("#A78BFA"),
    Color.from_hex("#F472B6"),
    Color.from_hex("#030305"),
    Color.from_hex("#0A0A0F"),
)

CRIMSON_GRADIENTS = create_brand_gradients(
    Color.from_hex("#C8323F"),
    Color.from_hex("#7E2A34"),
    Color.from_hex("#E39AA1"),
    Color.from_hex("#070708"),
    Color.from_hex("#0F0F12"),
)

CRIMSON_NEON_GRADIENTS = create_brand_gradients(
    Color.from_hex("#FF1F3D"),
    Color.from_hex("#B0081F"),
    Color.from_hex("#FF6B7D"),
    Color.from_hex("#050304"),
    Color.from_hex("#0E0608"),
)

THEME_GRADIENTS = {
    "midnight_technology": MIDNIGHT_GRADIENTS,
    "warm_classroom": WARM_GRADIENTS,
    "modern_science": SCIENCE_GRADIENTS,
    "minimal_editorial": MINIMAL_GRADIENTS,
    "vibrant_explainer": VIBRANT_GRADIENTS,
    "premium_dark": PREMIUM_GRADIENTS,
    "crimson_noir": CRIMSON_GRADIENTS,
    "crimson_neon": CRIMSON_NEON_GRADIENTS,
}


def get_theme_gradients(theme_name: str) -> dict:
    """Get gradients for a theme."""
    return THEME_GRADIENTS.get(theme_name, MIDNIGHT_GRADIENTS)


# ============================================================
# GRADIENT RENDERING
# ============================================================

def render_linear_gradient(width: int, height: int, gradient: Gradient) -> 'Image':
    """Render a linear gradient to a Pillow image."""
    from PIL import Image

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))

    # For simplicity, create gradient by interpolating scanlines
    # Real implementation would use more efficient method
    import math

    # Convert angle to vector
    angle_rad = math.radians(gradient.angle)
    dx = math.cos(angle_rad)
    dy = math.sin(angle_rad)

    # For each pixel, calculate position along gradient line
    # This is slow but correct - optimize later if needed
    pixels = []
    for y in range(height):
        row = []
        for x in range(width):
            # Project point onto gradient line
            # Normalize to 0-1
            proj = (x * dx + y * dy) / math.sqrt(width**2 + height**2) + 0.5
            proj = max(0.0, min(1.0, proj))
            color = interpolate_gradient_stops(gradient.stops, proj)
            row.append(color.to_rgba_tuple())
        pixels.extend(row)

    img.putdata(pixels)
    return img


def render_radial_gradient(width: int, height: int, gradient: Gradient) -> 'Image':
    """Render a radial gradient to a Pillow image."""
    from PIL import Image

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))

    cx = width * gradient.center_x
    cy = height * gradient.center_y
    max_r = min(width, height) * gradient.radius

    pixels = []
    for y in range(height):
        row = []
        for x in range(width):
            dist = math.sqrt((x - cx)**2 + (y - cy)**2)
            proj = min(1.0, dist / max_r) if max_r > 0 else 0.0
            color = interpolate_gradient_stops(gradient.stops, proj)
            row.append(color.to_rgba_tuple())
        pixels.extend(row)

    img.putdata(pixels)
    return img


def interpolate_gradient_stops(stops: List[GradientStop], t: float) -> Color:
    """Interpolate color at position t from gradient stops."""
    if not stops:
        return Color(0, 0, 0, 0)
    if len(stops) == 1:
        return stops[0].color

    # Clamp
    t = max(0.0, min(1.0, t))

    # Find surrounding stops
    for i in range(len(stops) - 1):
        if stops[i].position <= t <= stops[i + 1].position:
            p1, c1 = stops[i].position, stops[i].color
            p2, c2 = stops[i + 1].position, stops[i + 1].color
            if p2 == p1:
                return c1
            local_t = (t - p1) / (p2 - p1)
            return c1.mix(c2, local_t)

    # Beyond last stop
    return stops[-1].color


def apply_gradient_overlay(image: 'Image', gradient: Gradient,
                           opacity: float = 1.0, blend_mode: str = "normal") -> 'Image':
    """Apply gradient overlay to an image."""
    from PIL import Image

    grad_img = None
    if gradient.type == "linear":
        grad_img = render_linear_gradient(image.width, image.height, gradient)
    elif gradient.type == "radial":
        grad_img = render_radial_gradient(image.width, image.height, gradient)

    if not grad_img:
        return image

    # Apply opacity
    if opacity < 1.0:
        grad_img = grad_img.copy()
        alpha = grad_img.split()[-1]
        alpha = alpha.point(lambda a: int(a * opacity))
        grad_img.putalpha(alpha)

    # Blend
    if blend_mode == "normal":
        return Image.alpha_composite(image.convert("RGBA"), grad_img)
    elif blend_mode == "multiply":
        return Image.frombytes("RGBA", image.size,
                               Image.core.blend("multiply", image.convert("RGBA").tobytes(), grad_img.tobytes()))
    elif blend_mode == "screen":
        return Image.frombytes("RGBA", image.size,
                               Image.core.blend("screen", image.convert("RGBA").tobytes(), grad_img.tobytes()))
    elif blend_mode == "overlay":
        return Image.frombytes("RGBA", image.size,
                               Image.core.blend("overlay", image.convert("RGBA").tobytes(), grad_img.tobytes()))

    return image


__all__ = [
    "GradientType", "GradientStop", "Gradient",
    "linear_gradient", "radial_gradient",
    "create_brand_gradients", "get_theme_gradients",
    "THEME_GRADIENTS",
    "render_linear_gradient", "render_radial_gradient",
    "interpolate_gradient_stops", "apply_gradient_overlay",
]
