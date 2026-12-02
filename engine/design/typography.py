"""
VideoForge Typography System

Professional typography with font management, measurement, fitting, and fallback.
"""

from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union
from enum import Enum

from PIL import Image, ImageDraw, ImageFont

from .tokens import TYPOGRAPHY, TypographyTokens, get_scaled_tokens


class FontStyle(str, Enum):
    REGULAR = "regular"
    MEDIUM = "medium"
    SEMIBOLD = "semibold"
    BOLD = "bold"
    LIGHT = "light"
    ITALIC = "italic"
    BOLD_ITALIC = "bold_italic"


class FontFamily(str, Enum):
    SANS = "sans"
    MONO = "mono"
    SERIF = "serif"
    DISPLAY = "display"


@dataclass(frozen=True)
class FontVariant:
    """A specific font file variant."""
    family: FontFamily
    style: FontStyle
    path: Path
    weight: int
    is_variable: bool = False


@dataclass
class FontFace:
    """A loaded font face with metadata."""
    family: FontFamily
    style: FontStyle
    path: Path
    weight: int
    font: ImageFont.FreeTypeFont
    ascent: int
    descent: int
    line_gap: int

    @property
    def line_height(self) -> int:
        return self.ascent + self.descent + self.line_gap


@dataclass
class TextMetrics:
    """Measured text metrics."""
    width: int
    height: int
    ascent: int
    descent: int
    line_count: int
    lines: List[Tuple[str, int, int]]  # (text, width, height)


@dataclass
class TextLayout:
    """Laid out text with positioning."""
    metrics: TextMetrics
    x: float
    y: float
    max_width: int
    max_height: int
    alignment: str  # left, center, right
    line_height_mult: float


# Font search paths
FONT_SEARCH_PATHS = [
    Path("/usr/share/fonts"),
    Path("/usr/local/share/fonts"),
    Path.home() / ".local/share/fonts",
    Path.home() / ".fonts",
    Path("/System/Library/Fonts"),  # macOS
    Path("/Library/Fonts"),  # macOS
]

# Bundled fonts directory (for OFL/Apache/MIT fonts)
BUNDLED_FONTS_DIR = Path(__file__).parent.parent.parent / "assets" / "fonts"


