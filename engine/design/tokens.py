"""
VideoForge Design Tokens

Centralized design tokens for the visual design system.
All values are defined for 1080p baseline and scale proportionally.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Tuple
from enum import Enum


class Breakpoint(Enum):
    """Resolution breakpoints for responsive design."""
    P720 = (1280, 720)
    P1080 = (1920, 1080)
    P1440 = (2560, 1440)
    P4K = (3840, 2160)

    @property
    def width(self) -> int:
        return self.value[0]

    @property
    def height(self) -> int:
        return self.value[1]

    @property
    def scale_factor(self) -> float:
        """Scale factor relative to 1080p baseline."""
        return self.height / 1080.0


@dataclass(frozen=True)
class SpacingTokens:
    """8-point spacing system."""
    base: int = 8
    xs: int = 4   # 0.5x
    sm: int = 8   # 1x
    md: int = 16  # 2x
    lg: int = 24  # 3x
    xl: int = 32  # 4x
    xxl: int = 48 # 6x
    xxxl: int = 64 # 8x

    def scale(self, factor: float) -> 'SpacingTokens':
        return SpacingTokens(
            base=round(self.base * factor),
            xs=round(self.xs * factor),
            sm=round(self.sm * factor),
            md=round(self.md * factor),
            lg=round(self.lg * factor),
            xl=round(self.xl * factor),
            xxl=round(self.xxl * factor),
            xxxl=round(self.xxxl * factor),
        )


@dataclass(frozen=True)
class TypographyTokens:
    """Typography scale for 1080p baseline."""
    # Font families (in priority order)
    font_families: Dict[str, List[str]] = field(default_factory=lambda: {
        "sans": ["Inter", "Manrope", "DM Sans", "IBM Plex Sans", "DejaVu Sans"],
        "mono": ["JetBrains Mono", "IBM Plex Mono", "DejaVu Sans Mono"],
        "serif": ["Source Serif 4", "DejaVu Serif"],
        "display": ["Space Grotesk", "Inter", "Manrope"],
    })

    # Font sizes in pixels at 1080p
    hero_title: int = 104      # 88-120
    section_heading: int = 64  # 56-72
    main_heading: int = 48     # 42-56
    body: int = 34             # 30-38
    supporting: int = 28       # 24-30
    caption: int = 22          # 20-24
    label: int = 20            # 18-24

    # Line heights (multiplier of font size)
    line_height_tight: float = 1.1
    line_height_normal: float = 1.4
    line_height_relaxed: float = 1.6

    # Letter spacing (em units)
    letter_spacing_tight: float = -0.02
    letter_spacing_normal: float = 0.0
    letter_spacing_wide: float = 0.02

    # Font weights
    weight_light: int = 300
    weight_regular: int = 400
    weight_medium: int = 500
    weight_semibold: int = 600
    weight_bold: int = 700

    def scale(self, factor: float) -> 'TypographyTokens':
        return TypographyTokens(
            font_families=self.font_families,
            hero_title=round(self.hero_title * factor),
            section_heading=round(self.section_heading * factor),
            main_heading=round(self.main_heading * factor),
            body=round(self.body * factor),
            supporting=round(self.supporting * factor),
            caption=round(self.caption * factor),
            label=round(self.label * factor),
            line_height_tight=self.line_height_tight,
            line_height_normal=self.line_height_normal,
            line_height_relaxed=self.line_height_relaxed,
            letter_spacing_tight=self.letter_spacing_tight,
            letter_spacing_normal=self.letter_spacing_normal,
            letter_spacing_wide=self.letter_spacing_wide,
            weight_light=self.weight_light,
            weight_regular=self.weight_regular,
            weight_medium=self.weight_medium,
            weight_semibold=self.weight_semibold,
            weight_bold=self.weight_bold,
        )


@dataclass(frozen=True)
class BorderRadiusTokens:
    """Border radius scale."""
    none: int = 0
    sm: int = 4
    md: int = 8
    lg: int = 12
    xl: int = 16
    xxl: int = 24
    full: int = 9999

    def scale(self, factor: float) -> 'BorderRadiusTokens':
        return BorderRadiusTokens(
            none=self.none,
            sm=round(self.sm * factor),
            md=round(self.md * factor),
            lg=round(self.lg * factor),
            xl=round(self.xl * factor),
            xxl=round(self.xxl * factor),
            full=self.full,
        )


@dataclass(frozen=True)
class ShadowTokens:
    """Shadow system tokens."""
    # (offset_x, offset_y, blur, spread, color_rgba)
    none: Tuple[int, int, int, int, Tuple[int, int, int, int]] = (0, 0, 0, 0, (0, 0, 0, 0))
    xs: Tuple[int, int, int, int, Tuple[int, int, int, int]] = (0, 1, 2, 0, (0, 0, 0, 0.05))
    sm: Tuple[int, int, int, int, Tuple[int, int, int, int]] = (0, 2, 4, -1, (0, 0, 0, 0.1))
    md: Tuple[int, int, int, int, Tuple[int, int, int, int]] = (0, 4, 8, -2, (0, 0, 0, 0.12))
    lg: Tuple[int, int, int, int, Tuple[int, int, int, int]] = (0, 8, 16, -4, (0, 0, 0, 0.15))
    xl: Tuple[int, int, int, int, Tuple[int, int, int, int]] = (0, 16, 32, -8, (0, 0, 0, 0.18))
    inner: Tuple[int, int, int, int, Tuple[int, int, int, int]] = (0, 2, 4, 0, (0, 0, 0, 0.06))

    def scale(self, factor: float) -> 'ShadowTokens':
        def s(t):
            return (round(t[0]*factor), round(t[1]*factor), round(t[2]*factor), round(t[3]*factor), t[4])
        return ShadowTokens(
            none=self.none,
            xs=s(self.xs), sm=s(self.sm), md=s(self.md),
            lg=s(self.lg), xl=s(self.xl), inner=s(self.inner),
        )


@dataclass(frozen=True)
class ZIndexTokens:
    """Z-index layers."""
    background: int = 0
    content: int = 10
    raised: int = 20
    overlay: int = 30
    modal: int = 40
    tooltip: int = 50
    notification: int = 60


@dataclass(frozen=True)
class SafeAreaTokens:
    """Safe area margins as fraction of dimension."""
    # Title safe area (10% from edges)
    title_margin_x: float = 0.10
    title_margin_y: float = 0.10
    # Action safe area (5% from edges)
    action_margin_x: float = 0.05
    action_margin_y: float = 0.05
    # Minimum margin for text
    text_margin: float = 0.06


@dataclass(frozen=True)
class AnimationTokens:
    """Animation timing tokens."""
    # Durations in seconds
    instant: float = 0.0
    fast: float = 0.15
    normal: float = 0.3
    slow: float = 0.5
    slower: float = 0.8

    # Stagger delays
    stagger_xs: float = 0.03
    stagger_sm: float = 0.06
    stagger_md: float = 0.1
    stagger_lg: float = 0.15


# Default token instances at 1080p
SPACING = SpacingTokens()
TYPOGRAPHY = TypographyTokens()
BORDER_RADIUS = BorderRadiusTokens()
SHADOWS = ShadowTokens()
Z_INDEX = ZIndexTokens()
SAFE_AREA = SafeAreaTokens()
ANIMATION = AnimationTokens()


def get_scaled_tokens(resolution: Tuple[int, int]) -> Dict:
    """Scale tokens from the 1080px short-edge baseline.

    Using the long edge made text and spacing nearly twice as large on a
    1080x1920 reel as on a 1920x1080 video. The short edge is the stable
    reference across both orientations.
    """
    factor = min(resolution) / 1080.0
    return {
        "spacing": SPACING.scale(factor),
        "typography": TYPOGRAPHY.scale(factor),
        "border_radius": BORDER_RADIUS.scale(factor),
        "shadows": SHADOWS.scale(factor),
        "z_index": Z_INDEX,
        "safe_area": SAFE_AREA,
        "animation": ANIMATION,
        "scale_factor": factor,
    }
