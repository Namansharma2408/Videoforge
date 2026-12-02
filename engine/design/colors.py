"""
VideoForge Color Utilities

Color manipulation, contrast checking, interpolation, and accessibility.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Tuple, List, Optional
import math
import colorsys


@dataclass(frozen=True)
class Color:
    """Color in sRGB space with utility methods."""
    r: int
    g: int
    b: int
    a: int = 255

    def __post_init__(self):
        # Clamp values
        object.__setattr__(self, 'r', max(0, min(255, self.r)))
        object.__setattr__(self, 'g', max(0, min(255, self.g)))
        object.__setattr__(self, 'b', max(0, min(255, self.b)))
        object.__setattr__(self, 'a', max(0, min(255, self.a)))

    @classmethod
    def from_hex(cls, hex_color: str) -> 'Color':
        """Create from hex string (#RRGGBB or #RRGGBBAA)."""
        hex_color = hex_color.lstrip('#')
        if len(hex_color) == 3:
            hex_color = ''.join(c*2 for c in hex_color)
        if len(hex_color) == 6:
            return cls(
                int(hex_color[0:2], 16),
                int(hex_color[2:4], 16),
                int(hex_color[4:6], 16)
            )
        if len(hex_color) == 8:
            return cls(
                int(hex_color[0:2], 16),
                int(hex_color[2:4], 16),
                int(hex_color[4:6], 16),
                int(hex_color[6:8], 16)
            )
        raise ValueError(f"Invalid hex color: {hex_color}")

    @classmethod
    def from_hsl(cls, h: float, s: float, l: float, a: int = 255) -> 'Color':
        """Create from HSL (0-1 range)."""
        r, g, b = colorsys.hls_to_rgb(h, l, s)
        return cls(round(r * 255), round(g * 255), round(b * 255), a)

    @classmethod
    def from_hsv(cls, h: float, s: float, v: float, a: int = 255) -> 'Color':
        """Create from HSV (0-1 range)."""
        r, g, b = colorsys.hsv_to_rgb(h, s, v)
        return cls(round(r * 255), round(g * 255), round(b * 255), a)

    def to_hex(self, include_alpha: bool = False) -> str:
        """Convert to hex string."""
        if include_alpha or self.a < 255:
            return f"#{self.r:02x}{self.g:02x}{self.b:02x}{self.a:02x}"
        return f"#{self.r:02x}{self.g:02x}{self.b:02x}"

    def to_rgba_tuple(self) -> Tuple[int, int, int, int]:
        return (self.r, self.g, self.b, self.a)

    def to_rgb_tuple(self) -> Tuple[int, int, int]:
        return (self.r, self.g, self.b)

    def to_hsl(self) -> Tuple[float, float, float]:
        """Convert to HSL (0-1 range)."""
        r, g, b = self.r / 255.0, self.g / 255.0, self.b / 255.0
        return colorsys.rgb_to_hls(r, g, b)

    def to_hsv(self) -> Tuple[float, float, float]:
        """Convert to HSV (0-1 range)."""
        r, g, b = self.r / 255.0, self.g / 255.0, self.b / 255.0
        return colorsys.rgb_to_hsv(r, g, b)

    def with_alpha(self, alpha: int) -> 'Color':
        """Return new color with different alpha."""
        return Color(self.r, self.g, self.b, alpha)

    def with_opacity(self, opacity: float) -> 'Color':
        """Return new color with opacity multiplier."""
        return Color(self.r, self.g, self.b, round(self.a * opacity))

    def lighten(self, amount: float) -> 'Color':
        """Lighten color by amount (0-1)."""
        h, s, l = self.to_hsl()
        l = min(1.0, l + amount)
        return Color.from_hsl(h, s, l, self.a)

    def darken(self, amount: float) -> 'Color':
        """Darken color by amount (0-1)."""
        h, s, l = self.to_hsl()
        l = max(0.0, l - amount)
        return Color.from_hsl(h, s, l, self.a)

    def saturate(self, amount: float) -> 'Color':
        """Increase saturation by amount (0-1)."""
        h, s, l = self.to_hsl()
        s = min(1.0, s + amount)
        return Color.from_hsl(h, s, l, self.a)

    def desaturate(self, amount: float) -> 'Color':
        """Decrease saturation by amount (0-1)."""
        h, s, l = self.to_hsl()
        s = max(0.0, s - amount)
        return Color.from_hsl(h, s, l, self.a)

    def mix(self, other: 'Color', t: float) -> 'Color':
        """Mix with another color (t=0 is self, t=1 is other)."""
        t = max(0.0, min(1.0, t))
        return Color(
            round(self.r + (other.r - self.r) * t),
            round(self.g + (other.g - self.g) * t),
            round(self.b + (other.b - self.b) * t),
            round(self.a + (other.a - self.a) * t),
        )

    def contrast_ratio(self, other: 'Color') -> float:
        """Calculate WCAG contrast ratio against another color."""
        return contrast_ratio(self, other)

    def is_readable_on(self, background: 'Color', level: str = "AA") -> bool:
        """Check if this color is readable on background."""
        ratio = self.contrast_ratio(background)
        if level == "AA":
            return ratio >= 4.5
        if level == "AALarge":
            return ratio >= 3.0
        if level == "AAA":
            return ratio >= 7.0
        if level == "AAALarge":
            return ratio >= 4.5
        return ratio >= 4.5


def parse_color(color: str | Tuple[int, int, int] | Tuple[int, int, int, int] | Color) -> Color:
    """Parse various color formats to Color object."""
    if isinstance(color, Color):
        return color
    if isinstance(color, str):
        return Color.from_hex(color)
    if isinstance(color, tuple):
        if len(color) == 3:
            return Color(*color)
        if len(color) == 4:
            return Color(*color)
    raise ValueError(f"Cannot parse color: {color}")


def relative_luminance(color: Color) -> float:
    """Calculate relative luminance (WCAG)."""
    def linearize(c: int) -> float:
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = linearize(color.r), linearize(color.g), linearize(color.b)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(c1: Color, c2: Color) -> float:
    """Calculate WCAG contrast ratio between two colors."""
    l1 = relative_luminance(c1)
    l2 = relative_luminance(c2)
    lighter = max(l1, l2)
    darker = min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def find_readable_text_color(background: Color,
                             candidates: List[Color] = None,
                             level: str = "AA") -> Color:
    """Find the most readable text color from candidates."""
    if candidates is None:
        candidates = [Color(255, 255, 255), Color(0, 0, 0),
                      Color(245, 245, 245), Color(20, 20, 20)]

    best = candidates[0]
    best_ratio = 0.0
    for c in candidates:
        ratio = contrast_ratio(c, background)
        if ratio > best_ratio:
            best_ratio = ratio
            best = c

    # Ensure minimum contrast
    if (level == "AA" and best_ratio < 4.5) or \
       (level == "AAA" and best_ratio < 7.0):
        # Force high contrast
        l = relative_luminance(background)
        if l > 0.5:
            return Color(0, 0, 0)
        else:
            return Color(255, 255, 255)

    return best


def interpolate_colors(colors: List[Color], steps: int) -> List[Color]:
    """Interpolate between multiple colors."""
    if len(colors) < 2:
        return colors * steps
    if steps <= 1:
        return [colors[0]]

    result = []
    segments = len(colors) - 1
    steps_per_segment = steps / segments

    for i in range(segments):
        c1, c2 = colors[i], colors[i + 1]
        segment_steps = max(1, round(steps_per_segment))
        for j in range(segment_steps):
            t = j / max(1, segment_steps - 1) if segment_steps > 1 else 0.5
            result.append(c1.mix(c2, t))

    # Ensure exact count
    if len(result) > steps:
        result = result[:steps]
    elif len(result) < steps:
        result.extend([colors[-1]] * (steps - len(result)))

    return result


def generate_palette(base: Color, count: int = 5,
                     scheme: str = "monochromatic") -> List[Color]:
    """Generate a color palette from a base color."""
    h, s, l = base.to_hsl()
    palette = [base]

    if scheme == "monochromatic":
        # Vary lightness
        for i in range(1, count):
            new_l = max(0.1, min(0.9, l + (i - count//2) * 0.15))
            palette.append(Color.from_hsl(h, s, new_l))

    elif scheme == "analogous":
        # Adjacent hues
        for i in range(1, count):
            new_h = (h + (i - count//2) * 0.08) % 1.0
            palette.append(Color.from_hsl(new_h, s, l))

    elif scheme == "complementary":
        # Opposite hue
        comp_h = (h + 0.5) % 1.0
        palette.append(Color.from_hsl(comp_h, s, l))
        for i in range(2, count):
            new_h = (h + (i - 1) * 0.15) % 1.0
            palette.append(Color.from_hsl(new_h, s * 0.7, l))

    elif scheme == "triadic":
        # Three evenly spaced hues
        for i in range(1, count):
            new_h = (h + i / 3.0) % 1.0
            palette.append(Color.from_hsl(new_h, s, l))

    elif scheme == "tetradic":
        # Two complementary pairs
        comp_h = (h + 0.5) % 1.0
        palette.append(Color.from_hsl(comp_h, s, l))
        for i in range(2, count):
            new_h = (h + (i - 1) * 0.25) % 1.0
            palette.append(Color.from_hsl(new_h, s * 0.8, l))

    return palette[:count]


def blend_colors(bottom: Color, top: Color) -> Color:
    """Blend top over bottom (alpha compositing)."""
    if top.a == 255:
        return top
    if top.a == 0:
        return bottom

    alpha = top.a / 255.0
    inv_alpha = 1.0 - alpha

    r = round(top.r * alpha + bottom.r * inv_alpha)
    g = round(top.g * alpha + bottom.g * inv_alpha)
    b = round(top.b * alpha + bottom.b * inv_alpha)
    a = 255  # Result is opaque

    return Color(r, g, b, a)


# Accessibility constants
WCAG_AA_NORMAL = 4.5
WCAG_AA_LARGE = 3.0
WCAG_AAA_NORMAL = 7.0
WCAG_AAA_LARGE = 4.5


def check_contrast(foreground: Color, background: Color,
                   level: str = "AA", size: str = "normal") -> dict:
    """Comprehensive contrast check."""
    ratio = contrast_ratio(foreground, background)

    thresholds = {
        ("AA", "normal"): WCAG_AA_NORMAL,
        ("AA", "large"): WCAG_AA_LARGE,
        ("AAA", "normal"): WCAG_AAA_NORMAL,
        ("AAA", "large"): WCAG_AAA_LARGE,
    }

    threshold = thresholds.get((level, size), WCAG_AA_NORMAL)
    passed = ratio >= threshold

    return {
        "ratio": round(ratio, 2),
        "threshold": threshold,
        "passed": passed,
        "level": level,
        "size": size,
    }


__all__ = [
    "Color", "parse_color", "relative_luminance", "contrast_ratio",
    "find_readable_text_color", "interpolate_colors", "generate_palette",
    "blend_colors", "check_contrast",
    "WCAG_AA_NORMAL", "WCAG_AA_LARGE", "WCAG_AAA_NORMAL", "WCAG_AAA_LARGE",
]