class FontManager:
    """Manages font discovery, loading, and caching."""

    def __init__(self, tokens: TypographyTokens = TYPOGRAPHY):
        self.tokens = tokens
        self._font_cache: Dict[str, FontFace] = {}
        self._font_variants: Dict[FontFamily, Dict[FontStyle, List[FontVariant]]] = {}
        self._discovered = False

    def discover_fonts(self) -> None:
        """Discover available system and bundled fonts."""
        if self._discovered:
            return

        variants: Dict[FontFamily, Dict[FontStyle, List[FontVariant]]] = {
            FontFamily.SANS: {},
            FontFamily.MONO: {},
            FontFamily.SERIF: {},
            FontFamily.DISPLAY: {},
        }

        # Search paths
        for search_path in FONT_SEARCH_PATHS:
            if search_path.exists():
                self._scan_directory(search_path, variants)

        # Bundled fonts
        if BUNDLED_FONTS_DIR.exists():
            self._scan_directory(BUNDLED_FONTS_DIR, variants)

        self._font_variants = variants
        self._discovered = True

    def _scan_directory(self, directory: Path, variants: Dict) -> None:
        """Scan a directory for font files."""
        for ext in (".ttf", ".otf", ".ttc"):
            for font_path in directory.rglob(f"*{ext}"):
                try:
                    # Quick family detection from filename
                    name = font_path.stem.lower()
                    family = self._detect_family(name)
                    style = self._detect_style(name)
                    weight = self._detect_weight(name)

                    if family and style:
                        variant = FontVariant(
                            family=family, style=style, path=font_path, weight=weight
                        )
                        if style not in variants[family]:
                            variants[family][style] = []
                        variants[family][style].append(variant)
                except Exception:
                    continue

    def _detect_family(self, name: str) -> Optional[FontFamily]:
        """Detect font family from filename."""
        name = name.lower()
        # Symbol/icon fonts often have no family hint in the filename and
        # otherwise get misclassified as the first available sans font.
        if any(x in name for x in ("materialicon", "fontawesome", "symbols", "emoji")):
            return None
        # Display fonts
        if any(x in name for x in ["spacegrotesk", "space-grotesk", "display"]):
            return FontFamily.DISPLAY
        # Monospace
        if any(x in name for x in ["mono", "firacode", "jetbrains", "ibmplexmono", "dejavusansmono", "liberationmono", "nimbusmono"]):
            return FontFamily.MONO
        # Serif
        if any(x in name for x in ["source-serif", "dejavuserif", "liberationserif", "nimbusroman", "serif", "times"]):
            return FontFamily.SERIF
        # Sans
        if any(x in name for x in ["inter", "manrope", "dmsans", "ibmplexsans", "dejavusans", "liberationsans", "nimbussans", "roboto", "opensans"]):
            return FontFamily.SANS
        # An unknown face should not be treated as a text font. Leaving it out
        # lets the manager select a known text family or use Pillow's fallback.
        return None

    def _detect_style(self, name: str) -> Optional[FontStyle]:
        """Detect font style from filename."""
        name = name.lower()
        if "bolditalic" in name or "bold-italic" in name:
            return FontStyle.BOLD_ITALIC
        if "italic" in name or "oblique" in name:
            return FontStyle.ITALIC
        if "semibold" in name or "semi-bold" in name or "demibold" in name:
            return FontStyle.SEMIBOLD
        if "bold" in name:
            return FontStyle.BOLD
        if "medium" in name:
            return FontStyle.MEDIUM
        if "light" in name or "thin" in name or "extralight" in name:
            return FontStyle.LIGHT
        return FontStyle.REGULAR

    def _detect_weight(self, name: str) -> int:
        """Detect font weight from filename."""
        name = name.lower()
        if "thin" in name or "hairline" in name:
            return 100
        if "extralight" in name or "ultralight" in name:
            return 200
        if "light" in name:
            return 300
        if "regular" in name or "normal" in name or "book" in name:
            return 400
        if "medium" in name:
            return 500
        if "semibold" in name or "demibold" in name:
            return 600
        if "bold" in name and "italic" not in name:
            return 700
        if "extrabold" in name or "ultrabold" in name:
            return 800
        if "black" in name or "heavy" in name:
            return 900
        return 400

    def get_font(self, family: FontFamily, style: FontStyle = FontStyle.REGULAR,
                 size: int = 24, resolution: Tuple[int, int] = (1920, 1080)) -> FontFace:
        """Get or load a font face."""
        self.discover_fonts()

        # Scale size for resolution
        scaled_tokens = get_scaled_tokens(resolution)
        scale_factor = scaled_tokens["scale_factor"]
        scaled_size = round(size * scale_factor)

        cache_key = f"{family.value}:{style.value}:{scaled_size}"
        if cache_key in self._font_cache:
            return self._font_cache[cache_key]

        # Find best matching variant
        variant = self._find_best_variant(family, style)
        if not variant:
            # Fallback to default PIL font
            font = ImageFont.load_default()
            face = FontFace(
                family=family, style=style, path=Path("default"),
                weight=400, font=font, ascent=scaled_size, descent=0, line_gap=0
            )
        else:
            try:
                font = ImageFont.truetype(str(variant.path), scaled_size)
                # Get font metrics
                ascent, descent = font.getmetrics()
                line_gap = 0  # PIL doesn't expose line gap directly
                face = FontFace(
                    family=family, style=style, path=variant.path,
                    weight=variant.weight, font=font,
                    ascent=ascent, descent=descent, line_gap=line_gap
                )
            except Exception:
                font = ImageFont.load_default()
                face = FontFace(
                    family=family, style=style, path=Path("default"),
                    weight=400, font=font, ascent=scaled_size, descent=0, line_gap=0
                )

        self._font_cache[cache_key] = face
        return face

    def _find_best_variant(self, family: FontFamily, style: FontStyle) -> Optional[FontVariant]:
        """Find the best matching font variant."""
        family_variants = self._font_variants.get(family, {})

        # Try exact style match
        if style in family_variants and family_variants[style]:
            # Prefer variable fonts, then highest weight match
            variants = family_variants[style]
            variable = [v for v in variants if v.is_variable]
            if variable:
                return variable[0]
            return variants[0]

        # Fallback chain
        fallback_chain = {
            FontStyle.BOLD_ITALIC: [FontStyle.BOLD, FontStyle.ITALIC, FontStyle.REGULAR],
            FontStyle.BOLD: [FontStyle.SEMIBOLD, FontStyle.MEDIUM, FontStyle.REGULAR],
            FontStyle.SEMIBOLD: [FontStyle.BOLD, FontStyle.MEDIUM, FontStyle.REGULAR],
            FontStyle.MEDIUM: [FontStyle.SEMIBOLD, FontStyle.REGULAR],
            FontStyle.ITALIC: [FontStyle.REGULAR],
            FontStyle.LIGHT: [FontStyle.REGULAR],
        }

        for fallback in fallback_chain.get(style, [FontStyle.REGULAR]):
            if fallback in family_variants and family_variants[fallback]:
                return family_variants[fallback][0]

        # Try other families
        for other_family in [FontFamily.SANS, FontFamily.DISPLAY, FontFamily.SERIF, FontFamily.MONO]:
            if other_family != family:
                other_variants = self._font_variants.get(other_family, {})
                if style in other_variants and other_variants[style]:
                    return other_variants[style][0]
                if FontStyle.REGULAR in other_variants and other_variants[FontStyle.REGULAR]:
                    return other_variants[FontStyle.REGULAR][0]

        return None

    def get_font_for_text(self, text: str, family: FontFamily = FontFamily.SANS,
                          style: FontStyle = FontStyle.REGULAR,
                          size: int = 24, resolution: Tuple[int, int] = (1920, 1080)) -> FontFace:
        """Get a font that supports the given text (Unicode coverage check)."""
        face = self.get_font(family, style, size, resolution)
        # Check if font can render the text
        try:
            # Try to get bbox - if it fails or returns empty, font may not support chars
            bbox = face.font.getbbox(text)
            if bbox[2] > 0 or bbox[3] > 0:
                return face
        except Exception:
            pass
        # Try fallback families
        for fallback_family in [FontFamily.SANS, FontFamily.DISPLAY, FontFamily.SERIF, FontFamily.MONO]:
            if fallback_family != family:
                fallback_face = self.get_font(fallback_family, style, size, resolution)
                try:
                    bbox = fallback_face.font.getbbox(text)
                    if bbox[2] > 0 or bbox[3] > 0:
                        return fallback_face
                except Exception:
                    continue
        return face


