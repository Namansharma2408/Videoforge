"""
VideoForge Design Presets

Pre-configured design presets for templates and common use cases.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from enum import Enum

from .tokens import get_scaled_tokens
from .themes import get_theme, ThemeName
from .typography import TypographyPreset, DEFAULT_PRESETS, get_preset
from .spacing import get_spacing_for_density, DENSITY_PRESETS
from .layout import Rect, Alignment, LayoutDirection
from .colors import Color, check_contrast
from .composition import Composition, CompositionType, CompositionBuilder


class VisualDensity(str, Enum):
    COMPACT = "compact"
    BALANCED = "balanced"
    COMFORTABLE = "comfortable"
    SPACIOUS = "spacious"


@dataclass(frozen=True)
class TemplatePreset:
    """Complete preset for a template type."""
    name: str
    composition: CompositionType
    typography: Dict[str, str]  # role -> preset name
    colors: Dict[str, str]      # element -> semantic color token
    spacing_density: VisualDensity = VisualDensity.BALANCED
    icon_size_factor: float = 1.0
    animation_intensity: float = 1.0  # 0.0 to 1.0
    background_style: str = "plain"
    custom_params: Dict[str, Any] = field(default_factory=dict)


# Template-specific presets
TEMPLATE_PRESETS: Dict[str, TemplatePreset] = {
    "title_card": TemplatePreset(
        name="title_card",
        composition=CompositionType.HERO,
        typography={
            "title": "hero_title",
            "subtitle": "section_heading",
        },
        colors={
            "title": "text_primary",
            "subtitle": "text_secondary",
            "background": "background",
            "accent": "accent",
        },
        spacing_density=VisualDensity.SPACIOUS,
        icon_size_factor=1.5,
        animation_intensity=0.8,
        background_style="gradient",
    ),

    "hook_question": TemplatePreset(
        name="hook_question",
        composition=CompositionType.CENTERED,
        typography={
            "question": "hero_title",
            "supporting": "supporting",
        },
        colors={
            "question": "text_primary",
            "supporting": "text_secondary",
            "icon": "accent",
            "background": "background",
        },
        spacing_density=VisualDensity.SPACIOUS,
        icon_size_factor=1.3,
        animation_intensity=1.0,
        background_style="gradient",
    ),

    "concept_intro": TemplatePreset(
        name="concept_intro",
        composition=CompositionType.SPLIT,
        typography={
            "term": "main_heading",
            "meaning": "body",
        },
        colors={
            "term": "text_primary",
            "meaning": "text_secondary",
            "icon": "primary",
            "background": "background",
        },
        spacing_density=VisualDensity.BALANCED,
        icon_size_factor=1.2,
        animation_intensity=0.9,
        custom_params={"left_ratio": 0.35},
    ),

    "definition": TemplatePreset(
        name="definition",
        composition=CompositionType.CENTERED,
        typography={
            "term": "main_heading",
            "definition": "body",
            "example": "supporting",
        },
        colors={
            "term": "primary",
            "definition": "text_primary",
            "example": "text_muted",
            "background": "background",
        },
        spacing_density=VisualDensity.COMFORTABLE,
        icon_size_factor=1.0,
        animation_intensity=0.7,
    ),

    "analogy": TemplatePreset(
        name="analogy",
        composition=CompositionType.SPLIT,
        typography={
            "label": "label",
            "relation": "supporting",
        },
        colors={
            "left_label": "text_primary",
            "right_label": "text_primary",
            "relation": "accent",
            "left_bg": "surface",
            "right_bg": "surface",
            "arrow": "accent",
            "background": "background",
        },
        spacing_density=VisualDensity.BALANCED,
        icon_size_factor=1.3,
        animation_intensity=0.8,
        custom_params={"left_ratio": 0.5},
    ),

    "step_by_step": TemplatePreset(
        name="step_by_step",
        composition=CompositionType.STACK,
        typography={
            "step_title": "label",
            "step_detail": "supporting",
            "step_number": "caption",
        },
        colors={
            "active_step": "primary",
            "completed_step": "success",
            "pending_step": "text_muted",
            "connector": "border",
            "background": "background",
        },
        spacing_density=VisualDensity.COMFORTABLE,
        icon_size_factor=1.0,
        animation_intensity=0.9,
        custom_params={
            "direction": "vertical",
            "item_heights": [0.20, 0.20, 0.20, 0.20],
        },
    ),

    "compare_two": TemplatePreset(
        name="compare_two",
        composition=CompositionType.SPLIT,
        typography={
            "header": "label",
            "row": "body",
        },
        colors={
            "left_header": "primary",
            "right_header": "secondary",
            "left_row": "text_primary",
            "right_row": "text_primary",
            "winner": "success",
            "divider": "border",
            "background": "background",
        },
        spacing_density=VisualDensity.BALANCED,
        icon_size_factor=1.0,
        animation_intensity=0.7,
        custom_params={"left_ratio": 0.5},
    ),

    "list_reveal": TemplatePreset(
        name="list_reveal",
        composition=CompositionType.STACK,
        typography={
            "title": "main_heading",
            "item": "body",
        },
        colors={
            "title": "text_primary",
            "active_item": "primary",
            "revealed_item": "text_primary",
            "pending_item": "text_muted",
            "bullet": "accent",
            "background": "background",
        },
        spacing_density=VisualDensity.COMFORTABLE,
        icon_size_factor=0.9,
        animation_intensity=0.8,
        custom_params={
            "direction": "vertical",
            "item_heights": [0.20, 0.20, 0.20, 0.20],
        },
    ),

    "callout_tip": TemplatePreset(
        name="callout_tip",
        composition=CompositionType.CENTERED,
        typography={
            "text": "body",
        },
        colors={
            "text": "text_primary",
            "icon": "accent",
            "background": "surface",
            "border": "accent",
        },
        spacing_density=VisualDensity.COMFORTABLE,
        icon_size_factor=1.2,
        animation_intensity=0.6,
        background_style="gradient",
    ),

    "quiz_question": TemplatePreset(
        name="quiz_question",
        composition=CompositionType.CENTERED,
        typography={
            "question": "main_heading",
            "option": "body",
            "explanation": "supporting",
        },
        colors={
            "question": "text_primary",
            "correct_option": "success",
            "incorrect_option": "danger",
            "neutral_option": "surface",
            "explanation": "text_secondary",
            "timer": "warning",
            "background": "background",
        },
        spacing_density=VisualDensity.BALANCED,
        icon_size_factor=0.8,
        animation_intensity=0.8,
    ),

    "recap": TemplatePreset(
        name="recap",
        composition=CompositionType.STACK,
        typography={
            "title": "section_heading",
            "point": "body",
        },
        colors={
            "title": "text_primary",
            "point": "text_primary",
            "checkmark": "success",
            "background": "background",
        },
        spacing_density=VisualDensity.COMFORTABLE,
        icon_size_factor=0.9,
        animation_intensity=0.7,
        custom_params={"direction": "vertical"},
    ),

    "outro_cta": TemplatePreset(
        name="outro_cta",
        composition=CompositionType.HERO,
        typography={
            "headline": "hero_title",
            "subline": "section_heading",
            "next_video": "label",
        },
        colors={
            "headline": "text_primary",
            "subline": "text_secondary",
            "next_video": "accent",
            "cta_button": "primary",
            "background": "background",
        },
        spacing_density=VisualDensity.SPACIOUS,
        icon_size_factor=1.0,
        animation_intensity=0.8,
        background_style="gradient",
    ),

    "equation_steps": TemplatePreset(
        name="equation_steps",
        composition=CompositionType.MATH_DERIVATION,
        typography={
            "step": "math",
            "note": "caption",
        },
        colors={
            "current_step": "primary",
            "completed_step": "text_primary",
            "highlight": "accent",
            "background": "background",
        },
        spacing_density=VisualDensity.COMFORTABLE,
        icon_size_factor=0.0,
        animation_intensity=0.9,
        custom_params={"steps": 5},
    ),

    "graph_plot": TemplatePreset(
        name="graph_plot",
        composition=CompositionType.DATA_VIZ,
        typography={
            "axis_label": "label",
            "function_label": "caption",
            "point_label": "caption",
        },
        colors={
            "axes": "border",
            "grid": "border_subtle",
            "functions": "primary",
            "points": "accent",
            "labels": "text_primary",
            "background": "background",
        },
        spacing_density=VisualDensity.BALANCED,
        icon_size_factor=0.0,
        animation_intensity=0.8,
    ),

    "flowchart": TemplatePreset(
        name="flowchart",
        composition=CompositionType.DIAGRAM,
        typography={
            "node": "label",
            "edge_label": "caption",
        },
        colors={
            "node_default": "surface",
            "node_active": "primary",
            "node_start": "success",
            "node_end": "danger",
            "edge": "border",
            "edge_active": "accent",
            "background": "background",
        },
        spacing_density=VisualDensity.BALANCED,
        icon_size_factor=0.0,
        animation_intensity=0.8,
    ),

    "code_walkthrough": TemplatePreset(
        name="code_walkthrough",
        composition=CompositionType.SPLIT,
        typography={
            "code": "code",
            "note": "caption",
            "filename": "label",
        },
        colors={
            "code_bg": "code_bg",
            "code_text": "code_text",
            "highlight_line": "highlight",
            "note": "text_secondary",
            "background": "background",
        },
        spacing_density=VisualDensity.COMPACT,
        icon_size_factor=0.0,
        animation_intensity=0.7,
        custom_params={"left_ratio": 0.65},
    ),

    "data_structure": TemplatePreset(
        name="data_structure",
        composition=CompositionType.DIAGRAM,
        typography={
            "value": "code",
            "kind": "label",
        },
        colors={
            "cell_default": "surface",
            "cell_active": "primary",
            "cell_head": "accent",
            "connector": "border",
            "kind_label": "text_secondary",
            "background": "background",
        },
        spacing_density=VisualDensity.BALANCED,
        icon_size_factor=0.0,
        animation_intensity=0.9,
    ),

    "algorithm_sort_search": TemplatePreset(
        name="algorithm_sort_search",
        composition=CompositionType.DATA_VIZ,
        typography={
            "value": "code",
            "pointer": "label",
        },
        colors={
            "bar_default": "surface",
            "bar_compared": "warning",
            "bar_sorted": "success",
            "bar_pivot": "primary",
            "pointer": "accent",
            "background": "background",
        },
        spacing_density=VisualDensity.BALANCED,
        icon_size_factor=0.0,
        animation_intensity=1.0,
    ),
}


@dataclass(frozen=True)
class ResolvedPreset:
    """Fully resolved preset for a specific resolution and theme."""
    template_name: str
    composition: CompositionType
    typography: Dict[str, TypographyPreset]
    colors: Dict[str, Color]
    spacing: Dict[str, int]
    icon_size_factor: float
    animation_intensity: float
    background_style: str
    custom_params: Dict[str, Any]
    canvas: Rect
    theme_name: str


def resolve_preset(template_name: str,
                   canvas: Rect,
                   theme_name: str = "midnight_technology",
                   density: VisualDensity = VisualDensity.BALANCED) -> ResolvedPreset:
    """Resolve a template preset for specific canvas and theme."""
    preset = TEMPLATE_PRESETS.get(template_name)
    if not preset:
        # Default fallback
        preset = TemplatePreset(
            name=template_name,
            composition=CompositionType.CENTERED,
            typography={"default": "body"},
            colors={"default": "text_primary"},
        )

    theme = get_theme(theme_name)
    spacing_scale = get_spacing_for_density(density.value, (canvas.width, canvas.height))

    # Resolve typography
    resolved_typography = {}
    for role, preset_name in preset.typography.items():
        resolved_typography[role] = get_preset(preset_name)

    # Resolve colors
    resolved_colors = {}
    for element, token in preset.colors.items():
        resolved_colors[element] = Color.from_hex(
            getattr(theme.colors, token, theme.colors.text_primary)
        )

    # Verify contrast for text colors
    bg_color = resolved_colors.get("background", Color.from_hex(theme.colors.background))
    for element, color in resolved_colors.items():
        if "text" in element or "label" in element or "code" in element:
            check = check_contrast(color, bg_color, "AA", "normal")
            if not check["passed"]:
                # Auto-correct to readable color
                from .colors import find_readable_text_color
                resolved_colors[element] = find_readable_text_color(bg_color)

    return ResolvedPreset(
        template_name=template_name,
        composition=preset.composition,
        typography=resolved_typography,
        colors=resolved_colors,
        spacing={
            "base": spacing_scale.base,
            "xs": spacing_scale.xs,
            "sm": spacing_scale.sm,
            "md": spacing_scale.md,
            "lg": spacing_scale.lg,
            "xl": spacing_scale.xl,
        },
        icon_size_factor=preset.icon_size_factor,
        animation_intensity=preset.animation_intensity,
        background_style=preset.background_style,
        custom_params=preset.custom_params,
        canvas=canvas,
        theme_name=theme_name,
    )


def build_composition_for_template(
    template_name: str,
    canvas: Rect,
    theme_name: str = "midnight_technology",
    density: VisualDensity = VisualDensity.BALANCED,
) -> "Composition":
    """Build a composition for a template."""
    resolved = resolve_preset(template_name, canvas, theme_name, density)
    builder = CompositionBuilder(canvas, density.value)

    params = dict(resolved.custom_params)

    if resolved.composition == CompositionType.STACK:
        direction = params.get("direction", "vertical")
        if isinstance(direction, str):
            params["direction"] = LayoutDirection(direction)

        params.setdefault("item_heights", [0.20, 0.20, 0.20, 0.20])

    return getattr(
        builder,
        f"build_{resolved.composition.value}",
    )(**params)
    

__all__ = [
    "VisualDensity", "TemplatePreset", "TEMPLATE_PRESETS",
    "ResolvedPreset", "resolve_preset", "build_composition_for_template",
]
