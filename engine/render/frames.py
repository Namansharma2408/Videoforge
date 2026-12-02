"""
VideoForge Frame Renderer

Renders individual frames with full design system integration,
animations, mathematical formulas, icons, and data visualizations.
"""

from __future__ import annotations
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field

from PIL import Image, ImageDraw

# Design system
from engine.design import (
    get_theme, get_scaled_tokens, resolve_preset, build_composition_for_template,
    Rect, Alignment, hex_to_rgba,
    get_font_manager, FontFamily, FontStyle, measure_text, layout_text,
    VisualDensity
)

# Animation
from engine.animation import (
    KeyframeTimeline, PropertyType, Camera
)

# Math
from engine.math import (
    get_math_renderer, MathFormula, MathStyle
)

# Icons
from engine.icons import get_icon_registry, get_icon_or_fallback, IconCategory

# Data visualization
from engine.render.data_viz import render_chart, ChartConfig, ChartType, DataSeries

# Transitions


@dataclass
class RenderContext:
    """Context for frame rendering."""
    width: int
    height: int
    fps: int
    theme_name: str
    density: str
    design_tokens: Dict
    theme: Any
    composition: Any
    canvas: Rect
    safe_area: Rect
    math_renderer: Any
    icon_registry: Any
    base_image: Optional[Image.Image] = None
    frame_count: int = 0
    actions: List[Dict] = field(default_factory=list)
    math_step_count: int = 0
    code_layout: Optional[Dict] = None