# Global font manager instance
_font_manager: Optional[FontManager] = None


def get_font_manager() -> FontManager:
    """Get the global font manager instance."""
    global _font_manager
    if _font_manager is None:
        _font_manager = FontManager()
    return _font_manager


# ============================================================
# TEXT MEASUREMENT AND LAYOUT
# ============================================================

def measure_text(text: str, font: ImageFont.FreeTypeFont,
                 max_width: Optional[int] = None,
                 line_height_mult: float = 1.4) -> TextMetrics:
    """Measure text dimensions with optional wrapping."""
    draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))

    if max_width is None:
        # Single line
        bbox = draw.textbbox((0, 0), text, font=font)
        width = bbox[2] - bbox[0]
        height = bbox[3] - bbox[1]
        ascent, descent = font.getmetrics()
        return TextMetrics(
            width=width, height=height,
            ascent=ascent, descent=descent,
            line_count=1,
            lines=[(text, width, height)]
        )

    # Multi-line with wrapping
    words = text.split()
    lines = []
    current_line = ""

    for word in words:
        test_line = (current_line + " " + word).strip()
        bbox = draw.textbbox((0, 0), test_line, font=font)
        if bbox[2] - bbox[0] <= max_width:
            current_line = test_line
        else:
            if current_line:
                bbox = draw.textbbox((0, 0), current_line, font=font)
                lines.append((current_line, bbox[2] - bbox[0], bbox[3] - bbox[1]))
            current_line = word

    if current_line:
        bbox = draw.textbbox((0, 0), current_line, font=font)
        lines.append((current_line, bbox[2] - bbox[0], bbox[3] - bbox[1]))

    if not lines:
        lines = [("", 0, 0)]

    ascent, descent = font.getmetrics()
    line_height = int((ascent + descent) * line_height_mult)
    total_height = line_height * len(lines)
    max_width_actual = max(w for _, w, _ in lines)

    return TextMetrics(
        width=max_width_actual, height=total_height,
        ascent=ascent, descent=descent,
        line_count=len(lines),
        lines=lines
    )


