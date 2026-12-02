"""
VideoForge Spacing System

8-point spacing scale with responsive scaling and utility functions.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Tuple, Dict, Optional
from .tokens import SPACING, SpacingTokens, get_scaled_tokens


@dataclass(frozen=True)
class SpacingScale:
    """Complete spacing scale for a resolution."""
    base: int
    xs: int
    sm: int
    md: int
    lg: int
    xl: int
    xxl: int
    xxxl: int

    # Semantic aliases
    @property
    def gap_xs(self) -> int: return self.xs
    @property
    def gap_sm(self) -> int: return self.sm
    @property
    def gap_md(self) -> int: return self.md
    @property
    def gap_lg(self) -> int: return self.lg
    @property
    def gap_xl(self) -> int: return self.xl

    @property
    def padding_xs(self) -> int: return self.xs
    @property
    def padding_sm(self) -> int: return self.sm
    @property
    def padding_md(self) -> int: return self.md
    @property
    def padding_lg(self) -> int: return self.lg
    @property
    def padding_xl(self) -> int: return self.xl

    @property
    def margin_xs(self) -> int: return self.xs
    @property
    def margin_sm(self) -> int: return self.sm
    @property
    def margin_md(self) -> int: return self.md
    @property
    def margin_lg(self) -> int: return self.lg
    @property
    def margin_xl(self) -> int: return self.xl

    @property
    def radius_sm(self) -> int: return self.xs
    @property
    def radius_md(self) -> int: return self.sm
    @property
    def radius_lg(self) -> int: return self.md
    @property
    def radius_xl(self) -> int: return self.lg

    def get(self, name: str) -> int:
        """Get spacing value by name."""
        return getattr(self, name, self.base)


def get_spacing_scale(resolution: Tuple[int, int] = (1920, 1080)) -> SpacingScale:
    """Get spacing scale for resolution."""
    tokens = get_scaled_tokens(resolution)
    spacing = tokens["spacing"]
    return SpacingScale(
        base=spacing.base, xs=spacing.xs, sm=spacing.sm, md=spacing.md,
        lg=spacing.lg, xl=spacing.xl, xxl=spacing.xxl, xxxl=spacing.xxxl,
    )


# Preset spacing configurations for different visual densities
DENSITY_PRESETS = {
    "compact": {
        "multiplier": 0.75,
        "description": "Tight spacing for dense information",
    },
    "balanced": {
        "multiplier": 1.0,
        "description": "Default balanced spacing",
    },
    "comfortable": {
        "multiplier": 1.25,
        "description": "Relaxed spacing for readability",
    },
    "spacious": {
        "multiplier": 1.5,
        "description": "Generous spacing for premium feel",
    },
}


def get_spacing_for_density(density: str, resolution: Tuple[int, int] = (1920, 1080)) -> SpacingScale:
    """Get spacing scale adjusted for visual density."""
    preset = DENSITY_PRESETS.get(density, DENSITY_PRESETS["balanced"])
    scale = get_spacing_scale(resolution)
    mult = preset["multiplier"]
    return SpacingScale(
        base=round(scale.base * mult),
        xs=round(scale.xs * mult),
        sm=round(scale.sm * mult),
        md=round(scale.md * mult),
        lg=round(scale.lg * mult),
        xl=round(scale.xl * mult),
        xxl=round(scale.xxl * mult),
        xxxl=round(scale.xxxl * mult),
    )


# Component-specific spacing presets
COMPONENT_SPACING = {
    "card": {
        "padding": "md",
        "gap": "sm",
        "radius": "md",
        "shadow": "card",
    },
    "button": {
        "padding_x": "lg",
        "padding_y": "sm",
        "gap": "sm",
        "radius": "md",
    },
    "input": {
        "padding_x": "md",
        "padding_y": "sm",
        "gap": "xs",
        "radius": "md",
    },
    "badge": {
        "padding_x": "sm",
        "padding_y": "xs",
        "gap": "xs",
        "radius": "full",
    },
    "modal": {
        "padding": "xl",
        "gap": "lg",
        "radius": "lg",
        "shadow": "modal",
    },
    "tooltip": {
        "padding_x": "sm",
        "padding_y": "xs",
        "gap": "xs",
        "radius": "sm",
        "shadow": "tooltip",
    },
    "dropdown": {
        "padding": "sm",
        "gap": "xs",
        "radius": "md",
        "shadow": "dropdown",
    },
    "table": {
        "cell_padding_x": "md",
        "cell_padding_y": "sm",
        "row_gap": "xs",
        "header_gap": "sm",
    },
    "list": {
        "item_gap": "sm",
        "item_padding": "md",
    },
    "grid": {
        "gap": "md",
        "column_gap": "md",
        "row_gap": "md",
    },
    "hero": {
        "title_gap": "lg",
        "subtitle_gap": "md",
        "visual_gap": "xl",
    },
    "section": {
        "heading_gap": "lg",
        "content_gap": "xl",
        "item_gap": "md",
    },
}


def get_component_spacing(component: str, density: str = "balanced",
                          resolution: Tuple[int, int] = (1920, 1080)) -> Dict[str, int]:
    """Get resolved spacing values for a component."""
    spacing_scale = get_spacing_for_density(density, resolution)
    template = COMPONENT_SPACING.get(component, {})
    resolved = {}
    for key, spacing_name in template.items():
        if hasattr(spacing_scale, spacing_name):
            resolved[key] = getattr(spacing_scale, spacing_name)
        else:
            resolved[key] = spacing_scale.get(spacing_name)
    return resolved


# Layout spacing helpers
def calculate_grid_dimensions(container_width: int, container_height: int,
                              columns: int, rows: int,
                              gap: int, margin: int = 0) -> Tuple[int, int]:
    """Calculate cell dimensions for a grid."""
    available_w = container_width - 2 * margin - (columns - 1) * gap
    available_h = container_height - 2 * margin - (rows - 1) * gap
    cell_w = max(1, available_w // columns)
    cell_h = max(1, available_h // rows)
    return cell_w, cell_h


def distribute_space(total: int, items: int, min_item: int = 0,
                     max_item: Optional[int] = None) -> list[int]:
    """Distribute space among items evenly."""
    if items <= 0:
        return []
    if items == 1:
        return [total]

    base = total // items
    remainder = total % items

    sizes = [base + (1 if i < remainder else 0) for i in range(items)]

    # Apply constraints
    if min_item > 0:
        sizes = [max(min_item, s) for s in sizes]
    if max_item is not None:
        sizes = [min(max_item, s) for s in sizes]

    # Redistribute if constraints changed total
    current_total = sum(sizes)
    if current_total != total:
        diff = total - current_total
        for i in range(abs(diff)):
            idx = i % items
            if diff > 0:
                if max_item is None or sizes[idx] < max_item:
                    sizes[idx] += 1
            else:
                if sizes[idx] > min_item:
                    sizes[idx] -= 1

    return sizes


__all__ = [
    "SpacingScale", "get_spacing_scale", "get_spacing_for_density",
    "DENSITY_PRESETS", "COMPONENT_SPACING", "get_component_spacing",
    "calculate_grid_dimensions", "distribute_space",
]