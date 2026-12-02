"""
VideoForge Layout System

Grid-based layout engine with safe areas, collision detection, and composition primitives.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Tuple, Optional, Dict, Any
from enum import Enum
import math

from .tokens import SPACING, SAFE_AREA, SafeAreaTokens, SpacingTokens, get_scaled_tokens


class Alignment(str, Enum):
    TOP_LEFT = "top_left"
    TOP_CENTER = "top_center"
    TOP_RIGHT = "top_right"
    MIDDLE_LEFT = "middle_left"
    CENTER = "center"
    MIDDLE_RIGHT = "middle_right"
    BOTTOM_LEFT = "bottom_left"
    BOTTOM_CENTER = "bottom_center"
    BOTTOM_RIGHT = "bottom_right"


class LayoutDirection(str, Enum):
    HORIZONTAL = "horizontal"
    VERTICAL = "vertical"


@dataclass(frozen=True)
class Rect:
    """Rectangle with integer coordinates."""
    x: int
    y: int
    width: int
    height: int

    @property
    def left(self) -> int: return self.x
    @property
    def right(self) -> int: return self.x + self.width
    @property
    def top(self) -> int: return self.y
    @property
    def bottom(self) -> int: return self.y + self.height
    @property
    def center_x(self) -> int: return self.x + self.width // 2
    @property
    def center_y(self) -> int: return self.y + self.height // 2
    @property
    def center(self) -> Tuple[int, int]: return (self.center_x, self.center_y)

    def contains(self, other: 'Rect') -> bool:
        return (self.x <= other.x and self.y <= other.y and
                self.right >= other.right and self.bottom >= other.bottom)

    def intersects(self, other: 'Rect') -> bool:
        return not (self.right <= other.x or other.right <= self.x or
                    self.bottom <= other.y or other.bottom <= self.y)

    def intersection(self, other: 'Rect') -> Optional['Rect']:
        if not self.intersects(other):
            return None
        x = max(self.x, other.x)
        y = max(self.y, other.y)
        w = min(self.right, other.right) - x
        h = min(self.bottom, other.bottom) - y
        return Rect(x, y, w, h)

    def union(self, other: 'Rect') -> 'Rect':
        x = min(self.x, other.x)
        y = min(self.y, other.y)
        right = max(self.right, other.right)
        bottom = max(self.bottom, other.bottom)
        return Rect(x, y, right - x, bottom - y)

    def inset(self, padding: int) -> 'Rect':
        return Rect(self.x + padding, self.y + padding,
                    max(0, self.width - 2 * padding),
                    max(0, self.height - 2 * padding))

    def scale(self, factor: float) -> 'Rect':
        return Rect(
            round(self.x * factor), round(self.y * factor),
            round(self.width * factor), round(self.height * factor)
        )

    def translate(self, dx: int, dy: int) -> 'Rect':
        return Rect(self.x + dx, self.y + dy, self.width, self.height)


@dataclass
class LayoutConstraints:
    """Constraints for layout positioning."""
    min_width: int = 0
    min_height: int = 0
    max_width: Optional[int] = None
    max_height: Optional[int] = None
    aspect_ratio: Optional[float] = None  # width / height
    margin: int = 0


@dataclass
class GridSpec:
    """Grid specification for layout."""
    columns: int = 12
    rows: int = 8
    gap: int = 16  # Gap between cells
    margin: int = 0  # Outer margin

    def cell_size(self, container: Rect) -> Tuple[int, int]:
        """Calculate cell width and height."""
        available_w = container.width - 2 * self.margin - (self.columns - 1) * self.gap
        available_h = container.height - 2 * self.margin - (self.rows - 1) * self.gap
        cell_w = max(1, available_w // self.columns)
        cell_h = max(1, available_h // self.rows)
        return cell_w, cell_h

    def cell_rect(self, container: Rect, col: int, row: int,
                  col_span: int = 1, row_span: int = 1) -> Rect:
        """Get rectangle for grid cell(s)."""
        cell_w, cell_h = self.cell_size(container)
        x = container.x + self.margin + col * (cell_w + self.gap)
        y = container.y + self.margin + row * (cell_h + self.gap)
        w = cell_w * col_span + self.gap * (col_span - 1)
        h = cell_h * row_span + self.gap * (row_span - 1)
        return Rect(x, y, w, h)


class SafeAreaCalculator:
    """Calculates safe areas for different resolutions."""

    def __init__(self, tokens: SafeAreaTokens = SAFE_AREA):
        self.tokens = tokens

    def get_safe_rect(self, canvas: Rect, safe_type: str = "title") -> Rect:
        """Get safe area rectangle."""
        if safe_type == "title":
            margin_x = round(canvas.width * self.tokens.title_margin_x)
            margin_y = round(canvas.height * self.tokens.title_margin_y)
        elif safe_type == "action":
            margin_x = round(canvas.width * self.tokens.action_margin_x)
            margin_y = round(canvas.height * self.tokens.action_margin_y)
        elif safe_type == "text":
            margin_x = round(canvas.width * self.tokens.text_margin)
            margin_y = round(canvas.height * self.tokens.text_margin)
        else:
            margin_x = margin_y = 0
        return Rect(
            canvas.x + margin_x, canvas.y + margin_y,
            canvas.width - 2 * margin_x, canvas.height - 2 * margin_y
        )

    def validate_rect(self, rect: Rect, canvas: Rect, safe_type: str = "text") -> bool:
        """Check if rect is within safe area."""
        safe = self.get_safe_rect(canvas, safe_type)
        return safe.contains(rect)


class LayoutEngine:
    """Main layout engine for composing scenes."""

    def __init__(self, canvas: Rect, spacing: SpacingTokens = SPACING):
        self.canvas = canvas
        self.spacing = spacing
        self.safe_area = SafeAreaCalculator()
        self.grid = GridSpec()
        self._placed: List[Rect] = []

    def place(self, rect: Rect, alignment: Alignment = Alignment.CENTER,
              container: Optional[Rect] = None, safe_type: str = "text") -> Rect:
        """Place a rectangle within a container with alignment."""
        container = container or self.canvas
        safe = self.safe_area.get_safe_rect(container, safe_type)

        # Clamp rect to safe area
        if rect.width > safe.width:
            rect = Rect(rect.x, rect.y, safe.width, rect.height)
        if rect.height > safe.height:
            rect = Rect(rect.x, rect.y, rect.width, safe.height)

        # Calculate position based on alignment
        if alignment == Alignment.TOP_LEFT:
            x, y = safe.x, safe.y
        elif alignment == Alignment.TOP_CENTER:
            x, y = safe.x + (safe.width - rect.width) // 2, safe.y
        elif alignment == Alignment.TOP_RIGHT:
            x, y = safe.right - rect.width, safe.y
        elif alignment == Alignment.MIDDLE_LEFT:
            x, y = safe.x, safe.y + (safe.height - rect.height) // 2
        elif alignment == Alignment.CENTER:
            x, y = safe.x + (safe.width - rect.width) // 2, safe.y + (safe.height - rect.height) // 2
        elif alignment == Alignment.MIDDLE_RIGHT:
            x, y = safe.right - rect.width, safe.y + (safe.height - rect.height) // 2
        elif alignment == Alignment.BOTTOM_LEFT:
            x, y = safe.x, safe.bottom - rect.height
        elif alignment == Alignment.BOTTOM_CENTER:
            x, y = safe.x + (safe.width - rect.width) // 2, safe.bottom - rect.height
        elif alignment == Alignment.BOTTOM_RIGHT:
            x, y = safe.right - rect.width, safe.bottom - rect.height

        placed = Rect(x, y, rect.width, rect.height)
        self._placed.append(placed)
        return placed

    def stack(self, rects: List[Rect], direction: LayoutDirection = LayoutDirection.VERTICAL,
              gap: Optional[int] = None, alignment: Alignment = Alignment.CENTER,
              container: Optional[Rect] = None) -> List[Rect]:
        """Stack rectangles in a direction with gap."""
        gap = gap or self.spacing.md
        container = container or self.canvas
        safe = self.safe_area.get_safe_rect(container, "text")

        if not rects:
            return []

        # Calculate total size
        if direction == LayoutDirection.VERTICAL:
            total_height = sum(r.height for r in rects) + gap * (len(rects) - 1)
            max_width = max(r.width for r in rects)
            # Start position
            start_y = safe.y + (safe.height - total_height) // 2
            current_y = start_y
            placed = []
            for rect in rects:
                if alignment == Alignment.CENTER or alignment in (Alignment.TOP_CENTER, Alignment.BOTTOM_CENTER, Alignment.MIDDLE_LEFT, Alignment.MIDDLE_RIGHT):
                    x = safe.x + (safe.width - rect.width) // 2
                elif alignment in (Alignment.TOP_LEFT, Alignment.MIDDLE_LEFT, Alignment.BOTTOM_LEFT):
                    x = safe.x
                else:
                    x = safe.right - rect.width
                placed_rect = Rect(x, current_y, rect.width, rect.height)
                placed.append(placed_rect)
                self._placed.append(placed_rect)
                current_y += rect.height + gap
            return placed
        else:
            total_width = sum(r.width for r in rects) + gap * (len(rects) - 1)
            max_height = max(r.height for r in rects)
            start_x = safe.x + (safe.width - total_width) // 2
            current_x = start_x
            placed = []
            for rect in rects:
                if alignment in (Alignment.CENTER, Alignment.TOP_CENTER, Alignment.BOTTOM_CENTER, Alignment.MIDDLE_LEFT, Alignment.MIDDLE_RIGHT):
                    y = safe.y + (safe.height - rect.height) // 2
                elif alignment in (Alignment.TOP_LEFT, Alignment.TOP_CENTER, Alignment.TOP_RIGHT):
                    y = safe.y
                else:
                    y = safe.bottom - rect.height
                placed_rect = Rect(current_x, y, rect.width, rect.height)
                placed.append(placed_rect)
                self._placed.append(placed_rect)
                current_x += rect.width + gap
            return placed

    def grid_place(self, rects: List[Rect], cols: int, rows: int,
                   gap: Optional[int] = None, container: Optional[Rect] = None) -> List[Rect]:
        """Place rectangles in a grid."""
        gap = gap or self.spacing.md
        container = container or self.canvas
        safe = self.safe_area.get_safe_rect(container, "text")

        cell_w = (safe.width - gap * (cols - 1)) // cols
        cell_h = (safe.height - gap * (rows - 1)) // rows

        placed = []
        for i, rect in enumerate(rects):
            if i >= cols * rows:
                break
            col = i % cols
            row = i // cols
            x = safe.x + col * (cell_w + gap)
            y = safe.y + row * (cell_h + gap)
            # Center rect in cell
            cx = x + (cell_w - rect.width) // 2
            cy = y + (cell_h - rect.height) // 2
            placed_rect = Rect(cx, cy, rect.width, rect.height)
            placed.append(placed_rect)
            self._placed.append(placed_rect)
        return placed

    def check_collisions(self, rect: Rect, ignore: Optional[List[Rect]] = None) -> List[Rect]:
        """Check for collisions with already placed rectangles."""
        ignore = ignore or []
        collisions = []
        for placed in self._placed:
            if placed in ignore:
                continue
            if rect.intersects(placed):
                collisions.append(placed)
        return collisions

    def resolve_collisions(self, rect: Rect, direction: LayoutDirection = LayoutDirection.VERTICAL,
                           step: Optional[int] = None) -> Rect:
        """Resolve collisions by moving rect."""
        step = step or self.spacing.sm
        collisions = self.check_collisions(rect)
        if not collisions:
            return rect

        # Try moving in direction until no collision
        max_attempts = 100
        for _ in range(max_attempts):
            collisions = self.check_collisions(rect)
            if not collisions:
                break
            if direction == LayoutDirection.VERTICAL:
                rect = rect.translate(0, step)
            else:
                rect = rect.translate(step, 0)
        return rect


# ============================================================
# COMPOSITION PRIMITIVES
# ============================================================

@dataclass
class CompositionPrimitive:
    """Base class for composition primitives."""
    name: str
    canvas: Rect
    layout: LayoutEngine

    def build(self, **kwargs) -> Dict[str, Rect]:
        """Build the composition and return named rects."""
        raise NotImplementedError


class HeroComposition(CompositionPrimitive):
    """Full-screen hero with title, subtitle, and visual."""

    def build(self, title_height_factor: float = 0.15,
              visual_height_factor: float = 0.6,
              gap_factor: float = 0.05) -> Dict[str, Rect]:
        safe = self.layout.safe_area.get_safe_rect(self.canvas, "title")
        title_h = round(safe.height * title_height_factor)
        visual_h = round(safe.height * visual_height_factor)
        gap = round(safe.height * gap_factor)
        subtitle_h = safe.height - title_h - visual_h - gap * 2

        title_rect = Rect(safe.x, safe.y, safe.width, title_h)
        subtitle_rect = Rect(safe.x, safe.y + title_h + gap, safe.width, subtitle_h)
        visual_rect = Rect(safe.x, safe.y + title_h + gap + subtitle_h + gap, safe.width, visual_h)

        return {
            "title": self.layout.place(title_rect, Alignment.TOP_CENTER, safe_type="title"),
            "subtitle": self.layout.place(subtitle_rect, Alignment.TOP_CENTER, safe_type="title"),
            "visual": self.layout.place(visual_rect, Alignment.CENTER, safe_type="action"),
        }


class SplitComposition(CompositionPrimitive):
    """Left/right split composition."""

    def build(self, left_ratio: float = 0.5, gap_factor: float = 0.03,
              alignment: Alignment = Alignment.CENTER) -> Dict[str, Rect]:
        safe = self.layout.safe_area.get_safe_rect(self.canvas, "text")
        gap = round(safe.width * gap_factor)
        left_w = round(safe.width * left_ratio) - gap // 2
        right_w = safe.width - left_w - gap

        left_rect = Rect(safe.x, safe.y, left_w, safe.height)
        right_rect = Rect(safe.x + left_w + gap, safe.y, right_w, safe.height)

        return {
            "left": self.layout.place(left_rect, alignment, safe_type="text"),
            "right": self.layout.place(right_rect, alignment, safe_type="text"),
            "gap": Rect(safe.x + left_w, safe.y, gap, safe.height),
        }


class CenteredComposition(CompositionPrimitive):
    """Centered content with optional icon/visual above text."""

    def build(self, visual_height_factor: float = 0.4,
              text_height_factor: float = 0.3,
              gap_factor: float = 0.05) -> Dict[str, Rect]:
        safe = self.layout.safe_area.get_safe_rect(self.canvas, "text")
        visual_h = round(safe.height * visual_height_factor)
        text_h = round(safe.height * text_height_factor)
        gap = round(safe.height * gap_factor)

        total_h = visual_h + gap + text_h
        start_y = safe.y + (safe.height - total_h) // 2

        visual_rect = Rect(safe.x, start_y, safe.width, visual_h)
        text_rect = Rect(safe.x, start_y + visual_h + gap, safe.width, text_h)

        return {
            "visual": self.layout.place(visual_rect, Alignment.CENTER, safe_type="action"),
            "text": self.layout.place(text_rect, Alignment.CENTER, safe_type="text"),
        }


class DiagramComposition(CompositionPrimitive):
    """Diagram with labeled areas."""

    def build(self, diagram_height_factor: float = 0.7,
              legend_height_factor: float = 0.15,
              gap_factor: float = 0.03) -> Dict[str, Rect]:
        safe = self.layout.safe_area.get_safe_rect(self.canvas, "action")
        gap = round(safe.height * gap_factor)
        diagram_h = round(safe.height * diagram_height_factor)
        legend_h = round(safe.height * legend_height_factor)

        diagram_rect = Rect(safe.x, safe.y, safe.width, diagram_h)
        legend_rect = Rect(safe.x, safe.y + diagram_h + gap, safe.width, legend_h)

        return {
            "diagram": self.layout.place(diagram_rect, Alignment.CENTER, safe_type="action"),
            "legend": self.layout.place(legend_rect, Alignment.CENTER, safe_type="text"),
        }


class TimelineComposition(CompositionPrimitive):
    """Horizontal timeline with events."""

    def build(self, timeline_height_factor: float = 0.2,
              labels_height_factor: float = 0.15,
              gap_factor: float = 0.03,
              position: str = "center") -> Dict[str, Rect]:
        safe = self.layout.safe_area.get_safe_rect(self.canvas, "action")
        gap = round(safe.height * gap_factor)
        timeline_h = round(safe.height * timeline_height_factor)
        labels_h = round(safe.height * labels_height_factor)

        if position == "center":
            start_y = safe.y + (safe.height - timeline_h - gap - labels_h) // 2
        elif position == "bottom":
            start_y = safe.bottom - timeline_h - gap - labels_h
        else:  # top
            start_y = safe.y

        timeline_rect = Rect(safe.x, start_y, safe.width, timeline_h)
        labels_rect = Rect(safe.x, start_y + timeline_h + gap, safe.width, labels_h)

        return {
            "timeline": self.layout.place(timeline_rect, Alignment.CENTER, safe_type="action"),
            "labels": self.layout.place(labels_rect, Alignment.CENTER, safe_type="text"),
        }


class MathDerivationComposition(CompositionPrimitive):
    """Multi-line mathematical derivation."""

    def build(self, steps: int = 4,
              step_height_factor: float = 0.15,
              gap_factor: float = 0.02) -> Dict[str, Rect]:
        safe = self.layout.safe_area.get_safe_rect(self.canvas, "text")
        gap = round(safe.height * gap_factor)
        step_h = round(safe.height * step_height_factor)
        total_h = steps * step_h + (steps - 1) * gap
        start_y = safe.y + (safe.height - total_h) // 2

        step_rects = []
        for i in range(steps):
            y = start_y + i * (step_h + gap)
            step_rects.append(Rect(safe.x, y, safe.width, step_h))

        return {
            f"step_{i}": self.layout.place(rect, Alignment.CENTER, safe_type="text")
            for i, rect in enumerate(step_rects)
        }


class FullScreenVisualComposition(CompositionPrimitive):
    """Full-screen visual with minimal overlay."""

    def build(self, overlay_height_factor: float = 0.15,
              position: str = "bottom") -> Dict[str, Rect]:
        safe = self.layout.safe_area.get_safe_rect(self.canvas, "action")
        overlay_h = round(safe.height * overlay_height_factor)

        if position == "bottom":
            visual_rect = Rect(safe.x, safe.y, safe.width, safe.height - overlay_h)
            overlay_rect = Rect(safe.x, safe.bottom - overlay_h, safe.width, overlay_h)
        elif position == "top":
            visual_rect = Rect(safe.x, safe.y + overlay_h, safe.width, safe.height - overlay_h)
            overlay_rect = Rect(safe.x, safe.y, safe.width, overlay_h)
        else:  # center
            visual_rect = safe
            overlay_rect = Rect(safe.x, safe.y + (safe.height - overlay_h) // 2, safe.width, overlay_h)

        return {
            "visual": self.layout.place(visual_rect, Alignment.CENTER, safe_type="action"),
            "overlay": self.layout.place(overlay_rect, Alignment.CENTER, safe_type="title"),
        }


class DataVizComposition(CompositionPrimitive):
    """Data visualization with chart and labels."""

    def build(self, chart_height_factor: float = 0.65,
              labels_height_factor: float = 0.15,
              axis_width_factor: float = 0.08,
              gap_factor: float = 0.03) -> Dict[str, Rect]:
        safe = self.layout.safe_area.get_safe_rect(self.canvas, "action")
        gap = round(safe.height * gap_factor)
        axis_w = round(safe.width * axis_width_factor)
        chart_h = round(safe.height * chart_height_factor)
        labels_h = round(safe.height * labels_height_factor)

        # Y-axis labels on left
        y_axis_rect = Rect(safe.x, safe.y, axis_w, chart_h)
        # Chart area
        chart_rect = Rect(safe.x + axis_w + gap, safe.y, safe.width - axis_w - gap, chart_h)
        # X-axis labels below
        x_labels_rect = Rect(safe.x + axis_w + gap, safe.y + chart_h + gap, chart_rect.width, labels_h)

        return {
            "y_axis": self.layout.place(y_axis_rect, Alignment.CENTER, safe_type="text"),
            "chart": self.layout.place(chart_rect, Alignment.CENTER, safe_type="action"),
            "x_labels": self.layout.place(x_labels_rect, Alignment.CENTER, safe_type="text"),
        }


class QAComposition(CompositionPrimitive):
    """Question and answer composition."""

    def build(self, question_height_factor: float = 0.25,
              answer_height_factor: float = 0.4,
              gap_factor: float = 0.05) -> Dict[str, Rect]:
        safe = self.layout.safe_area.get_safe_rect(self.canvas, "text")
        gap = round(safe.height * gap_factor)
        q_h = round(safe.height * question_height_factor)
        a_h = round(safe.height * answer_height_factor)

        total_h = q_h + gap + a_h
        start_y = safe.y + (safe.height - total_h) // 2

        question_rect = Rect(safe.x, start_y, safe.width, q_h)
        answer_rect = Rect(safe.x, start_y + q_h + gap, safe.width, a_h)

        return {
            "question": self.layout.place(question_rect, Alignment.CENTER, safe_type="text"),
            "answer": self.layout.place(answer_rect, Alignment.CENTER, safe_type="text"),
        }


# Registry of composition primitives
COMPOSITIONS = {
    "hero": HeroComposition,
    "split": SplitComposition,
    "centered": CenteredComposition,
    "diagram": DiagramComposition,
    "timeline": TimelineComposition,
    "math_derivation": MathDerivationComposition,
    "fullscreen_visual": FullScreenVisualComposition,
    "data_viz": DataVizComposition,
    "qa": QAComposition,
}


def get_composition(name: str, canvas: Rect, layout: LayoutEngine) -> CompositionPrimitive:
    """Get a composition primitive by name."""
    cls = COMPOSITIONS.get(name)
    if not cls:
        raise ValueError(f"Unknown composition: {name}")
    return cls(name=name, canvas=canvas, layout=layout)


__all__ = [
    "Rect", "LayoutConstraints", "GridSpec", "Alignment", "LayoutDirection",
    "SafeAreaCalculator", "LayoutEngine",
    "CompositionPrimitive", "HeroComposition", "SplitComposition",
    "CenteredComposition", "DiagramComposition", "TimelineComposition",
    "MathDerivationComposition", "FullScreenVisualComposition",
    "DataVizComposition", "QAComposition",
    "COMPOSITIONS", "get_composition",
]