def fit_text(text: str, font: ImageFont.FreeTypeFont,
             max_width: int, max_height: int,
             line_height_mult: float = 1.4,
             min_font_size: int = 10) -> Tuple[ImageFont.FreeTypeFont, TextMetrics, List[str]]:
    """Fit text into a box by reducing font size if needed."""
    metrics = measure_text(text, font, max_width, line_height_mult)

    if metrics.width <= max_width and metrics.height <= max_height:
        return font, metrics, [line for line, _, _ in metrics.lines]

    # Binary search for best font size
    original_size = font.size
    low, high = min_font_size, original_size
    best_font = font
    best_metrics = metrics
    best_lines = [line for line, _, _ in metrics.lines]

    while low <= high:
        mid = (low + high) // 2
        try:
            test_font = ImageFont.truetype(font.path, mid) if hasattr(font, 'path') else font
        except Exception:
            # Can't resize loaded default font
            break

        test_metrics = measure_text(text, test_font, max_width, line_height_mult)
        if test_metrics.width <= max_width and test_metrics.height <= max_height:
            best_font = test_font
            best_metrics = test_metrics
            best_lines = [line for line, _, _ in test_metrics.lines]
            low = mid + 1
        else:
            high = mid - 1

    return best_font, best_metrics, best_lines


def layout_text(text: str, font: ImageFont.FreeTypeFont,
                x: float, y: float, max_width: int, max_height: int,
                alignment: str = "left", line_height_mult: float = 1.4,
                vertical_alignment: str = "top") -> TextLayout:
    """Create a text layout with positioning."""
    metrics = measure_text(text, font, max_width, line_height_mult)

    # Horizontal alignment adjustment
    if alignment == "center":
        x_adj = x + (max_width - metrics.width) / 2
    elif alignment == "right":
        x_adj = x + max_width - metrics.width
    else:
        x_adj = x

    # Vertical alignment adjustment
    if vertical_alignment == "center":
        y_adj = y + (max_height - metrics.height) / 2
    elif vertical_alignment == "bottom":
        y_adj = y + max_height - metrics.height
    else:
        y_adj = y

    return TextLayout(
        metrics=metrics, x=x_adj, y=y_adj,
        max_width=max_width, max_height=max_height,
        alignment=alignment, line_height_mult=line_height_mult
    )


def draw_text_layout(draw: ImageDraw.ImageDraw, layout: TextLayout,
                     color: Union[str, Tuple[int, int, int]],
                     font: Optional[ImageFont.FreeTypeFont] = None) -> None:
    """Draw a text layout."""
    if font is None:
        # Use font from first line metrics (approximate)
        pass

    ascent, descent = font.getmetrics() if font else (0, 0)
    line_height = int((ascent + descent) * layout.line_height_mult)

    current_y = layout.y
    for line_text, line_width, line_height_actual in layout.metrics.lines:
        if current_y + line_height > layout.y + layout.max_height:
            break

        if layout.alignment == "center":
            line_x = layout.x + (layout.max_width - line_width) / 2
        elif layout.alignment == "right":
            line_x = layout.x + layout.max_width - line_width
        else:
            line_x = layout.x

        draw.text((line_x, current_y), line_text, font=font, fill=color)
        current_y += line_height


# ============================================================
# TYPOGRAPHY PRESETS FOR TEMPLATES
# ============================================================

@dataclass(frozen=True)
class TypographyPreset:
    """Predefined typography configuration for a template role."""
    # Font
    family: FontFamily
    style: FontStyle
    size: int  # At 1080p
    # Layout
    line_height_mult: float = 1.4
    letter_spacing: float = 0.0
    # Color (semantic token name)
    color_token: str = "text_primary"
    # Constraints
    max_lines: Optional[int] = None
    max_width_factor: float = 0.9  # Fraction of safe width


