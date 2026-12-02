"""
VideoForge Composition System

High-level composition primitives for building scenes.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple, Any, Callable
from enum import Enum
from .layout import Rect, Alignment, LayoutDirection, LayoutEngine, SafeAreaCalculator
from .tokens import get_scaled_tokens
from .spacing import get_spacing_scale, calculate_grid_dimensions


class CompositionType(str, Enum):
    """Types of composition layouts."""
    HERO = "hero"
    SPLIT = "split"
    CENTERED = "centered"
    DIAGRAM = "diagram"
    TIMELINE = "timeline"
    MATH_DERIVATION = "math_derivation"
    FULLSCREEN_VISUAL = "fullscreen_visual"
    DATA_VIZ = "data_viz"
    QA = "qa"
    GRID = "grid"
    STACK = "stack"
    OVERLAY = "overlay"
    SIDEBAR = "sidebar"
    HERO_WITH_SIDEBAR = "hero_with_sidebar"


@dataclass
class CompositionSlot:
    """A named slot in a composition."""
    name: str
    rect: Rect
    alignment: Alignment = Alignment.CENTER
    constraints: Dict[str, Any] = field(default_factory=dict)
    # Content placed in this slot
    content: Any = None


@dataclass
class Composition:
    """A complete composition with named slots."""
    type: CompositionType
    canvas: Rect
    slots: List[CompositionSlot] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def get_slot(self, name: str) -> Optional[CompositionSlot]:
        """Get slot by name."""
        for slot in self.slots:
            if slot.name == name:
                return slot
        return None

    def get_slot_rect(self, name: str) -> Optional[Rect]:
        """Get slot rectangle by name."""
        slot = self.get_slot(name)
        return slot.rect if slot else None


class CompositionBuilder:
    """Builds compositions for different scene types."""

    def __init__(self, canvas: Rect, density: str = "balanced"):
        self.canvas = canvas
        self.density = density
        self.spacing = get_spacing_scale((canvas.width, canvas.height))
        self.safe_area = SafeAreaCalculator()
        self.layout = LayoutEngine(canvas, self.spacing)

    def _safe_rect(self, safe_type: str = "text") -> Rect:
        return self.safe_area.get_safe_rect(self.canvas, safe_type)

    def build_hero(self, title_height: float = 0.12,
                   subtitle_height: float = 0.08,
                   visual_height: float = 0.55,
                   gaps: int = 2) -> Composition:
        """Hero composition with title, subtitle, and main visual."""
        safe = self._safe_rect("title")
        gap = self.spacing.lg * gaps

        title_h = round(safe.height * title_height)
        subtitle_h = round(safe.height * subtitle_height)
        visual_h = round(safe.height * visual_height)

        # Adjust to fit
        total_h = title_h + subtitle_h + visual_h + gap * 2
        if total_h > safe.height:
            scale = safe.height / total_h
            title_h = round(title_h * scale)
            subtitle_h = round(subtitle_h * scale)
            visual_h = round(visual_h * scale)
            total_h = title_h + subtitle_h + visual_h + gap * 2

        start_y = safe.y + (safe.height - total_h) // 2

        slots = [
            CompositionSlot("title",
                Rect(safe.x, start_y, safe.width, title_h),
                Alignment.TOP_CENTER),
            CompositionSlot("subtitle",
                Rect(safe.x, start_y + title_h + gap, safe.width, subtitle_h),
                Alignment.TOP_CENTER),
            CompositionSlot("visual",
                Rect(safe.x, start_y + title_h + gap + subtitle_h + gap, safe.width, visual_h),
                Alignment.CENTER),
        ]

        return Composition(CompositionType.HERO, self.canvas, slots)

    def build_split(self, left_ratio: float = 0.5,
                    gap_factor: float = 0.04,
                    vertical: bool = False) -> Composition:
        """Split composition (horizontal or vertical)."""
        safe = self._safe_rect("text")
        gap = round(safe.width * gap_factor) if not vertical else round(safe.height * gap_factor)

        if not vertical:
            left_w = round(safe.width * left_ratio) - gap // 2
            right_w = safe.width - left_w - gap
            slots = [
                CompositionSlot("left", Rect(safe.x, safe.y, left_w, safe.height), Alignment.CENTER),
                CompositionSlot("right", Rect(safe.x + left_w + gap, safe.y, right_w, safe.height), Alignment.CENTER),
            ]
        else:
            top_h = round(safe.height * left_ratio) - gap // 2
            bottom_h = safe.height - top_h - gap
            slots = [
                CompositionSlot("top", Rect(safe.x, safe.y, safe.width, top_h), Alignment.CENTER),
                CompositionSlot("bottom", Rect(safe.x, safe.y + top_h + gap, safe.width, bottom_h), Alignment.CENTER),
            ]

        return Composition(CompositionType.SPLIT, self.canvas, slots)

    def build_centered(self, visual_height: float = 0.4,
                       text_height: float = 0.25,
                       gap_factor: float = 0.05) -> Composition:
        """Centered composition with visual above text."""
        safe = self._safe_rect("text")
        gap = round(safe.height * gap_factor)

        visual_h = round(safe.height * visual_height)
        text_h = round(safe.height * text_height)

        total_h = visual_h + gap + text_h
        start_y = safe.y + (safe.height - total_h) // 2

        slots = [
            CompositionSlot("visual", Rect(safe.x, start_y, safe.width, visual_h), Alignment.CENTER),
            CompositionSlot("text", Rect(safe.x, start_y + visual_h + gap, safe.width, text_h), Alignment.CENTER),
        ]

        return Composition(CompositionType.CENTERED, self.canvas, slots)

    def build_diagram(self, diagram_height: float = 0.7,
                      legend_height: float = 0.15,
                      gap_factor: float = 0.03) -> Composition:
        """Diagram with legend."""
        safe = self._safe_rect("action")
        gap = round(safe.height * gap_factor)

        diagram_h = round(safe.height * diagram_height)
        legend_h = round(safe.height * legend_height)

        slots = [
            CompositionSlot("diagram", Rect(safe.x, safe.y, safe.width, diagram_h), Alignment.CENTER),
            CompositionSlot("legend", Rect(safe.x, safe.y + diagram_h + gap, safe.width, legend_h), Alignment.CENTER),
        ]

        return Composition(CompositionType.DIAGRAM, self.canvas, slots)

    def build_timeline(self, timeline_height: float = 0.18,
                       labels_height: float = 0.12,
                       gap_factor: float = 0.02,
                       position: str = "center") -> Composition:
        """Horizontal timeline."""
        safe = self._safe_rect("action")
        gap = round(safe.height * gap_factor)

        timeline_h = round(safe.height * timeline_height)
        labels_h = round(safe.height * labels_height)

        total_h = timeline_h + gap + labels_h
        if position == "center":
            start_y = safe.y + (safe.height - total_h) // 2
        elif position == "bottom":
            start_y = safe.bottom - total_h
        else:
            start_y = safe.y

        slots = [
            CompositionSlot("timeline", Rect(safe.x, start_y, safe.width, timeline_h), Alignment.CENTER),
            CompositionSlot("labels", Rect(safe.x, start_y + timeline_h + gap, safe.width, labels_h), Alignment.CENTER),
        ]

        return Composition(CompositionType.TIMELINE, self.canvas, slots)

    def build_math_derivation(self, steps: int = 5,
                              step_height: float = 0.14,
                              gap_factor: float = 0.02) -> Composition:
        """Multi-step mathematical derivation."""
        safe = self._safe_rect("text")
        gap = round(safe.height * gap_factor)
        step_h = round(safe.height * step_height)

        total_h = steps * step_h + (steps - 1) * gap
        start_y = safe.y + (safe.height - total_h) // 2

        slots = []
        for i in range(steps):
            y = start_y + i * (step_h + gap)
            slots.append(CompositionSlot(
                f"step_{i+1}", Rect(safe.x, y, safe.width, step_h), Alignment.CENTER
            ))

        return Composition(CompositionType.MATH_DERIVATION, self.canvas, slots)

    def build_fullscreen_visual(self, overlay_height: float = 0.12,
                                 position: str = "bottom") -> Composition:
        """Full-screen visual with optional overlay."""
        safe = self._safe_rect("action")
        overlay_h = round(safe.height * overlay_height)

        if position == "bottom":
            visual_rect = Rect(safe.x, safe.y, safe.width, safe.height - overlay_h)
            overlay_rect = Rect(safe.x, safe.bottom - overlay_h, safe.width, overlay_h)
        elif position == "top":
            visual_rect = Rect(safe.x, safe.y + overlay_h, safe.width, safe.height - overlay_h)
            overlay_rect = Rect(safe.x, safe.y, safe.width, overlay_h)
        else:
            visual_rect = safe
            overlay_rect = Rect(safe.x, safe.y + (safe.height - overlay_h) // 2, safe.width, overlay_h)

        slots = [
            CompositionSlot("visual", visual_rect, Alignment.CENTER),
            CompositionSlot("overlay", overlay_rect, Alignment.CENTER),
        ]

        return Composition(CompositionType.FULLSCREEN_VISUAL, self.canvas, slots)

    def build_data_viz(self, chart_height: float = 0.65,
                       labels_height: float = 0.12,
                       axis_width: float = 0.07,
                       gap_factor: float = 0.03) -> Composition:
        """Data visualization with axes."""
        safe = self._safe_rect("action")
        gap = round(safe.height * gap_factor)
        axis_w = round(safe.width * axis_width)
        chart_h = round(safe.height * chart_height)
        labels_h = round(safe.height * labels_height)

        slots = [
            CompositionSlot("y_axis", Rect(safe.x, safe.y, axis_w, chart_h), Alignment.CENTER),
            CompositionSlot("chart", Rect(safe.x + axis_w + gap, safe.y, safe.width - axis_w - gap, chart_h), Alignment.CENTER),
            CompositionSlot("x_labels", Rect(safe.x + axis_w + gap, safe.y + chart_h + gap, safe.width - axis_w - gap, labels_h), Alignment.CENTER),
        ]

        return Composition(CompositionType.DATA_VIZ, self.canvas, slots)

    def build_qa(self, question_height: float = 0.22,
                 answer_height: float = 0.35,
                 gap_factor: float = 0.05) -> Composition:
        """Question and answer."""
        safe = self._safe_rect("text")
        gap = round(safe.height * gap_factor)

        q_h = round(safe.height * question_height)
        a_h = round(safe.height * answer_height)

        total_h = q_h + gap + a_h
        start_y = safe.y + (safe.height - total_h) // 2

        slots = [
            CompositionSlot("question", Rect(safe.x, start_y, safe.width, q_h), Alignment.CENTER),
            CompositionSlot("answer", Rect(safe.x, start_y + q_h + gap, safe.width, a_h), Alignment.CENTER),
        ]

        return Composition(CompositionType.QA, self.canvas, slots)

    def build_grid(self, columns: int, rows: int,
                   gap_factor: float = 0.03,
                   margin_factor: float = 0.05) -> Composition:
        """Grid composition."""
        safe = self._safe_rect("text")
        gap = round(safe.width * gap_factor)
        margin = round(safe.width * margin_factor)

        cell_w, cell_h = calculate_grid_dimensions(safe.width, safe.height, columns, rows, gap, margin)

        slots = []
        for row in range(rows):
            for col in range(columns):
                x = safe.x + margin + col * (cell_w + gap)
                y = safe.y + margin + row * (cell_h + gap)
                slots.append(CompositionSlot(
                    f"cell_{row}_{col}", Rect(x, y, cell_w, cell_h), Alignment.CENTER
                ))

        return Composition(CompositionType.GRID, self.canvas, slots)

    def build_stack(self, direction: LayoutDirection,
                    item_heights: List[float],
                    gap_factor: float = 0.03) -> Composition:
        """Stack items vertically or horizontally."""
        safe = self._safe_rect("text")
        gap = round(safe.height * gap_factor) if direction == LayoutDirection.VERTICAL else round(safe.width * gap_factor)

        if direction == LayoutDirection.VERTICAL:
            total_h = sum(round(safe.height * h) for h in item_heights) + gap * (len(item_heights) - 1)
            start_y = safe.y + (safe.height - total_h) // 2
            slots = []
            current_y = start_y
            for i, h_factor in enumerate(item_heights):
                h = round(safe.height * h_factor)
                slots.append(CompositionSlot(f"item_{i}", Rect(safe.x, current_y, safe.width, h), Alignment.CENTER))
                current_y += h + gap
        else:
            total_w = sum(round(safe.width * w) for w in item_heights) + gap * (len(item_heights) - 1)
            start_x = safe.x + (safe.width - total_w) // 2
            slots = []
            current_x = start_x
            for i, w_factor in enumerate(item_heights):
                w = round(safe.width * w_factor)
                slots.append(CompositionSlot(f"item_{i}", Rect(current_x, safe.y, w, safe.height), Alignment.CENTER))
                current_x += w + gap

        return Composition(CompositionType.STACK, self.canvas, slots)

    def build_overlay(self, base_type: CompositionType,
                      overlay_rect: Rect,
                      overlay_alignment: Alignment = Alignment.CENTER) -> Composition:
        """Base composition with overlay."""
        base = getattr(self, f"build_{base_type.value}")()
        base.slots.append(CompositionSlot("overlay", overlay_rect, overlay_alignment))
        base.type = CompositionType.OVERLAY
        return base

    def build_sidebar(self, sidebar_width: float = 0.3,
                      gap_factor: float = 0.03) -> Composition:
        """Main content with sidebar."""
        safe = self._safe_rect("text")
        gap = round(safe.width * gap_factor)
        sidebar_w = round(safe.width * sidebar_width)
        main_w = safe.width - sidebar_w - gap

        slots = [
            CompositionSlot("main", Rect(safe.x, safe.y, main_w, safe.height), Alignment.CENTER),
            CompositionSlot("sidebar", Rect(safe.x + main_w + gap, safe.y, sidebar_w, safe.height), Alignment.CENTER),
        ]

        return Composition(CompositionType.SIDEBAR, self.canvas, slots)

    def build_hero_with_sidebar(self, title_height: float = 0.1,
                                sidebar_width: float = 0.25,
                                gap_factor: float = 0.03) -> Composition:
        """Hero with sidebar."""
        safe = self._safe_rect("title")
        gap = round(safe.width * gap_factor)
        sidebar_w = round(safe.width * sidebar_width)
        main_w = safe.width - sidebar_w - gap
        title_h = round(safe.height * title_height)

        # Title spans full width
        # Main content and sidebar below
        content_y = safe.y + title_h + gap
        content_h = safe.height - title_h - gap

        slots = [
            CompositionSlot("title", Rect(safe.x, safe.y, safe.width, title_h), Alignment.TOP_CENTER),
            CompositionSlot("main", Rect(safe.x, content_y, main_w, content_h), Alignment.CENTER),
            CompositionSlot("sidebar", Rect(safe.x + main_w + gap, content_y, sidebar_w, content_h), Alignment.CENTER),
        ]

        return Composition(CompositionType.HERO_WITH_SIDEBAR, self.canvas, slots)


# Quick composition factory
def create_composition(canvas: Rect, comp_type: CompositionType,
                       density: str = "balanced", **kwargs) -> Composition:
    """Create a composition by type."""
    builder = CompositionBuilder(canvas, density)
    method_name = f"build_{comp_type.value}"
    method = getattr(builder, method_name, None)
    if not method:
        raise ValueError(f"Unknown composition type: {comp_type}")
    return method(**kwargs)


__all__ = [
    "CompositionType", "CompositionSlot", "Composition",
    "CompositionBuilder", "create_composition",
]