class FrameRenderer:
    """Renders individual frames for a scene."""

    def __init__(self, context: RenderContext):
        self.ctx = context
        self.width = context.width
        self.height = context.height
        self.fps = context.fps
        self.theme = context.theme
        self.tokens = context.design_tokens
        self.canvas = context.canvas
        self.safe_area = context.safe_area
        self.composition = context.composition
        self.math_renderer = context.math_renderer
        self.icon_registry = context.icon_registry

        # Font manager
        self.font_manager = get_font_manager()

        # Animation timelines per object
        self.object_timelines: Dict[str, KeyframeTimeline] = {}
        self.camera: Optional[Camera] = None

        # Cache for rendered elements
        self._element_cache: Dict[str, Image.Image] = {}

    def register_object(self, obj_id: str, timeline: KeyframeTimeline):
        """Register an animated object."""
        self.object_timelines[obj_id] = timeline

    def set_camera(self, camera: Camera):
        """Set the camera for this scene."""
        self.camera = camera

    def render_frame(self, frame_number: int) -> Image.Image:
        """Render a single frame."""
        # The scene card is the rendered visual source of truth. Previously it
        # was loaded by render_segment_frames but never composited, producing
        # blank and frozen output despite successful image rendering.
        if self.ctx.base_image is not None:
            frame = self.ctx.base_image.copy()
            if frame.size != (self.width, self.height):
                frame = frame.resize((self.width, self.height), Image.Resampling.LANCZOS)
            self._apply_item_reveals(frame, frame_number)
            if self.height > self.width and frame_number < max(1, round(self.fps * 0.35)):
                # A short eased lift and fade gives each reel scene a deliberate
                # entrance without delaying its narration or cue schedule.
                span = max(1, round(self.fps * 0.35))
                t = min(1.0, frame_number / span)
                eased = 1 - (1 - t) ** 3
                layer = Image.new("RGBA", frame.size, hex_to_rgba(self.theme.colors.background))
                foreground = frame.convert("RGBA")
                layer.alpha_composite(foreground, (0, round((1-eased) * self.height * 0.025)))
                frame = layer
        else:
            bg_color = hex_to_rgba(self.theme.colors.background)
            frame = Image.new("RGBA", (self.width, self.height), bg_color)
        draw = ImageDraw.Draw(frame)

        # Update camera
        if self.camera:
            self.camera.update(frame_number)

        # Draw background
        if self.ctx.base_image is None:
            self._draw_background(frame, draw, frame_number)

        # Draw composition slots
        if self.ctx.base_image is None and self.composition:
            self._draw_composition(frame, draw, frame_number)

        self._draw_math_step_reveals(frame, draw, frame_number)
        self._draw_code_line_highlight(frame, draw, frame_number)
        self._draw_action_cues(frame, draw, frame_number)
        self._draw_progress(frame, draw, frame_number)

        # Draw animated objects
        for obj_id, timeline in self.object_timelines.items():
            self._draw_animated_object(frame, draw, obj_id, timeline, frame_number)

        # Draw camera effects (shake, etc.)
        if self.camera:
            state = self.camera.get_state()
            if state.x != 0 or state.y != 0 or state.zoom != 1.0 or state.rotation != 0:
                frame = self._apply_camera_transform(frame, state)

        return frame

    def _apply_item_reveals(self, frame: Image.Image, frame_number: int):
        """Reveal template items (flow nodes, steps, rows) one after another.

        The card renderer records each item's box and an empty copy of the
        card. Items that are not due yet show the empty card; the current one
        fades in, so the visual follows the narration instead of sitting still.
        """
        layout = self.ctx.code_layout or {}
        reveal = layout.get("reveal") if isinstance(layout, dict) else None
        if not reveal or self.ctx.frame_count < 2:
            return
        empty = getattr(self, "_reveal_empty", None)
        if empty is None:
            try:
                empty = Image.open(reveal["empty"]).convert("RGBA")
            except (OSError, KeyError):
                self.ctx.code_layout = None
                return
            if empty.size != frame.size:
                empty = empty.resize(frame.size, Image.Resampling.LANCZOS)
            self._reveal_empty = empty
        boxes = reveal.get("boxes") or []
        n = len(boxes)
        start = round(self.fps * 0.3)
        span = max(1, int(self.ctx.frame_count * 0.78) - start)
        fade = max(1, round(self.fps * 0.35))
        for i, box in enumerate(boxes):
            due = start + int(span * i / n)
            if frame_number >= due + fade:
                continue
            x0, y0, x1, y1 = (int(v) for v in box)
            if x1 <= x0 or y1 <= y0:
                continue
            hidden = empty.crop((x0, y0, x1, y1))
            if frame_number >= due:
                t = (frame_number - due) / fade
                t = 1 - (1 - t) ** 3
                hidden = Image.blend(hidden, frame.crop((x0, y0, x1, y1)), t)
            frame.paste(hidden, (x0, y0))

    def _draw_math_step_reveals(self, frame: Image.Image, draw: ImageDraw.ImageDraw, frame_number: int):
        """Hide unrevealed LaTeX derivation rows until their cue starts."""
        step_actions = [action for action in self.ctx.actions
                        if action.get("cue") == "show_step" and isinstance(action.get("args"), dict)]
        if self.ctx.math_step_count < 2 or not step_actions or self.height <= self.width:
            return
        revealed = [int(action["args"].get("index", -1)) for action in step_actions
                    if int(action.get("start_frame", 0)) <= frame_number]
        latest = max(revealed, default=-1)
        scale = self.width / 1080
        left, right = int(self.width*.075), int(self.width*.925)
        first_y = int(self.height*.375 + 74*scale)
        row_height = int(168*scale)
        for step_index in range(max(0, latest+1), self.ctx.math_step_count):
            y0 = first_y + step_index*row_height
            draw.rectangle((left, y0, right, y0+int(152*scale)),
                           fill=hex_to_rgba(self.theme.colors.surface))

    def _draw_code_line_highlight(self, frame: Image.Image, draw: ImageDraw.ImageDraw, frame_number: int):
        """Mark the code line the narration is currently on.

        The card renderer records where it drew every code line. The line is
        picked from the scene progress, so the panel follows the narration
        instead of sitting still for a whole long-form scene.
        """
        layout = self.ctx.code_layout
        if not layout:
            return
        lines = layout.get("lines") or []
        if not lines or self.ctx.frame_count < 2:
            return
        progress = min(1.0, max(0.0, frame_number / (self.ctx.frame_count - 1)))
        position = progress * len(lines)
        index = min(len(lines) - 1, int(position))
        fraction = position - index

        panel = layout.get("panel_color") or "#14141B"
        accent = layout.get("accent") or "#FF4160"

        def blend(first: str, second: str, amount: float) -> Tuple[int, int, int]:
            left = tuple(int(first[index:index + 2], 16) for index in (1, 3, 5))
            right = tuple(int(second[index:index + 2], 16) for index in (1, 3, 5))
            return tuple(int(left[channel] + (right[channel] - left[channel]) * amount)
                        for channel in range(3))

        # The band fades in as the narration reaches the line and fades out
        # again when it moves on, so the change is easy to follow.
        fade = min(1.0, fraction / 0.25) * min(1.0, max(0.0, (1.0 - fraction) / 0.25) if fraction > 0.75 else 1.0)
        marker = blend(panel, accent, 0.9 * fade)

        box = lines[index]
        y0 = int(box["y0"]); y1 = int(box["y1"]); x0 = int(box["x0"]); x1 = int(box["x1"])
        if x1 <= x0:
            return
        # An underline and a marker in the number gutter mark the line without
        # covering any of the source text.
        rule_height = max(2, self.height // 540)
        draw.rectangle((x0, y1, x1, y1 + rule_height), fill=marker)
        bar_width = max(3, self.width // 640)
        draw.rectangle((x0 - bar_width * 3, y0, x0 - bar_width * 2, y1), fill=marker)

    def _draw_action_cues(self, frame: Image.Image, draw: ImageDraw.ImageDraw, frame_number: int):
        """Show a short accent treatment when a scheduled cue becomes active."""
        accent = hex_to_rgba(self.theme.colors.accent)
        for action in self.ctx.actions:
            start = int(action.get("start_frame", 0))
            duration = max(1, int(action.get("duration_frames", 1)))
            elapsed = frame_number - start
            if 0 <= elapsed < duration:
                # Keep the treatment restrained and inside the composition
                # panel's safe bounds. Its first frame is also the visible cue
                # boundary checked by Q05.
                portrait = self.height > self.width
                x_margin = 0.07 if portrait else 0.055
                x0, y0 = int(self.width * x_margin), int(self.height * (0.375 if portrait else 0.32))
                x1, y1 = int(self.width * (1-x_margin)), int(self.height * (0.795 if portrait else 0.89))
                phase = elapsed / duration
                alpha = max(64, round(190 * (1 - phase)))
                draw.rounded_rectangle(
                    (x0, y0, x1, y1),
                    radius=max(8, int(self.width * 0.012)),
                    outline=(*accent[:3], alpha),
                    width=max(2, round(self.width / 320)),
                )
                if portrait:
                    # Moving accent trace communicates the scheduled action
                    # inside the card instead of outlining the whole canvas.
                    trace_x = round(x0 + (x1 - x0) * min(1, phase * 1.8))
                    draw.line((x0+24, y0, trace_x, y0), fill=(*accent[:3], min(255, alpha+40)),
                              width=max(3, round(self.width / 180)))

    def _draw_progress(self, frame: Image.Image, draw: ImageDraw.ImageDraw, frame_number: int):
        """Draw the scene's advancing playback indicator."""
        if self.ctx.frame_count < 2:
            return
        left = int(self.width * 0.055)
        right = int(self.width * 0.945)
        y = int(self.height * (0.93 if self.height > self.width else 0.99))
        progress = min(1.0, max(0.0, frame_number / (self.ctx.frame_count - 1)))
        bar_height = max(3, self.height // 240)
        draw.rounded_rectangle(
            (left, y, right, y + bar_height),
            radius=max(2, self.height // 360),
            fill=hex_to_rgba(self.theme.colors.border),
        )
        head = left + round((right - left) * progress)
        draw.rounded_rectangle(
            (left, y, head, y + bar_height),
            radius=max(2, self.height // 360),
            fill=hex_to_rgba(self.theme.colors.primary),
        )
        # A long landscape scene advances the bar by only a pixel or two per
        # frame, which is too small a change for the freeze detector and
        # leaves the picture looking frozen. The playhead keeps a visible,
        # moving element on screen for the whole scene.
        knob = max(6, int(self.height * 0.012))
        draw.ellipse(
            (head - knob // 2, y + bar_height // 2 - knob // 2,
             head + knob // 2, y + bar_height // 2 + knob // 2),
            fill=hex_to_rgba(self.theme.colors.accent),
        )

    def _draw_background(self, frame: Image.Image, draw: ImageDraw.Draw, frame_number: int):
        """Draw scene background with gradients, patterns, etc."""
        # Check for background style in composition
        if hasattr(self.composition, 'background_style'):
            style = self.composition.background_style
            if style == "gradient":
                # Draw theme gradient
                from engine.design.gradients import render_linear_gradient, get_theme_gradients
                gradients = get_theme_gradients(self.ctx.theme_name)
                if gradients:
                    primary_grad = gradients["hero"]
                    frame.alpha_composite(render_linear_gradient(self.width, self.height, primary_grad))
                    return

        # Solid background
        bg_color = hex_to_rgba(self.theme.colors.background)
        draw.rectangle([0, 0, self.width, self.height], fill=bg_color)

    def _draw_composition(self, frame: Image.Image, draw: ImageDraw.Draw, frame_number: int):
        """Draw composition slots."""
        if not self.composition or not self.composition.slots:
            return

        for slot in self.composition.slots:
            self._draw_slot(frame, draw, slot, frame_number)

    def _draw_slot(
        self,
        frame: Image.Image,
        draw: ImageDraw.Draw,
        slot,
        frame_number: int,
    ):
        """Draw a composition slot using the current CompositionSlot schema."""
        rect = slot.rect

        if rect.width <= 0 or rect.height <= 0:
            return

        # CompositionSlot stores optional styling in constraints.
        constraints = getattr(slot, "constraints", None) or {}

        if not isinstance(constraints, dict):
            constraints = {}

        bounds = [
            rect.x,
            rect.y,
            rect.x + rect.width,
            rect.y + rect.height,
        ]

        # Resolve theme color tokens or literal colors.
        def resolve_slot_color(value):
            if not value:
                return None

            if not isinstance(value, str):
                return value

            theme_colors = getattr(self.theme, "colors", None)

            if theme_colors is not None and hasattr(theme_colors, value):
                value = getattr(theme_colors, value)

            return hex_to_rgba(value)

        # Background.
        background = constraints.get(
            "background",
            constraints.get("background_color"),
        )

        if background:
            draw.rounded_rectangle(
                bounds,
                radius=max(0, int(constraints.get("border_radius", 0))),
                fill=resolve_slot_color(background),
            )

        # Border.
        border_color = constraints.get("border_color")
        border_width = constraints.get("border_width", 0)

        if border_color and border_width:
            draw.rounded_rectangle(
                bounds,
                radius=max(0, int(constraints.get("border_radius", 0))),
                outline=resolve_slot_color(border_color),
                width=max(1, int(border_width)),
            )

        # Content.
        content = getattr(slot, "content", None)

        if not content:
            return

        if not isinstance(content, dict):
            return

        content_type = content.get("type", "text")

        renderers = {
            "text": self._draw_text_content,
            "math": self._draw_math_content,
            "icon": self._draw_icon_content,
            "chart": self._draw_chart_content,
            "image": self._draw_image_content,
            "code": self._draw_code_content,
            "diagram": self._draw_diagram_content,
        }

        renderer = renderers.get(content_type)

        if renderer:
            renderer(frame, draw, rect, content, frame_number)

    def _draw_text_content(self, frame: Image.Image, draw: ImageDraw.Draw, rect: Rect, content: Dict, frame_number: int):
        """Draw text content with typography presets."""
        text = content.get("text", "")
        if not text:
            return

        # Get typography preset
        preset_name = content.get("preset", "body")
        from engine.design.typography import get_preset
        preset = get_preset(preset_name)

        # Get color
        color_token = content.get("color", "text_primary")
        color = hex_to_rgba(getattr(self.theme.colors, color_token, self.theme.colors.text_primary))

        # Get font
        font = self.font_manager.get_font(preset.font_family, preset.font_style, preset.size)

        # Alignment
        alignment = content.get("alignment", "center")
        align_map = {"left": Alignment.LEFT, "center": Alignment.CENTER, "right": Alignment.RIGHT}
        halign = align_map.get(alignment, Alignment.CENTER)

        # Layout text
        layout = layout_text(
            text, font, rect.width - 2 * self.tokens["spacing"]["md"],
            alignment=halign, line_height=preset.line_height
        )

        # Calculate position
        x = rect.x + (rect.width - layout.width) // 2
        y = rect.y + (rect.height - layout.height) // 2

        # Draw each line
        for line in layout.lines:
            line_w = sum(g.advance_width for g in line.glyphs)
            if halign == Alignment.LEFT:
                line_x = rect.x + self.tokens["spacing"]["md"]
            elif halign == Alignment.RIGHT:
                line_x = rect.x + rect.width - self.tokens["spacing"]["md"] - line_w
            else:
                line_x = rect.x + (rect.width - line_w) // 2

            for glyph in line.glyphs:
                if glyph.char != ' ':
                    draw.text((line_x, y), glyph.char, font=font, fill=color)
                line_x += glyph.advance_width

            y += preset.line_height * font.size

    def _draw_math_content(self, frame: Image.Image, draw: ImageDraw.Draw, rect: Rect, content: Dict, frame_number: int):
        """Draw mathematical formula."""
        latex = content.get("latex", "")
        if not latex:
            return

        style = content.get("style", "inline")
        math_style = MathStyle.DISPLAY if style == "display" else MathStyle.INLINE

        formula = MathFormula(
            latex=latex,
            style=math_style,
            color=content.get("color", "text_primary"),
            font_size=content.get("font_size", 28),
            alignment=content.get("alignment", "center")
        )

        # Render formula
        rendered = self.math_renderer.render_formula(formula, self.theme.colors, (self.width, self.height))

        # Position
        x = rect.x + (rect.width - rendered.width) // 2
        y = rect.y + (rect.height - rendered.height) // 2

        # Paste onto frame
        frame.paste(rendered.image, (x, y), rendered.image)

    def _draw_icon_content(self, frame: Image.Image, draw: ImageDraw.Draw, rect: Rect, content: Dict, frame_number: int):
        """Draw icon."""
        concept = content.get("concept", "")
        category_str = content.get("category", "general")
        category = IconCategory(category_str) if category_str in IconCategory.__members__.values() else IconCategory.GENERAL

        size = content.get("size", min(rect.width, rect.height))
        icon_size = (size, size)

        # Get icon or fallback
        icon_img, is_fallback = get_icon_or_fallback(concept, category, icon_size)

        if icon_img:
            # Apply color if specified
            color_token = content.get("color")
            if color_token and not is_fallback:
                color = hex_to_rgba(getattr(self.theme.colors, color_token, self.theme.colors.text_primary))
                # Recolor
                import numpy as np
                arr = np.array(icon_img)
                if arr.shape[2] == 4:
                    alpha = arr[:, :, 3]
                    if alpha.max() > 0:
                        arr[:, :, 0] = color[0]
                        arr[:, :, 1] = color[1]
                        arr[:, :, 2] = color[2]
                        icon_img = Image.fromarray(arr, "RGBA")

            # Position
            x = rect.x + (rect.width - icon_img.width) // 2
            y = rect.y + (rect.height - icon_img.height) // 2
            frame.paste(icon_img, (x, y), icon_img)

    def _draw_chart_content(self, frame: Image.Image, draw: ImageDraw.Draw, rect: Rect, content: Dict, frame_number: int):
        """Draw data visualization chart."""
        chart_data = content.get("data", [])
        chart_type_str = content.get("chart_type", "line")
        chart_type = ChartType(chart_type_str) if chart_type_str in ChartType.__members__.values() else ChartType.LINE

        # Build series
        series_list = []
        for series_data in chart_data:
            series = DataSeries(
                name=series_data.get("name", ""),
                data=series_data.get("data", []),
                color=series_data.get("color", "primary"),
                line_width=series_data.get("line_width", 2),
                marker=series_data.get("marker", "circle"),
                marker_size=series_data.get("marker_size", 6),
                fill=series_data.get("fill", False)
            )
            series_list.append(series)

        # Chart config
        config = ChartConfig(
            chart_type=chart_type,
            title=content.get("title", ""),
            subtitle=content.get("subtitle", ""),
            width=rect.width,
            height=rect.height,
            margin=content.get("margin", {"top": 40, "right": 30, "bottom": 50, "left": 60}),
            x_axis=content.get("x_axis", {}),
            y_axis=content.get("y_axis", {}),
            legend=content.get("legend", True)
        )

        # Render chart
        chart_img = render_chart(series_list, config, self.theme.colors, (self.width, self.height))

        # Position
        x = rect.x + (rect.width - chart_img.width) // 2
        y = rect.y + (rect.height - chart_img.height) // 2
        frame.paste(chart_img, (x, y), chart_img)

    def _draw_image_content(self, frame: Image.Image, draw: ImageDraw.Draw, rect: Rect, content: Dict, frame_number: int):
        """Draw image asset."""
        asset_id = content.get("asset_id", "")
        if not asset_id:
            return

        from engine.assets.manifest import resolve_asset_file
        asset_path = resolve_asset_file(asset_id)
        if not asset_path or not asset_path.exists():
            return

        # Load and resize
        img = Image.open(asset_path).convert("RGBA")

        # Fit to rect maintaining aspect ratio
        scale = min(rect.width / img.width, rect.height / img.height)
        new_size = (int(img.width * scale), int(img.height * scale))
        img = img.resize(new_size, Image.Resampling.LANCZOS)

        # Position
        x = rect.x + (rect.width - img.width) // 2
        y = rect.y + (rect.height - img.height) // 2
        frame.paste(img, (x, y), img)

    def _draw_code_content(self, frame: Image.Image, draw: ImageDraw.Draw, rect: Rect, content: Dict, frame_number: int):
        """Draw code block with syntax highlighting."""
        code = content.get("code", "")
        if not code:
            return

        language = content.get("language", "python")
        theme_name = content.get("theme", "monokai")

        # Simple code rendering (would use pygments in production)
        font = self.font_manager.get_font(FontFamily.MONO, FontStyle.REGULAR, self.tokens["typography"]["code"])

        lines = code.split('\n')
        line_height = font.size * 1.4
        padding = self.tokens["spacing"]["md"]

        # Background
        code_bg = hex_to_rgba(self.theme.colors.code_bg)
        draw.rounded_rectangle(
            [rect.x, rect.y, rect.x + rect.width, rect.y + rect.height],
            radius=8, fill=code_bg
        )

        # Line numbers
        if content.get("line_numbers", True):
            ln_color = hex_to_rgba(self.theme.colors.text_muted)
            for i, line in enumerate(lines):
                y = rect.y + padding + i * line_height
                draw.text((rect.x + padding, y), f"{i+1:3d}", font=font, fill=ln_color)

        # Code text
        code_color = hex_to_rgba(self.theme.colors.code_text)
        for i, line in enumerate(lines):
            y = rect.y + padding + i * line_height
            x = rect.x + padding + (50 if content.get("line_numbers", True) else 0)
            draw.text((x, y), line, font=font, fill=code_color)

        # Highlight line
        highlight_line = content.get("highlight_line")
        if highlight_line and 1 <= highlight_line <= len(lines):
            highlight_color = hex_to_rgba(self.theme.colors.highlight)
            y = rect.y + padding + (highlight_line - 1) * line_height
            draw.rectangle(
                [rect.x, y, rect.x + rect.width, y + line_height],
                fill=highlight_color + (50,)
            )

    def _draw_diagram_content(self, frame: Image.Image, draw: ImageDraw.Draw, rect: Rect, content: Dict, frame_number: int):
        """Draw diagram (flowchart, data structure, etc.)."""
        diagram_type = content.get("diagram_type", "flowchart")
        nodes = content.get("nodes", [])
        edges = content.get("edges", [])

        if diagram_type == "flowchart":
            self._draw_flowchart(frame, draw, rect, nodes, edges)
        elif diagram_type == "data_structure":
            self._draw_data_structure(frame, draw, rect, nodes, edges)

    def _draw_flowchart(self, frame: Image.Image, draw: ImageDraw.Draw, rect: Rect, nodes: List[Dict], edges: List[Tuple[int, int]]):
        """Draw flowchart diagram."""
        # Simple force-directed layout
        from engine.render.data_viz import NetworkGraphRenderer
        renderer = NetworkGraphRenderer(rect.width, rect.height, self.theme.colors)

        # Convert to network format
        net_nodes = []
        for node in nodes:
            net_nodes.append({
                "label": node.get("label", ""),
                "color": getattr(self.theme.colors, node.get("color", "primary"), self.theme.colors.primary),
                "size": node.get("size", 30)
            })

        net_edges = [(e[0], e[1]) for e in edges if len(e) == 2]

        diagram_img = renderer.render(net_nodes, net_edges, layout="force")

        # Paste
        x = rect.x + (rect.width - diagram_img.width) // 2
        y = rect.y + (rect.height - diagram_img.height) // 2
        frame.paste(diagram_img, (x, y), diagram_img)

    def _draw_data_structure(self, frame: Image.Image, draw: ImageDraw.Draw, rect: Rect, nodes: List[Dict], edges: List[Tuple[int, int]]):
        """Draw data structure diagram (array, linked list, tree)."""
        struct_type = nodes[0].get("structure", "array") if nodes else "array"

        if struct_type == "array":
            self._draw_array(frame, draw, rect, nodes)
        elif struct_type == "linked_list":
            self._draw_linked_list(frame, draw, rect, nodes)
        elif struct_type == "tree":
            self._draw_tree(frame, draw, rect, nodes)

    def _draw_array(self, frame: Image.Image, draw: ImageDraw.Draw, rect: Rect, nodes: List[Dict]):
        """Draw array visualization."""
        if not nodes:
            return

        cell_width = min(80, rect.width // max(1, len(nodes)))
        cell_height = 60
        start_x = rect.x + (rect.width - len(nodes) * cell_width) // 2
        y = rect.y + (rect.height - cell_height) // 2

        for i, node in enumerate(nodes):
            x = start_x + i * cell_width
            value = node.get("value", "")
            color_token = node.get("color", "surface")
            color = hex_to_rgba(getattr(self.theme.colors, color_token, self.theme.colors.surface))
            border_color = hex_to_rgba(self.theme.colors.border)

            # Cell
            draw.rectangle([x, y, x + cell_width - 2, y + cell_height], fill=color, outline=border_color, width=2)

            # Value
            font = self.font_manager.get_font(FontFamily.MONO, FontStyle.BOLD, 20)
            text_color = hex_to_rgba(self.theme.colors.code_text)
            metrics = measure_text(str(value), font)
            draw.text((x + (cell_width - metrics.width) // 2, y + (cell_height - metrics.height) // 2),
                      str(value), font=font, fill=text_color)

            # Index
            index_font = self.font_manager.get_font(FontFamily.SANS, FontStyle.REGULAR, 10)
            index_color = hex_to_rgba(self.theme.colors.text_muted)
            draw.text((x + (cell_width - 10) // 2, y + cell_height + 5), str(i), font=index_font, fill=index_color)

    def _draw_linked_list(self, frame: Image.Image, draw: ImageDraw.Draw, rect: Rect, nodes: List[Dict]):
        """Draw linked list visualization."""
        if not nodes:
            return

        node_width = 100
        node_height = 50
        spacing = 30
        total_width = len(nodes) * (node_width + spacing) - spacing
        start_x = rect.x + (rect.width - total_width) // 2
        y = rect.y + (rect.height - node_height) // 2

        for i, node in enumerate(nodes):
            x = start_x + i * (node_width + spacing)
            value = node.get("value", "")
            color_token = node.get("color", "surface")
            color = hex_to_rgba(getattr(self.theme.colors, color_token, self.theme.colors.surface))
            border_color = hex_to_rgba(self.theme.colors.border)

            # Node box
            draw.rounded_rectangle([x, y, x + node_width, y + node_height], radius=5, fill=color, outline=border_color, width=2)

            # Value
            font = self.font_manager.get_font(FontFamily.MONO, FontStyle.BOLD, 18)
            text_color = hex_to_rgba(self.theme.colors.code_text)
            metrics = measure_text(str(value), font)
            draw.text((x + 15, y + (node_height - metrics.height) // 2), str(value), font=font, fill=text_color)

            # Next pointer (arrow)
            if i < len(nodes) - 1:
                arrow_x = x + node_width
                arrow_y = y + node_height // 2
                draw.line([arrow_x, arrow_y, arrow_x + spacing, arrow_y], fill=border_color, width=2)
                # Arrow head
                draw.polygon([
                    (arrow_x + spacing - 8, arrow_y - 6),
                    (arrow_x + spacing, arrow_y),
                    (arrow_x + spacing - 8, arrow_y + 6)
                ], fill=border_color)

            # Null terminator
            if i == len(nodes) - 1:
                null_x = x + node_width + spacing // 2
                null_y = y + node_height // 2
                draw.text((null_x - 15, null_y - 8), "NULL", font=font, fill=hex_to_rgba(self.theme.colors.text_muted))

    def _draw_tree(self, frame: Image.Image, draw: ImageDraw.Draw, rect: Rect, nodes: List[Dict]):
        """Draw a tree from nodes with optional ``parent`` indices."""
        if not nodes:
            return

        levels: List[int] = []
        for i, node in enumerate(nodes):
            parent = node.get("parent")
            if isinstance(parent, int) and 0 <= parent < i:
                levels.append(levels[parent] + 1)
            else:
                levels.append(0)
        max_level = max(levels, default=0)
        by_level = [[i for i, level in enumerate(levels) if level == d] for d in range(max_level + 1)]
        radius = max(14, min(30, rect.width // max(4, 2 * max(map(len, by_level)) + 1)))
        positions: Dict[int, Tuple[int, int]] = {}
        for depth, row in enumerate(by_level):
            y = rect.y + radius + (rect.height - 2 * radius) * depth // max(1, max_level)
            for col, index in enumerate(row):
                x = rect.x + rect.width * (col + 1) // (len(row) + 1)
                positions[index] = (x, y)

        edge = hex_to_rgba(self.theme.colors.border)
        for i, node in enumerate(nodes):
            parent = node.get("parent")
            if isinstance(parent, int) and parent in positions and i in positions:
                draw.line((positions[parent], positions[i]), fill=edge, width=max(2, radius // 8))
        font = self.font_manager.get_font(FontFamily.MONO, FontStyle.BOLD, max(12, radius // 2))
        for i, node in enumerate(nodes):
            x, y = positions[i]
            fill = hex_to_rgba(getattr(self.theme.colors, node.get("color", "surface"), self.theme.colors.surface))
            draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill=fill, outline=edge, width=2)
            label = str(node.get("value", ""))
            box = draw.textbbox((0, 0), label, font=font)
            draw.text((x-(box[2]-box[0])//2, y-(box[3]-box[1])//2), label, font=font,
                      fill=hex_to_rgba(self.theme.colors.text_primary))

    def _draw_animated_object(self, frame: Image.Image, draw: ImageDraw.Draw, obj_id: str, timeline: KeyframeTimeline, frame_number: int):
        """Draw an animated object."""
        state = timeline.get_all_values(frame_number)
        if not state:
            return

        # Get object properties
        x = state.get("x", 0)
        y = state.get("y", 0)
        opacity = state.get("opacity", 1.0)
        scale = state.get("scale", 1.0)
        rotation = state.get("rotation", 0)

        # Get object content (would be stored in timeline metadata)
        obj_content = getattr(timeline, 'content', {})

        # Apply transform and draw
        # This is simplified - full implementation would handle nested transforms
        pass

    def _apply_camera_transform(self, frame: Image.Image, state) -> Image.Image:
        """Apply camera transformation (pan, zoom, rotate)."""
        a, b, c, d, tx, ty = state.get_view_matrix()
        determinant = a * d - b * c
        if abs(determinant) < 1e-9:
            return frame
        # Pillow expects output-to-input affine coefficients; invert the camera
        # world-to-screen matrix so the viewport is resampled in the right direction.
        inverse = (d / determinant, -c / determinant, (c * ty - d * tx) / determinant,
                   -b / determinant, a / determinant, (b * tx - a * ty) / determinant)
        return frame.transform(
            frame.size, Image.Transform.AFFINE, inverse,
            resample=Image.Resampling.BICUBIC,
            fillcolor=hex_to_rgba(self.theme.colors.background),
        )


def render_segment_frames(
    image_path: str,
    actions: List[Dict],
    total_frames: int,
    fps: int,
    width: int,
    height: int,
    output_path: str,
    preset: str,
    crf: int,
    theme_name: str = "midnight_technology",
    theme_overrides: Optional[Dict[str, str]] = None,
    math_step_count: int = 0,
    code_layout: Optional[Dict] = None,
):
    """
    Render a scene segment to video file.

    This is the main entry point called by the render pipeline.
    """
    # Load base image
    base_image = Image.open(image_path).convert("RGBA")

    # Get theme
    theme = get_theme(theme_name)
    if theme_overrides:
        from dataclasses import replace

        color_fields = {
            "bg_1": "background", "bg_2": "surface", "bg_3": "surface_elevated",
            "text_primary": "text_primary", "text_secondary": "text_secondary", "text_muted": "text_muted",
            "accent_1": "primary", "accent_2": "secondary", "accent_3": "accent",
            "accent_4": "highlight", "success": "success", "error": "danger",
            "highlight": "highlight",
        }
        colors = {
            target: theme_overrides[source]
            for source, target in color_fields.items()
            if source in theme_overrides
        }
        if colors:
            theme = replace(theme, colors=replace(theme.colors, **colors))

    # Get design tokens
    tokens = get_scaled_tokens((width, height))

    # Build composition for first scene (simplified)
    from engine.design import Rect
    canvas = Rect(0, 0, width, height)
    resolved = resolve_preset("concept_intro", canvas, theme_name, VisualDensity.BALANCED)
    composition = build_composition_for_template("concept_intro", canvas, theme_name, VisualDensity.BALANCED)

    # Create render context
    context = RenderContext(
        width=width,
        height=height,
        fps=fps,
        theme_name=theme_name,
        density="balanced",
        design_tokens={
            "spacing": {
                "xs": tokens["spacing"].xs,
                "sm": tokens["spacing"].sm,
                "md": tokens["spacing"].md,
                "lg": tokens["spacing"].lg,
                "xl": tokens["spacing"].xl,
            },
            "typography": {
                "hero": tokens["typography"].hero_title,
                "section": tokens["typography"].section_heading,
                "main": tokens["typography"].main_heading,
                "body": tokens["typography"].body,
                "supporting": tokens["typography"].supporting,
                "caption": tokens["typography"].caption,
                "label": tokens["typography"].label,
                "code": tokens["typography"].supporting,
            },
        },
        theme=theme,
        composition=composition,
        canvas=canvas,
        safe_area=Rect(0, 0, width, height),  # Simplified
        math_renderer=None,  # Will be initialized if needed
        icon_registry=None,
        base_image=base_image,
        frame_count=total_frames,
        actions=actions,
        math_step_count=math_step_count,
        code_layout=code_layout,
    )

    # Initialize math renderer
    context.math_renderer = get_math_renderer()

    # Initialize icon registry
    context.icon_registry = get_icon_registry()

    # Create frame renderer
    renderer = FrameRenderer(context)

    # Parse actions into animation timelines
    object_timelines = _parse_actions_to_timelines(actions, tokens, theme, (width, height))

    for obj_id, timeline in object_timelines.items():
        renderer.register_object(obj_id, timeline)

    # Render frames
    frame_files = []
    temp_dir = Path(output_path).parent / f".frames_{Path(output_path).stem}"
    temp_dir.mkdir(exist_ok=True)

    try:
        for frame_num in range(total_frames):
            frame = renderer.render_frame(frame_num)
            frame_path = temp_dir / f"frame_{frame_num:06d}.png"
            frame.save(frame_path)
            frame_files.append(str(frame_path))

        # Encode to video
        _encode_frames_to_video(frame_files, output_path, fps, preset, crf, width, height)

    finally:
        # Cleanup
        for f in frame_files:
            Path(f).unlink(missing_ok=True)
        temp_dir.rmdir()


def _parse_actions_to_timelines(actions: List[Dict], tokens: Dict, theme: Any, resolution: Tuple[int, int]) -> Dict[str, KeyframeTimeline]:
    """Parse timeline actions into keyframe timelines."""
    from engine.animation import KeyframeTimeline

    timelines = {}

    for action in actions:
        target = action.get("target", "")
        if not target:
            continue

        obj_id = target.split(".")[0] if "." in target else target
        prop = target.split(".")[1] if "." in target else "opacity"

        if obj_id not in timelines:
            timelines[obj_id] = KeyframeTimeline()

        timeline = timelines[obj_id]

        start_frame = action.get("start_frame", 0)
        duration_frames = action.get("duration_frames", 30)
        easing = action.get("easing", "ease_in_out")

        # Get property type
        prop_type = PropertyType.NUMBER
        if prop in ("opacity", "scale"):
            prop_type = PropertyType.NUMBER
        elif prop in ("x", "y", "position"):
            prop_type = PropertyType.NUMBER
        elif prop == "rotation":
            prop_type = PropertyType.ANGLE
        elif prop == "color":
            prop_type = PropertyType.COLOR

        # Parse keyframes from action
        if "keyframes" in action:
            for kf in action["keyframes"]:
                frame = kf.get("frame", start_frame)
                value = kf.get("value", 1.0)
                kf_easing = kf.get("easing", easing)
                timeline.set_keyframe(prop, frame, value, kf_easing, prop_type)
        else:
            # Default: animate from 0 to 1 (for opacity/scale) or from current to target
            from_value = action.get("from", 0.0 if prop in ("opacity", "scale") else 0)
            to_value = action.get("to", 1.0 if prop in ("opacity", "scale") else 100)

            timeline.set_keyframe(prop, start_frame, from_value, "linear", prop_type)
            timeline.set_keyframe(prop, start_frame + duration_frames, to_value, easing, prop_type)

    return timelines


def _encode_frames_to_video(frame_files: List[str], output_path: str, fps: int, preset: str, crf: int, width: int, height: int):
    """Encode frame images to video using FFmpeg."""
    import subprocess
    import re

    if not frame_files:
        raise ValueError("Cannot encode a scene with no frames")

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    match = re.fullmatch(r"(.*?)(\d+)(\.[^.]+)", Path(frame_files[0]).name)
    if not match:
        raise ValueError(f"Frame sequence has no numeric image suffix: {frame_files[0]}")
    prefix, digits, extension = match.groups()
    start_number = int(digits)
    expected_paths = [
        Path(frame_files[0]).with_name(f"{prefix}{start_number + i:0{len(digits)}d}{extension}")
        for i in range(len(frame_files))
    ]
    if [Path(path) for path in frame_files] != expected_paths:
        raise ValueError("Frame sequence must be contiguous, ordered, and share one directory")

    pattern = str(Path(frame_files[0]).parent / f"{prefix}%0{len(digits)}d{extension}")
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "image2", "-framerate", str(fps), "-start_number", str(start_number),
        "-i", pattern, "-frames:v", str(len(frame_files)), "-fps_mode", "passthrough",
        "-c:v", "ffv1", "-level", "3", "-pix_fmt", "yuv420p", str(output_path)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        output.unlink(missing_ok=True)
        raise RuntimeError(f"FFmpeg encoding failed for {output_path}: {result.stderr[-3000:]}")


__all__ = [
    "RenderContext", "FrameRenderer", "render_segment_frames",
    "_parse_actions_to_timelines", "_encode_frames_to_video",
]
