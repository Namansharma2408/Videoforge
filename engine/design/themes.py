"""
VideoForge Theme System

Professional color themes with semantic color tokens.
Each theme provides a complete color palette for educational videos.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from enum import Enum


class ThemeName(str, Enum):
    MIDNIGHT_TECHNOLOGY = "midnight_technology"
    WARM_CLASSROOM = "warm_classroom"
    MODERN_SCIENCE = "modern_science"
    MINIMAL_EDITORIAL = "minimal_editorial"
    VIBRANT_EXPLAINER = "vibrant_explainer"
    PREMIUM_DARK = "premium_dark"
    CRIMSON_NOIR = "crimson_noir"
    CRIMSON_NEON = "crimson_neon"


@dataclass(frozen=True)
class SemanticColors:
    """Semantic color roles - every theme must define these."""
    # Background layers
    background: str           # Main canvas background
    surface: str              # Card/panel background
    surface_elevated: str     # Raised panels, modals

    # Brand colors
    primary: str              # Primary brand color
    secondary: str            # Secondary brand color
    accent: str               # Accent for highlights, CTAs

    # Status colors
    success: str
    warning: str
    danger: str

    # Text colors
    text_primary: str         # Main body text
    text_secondary: str       # Supporting text
    text_muted: str           # Captions, labels
    text_inverse: str         # Text on dark backgrounds

    # Border & dividers
    border: str
    border_subtle: str

    # Special
    highlight: str            # Highlight color for emphasis
    focus: str                # Focus ring color
    overlay: str              # Semi-transparent overlay


@dataclass(frozen=True)
class GradientDefinition:
    """Gradient definition."""
    name: str
    colors: List[str]         # List of hex colors
    angle: float = 135        # Degrees
    stops: Optional[List[float]] = None  # Optional stop positions 0-1


@dataclass(frozen=True)
class Theme:
    """Complete theme definition."""
    name: ThemeName
    display_name: str
    description: str
    colors: SemanticColors
    gradients: List[GradientDefinition] = field(default_factory=list)
    # Font preferences for this theme
    preferred_font_sans: str = "Inter"
    preferred_font_mono: str = "JetBrains Mono"
    preferred_font_serif: str = "Source Serif 4"
    preferred_font_display: str = "Space Grotesk"


# ============================================================
# THEME DEFINITIONS
# ============================================================

MIDNIGHT_TECHNOLOGY = Theme(
    name=ThemeName.MIDNIGHT_TECHNOLOGY,
    display_name="Midnight Technology",
    description="Deep navy with electric blue and cyan accents for tech topics",
    colors=SemanticColors(
        background="#090B1A",
        surface="#111425",
        surface_elevated="#1A1E35",
        primary="#00D4FF",      # Electric cyan
        secondary="#6366F1",    # Indigo
        accent="#A78BFA",       # Violet
        success="#10B981",
        warning="#F59E0B",
        danger="#EF4444",
        text_primary="#F5F7FF",
        text_secondary="#CBD5E1",
        # Keep muted labels readable at normal text sizes on the navy canvas.
        text_muted="#94A3B8",
        text_inverse="#090B1A",
        border="#2A2F4A",
        border_subtle="#1E223A",
        highlight="#00D4FF",
        focus="#00D4FF",
        overlay="rgba(9, 11, 26, 0.85)",
    ),
    gradients=[
        GradientDefinition("primary", ["#090B1A", "#1A1E35", "#0F1428"], 135),
        GradientDefinition("accent", ["#00D4FF", "#6366F1", "#A78BFA"], 135),
        GradientDefinition("surface", ["#111425", "#1A1E35"], 180),
        GradientDefinition("glow", ["#00D4FF40", "#6366F140", "#A78BFA40"], 135),
    ],
    preferred_font_sans="Inter",
    preferred_font_mono="JetBrains Mono",
    preferred_font_display="Space Grotesk",
)

WARM_CLASSROOM = Theme(
    name=ThemeName.WARM_CLASSROOM,
    display_name="Warm Classroom",
    description="Warm off-white with charcoal, orange and teal for approachable education",
    colors=SemanticColors(
        background="#FDF8F3",
        surface="#FFFFFF",
        surface_elevated="#FFF5EB",
        primary="#E86C00",      # Warm orange
        secondary="#0D9488",    # Teal
        accent="#D97706",       # Amber
        success="#16A34A",
        warning="#F59E0B",
        danger="#DC2626",
        text_primary="#1C1917",
        text_secondary="#44403C",
        text_muted="#78716C",
        text_inverse="#FDF8F3",
        border="#E7E5E4",
        border_subtle="#F5F0EB",
        highlight="#E86C00",
        focus="#E86C00",
        overlay="rgba(28, 25, 23, 0.06)",
    ),
    gradients=[
        GradientDefinition("primary", ["#FDF8F3", "#FFF5EB", "#FEF3E2"], 135),
        GradientDefinition("accent", ["#E86C00", "#F59E0B", "#D97706"], 135),
        GradientDefinition("surface", ["#FFFFFF", "#FFF5EB"], 180),
        GradientDefinition("teal", ["#0D9488", "#14B8A6", "#2DD4BF"], 135),
    ],
    preferred_font_sans="DM Sans",
    preferred_font_mono="JetBrains Mono",
    preferred_font_display="Manrope",
)

MODERN_SCIENCE = Theme(
    name=ThemeName.MODERN_SCIENCE,
    display_name="Modern Science",
    description="Deep blue with cyan and mint for scientific visualization",
    colors=SemanticColors(
        background="#06142E",
        surface="#0A1F44",
        surface_elevated="#0E2A5E",
        primary="#06B6D4",      # Cyan
        secondary="#10B981",    # Emerald/mint
        accent="#22D3EE",       # Light cyan
        success="#10B981",
        warning="#FBBF24",
        danger="#F87171",
        text_primary="#F0F9FF",
        text_secondary="#BAE6FD",
        text_muted="#67E8F9",
        text_inverse="#06142E",
        border="#1E3A5F",
        border_subtle="#152A4A",
        highlight="#06B6D4",
        focus="#06B6D4",
        overlay="rgba(6, 20, 46, 0.85)",
    ),
    gradients=[
        GradientDefinition("primary", ["#06142E", "#0A1F44", "#0E2A5E"], 135),
        GradientDefinition("accent", ["#06B6D4", "#0891B2", "#0E7490"], 135),
        GradientDefinition("mint", ["#10B981", "#34D399", "#6EE7B7"], 135),
        GradientDefinition("surface", ["#0A1F44", "#0E2A5E"], 180),
    ],
    preferred_font_sans="Inter",
    preferred_font_mono="JetBrains Mono",
    preferred_font_display="Space Grotesk",
)

MINIMAL_EDITORIAL = Theme(
    name=ThemeName.MINIMAL_EDITORIAL,
    display_name="Minimal Editorial",
    description="Off-white and black with muted grey, one strong accent for editorial style",
    colors=SemanticColors(
        background="#FAFAF9",
        surface="#FFFFFF",
        surface_elevated="#F5F5F4",
        primary="#1C1917",      # Near black
        secondary="#78716C",    # Muted grey
        accent="#E11D48",       # Rose red (single accent)
        success="#16A34A",
        warning="#D97706",
        danger="#DC2626",
        text_primary="#1C1917",
        text_secondary="#44403C",
        text_muted="#78716C",
        text_inverse="#FAFAF9",
        border="#E7E5E4",
        border_subtle="#F5F5F4",
        highlight="#E11D48",
        focus="#E11D48",
        overlay="rgba(28, 25, 23, 0.04)",
    ),
    gradients=[
        GradientDefinition("primary", ["#FAFAF9", "#F5F5F4"], 180),
        GradientDefinition("accent", ["#E11D48", "#BE123C", "#9F1239"], 135),
        GradientDefinition("subtle", ["#FAFAF9", "#F5F5F4", "#E7E5E4"], 180),
    ],
    preferred_font_sans="Source Serif 4",
    preferred_font_mono="IBM Plex Mono",
    preferred_font_serif="Source Serif 4",
    preferred_font_display="Inter",
)

VIBRANT_EXPLAINER = Theme(
    name=ThemeName.VIBRANT_EXPLAINER,
    display_name="Vibrant Explainer",
    description="Deep navy with coral, yellow, cyan for high-energy explainers",
    colors=SemanticColors(
        background="#0A0F1A",
        surface="#111827",
        surface_elevated="#1F2937",
        primary="#F97316",      # Coral/orange
        secondary="#EAB308",    # Yellow
        accent="#06B6D4",       # Cyan
        success="#22C55E",
        warning="#EAB308",
        danger="#F97316",
        text_primary="#F8FAFC",
        text_secondary="#CBD5E1",
        text_muted="#64748B",
        text_inverse="#0A0F1A",
        border="#2A3545",
        border_subtle="#1E293B",
        highlight="#F97316",
        focus="#06B6D4",
        overlay="rgba(10, 15, 26, 0.85)",
    ),
    gradients=[
        GradientDefinition("primary", ["#0A0F1A", "#111827", "#1F2937"], 135),
        GradientDefinition("sunset", ["#F97316", "#EAB308", "#FDE047"], 135),
        GradientDefinition("ocean", ["#06B6D4", "#0891B2", "#3B82F6"], 135),
        GradientDefinition("surface", ["#111827", "#1F2937"], 180),
    ],
    preferred_font_sans="Manrope",
    preferred_font_mono="JetBrains Mono",
    preferred_font_display="Space Grotesk",
)

PREMIUM_DARK = Theme(
    name=ThemeName.PREMIUM_DARK,
    display_name="Premium Dark",
    description="Near-black with soft white, electric blue, violet gradients for premium feel",
    colors=SemanticColors(
        background="#030305",
        surface="#0A0A0F",
        surface_elevated="#14141F",
        primary="#60A5FA",      # Electric blue
        secondary="#A78BFA",    # Violet
        accent="#F472B6",       # Pink
        success="#34D399",
        warning="#FBBF24",
        danger="#F87171",
        text_primary="#FAFAFA",
        text_secondary="#D4D4D4",
        text_muted="#737373",
        text_inverse="#030305",
        border="#262626",
        border_subtle="#1A1A2E",
        highlight="#60A5FA",
        focus="#A78BFA",
        overlay="rgba(3, 3, 5, 0.9)",
    ),
    gradients=[
        GradientDefinition("primary", ["#030305", "#0A0A0F", "#14141F"], 135),
        GradientDefinition("premium", ["#60A5FA", "#A78BFA", "#F472B6"], 135),
        GradientDefinition("violet", ["#A78BFA", "#8B5CF6", "#7C3AED"], 135),
        GradientDefinition("surface", ["#0A0A0F", "#14141F"], 180),
        GradientDefinition("glow", ["#60A5FA30", "#A78BFA30", "#F472B630"], 135),
    ],
    preferred_font_sans="Inter",
    preferred_font_mono="JetBrains Mono",
    preferred_font_display="Space Grotesk",
)


CRIMSON_NOIR = Theme(
    name=ThemeName.CRIMSON_NOIR,
    display_name="Crimson Noir",
    description="Near-black with a single muted crimson accent and warm greys; quiet and premium",
    colors=SemanticColors(
        background="#070708",
        surface="#0F0F12",
        surface_elevated="#17171B",
        primary="#A82A36",      # Muted crimson
        secondary="#7E2A34",    # Wine
        accent="#E39AA1",       # Dusty rose
        success="#CFC6BB",      # Warm stone (visited)
        warning="#E8414E",      # Lit crimson (highlight)
        danger="#E5484D",
        text_primary="#F4F4F6",
        text_secondary="#B3B3BB",
        text_muted="#7E7E87",   # 5:1 on the background (WCAG AA)
        text_inverse="#070708",
        border="#26262B",
        border_subtle="#1A1A1E",
        highlight="#C8323F",
        focus="#E39AA1",
        overlay="rgba(7, 7, 8, 0.9)",
    ),
    gradients=[
        GradientDefinition("primary", ["#070708", "#0F0F12", "#17171B"], 135),
        GradientDefinition("premium", ["#7E2A34", "#C8323F", "#E39AA1"], 135),
        GradientDefinition("surface", ["#0F0F12", "#17171B"], 180),
        GradientDefinition("glow", ["#C8323F26", "#7E2A3426"], 135),
    ],
    preferred_font_sans="Inter",
    preferred_font_mono="JetBrains Mono",
    preferred_font_display="Space Grotesk",
)


CRIMSON_NEON = Theme(
    name=ThemeName.CRIMSON_NEON,
    display_name="Crimson Neon",
    description="Deep black with saturated, glowing scarlet; vibrant red-black for high-energy explainers",
    colors=SemanticColors(
        background="#050304",
        surface="#0E0608",
        surface_elevated="#1A0A0E",
        primary="#FF1F3D",      # Vivid scarlet
        secondary="#B0081F",    # Blood red
        accent="#FF6B7D",       # Hot coral
        success="#FFD3D9",      # Pale rose (visited)
        warning="#FF2E4D",      # Lit scarlet (highlight)
        danger="#FF2D55",
        text_primary="#FFFFFF",
        text_secondary="#E2C9CD",
        text_muted="#9A8487",
        text_inverse="#050304",
        border="#3A1018",
        border_subtle="#22090E",
        highlight="#FF1F3D",
        focus="#FF6B7D",
        overlay="rgba(5, 3, 4, 0.9)",
    ),
    gradients=[
        GradientDefinition("primary", ["#050304", "#0E0608", "#1A0A0E"], 135),
        GradientDefinition("premium", ["#B0081F", "#FF1F3D", "#FF6B7D"], 135),
        GradientDefinition("surface", ["#0E0608", "#1A0A0E"], 180),
        GradientDefinition("glow", ["#FF1F3D40", "#B0081F40"], 135),
    ],
    preferred_font_sans="Inter",
    preferred_font_mono="JetBrains Mono",
    preferred_font_display="Space Grotesk",
)


# Registry
THEMES: Dict[ThemeName, Theme] = {
    ThemeName.MIDNIGHT_TECHNOLOGY: MIDNIGHT_TECHNOLOGY,
    ThemeName.WARM_CLASSROOM: WARM_CLASSROOM,
    ThemeName.MODERN_SCIENCE: MODERN_SCIENCE,
    ThemeName.MINIMAL_EDITORIAL: MINIMAL_EDITORIAL,
    ThemeName.VIBRANT_EXPLAINER: VIBRANT_EXPLAINER,
    ThemeName.PREMIUM_DARK: PREMIUM_DARK,
    ThemeName.CRIMSON_NOIR: CRIMSON_NOIR,
    ThemeName.CRIMSON_NEON: CRIMSON_NEON,
}

# Legacy palette mapping for backwards compatibility
LEGACY_PALETTE_MAP = {
    "bright_classroom": ThemeName.WARM_CLASSROOM,
    "dark_code": ThemeName.MIDNIGHT_TECHNOLOGY,
    "chalkboard": ThemeName.MODERN_SCIENCE,
    "paper_notes": ThemeName.WARM_CLASSROOM,
    "neon_tech": ThemeName.VIBRANT_EXPLAINER,
}


def get_theme(name: str | ThemeName) -> Theme:
    """Get theme by name (string or enum)."""
    if isinstance(name, str):
        try:
            name = ThemeName(name)
        except ValueError:
            # Try legacy mapping
            name = LEGACY_PALETTE_MAP.get(name, ThemeName.MIDNIGHT_TECHNOLOGY)
    return THEMES[name]


def get_legacy_palette(preset: str) -> tuple[str, str, str, str]:
    """Get legacy 4-color palette for backwards compatibility."""
    theme = get_theme(preset)
    c = theme.colors
    return (c.background, c.text_primary, c.primary, c.surface)


__all__ = [
    "ThemeName",
    "SemanticColors",
    "GradientDefinition",
    "Theme",
    "THEMES",
    "get_theme",
    "get_legacy_palette",
    "LEGACY_PALETTE_MAP",
]
