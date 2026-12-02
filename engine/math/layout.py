"""
VideoForge Math Layout

Layout engine for mathematical formulas, derivations, and multi-line equations.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Optional, Tuple, Dict, Any
from enum import Enum
from ..design.layout import Rect, Alignment, LayoutDirection
from ..design.tokens import get_scaled_tokens


class MathLayoutType(str, Enum):
    INLINE = "inline"
    DISPLAY = "display"
    ALIGNED = "aligned"
    GATHERED = "gathered"
    CASES = "cases"
    MATRIX = "matrix"
    ARRAY = "array"


@dataclass
class MathLayoutOptions:
    """Options for math layout."""
    layout_type: MathLayoutType = MathLayoutType.DISPLAY
    alignment: Alignment = Alignment.CENTER
    column_alignment: str = "c"  # l, c, r for each column
    column_spacing: float = 2.0  # em units
    row_spacing: float = 1.5     # em units
    tag_position: str = "right"  # left, right, none
    numbering: bool = False
    start_number: int = 1


@dataclass
class PositionedFormula:
    """A formula with position information."""
    latex: str
    rect: Rect
    baseline: int
    alignment: Alignment = Alignment.CENTER
    tag: str = ""
    number: int = 0


@dataclass
class MathLayoutResult:
    """Result of math layout computation."""
    formulas: List[PositionedFormula]
    total_width: int
    total_height: int
    bounding_box: Rect
    alignment_offsets: List[int] = field(default_factory=list)


class MathLayoutEngine:
    """Lays out mathematical formulas and derivations."""

    def __init__(self, canvas: Rect, resolution: Tuple[int, int] = (1920, 1080)):
        self.canvas = canvas
        self.resolution = resolution
        self.scaled = get_scaled_tokens(resolution)
        self.spacing = self.scaled["spacing"]
        self.typography = self.scaled["typography"]

    def _em(self, em: float) -> int:
        """Convert em to pixels."""
        base_font = self.typography.body
        return round(em * base_font)

    def layout_inline(self, formulas: List[str],
                      container: Optional[Rect] = None) -> MathLayoutResult:
        """Layout formulas inline (horizontal)."""
        container = container or self.canvas
        safe = self._get_safe_area(container)

        positioned = []
        x = safe.x
        max_height = 0
        total_width = 0

        for i, latex in enumerate(formulas):
            # Estimate size (would use actual measurements in production)
            est_width = len(latex) * self._em(0.6)
            est_height = self._em(1.5)

            rect = Rect(x, safe.y + (safe.height - est_height) // 2, est_width, est_height)
            positioned.append(PositionedFormula(
                latex=latex, rect=rect, baseline=rect.y + est_height // 2
            ))
            x += est_width + self._em(0.5)
            max_height = max(max_height, est_height)
            total_width += est_width

        # Center if needed
        if total_width < safe.width:
            offset = (safe.width - total_width) // 2
            for pf in positioned:
                pf.rect = pf.rect.translate(offset, 0)

        return MathLayoutResult(
            formulas=positioned,
            total_width=total_width,
            total_height=max_height,
            bounding_box=Rect(safe.x, safe.y, total_width, max_height),
        )

    def layout_display(self, formulas: List[str],
                       container: Optional[Rect] = None,
                       spacing: Optional[float] = None) -> MathLayoutResult:
        """Layout formulas as display equations (vertical stack)."""
        container = container or self.canvas
        safe = self._get_safe_area(container)
        row_space = self._em(spacing or 1.5)

        positioned = []
        y = safe.y
        max_width = 0

        for i, latex in enumerate(formulas):
            est_width = min(len(latex) * self._em(0.6), safe.width)
            est_height = self._em(1.8)

            x = safe.x + (safe.width - est_width) // 2
            rect = Rect(x, y, est_width, est_height)
            positioned.append(PositionedFormula(
                latex=latex, rect=rect, baseline=rect.y + est_height // 2
            ))
            y += est_height + row_space
            max_width = max(max_width, est_width)

        total_height = y - safe.y - row_space

        return MathLayoutResult(
            formulas=positioned,
            total_width=max_width,
            total_height=total_height,
            bounding_box=Rect(safe.x, safe.y, max_width, total_height),
        )

    def layout_aligned(self, formulas: List[str],
                       alignment_points: List[str] = None,
                       container: Optional[Rect] = None) -> MathLayoutResult:
        """Layout aligned equations (like align environment)."""
        container = container or self.canvas
        safe = self._get_safe_area(container)
        row_space = self._em(1.2)

        # Default alignment at =, &=
        if alignment_points is None:
            alignment_points = ['=', '&']

        # Find alignment positions in each formula
        align_positions = []
        for latex in formulas:
            pos = -1
            for ap in alignment_points:
                idx = latex.find(ap)
                if idx >= 0:
                    pos = idx
                    break
            align_positions.append(pos)

        # Calculate column widths
        positioned = []
        y = safe.y
        max_width = 0

        for i, (latex, align_pos) in enumerate(zip(formulas, align_positions)):
            est_width = min(len(latex) * self._em(0.6), safe.width)
            est_height = self._em(1.6)

            # Position based on alignment
            if align_pos >= 0:
                # Estimate position of alignment character
                char_width = self._em(0.6)
                align_x = align_pos * char_width
                x = safe.x + (safe.width // 2) - align_x
            else:
                x = safe.x + (safe.width - est_width) // 2

            rect = Rect(x, y, est_width, est_height)
            positioned.append(PositionedFormula(
                latex=latex, rect=rect, baseline=rect.y + est_height // 2
            ))
            y += est_height + row_space
            max_width = max(max_width, est_width)

        total_height = y - safe.y - row_space

        return MathLayoutResult(
            formulas=positioned,
            total_width=max_width,
            total_height=total_height,
            bounding_box=Rect(safe.x, safe.y, max_width, total_height),
            alignment_offsets=align_positions,
        )

    def layout_cases(self, cases: List[Tuple[str, str]],
                     container: Optional[Rect] = None) -> MathLayoutResult:
        """Layout piecewise function (cases environment)."""
        container = container or self.canvas
        safe = self._get_safe_area(container)
        row_space = self._em(1.0)

        # Left brace width
        brace_width = self._em(1.0)

        positioned = []
        y = safe.y
        max_width = 0

        for i, (expr, condition) in enumerate(cases):
            expr_width = min(len(expr) * self._em(0.6), safe.width * 0.6)
            cond_width = min(len(condition) * self._em(0.5), safe.width * 0.3)
            est_height = self._em(1.4)

            # Expression on left, condition on right
            expr_x = safe.x + brace_width
            cond_x = safe.x + safe.width - cond_width

            positioned.append(PositionedFormula(
                latex=expr, rect=Rect(expr_x, y, expr_width, est_height),
                baseline=y + est_height // 2
            ))
            positioned.append(PositionedFormula(
                latex=condition, rect=Rect(cond_x, y, cond_width, est_height),
                baseline=y + est_height // 2, alignment=Alignment.MIDDLE_RIGHT
            ))

            y += est_height + row_space
            max_width = max(max_width, expr_width + cond_width + brace_width)

        total_height = y - safe.y - row_space

        return MathLayoutResult(
            formulas=positioned,
            total_width=max_width,
            total_height=total_height,
            bounding_box=Rect(safe.x, safe.y, max_width, total_height),
        )

    def layout_matrix(self, rows: List[List[str]],
                      container: Optional[Rect] = None,
                      delimiters: Tuple[str, str] = ("(", ")")) -> MathLayoutResult:
        """Layout matrix/array."""
        container = container or self.canvas
        safe = self._get_safe_area(container)

        if not rows or not rows[0]:
            return MathLayoutResult([], 0, 0, Rect(0, 0, 0, 0))

        num_rows = len(rows)
        num_cols = len(rows[0])

        col_space = self._em(1.5)
        row_space = self._em(1.0)

        # Calculate column widths
        col_widths = [0] * num_cols
        for row in rows:
            for j, cell in enumerate(row):
                col_widths[j] = max(col_widths[j], len(cell) * self._em(0.6))

        total_width = sum(col_widths) + col_space * (num_cols - 1) + 2 * self._em(1.0)
        total_height = num_rows * self._em(1.4) + row_space * (num_rows - 1) + 2 * self._em(0.5)

        # Scale if too large
        scale = min(1.0, safe.width / total_width, safe.height / total_height)
        col_widths = [int(w * scale) for w in col_widths]
        col_space = int(col_space * scale)
        row_space = int(row_space * scale)
        total_width = int(total_width * scale)
        total_height = int(total_height * scale)

        start_x = safe.x + (safe.width - total_width) // 2
        start_y = safe.y + (safe.height - total_height) // 2

        positioned = []

        # Add left delimiter
        if delimiters[0]:
            positioned.append(PositionedFormula(
                latex=delimiters[0],
                rect=Rect(start_x, start_y, self._em(1.0), total_height),
                baseline=start_y + total_height // 2,
            ))
            start_x += self._em(1.0)

        for i, row in enumerate(rows):
            row_y = start_y + i * (self._em(1.4) + row_space)
            cell_x = start_x

            for j, cell in enumerate(row):
                cell_w = col_widths[j]
                cell_h = self._em(1.4)

                positioned.append(PositionedFormula(
                    latex=cell,
                    rect=Rect(cell_x, row_y, cell_w, cell_h),
                    baseline=row_y + cell_h // 2,
                    alignment=Alignment.CENTER,
                ))
                cell_x += cell_w + col_space

        # Add right delimiter
        if delimiters[1]:
            positioned.append(PositionedFormula(
                latex=delimiters[1],
                rect=Rect(cell_x, start_y, self._em(1.0), total_height),
                baseline=start_y + total_height // 2,
            ))

        return MathLayoutResult(
            formulas=positioned,
            total_width=total_width,
            total_height=total_height,
            bounding_box=Rect(
                safe.x + (safe.width - total_width) // 2,
                safe.y + (safe.height - total_height) // 2,
                total_width, total_height
            ),
        )

    def layout_derivation(self, steps: List[str],
                          align_at: str = "=",
                          container: Optional[Rect] = None) -> MathLayoutResult:
        """Layout multi-step derivation with alignment."""
        # Similar to aligned but with step numbers
        return self.layout_aligned(steps, alignment_points=[align_at, '&'], container=container)

    def _get_safe_area(self, container: Rect) -> Rect:
        """Get safe area within container."""
        from ..design.layout import SafeAreaCalculator
        safe = SafeAreaCalculator()
        return safe.get_safe_rect(container, "text")


def layout_formulas(formulas: List[str],
                    layout_type: MathLayoutType = MathLayoutType.DISPLAY,
                    canvas: Rect = Rect(0, 0, 1920, 1080),
                    resolution: Tuple[int, int] = (1920, 1080),
                    **options) -> MathLayoutResult:
    """Convenience function to layout formulas."""
    engine = MathLayoutEngine(canvas, resolution)

    if layout_type == MathLayoutType.INLINE:
        return engine.layout_inline(formulas)
    elif layout_type == MathLayoutType.DISPLAY:
        return engine.layout_display(formulas)
    elif layout_type == MathLayoutType.ALIGNED:
        return engine.layout_aligned(formulas)
    elif layout_type == MathLayoutType.CASES:
        # Expect options to contain 'cases'
        cases = options.get('cases', [])
        return engine.layout_cases(cases)
    elif layout_type == MathLayoutType.MATRIX:
        return engine.layout_matrix(options.get('rows', []))
    elif layout_type == MathLayoutType.ARRAY:
        return engine.layout_matrix(options.get('rows', []), delimiters=("", ""))
    else:
        return engine.layout_display(formulas)


__all__ = [
    "MathLayoutType", "MathLayoutOptions", "PositionedFormula", "MathLayoutResult",
    "MathLayoutEngine", "layout_formulas",
]