# Default presets for common roles
DEFAULT_PRESETS = {
    "hero_title": TypographyPreset(
        family=FontFamily.DISPLAY, style=FontStyle.BOLD, size=104,
        line_height_mult=1.1, letter_spacing=-0.02,
        color_token="text_primary", max_lines=2, max_width_factor=0.85
    ),
    "section_heading": TypographyPreset(
        family=FontFamily.DISPLAY, style=FontStyle.SEMIBOLD, size=64,
        line_height_mult=1.2, letter_spacing=-0.01,
        color_token="text_primary", max_lines=2, max_width_factor=0.9
    ),
    "main_heading": TypographyPreset(
        family=FontFamily.SANS, style=FontStyle.SEMIBOLD, size=48,
        line_height_mult=1.3, letter_spacing=0.0,
        color_token="text_primary", max_lines=3, max_width_factor=0.9
    ),
    "body": TypographyPreset(
        family=FontFamily.SANS, style=FontStyle.REGULAR, size=34,
        line_height_mult=1.5, letter_spacing=0.0,
        color_token="text_primary", max_lines=8, max_width_factor=0.9
    ),
    "supporting": TypographyPreset(
        family=FontFamily.SANS, style=FontStyle.REGULAR, size=28,
        line_height_mult=1.5, letter_spacing=0.0,
        color_token="text_secondary", max_lines=6, max_width_factor=0.9
    ),
    "caption": TypographyPreset(
        family=FontFamily.SANS, style=FontStyle.REGULAR, size=22,
        line_height_mult=1.4, letter_spacing=0.01,
        color_token="text_muted", max_lines=4, max_width_factor=0.9
    ),
    "label": TypographyPreset(
        family=FontFamily.SANS, style=FontStyle.MEDIUM, size=20,
        line_height_mult=1.3, letter_spacing=0.02,
        color_token="text_secondary", max_lines=2, max_width_factor=0.9
    ),
    "code": TypographyPreset(
        family=FontFamily.MONO, style=FontStyle.REGULAR, size=20,
        line_height_mult=1.4, letter_spacing=0.0,
        color_token="text_primary", max_lines=12, max_width_factor=0.95
    ),
    "math": TypographyPreset(
        family=FontFamily.SERIF, style=FontStyle.REGULAR, size=30,
        line_height_mult=1.6, letter_spacing=0.0,
        color_token="text_primary", max_lines=5, max_width_factor=0.9
    ),
    "button": TypographyPreset(
        family=FontFamily.SANS, style=FontStyle.SEMIBOLD, size=24,
        line_height_mult=1.2, letter_spacing=0.02,
        color_token="text_inverse", max_lines=1, max_width_factor=0.8
    ),
}


def get_preset(name: str) -> TypographyPreset:
    """Get a typography preset by name."""
    return DEFAULT_PRESETS.get(name, DEFAULT_PRESETS["body"])


def resolve_color(token: str, theme_colors, opacity: float = 1.0) -> Tuple[int, int, int, int]:
    """Resolve a semantic color token to RGBA."""
    color_map = {
        "background": theme_colors.background,
        "surface": theme_colors.surface,
        "surface_elevated": theme_colors.surface_elevated,
        "primary": theme_colors.primary,
        "secondary": theme_colors.secondary,
        "accent": theme_colors.accent,
        "success": theme_colors.success,
        "warning": theme_colors.warning,
        "danger": theme_colors.danger,
        "text_primary": theme_colors.text_primary,
        "text_secondary": theme_colors.text_secondary,
        "text_muted": theme_colors.text_muted,
        "text_inverse": theme_colors.text_inverse,
        "border": theme_colors.border,
        "border_subtle": theme_colors.border_subtle,
        "highlight": theme_colors.highlight,
        "focus": theme_colors.focus,
    }
    hex_color = color_map.get(token, theme_colors.text_primary)
    return hex_to_rgba(hex_color, opacity)


def hex_to_rgba(hex_color: str, opacity: float = 1.0) -> Tuple[int, int, int, int]:
    """Convert hex color to RGBA tuple."""
    hex_color = hex_color.lstrip('#')
    if len(hex_color) == 3:
        hex_color = ''.join(c*2 for c in hex_color)
    if len(hex_color) == 6:
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        a = int(255 * opacity)
        return (r, g, b, a)
    if len(hex_color) == 8:
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        a = int(hex_color[6:8], 16)
        return (r, g, b, a)
    return (255, 255, 255, int(255 * opacity))


__all__ = [
    "FontStyle", "FontFamily", "FontVariant", "FontFace",
    "TextMetrics", "TextLayout", "FontManager",
    "get_font_manager", "measure_text", "fit_text", "layout_text", "draw_text_layout",
    "TypographyPreset", "DEFAULT_PRESETS", "get_preset", "resolve_color", "hex_to_rgba",
]
