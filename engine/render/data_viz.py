"""
VideoForge Data Visualization

Charts, graphs, and data visualization components for educational videos.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional, Any, Callable
from enum import Enum
from pathlib import Path
import math
import json

from PIL import Image, ImageDraw, ImageFont

from ..design.tokens import get_scaled_tokens
from ..design import Color, hex_to_rgba
from ..design.typography import get_font_manager, FontFamily, FontStyle, measure_text
from ..design.layout import Rect, Alignment


class ChartType(str, Enum):
    LINE = "line"
    BAR = "bar"
    HORIZONTAL_BAR = "horizontal_bar"
    SCATTER = "scatter"
    PIE = "pie"
    DONUT = "donut"
    AREA = "area"
    STACKED_BAR = "stacked_bar"
    GROUPED_BAR = "grouped_bar"
    HEATMAP = "heatmap"


@dataclass
class DataSeries:
    """A single data series for charting."""
    name: str
    data: List[Tuple[float, float]]  # (x, y) pairs
    color: str = "primary"
    line_width: int = 2
    marker: str = "circle"  # circle, square, triangle, diamond, none
    marker_size: int = 6
    fill: bool = False
    fill_opacity: float = 0.2
    dash_pattern: Optional[List[int]] = None


@dataclass
class AxisConfig:
    """Axis configuration."""
    label: str = ""
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    tick_count: int = 5
    tick_format: str = "auto"  # auto, scientific, fixed, percentage
    grid_lines: bool = True
    grid_color: str = "border_subtle"
    axis_color: str = "border"
    label_color: str = "text_secondary"
    tick_color: str = "text_muted"
    font_size: int = 12
    show_axis: bool = True
    show_ticks: bool = True
    show_grid: bool = True


@dataclass
class ChartConfig:
    """Complete chart configuration."""
    chart_type: ChartType = ChartType.LINE
    title: str = ""
    subtitle: str = ""
    width: int = 800
    height: int = 500
    margin: Dict[str, int] = field(default_factory=lambda: {"top": 60, "right": 40, "bottom": 60, "left": 80})
    x_axis: AxisConfig = field(default_factory=AxisConfig)
    y_axis: AxisConfig = field(default_factory=AxisConfig)
    legend: bool = True
    legend_position: str = "top_right"  # top_left, top_right, bottom_left, bottom_right, top, bottom
    background_color: str = "background"
    animation_duration: float = 1.0
    colors: List[str] = field(default_factory=list)


class DataTransformer:
    """Transforms data for visualization."""

    @staticmethod
    def normalize(data: List[Tuple[float, float]],
                  x_range: Tuple[float, float],
                  y_range: Tuple[float, float],
                  target_rect: Rect) -> List[Tuple[float, float]]:
        """Normalize data points to target rectangle."""
        x_min, x_max = x_range
        y_min, y_max = y_range

        if x_max == x_min:
            x_max = x_min + 1
        if y_max == y_min:
            y_max = y_min + 1

        result = []
        for x, y in data:
            nx = target_rect.x + (x - x_min) / (x_max - x_min) * target_rect.width
            ny = target_rect.y + target_rect.height - (y - y_min) / (y_max - y_min) * target_rect.height
            result.append((nx, ny))
        return result

    @staticmethod
    def compute_ranges(series_list: List[DataSeries],
                       padding: float = 0.1) -> Tuple[Tuple[float, float], Tuple[float, float]]:
        """Compute min/max ranges for all series."""
        all_x = []
        all_y = []
        for series in series_list:
            for x, y in series.data:
                all_x.append(x)
                all_y.append(y)

        if not all_x or not all_y:
            return ((0, 1), (0, 1))

        x_min, x_max = min(all_x), max(all_x)
        y_min, y_max = min(all_y), max(all_y)

        x_pad = (x_max - x_min) * padding if x_max != x_min else 1
        y_pad = (y_max - y_min) * padding if y_max != y_min else 1

        return ((x_min - x_pad, x_max + x_pad), (y_min - y_pad, y_max + y_pad))

    @staticmethod
    def compute_ticks(min_val: float, max_val: float, count: int = 5) -> List[float]:
        """Compute nice tick values."""
        if max_val == min_val:
            return [min_val]

        range_val = max_val - min_val
        rough_step = range_val / (count - 1)

        # Find nice step
        magnitude = 10 ** math.floor(math.log10(rough_step))
        residual = rough_step / magnitude

        if residual >= 5:
            nice_step = 5 * magnitude
        elif residual >= 2:
            nice_step = 2 * magnitude
        elif residual >= 1:
            nice_step = 1 * magnitude
        else:
            nice_step = 0.5 * magnitude

        # Generate ticks
        start = math.ceil(min_val / nice_step) * nice_step
        ticks = []
        val = start
        while val <= max_val + 1e-10:
            ticks.append(val)
            val += nice_step

        return ticks


class ChartRenderer:
    """Renders charts to PIL Images."""

    def __init__(self, config: ChartConfig, theme_colors, resolution: Tuple[int, int] = (1920, 1080)):
        self.config = config
        self.theme = theme_colors
        self.resolution = resolution
        self.scaled = get_scaled_tokens(resolution)
        self.font_manager = get_font_manager()

        # Canvas
        self.image = Image.new("RGBA", (config.width, config.height), (0, 0, 0, 0))
        self.draw = ImageDraw.Draw(self.image)

        # Plot area
        m = config.margin
        self.plot_rect = Rect(
            m["left"],
            m["top"],
            config.width - m["left"] - m["right"],
            config.height - m["top"] - m["bottom"]
        )

        # Colors
        self.bg_color = self._resolve_color(config.background_color)
        self.axis_color = self._resolve_color(config.x_axis.axis_color)
        self.grid_color = self._resolve_color(config.x_axis.grid_color)
        self.text_color = self._resolve_color(config.x_axis.label_color)
        self.tick_color = self._resolve_color(config.x_axis.tick_color)

        # Series colors
        self.series_colors = []
        color_tokens = config.colors or ["primary", "secondary", "accent", "success", "warning", "danger"]
        for i, token in enumerate(color_tokens):
            self.series_colors.append(self._resolve_color(token))

    def _resolve_color(self, token: str) -> Tuple[int, int, int, int]:
        """Resolve semantic color token."""
        color_map = {
            "text_primary": self.theme.text_primary,
            "text_secondary": self.theme.text_secondary,
            "text_muted": self.theme.text_muted,
            "primary": self.theme.primary,
            "secondary": self.theme.secondary,
            "accent": self.theme.accent,
            "success": self.theme.success,
            "warning": self.theme.warning,
            "danger": self.theme.danger,
            "background": self.theme.background,
            "surface": self.theme.surface,
            "border": self.theme.border,
            "border_subtle": self.theme.border_subtle,
            "code_bg": self.theme.code_bg,
        }
        hex_color = color_map.get(token, self.theme.text_primary)
        return hex_to_rgba(hex_color)

    def render(self, series_list: List[DataSeries]) -> Image.Image:
        """Render complete chart."""
        # Clear background
        self.draw.rectangle([0, 0, self.config.width, self.config.height], fill=self.bg_color)

        # Compute data ranges
        x_range, y_range = DataTransformer.compute_ranges(series_list)

        # Override with axis config if set
        if self.config.x_axis.min_value is not None:
            x_range = (self.config.x_axis.min_value, x_range[1])
        if self.config.x_axis.max_value is not None:
            x_range = (x_range[0], self.config.x_axis.max_value)
        if self.config.y_axis.min_value is not None:
            y_range = (self.config.y_axis.min_value, y_range[1])
        if self.config.y_axis.max_value is not None:
            y_range = (y_range[0], self.config.y_axis.max_value)

        # Draw components
        if self.config.y_axis.show_grid or self.config.x_axis.show_grid:
            self._draw_grid(x_range, y_range)

        if self.config.y_axis.show_axis or self.config.x_axis.show_axis:
            self._draw_axes(x_range, y_range)

        # Draw series
        for i, series in enumerate(series_list):
            color = self.series_colors[i % len(self.series_colors)]
            self._draw_series(series, color, x_range, y_range)

        # Draw legend
        if self.config.legend and series_list:
            self._draw_legend(series_list)

        # Draw title
        if self.config.title:
            self._draw_title()

        return self.image

    def _draw_grid(self, x_range: Tuple[float, float], y_range: Tuple[float, float]) -> None:
        """Draw grid lines."""
        # Vertical grid lines (x-axis)
        if self.config.x_axis.show_grid:
            x_ticks = DataTransformer.compute_ticks(x_range[0], x_range[1], self.config.x_axis.tick_count)
            for x_val in x_ticks:
                x_pos = self.plot_rect.x + (x_val - x_range[0]) / (x_range[1] - x_range[0]) * self.plot_rect.width
                self.draw.line(
                    [(x_pos, self.plot_rect.y), (x_pos, self.plot_rect.y + self.plot_rect.height)],
                    fill=self.grid_color, width=1
                )

        # Horizontal grid lines (y-axis)
        if self.config.y_axis.show_grid:
            y_ticks = DataTransformer.compute_ticks(y_range[0], y_range[1], self.config.y_axis.tick_count)
            for y_val in y_ticks:
                y_pos = self.plot_rect.y + self.plot_rect.height - (y_val - y_range[0]) / (y_range[1] - y_range[0]) * self.plot_rect.height
                self.draw.line(
                    [(self.plot_rect.x, y_pos), (self.plot_rect.x + self.plot_rect.width, y_pos)],
                    fill=self.grid_color, width=1
                )

    def _draw_axes(self, x_range: Tuple[float, float], y_range: Tuple[float, float]) -> None:
        """Draw axis lines and ticks."""
        font = self.font_manager.get_font(FontFamily.SANS, FontStyle.REGULAR, self.scaled["typography"]["caption"])

        # X-axis line
        if self.config.x_axis.show_axis:
            self.draw.line(
                [(self.plot_rect.x, self.plot_rect.y + self.plot_rect.height),
                 (self.plot_rect.x + self.plot_rect.width, self.plot_rect.y + self.plot_rect.height)],
                fill=self.axis_color, width=2
            )

        # Y-axis line
        if self.config.y_axis.show_axis:
            self.draw.line(
                [(self.plot_rect.x, self.plot_rect.y),
                 (self.plot_rect.x, self.plot_rect.y + self.plot_rect.height)],
                fill=self.axis_color, width=2
            )

        # X-axis ticks and labels
        if self.config.x_axis.show_ticks:
            x_ticks = DataTransformer.compute_ticks(x_range[0], x_range[1], self.config.x_axis.tick_count)
            for x_val in x_ticks:
                x_pos = self.plot_rect.x + (x_val - x_range[0]) / (x_range[1] - x_range[0]) * self.plot_rect.width
                # Tick mark
                self.draw.line(
                    [(x_pos, self.plot_rect.y + self.plot_rect.height),
                     (x_pos, self.plot_rect.y + self.plot_rect.height + 6)],
                    fill=self.tick_color, width=1
                )
                # Label
                label = self._format_tick(x_val, self.config.x_axis.tick_format)
                metrics = measure_text(label, font)
                self.draw.text(
                    (x_pos - metrics.width // 2, self.plot_rect.y + self.plot_rect.height + 10),
                    label, font=font, fill=self.tick_color
                )

        # Y-axis ticks and labels
        if self.config.y_axis.show_ticks:
            y_ticks = DataTransformer.compute_ticks(y_range[0], y_range[1], self.config.y_axis.tick_count)
            for y_val in y_ticks:
                y_pos = self.plot_rect.y + self.plot_rect.height - (y_val - y_range[0]) / (y_range[1] - y_range[0]) * self.plot_rect.height
                # Tick mark
                self.draw.line(
                    [(self.plot_rect.x - 6, y_pos), (self.plot_rect.x, y_pos)],
                    fill=self.tick_color, width=1
                )
                # Label
                label = self._format_tick(y_val, self.config.y_axis.tick_format)
                metrics = measure_text(label, font)
                self.draw.text(
                    (self.plot_rect.x - metrics.width - 10, y_pos - metrics.height // 2),
                    label, font=font, fill=self.tick_color
                )

        # Axis labels
        if self.config.x_axis.label:
            label_font = self.font_manager.get_font(FontFamily.SANS, FontStyle.MEDIUM, self.scaled["typography"]["label"])
            metrics = measure_text(self.config.x_axis.label, label_font)
            self.draw.text(
                (self.plot_rect.x + self.plot_rect.width // 2 - metrics.width // 2,
                 self.plot_rect.y + self.plot_rect.height + 40),
                self.config.x_axis.label, font=label_font, fill=self.text_color
            )

        if self.config.y_axis.label:
            label_font = self.font_manager.get_font(FontFamily.SANS, FontStyle.MEDIUM, self.scaled["typography"]["label"])
            metrics = measure_text(self.config.y_axis.label, label_font)
            # Rotate text for y-axis (simplified - draw vertical)
            self.draw.text(
                (self.plot_rect.x - 50, self.plot_rect.y + self.plot_rect.height // 2),
                self.config.y_axis.label, font=label_font, fill=self.text_color
            )

    def _format_tick(self, value: float, format_type: str) -> str:
        """Format tick value."""
        if format_type == "scientific":
            return f"{value:.2e}"
        elif format_type == "fixed":
            return f"{value:.2f}"
        elif format_type == "percentage":
            return f"{value * 100:.0f}%"
        else:  # auto
            if abs(value) >= 1e6 or (abs(value) > 0 and abs(value) < 1e-3):
                return f"{value:.2e}"
            elif value == int(value):
                return str(int(value))
            else:
                return f"{value:.2f}".rstrip('0').rstrip('.')

    def _draw_series(self, series: DataSeries, color: Tuple[int, int, int, int],
                     x_range: Tuple[float, float], y_range: Tuple[float, float]) -> None:
        """Draw a single data series."""
        if not series.data:
            return

        # Normalize data points
        points = DataTransformer.normalize(series.data, x_range, y_range, self.plot_rect)

        if self.config.chart_type in (ChartType.LINE, ChartType.AREA):
            self._draw_line_series(points, series, color)
        elif self.config.chart_type in (ChartType.BAR, ChartType.STACKED_BAR, ChartType.GROUPED_BAR):
            self._draw_bar_series(points, series, color, x_range)
        elif self.config.chart_type == ChartType.SCATTER:
            self._draw_scatter_series(points, series, color)
        elif self.config.chart_type in (ChartType.PIE, ChartType.DONUT):
            self._draw_pie_series(series, color)

    def _draw_line_series(self, points: List[Tuple[float, float]],
                          series: DataSeries, color: Tuple[int, int, int, int]) -> None:
        """Draw line/area series."""
        if len(points) < 2:
            return

        # Draw filled area if requested
        if series.fill and self.config.chart_type == ChartType.AREA:
            # Create polygon for fill
            fill_points = [(points[0][0], self.plot_rect.y + self.plot_rect.height)]
            fill_points.extend(points)
            fill_points.append((points[-1][0], self.plot_rect.y + self.plot_rect.height))

            fill_color = color[:3] + (int(color[3] * series.fill_opacity),)
            self.draw.polygon(fill_points, fill=fill_color)

        # Draw line
        line_color = color
        if series.dash_pattern:
            # Dashed line (simplified)
            for i in range(len(points) - 1):
                self.draw.line([points[i], points[i + 1]], fill=line_color, width=series.line_width)
        else:
            for i in range(len(points) - 1):
                self.draw.line([points[i], points[i + 1]], fill=line_color, width=series.line_width)

        # Draw markers
        if series.marker != "none":
            for x, y in points:
                self._draw_marker(x, y, series.marker, series.marker_size, color)

    def _draw_bar_series(self, points: List[Tuple[float, float]],
                         series: DataSeries, color: Tuple[int, int, int, int],
                         x_range: Tuple[float, float]) -> None:
        """Draw bar series."""
        if not points:
            return

        base_y = self.plot_rect.y + self.plot_rect.height
        bar_width = self.plot_rect.width / max(1, len(points)) * 0.8

        for i, (x, y) in enumerate(points):
            bar_height = base_y - y
            left = x - bar_width / 2
            right = x + bar_width / 2

            self.draw.rectangle(
                [left, y, right, base_y],
                fill=color, outline=color
            )

    def _draw_scatter_series(self, points: List[Tuple[float, float]],
                             series: DataSeries, color: Tuple[int, int, int, int]) -> None:
        """Draw scatter series."""
        for x, y in points:
            self._draw_marker(x, y, series.marker, series.marker_size, color)

    def _draw_pie_series(self, series: DataSeries, color: Tuple[int, int, int, int]) -> None:
        """Draw pie/donut series."""
        if not series.data:
            return

        # For pie, data values are just the values
        values = [y for _, y in series.data]
        total = sum(values)
        if total == 0:
            return

        cx = self.config.width // 2
        cy = self.config.height // 2
        radius = min(self.plot_rect.width, self.plot_rect.height) // 2 - 20

        start_angle = -90  # Start at top
        for i, val in enumerate(values):
            angle = val / total * 360
            end_angle = start_angle + angle

            # Use color palette
            slice_color = self.series_colors[i % len(self.series_colors)]
            self.draw.pieslice(
                [cx - radius, cy - radius, cx + radius, cy + radius],
                start_angle, end_angle, fill=slice_color
            )
            start_angle = end_angle

        if self.config.chart_type == ChartType.DONUT:
            # Cut out center
            inner_radius = radius // 2
            self.draw.ellipse(
                [cx - inner_radius, cy - inner_radius, cx + inner_radius, cy + inner_radius],
                fill=self.bg_color
            )

    def _draw_marker(self, x: float, y: float, marker: str, size: int, color: Tuple[int, int, int, int]) -> None:
        """Draw data point marker."""
        half = size // 2
        if marker == "circle":
            self.draw.ellipse([x - half, y - half, x + half, y + half], fill=color)
        elif marker == "square":
            self.draw.rectangle([x - half, y - half, x + half, y + half], fill=color)
        elif marker == "triangle":
            self.draw.polygon([(x, y - half), (x - half, y + half), (x + half, y + half)], fill=color)
        elif marker == "diamond":
            self.draw.polygon([(x, y - half), (x + half, y), (x, y + half), (x - half, y)], fill=color)
        elif marker == "cross":
            self.draw.line([(x - half, y - half), (x + half, y + half)], fill=color, width=2)
            self.draw.line([(x + half, y - half), (x - half, y + half)], fill=color, width=2)

    def _draw_legend(self, series_list: List[DataSeries]) -> None:
        """Draw legend."""
        font = self.font_manager.get_font(FontFamily.SANS, FontStyle.REGULAR, self.scaled["typography"]["caption"])

        # Calculate legend size
        item_height = 20
        padding = 10
        max_width = 0
        for i, series in enumerate(series_list):
            metrics = measure_text(series.name, font)
            max_width = max(max_width, metrics.width + 30)

        legend_width = max_width + 2 * padding
        legend_height = len(series_list) * item_height + 2 * padding

        # Position
        pos = self.config.legend_position
        if pos == "top_right":
            lx = self.config.width - legend_width - 20
            ly = self.config.margin["top"] + 10
        elif pos == "top_left":
            lx = 20
            ly = self.config.margin["top"] + 10
        elif pos == "bottom_right":
            lx = self.config.width - legend_width - 20
            ly = self.config.height - self.config.margin["bottom"] - legend_height - 10
        elif pos == "bottom_left":
            lx = 20
            ly = self.config.height - self.config.margin["bottom"] - legend_height - 10
        elif pos == "top":
            lx = (self.config.width - legend_width) // 2
            ly = self.config.margin["top"] + 10
        else:  # bottom
            lx = (self.config.width - legend_width) // 2
            ly = self.config.height - self.config.margin["bottom"] - legend_height - 10

        # Background
        self.draw.rectangle(
            [lx - 5, ly - 5, lx + legend_width + 5, ly + legend_height + 5],
            fill=self._resolve_color("surface") + (200,), outline=self._resolve_color("border")
        )

        # Items
        for i, series in enumerate(series_list):
            color = self.series_colors[i % len(self.series_colors)]
            iy = ly + padding + i * item_height

            # Marker
            self._draw_marker(lx + padding + 5, iy + item_height // 2, "circle", 8, color)

            # Text
            self.draw.text(
                (lx + padding + 20, iy),
                series.name, font=font, fill=self.text_color
            )

    def _draw_title(self) -> None:
        """Draw chart title and subtitle."""
        title_font = self.font_manager.get_font(FontFamily.SANS, FontStyle.BOLD, self.scaled["typography"]["label"])
        subtitle_font = self.font_manager.get_font(FontFamily.SANS, FontStyle.REGULAR, self.scaled["typography"]["caption"])

        y = 15
        if self.config.title:
            metrics = measure_text(self.config.title, title_font)
            self.draw.text(
                ((self.config.width - metrics.width) // 2, y),
                self.config.title, font=title_font, fill=self.text_color
            )
            y += metrics.height + 5

        if self.config.subtitle:
            metrics = measure_text(self.config.subtitle, subtitle_font)
            self.draw.text(
                ((self.config.width - metrics.width) // 2, y),
                self.config.subtitle, font=subtitle_font, fill=self._resolve_color("text_muted")
            )


def render_chart(series_list: List[DataSeries], config: ChartConfig,
                 theme_colors, resolution: Tuple[int, int] = (1920, 1080)) -> Image.Image:
    """Convenience function to render a chart."""
    renderer = ChartRenderer(config, theme_colors, resolution)
    return renderer.render(series_list)


# ============================================================
# SPECIALIZED CHART BUILDERS
# ============================================================

class FunctionPlotter:
    """Plots mathematical functions."""

    def __init__(self, config: ChartConfig, theme_colors, resolution: Tuple[int, int] = (1920, 1080)):
        self.config = config
        self.theme = theme_colors
        self.resolution = resolution

    def plot_function(self, func: Callable[[float], float],
                      x_range: Tuple[float, float],
                      num_points: int = 200,
                      name: str = "f(x)",
                      color: str = "primary") -> Image.Image:
        """Plot a mathematical function."""
        # Generate points
        x_min, x_max = x_range
        step = (x_max - x_min) / num_points
        data = []
        for i in range(num_points + 1):
            x = x_min + i * step
            try:
                y = func(x)
                if math.isfinite(y):
                    data.append((x, y))
            except Exception:
                pass

        series = DataSeries(name=name, data=data, color=color, marker="none")
        return render_chart([series], self.config, self.theme, self.resolution)

    def plot_multiple(self, functions: List[Tuple[Callable[[float], float], str, str]],
                      x_range: Tuple[float, float],
                      num_points: int = 200) -> Image.Image:
        """Plot multiple functions."""
        series_list = []
        for func, name, color in functions:
            x_min, x_max = x_range
            step = (x_max - x_min) / num_points
            data = []
            for i in range(num_points + 1):
                x = x_min + i * step
                try:
                    y = func(x)
                    if math.isfinite(y):
                        data.append((x, y))
                except Exception:
                    pass
            series_list.append(DataSeries(name=name, data=data, color=color, marker="none"))

        return render_chart(series_list, self.config, self.theme, self.resolution)


class NetworkGraphRenderer:
    """Renders network/graph diagrams."""

    def __init__(self, width: int = 800, height: int = 600, theme_colors=None):
        self.width = width
        self.height = height
        self.theme = theme_colors
        self.scaled = get_scaled_tokens((1920, 1080))

    def render(self, nodes: List[Dict[str, Any]], edges: List[Tuple[int, int]],
               layout: str = "force", **kwargs) -> Image.Image:
        """Render network graph."""
        image = Image.new("RGBA", (self.width, self.height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)

        # Compute positions
        positions = self._compute_layout(nodes, edges, layout)

        # Draw edges
        edge_color = hex_to_rgba(self.theme.border if self.theme else "#64748B")
        for source, target in edges:
            if source < len(positions) and target < len(positions):
                x1, y1 = positions[source]
                x2, y2 = positions[target]
                draw.line([(x1, y1), (x2, y2)], fill=edge_color, width=2)

        # Draw nodes
        for i, node in enumerate(nodes):
            x, y = positions[i]
            radius = node.get("size", 20)
            color = hex_to_rgba(node.get("color", self.theme.primary if self.theme else "#4263EB"))
            label = node.get("label", str(i))

            draw.ellipse([x - radius, y - radius, x + radius, y + radius], fill=color)

            # Label
            font = get_font_manager().get_font(FontFamily.SANS, FontStyle.BOLD, 12)
            metrics = measure_text(label, font)
            draw.text((x - metrics.width // 2, y - metrics.height // 2), label, font=font, fill=(255, 255, 255, 255))

        return image

    def _compute_layout(self, nodes: List[Dict], edges: List[Tuple[int, int]], layout: str) -> List[Tuple[float, float]]:
        """Compute node positions."""
        n = len(nodes)
        if n == 0:
            return []

        if layout == "circle":
            positions = []
            cx, cy = self.width / 2, self.height / 2
            radius = min(self.width, self.height) / 2 - 50
            for i in range(n):
                angle = 2 * math.pi * i / n
                positions.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
            return positions

        elif layout == "grid":
            cols = int(math.ceil(math.sqrt(n)))
            rows = int(math.ceil(n / cols))
            cell_w = self.width / (cols + 1)
            cell_h = self.height / (rows + 1)
            positions = []
            for i in range(n):
                row = i // cols
                col = i % cols
                positions.append((cell_w * (col + 1), cell_h * (row + 1)))
            return positions

        else:  # force-directed (simplified)
            # Random initial positions
            import random
            positions = [(random.uniform(50, self.width - 50), random.uniform(50, self.height - 50)) for _ in range(n)]

            # Simple force iteration
            for _ in range(50):
                forces = [(0.0, 0.0) for _ in range(n)]

                # Repulsion
                for i in range(n):
                    for j in range(i + 1, n):
                        dx = positions[i][0] - positions[j][0]
                        dy = positions[i][1] - positions[j][1]
                        dist = math.hypot(dx, dy) + 1e-6
                        force = 1000 / (dist * dist)
                        fx = force * dx / dist
                        fy = force * dy / dist
                        forces[i] = (forces[i][0] + fx, forces[i][1] + fy)
                        forces[j] = (forces[j][0] - fx, forces[j][1] - fy)

                # Attraction (edges)
                for source, target in edges:
                    if source < n and target < n:
                        dx = positions[target][0] - positions[source][0]
                        dy = positions[target][1] - positions[source][1]
                        dist = math.hypot(dx, dy) + 1e-6
                        force = dist * dist / 1000
                        fx = force * dx / dist
                        fy = force * dy / dist
                        forces[source] = (forces[source][0] + fx, forces[source][1] + fy)
                        forces[target] = (forces[target][0] - fx, forces[target][1] - fy)

                # Apply forces with damping
                for i in range(n):
                    x, y = positions[i]
                    fx, fy = forces[i]
                    positions[i] = (x + fx * 0.1, y + fy * 0.1)

            return positions


__all__ = [
    "ChartType", "DataSeries", "AxisConfig", "ChartConfig",
    "DataTransformer", "ChartRenderer", "render_chart",
    "FunctionPlotter", "NetworkGraphRenderer",
]