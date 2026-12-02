"""
VideoForge Design System

Centralized professional visual design system for educational video production.
"""

from .tokens import (
    SpacingTokens, TypographyTokens, BorderRadiusTokens, ShadowTokens,
    ZIndexTokens, SafeAreaTokens, AnimationTokens,
    SPACING, TYPOGRAPHY, BORDER_RADIUS, SHADOWS, Z_INDEX, SAFE_AREA, ANIMATION,
    Breakpoint, get_scaled_tokens,
)

from .themes import (
    ThemeName, SemanticColors, GradientDefinition, Theme,
    THEMES, get_theme, get_legacy_palette, LEGACY_PALETTE_MAP,
)

from .typography import (
    FontStyle, FontFamily, FontVariant, FontFace,
    TextMetrics, TextLayout, FontManager,
    get_font_manager, measure_text, fit_text, layout_text, draw_text_layout,
    TypographyPreset, DEFAULT_PRESETS, get_preset, resolve_color, hex_to_rgba,
)

from .layout import (
    Rect, LayoutConstraints, GridSpec, Alignment, LayoutDirection,
    SafeAreaCalculator, LayoutEngine,
    CompositionPrimitive, HeroComposition, SplitComposition,
    CenteredComposition, DiagramComposition, TimelineComposition,
    MathDerivationComposition, FullScreenVisualComposition,
    DataVizComposition, QAComposition,
    COMPOSITIONS, get_composition,
)

from .colors import (
    Color, parse_color, relative_luminance, contrast_ratio,
    find_readable_text_color, interpolate_colors, generate_palette,
    blend_colors, check_contrast,
    WCAG_AA_NORMAL, WCAG_AA_LARGE, WCAG_AAA_NORMAL, WCAG_AAA_LARGE,
)

from .shadows import (
    ShadowLayer, ShadowStyle, DEFAULT_SHADOWS,
    get_shadow_style, draw_shadow, create_shadow_layer,
)

from .gradients import (
    GradientType, GradientStop, Gradient,
    linear_gradient, radial_gradient,
    create_brand_gradients, get_theme_gradients,
    THEME_GRADIENTS,
    render_linear_gradient, render_radial_gradient,
    interpolate_gradient_stops, apply_gradient_overlay,
)

from .spacing import (
    SpacingScale, get_spacing_scale, get_spacing_for_density,
    DENSITY_PRESETS, COMPONENT_SPACING, get_component_spacing,
    calculate_grid_dimensions, distribute_space,
)

from .composition import (
    CompositionType, CompositionSlot, Composition,
    CompositionBuilder, create_composition,
)

from .presets import (
    VisualDensity, TemplatePreset, TEMPLATE_PRESETS,
    ResolvedPreset, resolve_preset, build_composition_for_template,
)

__all__ = [
    # Tokens
    "SpacingTokens", "TypographyTokens", "BorderRadiusTokens", "ShadowTokens",
    "ZIndexTokens", "SafeAreaTokens", "AnimationTokens",
    "SPACING", "TYPOGRAPHY", "BORDER_RADIUS", "SHADOWS", "Z_INDEX", "SAFE_AREA", "ANIMATION",
    "Breakpoint", "get_scaled_tokens",

    # Themes
    "ThemeName", "SemanticColors", "GradientDefinition", "Theme",
    "THEMES", "get_theme", "get_legacy_palette", "LEGACY_PALETTE_MAP",

    # Typography
    "FontStyle", "FontFamily", "FontVariant", "FontFace",
    "TextMetrics", "TextLayout", "FontManager",
    "get_font_manager", "measure_text", "fit_text", "layout_text", "draw_text_layout",
    "TypographyPreset", "DEFAULT_PRESETS", "get_preset", "resolve_color", "hex_to_rgba",

    # Layout
    "Rect", "LayoutConstraints", "GridSpec", "Alignment", "LayoutDirection",
    "SafeAreaCalculator", "LayoutEngine",
    "CompositionPrimitive", "HeroComposition", "SplitComposition",
    "CenteredComposition", "DiagramComposition", "TimelineComposition",
    "MathDerivationComposition", "FullScreenVisualComposition",
    "DataVizComposition", "QAComposition",
    "COMPOSITIONS", "get_composition",

    # Colors
    "Color", "parse_color", "relative_luminance", "contrast_ratio",
    "find_readable_text_color", "interpolate_colors", "generate_palette",
    "blend_colors", "check_contrast", "hex_to_rgba",
    "WCAG_AA_NORMAL", "WCAG_AA_LARGE", "WCAG_AAA_NORMAL", "WCAG_AAA_LARGE",

    # Shadows
    "ShadowLayer", "ShadowStyle", "DEFAULT_SHADOWS",
    "get_shadow_style", "draw_shadow", "create_shadow_layer",

    # Gradients
    "GradientType", "GradientStop", "Gradient",
    "linear_gradient", "radial_gradient",
    "create_brand_gradients", "get_theme_gradients",
    "THEME_GRADIENTS",
    "render_linear_gradient", "render_radial_gradient",
    "interpolate_gradient_stops", "apply_gradient_overlay",

    # Spacing
    "SpacingScale", "get_spacing_scale", "get_spacing_for_density",
    "DENSITY_PRESETS", "COMPONENT_SPACING", "get_component_spacing",
    "calculate_grid_dimensions", "distribute_space",

    # Composition
    "CompositionType", "CompositionSlot", "Composition",
    "CompositionBuilder", "create_composition",

    # Presets
    "VisualDensity", "TemplatePreset", "TEMPLATE_PRESETS",
    "ResolvedPreset", "resolve_preset", "build_composition_for_template",
]
