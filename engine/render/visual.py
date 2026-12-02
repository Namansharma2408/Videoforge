
"""
VideoForge Visual Renderer v2.0

Professional visual rendering using the centralized design system.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Optional, Tuple, List, Any

from PIL import Image, ImageDraw, ImageFont, ImageFilter

from engine.design import (
    get_theme,
    ThemeName,
    get_scaled_tokens,
    resolve_preset,
    build_composition_for_template,
    VisualDensity,
    Rect,
    hex_to_rgba,
    get_font_manager,
    FontFamily,
    FontStyle,
)

from engine.icons import get_icon_registry, get_icon_or_fallback, IconCategory
from engine.math import get_math_renderer, MathFormula, MathStyle
from engine.render.data_viz import render_chart, ChartConfig, ChartType, DataSeries


def _pillow_font(font: Any):
    """Unwrap VideoForge FontFace objects without unwrapping Pillow fonts."""
    # FontFace has metadata that native Pillow fonts do not have.
    if (
        hasattr(font, "family")
        and hasattr(font, "ascent")
        and hasattr(font, "descent")
        and hasattr(font, "font")
    ):
        return font.font

    # Already a native Pillow font: leave it untouched.
    return font


def _font_size(font: Any) -> int:
    """Get the effective font size from a FontFace or Pillow font."""
    pillow_font = _pillow_font(font)
    return int(getattr(pillow_font, "size", getattr(font, "size", 12)))


def _resolve_theme(preset: str) -> ThemeName:
    """Resolve a theme name safely, falling back to the default theme."""
    try:
        return ThemeName(preset)
    except (ValueError, TypeError):
        return ThemeName.MIDNIGHT_TECHNOLOGY


# Pygments token classes mapped to the palette used by the landscape card.
# The renderer stays readable on a dark surface without pulling in a full
# editor theme. More specific classes come first so they win the lookup.
_LANDSCAPE_TOKEN_COLORS = {
    "Comment": "#8B949E",
    "Literal.String.Doc": "#8B949E",
    "Literal.String": "#A5D6FF",
    "Literal.Number": "#79C0FF",
    "Keyword": "#FF7B72",
    "Name.Builtin.Pseudo": "#79C0FF",
    "Name.Builtin": "#79C0FF",
    "Name.Function": "#D2A8FF",
    "Name.Class": "#D2A8FF",
    "Name.Decorator": "#D2A8FF",
    "Name": "#E6EDF3",
    "Operator": "#FF7B72",
    "Punctuation": "#C9D1D9",
    "Error": "#FF7B72",
    "Text": "#C9D1D9",
}


def _token_colour(token_type: Any, token_module: Any) -> str:
    """Resolve the palette colour for a Pygments token type."""
    for key, colour in _LANDSCAPE_TOKEN_COLORS.items():
        parent = token_module
        for part in key.split("."):
            parent = getattr(parent, part, None)
            if parent is None:
                break
        if parent is not None and token_type in parent:
            return colour
    return _LANDSCAPE_TOKEN_COLORS["Text"]


def _highlight_python(source: str, language: str = "python") -> List[List[Tuple[str, str]]]:
    """Return per-line token runs for a Python snippet.

    Each run is a ``(text, colour)`` pair. Notebook cells use the IPython
    lexer so cell magics such as ``%timeit`` are highlighted instead of being
    flagged as errors. When Pygments is unavailable the whole line falls back
    to the plain body colour, so the card still renders.
    """
    plain = [[(line, _LANDSCAPE_TOKEN_COLORS["Text"])] for line in source.splitlines()]
    try:
        from pygments import lex
        from pygments.lexers import get_lexer_by_name
        from pygments.token import Token
    except Exception:
        return plain

    try:
        lexer = get_lexer_by_name("ipython" if language == "notebook" else "python")
    except Exception:
        lexer = None

    runs: List[List[Tuple[str, str]]] = []
    current: List[Tuple[str, str]] = []
    try:
        for token_type, value in lex(source, lexer):
            colour = _token_colour(token_type, Token)
            for index, part in enumerate(value.split("\n")):
                if index:
                    runs.append(current)
                    current = []
                if part:
                    current.append((part, colour))
    except Exception:
        return plain
    runs.append(current)
    # A trailing newline produces one empty run; drop it so the line numbers
    # in the card match the source lines exactly.
    while len(runs) > 1 and not runs[-1]:
        runs.pop()
    return runs


def _render_landscape_card(
    scene: Dict,
    theme_spec: Dict,
    width: int,
    height: int,
    out: str | Path,
    index: int = 0,
    theme_name: ThemeName = None,
) -> Path:
    """Render a 16:9 scene card for long-form tutorials.

    Landscape deliveries need a different composition from the vertical reel
    card: a wide header, a code panel that can hold real source lines, and an
    output column that shows what the code prints. The reel card stacks
    everything in the middle of a tall frame, which wastes a 16:9 canvas and
    truncates tutorial code.
    """
    theme = get_theme(theme_name)
    palette = theme.colors
    overrides = theme_spec.get("overrides", {}) if isinstance(theme_spec, dict) else {}

    bg = overrides.get("bg_1", palette.background)
    panel = overrides.get("bg_2", palette.surface)
    fg = overrides.get("text_primary", palette.text_primary)
    muted = overrides.get("text_secondary", palette.text_secondary)
    primary = overrides.get("accent_1", palette.primary)
    accent = overrides.get("accent_2", palette.accent)

    content = scene.get("content", {}) or {}
    template = scene.get("template", "concept_intro")

    image = Image.new("RGBA", (width, height), hex_to_rgba(bg))
    from engine.design.gradients import render_linear_gradient, get_theme_gradients

    gradients = get_theme_gradients(theme_name.value)
    if gradients and "bg_1" not in overrides:
        image.alpha_composite(render_linear_gradient(width, height, gradients["hero"]))
    draw = ImageDraw.Draw(image)

    scale = width / 1920.0
    fm = get_font_manager()

    def mono(size: int, style=FontStyle.REGULAR):
        return _pillow_font(fm.get_font(FontFamily.MONO, style, int(size)))

    def sans(size: int, style=FontStyle.REGULAR):
        return _pillow_font(fm.get_font(FontFamily.SANS, style, int(size)))

    def display(size: int, style=FontStyle.BOLD):
        return _pillow_font(fm.get_font(FontFamily.DISPLAY, style, int(size)))

    margin = int(72 * scale)
    inner_width = width - 2 * margin

    # ------------------------------------------------------------------
    # Header: chapter marker and scene title.
    # ------------------------------------------------------------------
    chapter = str(scene.get("chapter") or "").strip()
    title = str(
        content.get("title")
        or content.get("term")
        or content.get("question")
        or content.get("headline")
        or content.get("rule")
        or content.get("story")
        or template.replace("_", " ").title()
    )

    header_top = int(44 * scale)
    chip_font = sans(22 * scale, FontStyle.MEDIUM)
    chip_height = int(34 * scale)
    if chapter:
        chip_text = chapter.upper()
        chip_width = int(draw.textbbox((0, 0), chip_text, font=chip_font)[2]) + int(28 * scale)
        draw.rounded_rectangle(
            (margin, header_top, margin + chip_width, header_top + chip_height),
            radius=chip_height // 2,
            fill=(*hex_to_rgba(primary)[:3], 46),
            outline=(*hex_to_rgba(primary)[:3], 190),
            width=max(1, int(2 * scale)),
        )
        draw.text(
            (margin + int(14 * scale), header_top + int(7 * scale)),
            chip_text,
            font=chip_font,
            fill=hex_to_rgba(accent),
        )

    title_top = header_top + chip_height + int(26 * scale)
    title_font = display(52 * scale)
    title_lines = _wrap_text(draw, title, title_font, inner_width)
    while len(title_lines) > 2 and title_font.size > int(34 * scale):
        title_font = display(title_font.size - 3)
        title_lines = _wrap_text(draw, title, title_font, inner_width)
    for line in title_lines[:2]:
        draw.text((margin, title_top), line, font=title_font, fill=hex_to_rgba(fg))
        title_top += title_font.size + int(10 * scale)

    rule_y = title_top + int(10 * scale)
    draw.rounded_rectangle(
        (margin, rule_y, margin + int(120 * scale), rule_y + max(3, int(6 * scale))),
        radius=3,
        fill=hex_to_rgba(accent),
    )

    body_top = rule_y + int(34 * scale)
    # Leave room under the panels for the burned-in caption strip.
    body_bottom = int(height * 0.87)
    body_height = body_bottom - body_top

    # ------------------------------------------------------------------
    # Body: code and output side by side, or one wide content panel.
    # ------------------------------------------------------------------
    code_lines = content.get("code")
    output_lines = content.get("output")
    notes = content.get("notes")
    line_boxes: List[Dict[str, float]] = []

    code_panel_width = 0
    if code_lines and body_height > int(200 * scale):
        code_panel_width = int(inner_width * 0.60)

    if code_panel_width and content.get("output_layout") == "below" and output_lines:
        gap = int(20 * scale)
        output_height = int(body_height * 0.27)
        code_height = body_height - output_height - gap
        code_panel_width = inner_width
        code_box = (margin, body_top, margin + inner_width, body_top + code_height)
        output_box = (margin, code_box[3] + gap, margin + inner_width, body_bottom)
    elif code_panel_width:
        gap = int(28 * scale)
        output_width = inner_width - code_panel_width - gap
        code_box = (margin, body_top, margin + code_panel_width, body_bottom)
        output_box = (
            margin + code_panel_width + gap,
            body_top,
            margin + code_panel_width + gap + output_width,
            body_bottom,
        )
    else:
        code_box = (margin, body_top, margin + inner_width, body_bottom)
        output_box = None

    def draw_panel(box, fill_alpha=236):
        draw.rounded_rectangle(
            box,
            radius=int(22 * scale),
            fill=(*hex_to_rgba(panel)[:3], fill_alpha),
            outline=(*hex_to_rgba(primary)[:3], 120),
            width=max(1, int(2 * scale)),
        )

    def panel_header(box, label, colour):
        x0, y0, x1, _ = box
        label_font = sans(20 * scale, FontStyle.MEDIUM)
        draw.text((x0 + int(26 * scale), y0 + int(18 * scale)), label.upper(),
                  font=label_font, fill=hex_to_rgba(colour))
        line_y = y0 + int(52 * scale)
        draw.line((x0 + int(26 * scale), line_y, x1 - int(26 * scale), line_y),
                  fill=(*hex_to_rgba(primary)[:3], 110), width=max(1, int(1 * scale)))
        return line_y

    if code_panel_width:
        draw_panel(code_box)
        draw_panel(output_box)

        header_y = panel_header(code_box, str(content.get("filename") or content.get("language") or "code"), accent)

        # Code body: shrink the mono font until the longest line fits.
        source_lines = [str(line) for line in (code_lines if isinstance(code_lines, list) else str(code_lines).splitlines())]
        inner_x = code_box[0] + int(26 * scale)
        inner_w = code_box[2] - code_box[0] - int(52 * scale)
        gutter_w = int(58 * scale)

        code_size = int(26 * scale)
        while code_size > int(15 * scale):
            probe = mono(code_size)
            widest = max((draw.textbbox((0, 0), line, font=probe)[2] for line in source_lines), default=0)
            if widest <= inner_w - gutter_w:
                break
            code_size -= 1

        code_font = mono(code_size)
        line_step = int(code_size * 1.55)
        available = code_box[3] - header_y - int(34 * scale)
        max_lines = max(1, int(available // line_step))
        highlighted = _highlight_python("\n".join(source_lines), str(content.get("language") or "python"))
        visible = highlighted[:max_lines]
        # Centre the snippet inside the panel so a short cell does not sit
        # against the top edge while a long one still uses the full height.
        block_height = len(visible) * line_step
        y = header_y + int(22 * scale) + max(0, (available - block_height) // 2)
        number_font = mono(int(code_size * 0.78))
        line_boxes=[]
        for index_line, line_runs in enumerate(visible, 1):
            draw.text((inner_x, y), f"{index_line:02d}", font=number_font, fill=hex_to_rgba(muted))
            x = inner_x + gutter_w
            for text, colour in line_runs:
                draw.text((x, y), text, font=code_font, fill=hex_to_rgba(colour))
                x += draw.textlength(text, font=code_font)
            line_boxes.append({"y0": y, "y1": y + int(code_size * 1.35),
                               "x0": inner_x, "x1": x})
            y += line_step

        # Output column.
        out_header_y = panel_header(output_box, "output", accent)
        out_x = output_box[0] + int(26 * scale)
        out_w = output_box[2] - output_box[0] - int(52 * scale)
        out_font = mono(int(24 * scale))
        out_y = out_header_y + int(22 * scale)
        out_step = int(24 * scale * 1.5)

        output_text = ""
        if isinstance(output_lines, list):
            output_text = "\n".join(str(line) for line in output_lines)
        elif output_lines:
            output_text = str(output_lines)
        elif isinstance(notes, dict):
            output_text = "\n".join(f"{key}: {value}" for key, value in notes.items())
        elif notes:
            output_text = str(notes)

        if output_text.strip():
            output_lines_wrapped=[]
            for line in output_text.splitlines():
                output_lines_wrapped.extend(_wrap_text(draw, line, out_font, out_w)[:3])
            block_height=len(output_lines_wrapped)*out_step
            out_y=out_header_y+int(22*scale)+max(0,(output_box[3]-out_header_y-int(44*scale)-block_height)//2)
            for wrapped in output_lines_wrapped:
                if out_y > output_box[3] - int(30 * scale):
                    break
                draw.text((out_x, out_y), wrapped, font=out_font, fill=hex_to_rgba(fg))
                out_y += out_step
        else:
            body_font = sans(24 * scale)
            summary = next(
                (
                    str(content[key])
                    for key in ("meaning", "definition", "explanation", "text", "subtitle")
                    if content.get(key)
                ),
                "",
            )
            for line in _wrap_text(draw, summary, body_font, out_w):
                if out_y > output_box[3] - int(30 * scale):
                    break
                draw.text((out_x, out_y), line, font=body_font, fill=hex_to_rgba(fg))
                out_y += int(30 * scale)
    else:
        draw_panel(code_box)
        header_y = panel_header(code_box, template.replace("_", " "), accent)
        body_font = sans(30 * scale)
        blocks: List[str] = []
        for key in ("meaning", "definition", "subtitle", "example", "text", "explanation", "rule", "answer", "story"):
            if content.get(key):
                blocks.append(str(content[key]))
        for key in ("items", "steps", "points", "rows", "options", "branches", "statements", "commands", "values"):
            value = content.get(key)
            if isinstance(value, list):
                for item in value[:7]:
                    if isinstance(item, dict):
                        label = item.get("title") or item.get("text") or item.get("label") or ""
                        detail = item.get("detail") or item.get("reason") or ""
                        blocks.append(f"• {label}" + (f" — {detail}" if detail else ""))
                    else:
                        blocks.append(f"• {item}")

        text_width = inner_width - int(60 * scale)
        line_step = int(42 * scale)
        wrapped_blocks = [_wrap_text(draw, block, body_font, text_width)[:3] for block in blocks]
        total_height = sum(len(lines) for lines in wrapped_blocks) * line_step
        y = header_y + int(26 * scale) + max(0, (body_bottom - header_y - int(50 * scale) - total_height) // 2)
        for lines in wrapped_blocks:
            for line in lines:
                if y > body_bottom - int(24 * scale):
                    break
                draw.text((code_box[0] + int(30 * scale), y), line, font=body_font, fill=hex_to_rgba(fg))
                y += line_step

    # ------------------------------------------------------------------
    # Footer strip: reserved for the playback progress indicator that the
    # frame renderer draws on every frame.
    # ------------------------------------------------------------------
    out_path = Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    image.convert("RGB").save(out_path)

    # Publish the code line geometry so the frame renderer can highlight the
    # line that the narration is currently discussing.
    if line_boxes:
        layout = {
            "lines": line_boxes,
            "panel_color": panel,
            "accent": accent,
            "text_color": fg,
        }
        Path(str(out_path) + ".layout.json").write_text(json.dumps(layout), encoding="utf-8")

    return out_path


def _asset_image(
    asset_id: str,
    size: Tuple[int, int],
) -> Optional[Image.Image]:
    """Load and resize an asset image."""
    try:
        from engine.assets.manifest import resolve_asset_file

        path = resolve_asset_file(asset_id)
        if path is None:
            return None

        if path.suffix.lower() == ".svg":
            import cairosvg
            import io

            raw = cairosvg.svg2png(
                url=str(path),
                output_width=size[0],
                output_height=size[1],
            )
            source = Image.open(io.BytesIO(raw)).convert("RGBA")
        else:
            source = Image.open(path).convert("RGBA")

        source.thumbnail(size, Image.Resampling.LANCZOS)
        return source

    except Exception:
        return None


def _draw_template_content(
    draw: ImageDraw.ImageDraw,
    canvas: Image.Image,
    template: str,
    content: Dict,
    x: int,
    y: int,
    maxw: int,
    height: int,
    width: int,
    theme,
    tokens: Dict,
    fonts: Dict,
    colors: Dict,
) -> bool:
    """Draw template-specific content.

    Returns False when generic content rendering should be used.
    """
    return False


def _render_reel_card(scene: Dict, theme_spec: Dict, width: int, height: int,
                      out: str | Path, index: int, theme_name: ThemeName) -> Path:
    """Render an editorial 9:16 scene card with template-aware content."""
    theme = get_theme(theme_name)
    palette = theme.colors
    overrides = theme_spec.get("overrides", {})
    bg = overrides.get("bg_1", palette.background)
    panel = overrides.get("bg_2", palette.surface)
    fg = overrides.get("text_primary", palette.text_primary)
    muted = overrides.get("text_secondary", palette.text_secondary)
    main = overrides.get("accent_1", palette.primary)
    accent = overrides.get("accent_2", palette.accent)
    content = scene.get("content", {}) or {}
    template = scene.get("template", "concept_intro")
    image = Image.new("RGBA", (width, height), hex_to_rgba(bg))

    # A quiet vertical gradient with soft colored light keeps contrast while
    # giving the reel depth. The glow layer is blurred before compositing.
    from engine.design.gradients import render_linear_gradient, get_theme_gradients
    gradients = get_theme_gradients(theme_name.value)
    if gradients and "bg_1" not in overrides:
        image.alpha_composite(render_linear_gradient(width, height, gradients["hero"]))
    glow = Image.new("RGBA", image.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    glow_rgb = hex_to_rgba(main)[:3]
    gd.ellipse((int(width*.42), int(height*.22), int(width*1.14), int(height*.57)),
               fill=(*glow_rgb, 48))
    gd.ellipse((-int(width*.55), int(height*.62), int(width*.5), int(height*.95)),
               fill=(*glow_rgb, 24))
    glow = glow.filter(ImageFilter.GaussianBlur(max(24, width//12)))
    image = Image.alpha_composite(image, glow)
    draw = ImageDraw.Draw(image)

    scale = width / 1080
    margin = int(76 * scale)
    fm = get_font_manager()
    fonts = {
        "hero": _pillow_font(fm.get_font(FontFamily.DISPLAY, FontStyle.BOLD, int(116*scale))),
        "title": _pillow_font(fm.get_font(FontFamily.DISPLAY, FontStyle.SEMIBOLD, int(78*scale))),
        "body": _pillow_font(fm.get_font(FontFamily.SANS, FontStyle.REGULAR, int(48*scale))),
        "label": _pillow_font(fm.get_font(FontFamily.SANS, FontStyle.SEMIBOLD, int(27*scale))),
        "code": _pillow_font(fm.get_font(FontFamily.MONO, FontStyle.MEDIUM, int(42*scale))),
    }
    fg_rgba, muted_rgba, accent_rgba = map(hex_to_rgba, (fg, muted, accent))
    title = str(content.get("title") or content.get("term") or content.get("question")
                or content.get("headline") or content.get("word") or content.get("rule")
                or template.replace("_", " ").title())
    from engine.render import reel_items
    chip_label = None
    if not any(content.get(k) for k in ("title", "term", "question", "headline", "word", "rule")):
        item_title = reel_items.scene_title(template, content, str(scene.get("chapter") or ""))
        if item_title:
            title = item_title
            if template != "compare_two":
                chip_label = reel_items.KIND_LABELS.get(template)
    title_font = fonts["hero"] if len(title) < 12 else fonts["title"]

    def centered(text: str, y: int, font, color, max_width: int, line_gap: int = 8) -> int:
        lines = _wrap_text(draw, text, font, max_width)
        box = draw.textbbox((0, 0), "Ag", font=font)
        line_height = max(1, box[3] - box[1]) + line_gap
        for line in lines:
            bb = draw.textbbox((0, 0), line, font=font)
            draw.text(((width - (bb[2]-bb[0]))//2, y), line, font=font, fill=color)
            y += line_height
        return y

    # Scene cards retain their chapter label. Thumbnails omit the repeated
    # VideoForge branding so the topic itself leads the artwork.
    show_chapter = scene.get("show_chapter", True)
    if show_chapter:
        brand_y = int(height * .115)
        brand = str(chip_label or scene.get("chapter") or "VIDEO FORGE").upper()
        draw.rounded_rectangle((margin, brand_y, width-margin, brand_y+58*scale),
                               radius=int(30*scale), fill=panel,
                               outline=(*hex_to_rgba(main)[:3], 180), width=max(1, int(2*scale)))
        bb = draw.textbbox((0, 0), brand, font=fonts["label"])
        draw.text(((width-(bb[2]-bb[0]))//2, brand_y+14*scale), brand,
                  font=fonts["label"], fill=accent_rgba)

    title_y = int(height * (.205 if show_chapter else .115))
    title_lines = _wrap_text(draw, title, title_font, width-2*margin)
    while len(title_lines) > 2 and title_font.size > int(36*scale):
        title_font = _pillow_font(fm.get_font(FontFamily.DISPLAY, FontStyle.SEMIBOLD, title_font.size-4))
        title_lines = _wrap_text(draw, title, title_font, width-2*margin)
    title_end = centered(title, title_y, title_font, fg_rgba, width-2*margin)
    rule_y = max(int(height * .315), title_end+int(24*scale))
    draw.rounded_rectangle((width*.36, rule_y, width*.64, rule_y+8*scale),
                           radius=5*scale, fill=accent_rgba)

    # Keep the shared card bounds stable across templates so cue traces align
    # exactly with the surface while content uses the space it needs.
    card_top, card_bottom = int(height*.375), int(height*.795)
    card_box = (margin, card_top, width-margin, card_bottom)
    draw.rounded_rectangle(card_box, radius=int(42*scale), fill=(*hex_to_rgba(panel)[:3], 238),
                           outline=(*hex_to_rgba(main)[:3], 190), width=max(1, int(2*scale)))
    inner_x, inner_w = margin+int(48*scale), width-2*(margin+int(48*scale))
    empty_card = image.copy()
    reveal_boxes = []

    # Template-aware code block, with a legible header and real source lines.
    code = content.get("code")
    if template in {"code_walkthrough", "code_trace", "terminal_demo"} and code:
        code_lines = code if isinstance(code, list) else str(code).splitlines()
        header = str(content.get("filename") or content.get("language") or "CODE").upper()
        draw.ellipse((inner_x, card_top+int(34*scale), inner_x+12*scale, card_top+int(46*scale)), fill=accent_rgba)
        draw.text((inner_x+24*scale, card_top+int(24*scale)), header,
                  font=fonts["label"], fill=muted_rgba)
        divider_y = card_top+int(80*scale)
        draw.line((inner_x, divider_y, width-margin-int(48*scale), divider_y),
                  fill=hex_to_rgba(main), width=max(1, int(2*scale)))
        output_lines = content.get("output") or []
        stack_output = content.get("output_layout") == "below" and output_lines
        output_top = card_bottom-int(238*scale) if stack_output else card_bottom
        code_area = output_top-divider_y-int(34*scale)
        y = divider_y+int(28*scale)
        code_font = fonts["code"]
        line_step = max(int(36*scale), min(int(76*scale),
                         code_area//max(1, len(code_lines[:12]))))
        for line_no, line in enumerate(code_lines[:12], 1):
            line = str(line)
            max_code_width = inner_w-int(64*scale)
            while code_font.size > 20*scale and draw.textbbox((0,0), line, font=code_font)[2] > max_code_width:
                code_font = _pillow_font(fm.get_font(FontFamily.MONO, FontStyle.MEDIUM, code_font.size-2))
            number_font = _pillow_font(fm.get_font(FontFamily.MONO, FontStyle.REGULAR, int(26*scale)))
            draw.text((inner_x, y), f"{line_no:02d}", font=number_font, fill=muted_rgba)
            draw.text((inner_x+int(64*scale), y), line, font=code_font, fill=fg_rgba)
            y += line_step
        if stack_output:
            output_y = output_top+int(18*scale)
            draw.line((inner_x, output_top, width-margin-int(48*scale), output_top),
                      fill=hex_to_rgba(main), width=max(1, int(2*scale)))
            draw.text((inner_x, output_y), "OUTPUT", font=fonts["label"], fill=accent_rgba)
            out_font = _pillow_font(fm.get_font(FontFamily.MONO, FontStyle.REGULAR, int(27*scale)))
            output_y += int(44*scale)
            for output_line in output_lines[:4]:
                draw.text((inner_x, output_y), str(output_line)[:80], font=out_font, fill=fg_rgba)
                output_y += int(40*scale)
    elif template in reel_items.DRAWERS:
        family_map = {"sans": FontFamily.SANS, "mono": FontFamily.MONO, "display": FontFamily.DISPLAY}
        style_map = {"regular": FontStyle.REGULAR, "medium": FontStyle.MEDIUM,
                     "semibold": FontStyle.SEMIBOLD, "bold": FontStyle.BOLD}
        kit = reel_items.Kit(
            image=image, scale=scale,
            font=lambda family, style, px: _pillow_font(fm.get_font(family_map[family], style_map[style], int(px))),
            icon=lambda icon_id, size: _asset_image(icon_id, (size, size)),
            wrap=_wrap_text, fg=fg, muted=muted, main=main, soft=accent, panel=panel,
            sand=overrides.get("bg_3", palette.surface_elevated), bg=bg)
        pad = int(44*scale)
        reveal_boxes = reel_items.draw_items(
            kit, template, content, (inner_x, card_top+pad, width-margin-int(48*scale), card_bottom-pad))
        draw = ImageDraw.Draw(image)
    elif template == "recap":
        raw_points = content.get("points") or content.get("items") or []
        points = [
            str(point.get("text", "")).strip() if isinstance(point, dict) else str(point).strip()
            for point in raw_points
        ]
        points = [point for point in points if point][:6]
        if points:
            marker_x = inner_x + int(12*scale)
            text_x = inner_x + int(54*scale)
            text_width = inner_w - int(64*scale)
            available_h = card_bottom - card_top - int(96*scale)
            font_size = int(48*scale)
            line_gap = int(8*scale)
            row_gap = int(24*scale)

            # Fit every takeaway inside the card, shrinking the type only as
            # much as needed instead of silently dropping overflow text.
            while True:
                point_font = _pillow_font(fm.get_font(FontFamily.SANS, FontStyle.MEDIUM, font_size))
                glyph = draw.textbbox((0, 0), "Ag", font=point_font)
                line_h = max(1, glyph[3]-glyph[1]) + line_gap
                wrapped_points = [_wrap_text(draw, point, point_font, text_width) for point in points]
                row_heights = [len(lines)*line_h for lines in wrapped_points]
                total_h = sum(row_heights) + row_gap*max(0, len(points)-1)
                if total_h <= available_h or font_size <= int(32*scale):
                    break
                font_size -= max(1, int(2*scale))

            y = card_top + max(int(36*scale), (card_bottom-card_top-total_h)//2)
            marker_size = max(8, int(18*scale))
            for point_index, lines in enumerate(wrapped_points):
                row_y = y
                draw.ellipse((marker_x, row_y + int(12*scale), marker_x+marker_size,
                              row_y + int(12*scale)+marker_size), fill=accent_rgba)
                for line in lines:
                    draw.text((text_x, y), line, font=point_font, fill=fg_rgba)
                    y += line_h
                if point_index < len(wrapped_points)-1:
                    y += row_gap
                    draw.line((text_x, y-row_gap//2, width-margin-int(48*scale), y-row_gap//2),
                              fill=(*hex_to_rgba(main)[:3], 90), width=max(1, int(2*scale)))
        else:
            centered(str(content.get("title", "Remember the key idea")),
                     card_top+int(100*scale), fonts["body"], fg_rgba, inner_w)
    else:
        # Formula content uses the LaTeX renderer when available.
        latex = (content.get("latex") or content.get("formula") or content.get("equation")
                 or content.get("expression"))
        if not latex and isinstance(content.get("steps"), list):
            latex = [step.get("latex") or step.get("formula") or step.get("expression")
                     or ("".join(map(str, step.get("parts", []))) if isinstance(step.get("parts"), list) else None)
                     for step in content["steps"] if isinstance(step, dict)]
        if isinstance(latex, dict):
            latex = latex.get("steps") or latex.get("latex") or latex.get("expression")
        expressions = latex if isinstance(latex, list) else [latex]
        expressions = [str(expr) for expr in expressions if expr]
        formula_images = []
        math_renderer = get_math_renderer()
        for expression in expressions[:4]:
            try:
                rendered = math_renderer.render_formula(
                    MathFormula(latex=expression, style=MathStyle.DISPLAY,
                                font_size=int((48 if len(expressions) > 1 else 58)*scale)),
                    palette, (width, height))
                formula_images.append((rendered.image.convert("RGBA"), expression))
            except Exception:
                formula_images.append((None, expression))
        icon_id = None
        for key in ("icon", "asset", "left_icon", "right_icon"):
            value = content.get(key)
            if isinstance(value, str) and value.startswith("icon:"):
                icon_id = value
                break
        if icon_id:
            icon_size = int(260*scale)
            icon_image = _asset_image(icon_id, (icon_size, icon_size))
            if icon_image:
                alpha = icon_image.getchannel("A")
                tinted = Image.new("RGBA", icon_image.size, accent_rgba)
                tinted.putalpha(alpha)
                image.alpha_composite(tinted, ((width-icon_size)//2, card_top+int(48*scale)))
                draw = ImageDraw.Draw(image)
        formula_y = card_top+int(74*scale)
        for formula_image, expression in formula_images:
            if formula_image:
                glyph_box = formula_image.getchannel("A").getbbox()
                if glyph_box:
                    formula_image = formula_image.crop(glyph_box)
                formula_image.thumbnail((inner_w, int(150*scale)), Image.Resampling.LANCZOS)
                image.alpha_composite(formula_image, ((width-formula_image.width)//2, formula_y))
                formula_y += formula_image.height+int(18*scale)
                draw = ImageDraw.Draw(image)
            else:
                formula_y = centered(expression, formula_y, fonts["code"], accent_rgba, inner_w)
        description = next((str(content[k]) for k in
                            ("meaning", "definition", "description", "explanation", "example", "text")
                            if content.get(k)), "")
        text_y = card_top+int((340 if icon_id else (300 if formula_images else 88))*scale)
        centered(description, text_y, fonts["body"], fg_rgba, inner_w, int(16*scale))

    # Compact footer stays clear of platform controls; the live progress bar
    # is drawn by the frame renderer so it advances with the actual timeline.
    footer_y = int(height*.875)
    footer = str(scene.get("footer") or "A QUICK IDEA, MADE CLEAR").upper()
    bb = draw.textbbox((0,0), footer, font=fonts["label"])
    draw.text(((width-(bb[2]-bb[0]))//2, footer_y+int(28*scale)), footer,
              font=fonts["label"], fill=muted_rgba)

    out_path = Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    image.convert("RGB").save(out_path, quality=95)
    # Publish the item boxes so the frame renderer can reveal them one by one.
    if len(reveal_boxes) > 1:
        empty_path = Path(str(out_path) + ".empty.png").resolve()
        empty_card.convert("RGB").save(empty_path)
        Path(str(out_path) + ".layout.json").write_text(json.dumps(
            {"reveal": {"empty": str(empty_path), "boxes": [list(b) for b in reveal_boxes]}}), encoding="utf-8")
    return out_path


def render_card(
    scene: Dict,
    theme_spec: Dict,
    width: int,
    height: int,
    out: str | Path,
    index: int = 0,
) -> Path:
    """Render a scene card using the professional design system."""

    preset = theme_spec.get("preset", "midnight_technology")
    theme_name = _resolve_theme(preset)
    if height > width:
        return _render_reel_card(scene, theme_spec, width, height, out, index, theme_name)
    return _render_landscape_card(scene, theme_spec, width, height, out, index, theme_name)



def _wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: Any,
    max_width: int,
) -> List[str]:
    """Wrap text to fit within max_width."""

    pillow_font = _pillow_font(font)

    words = str(text).split()
    lines = []
    line = ""

    for word in words:
        candidate = (line + " " + word).strip()

        bbox = draw.textbbox(
            (0, 0),
            candidate,
            font=pillow_font,
        )

        if bbox[2] - bbox[0] <= max_width:
            line = candidate
        else:
            if line:
                lines.append(line)
            line = word

    if line:
        lines.append(line)

    return lines or [""]


def _draw_generic_content(
    draw: ImageDraw.ImageDraw,
    canvas: Image.Image,
    template: str,
    content: Dict,
    x: int,
    y: int,
    maxw: int,
    height: int,
    width: int,
    theme,
    tokens: Dict,
    fonts: Dict,
    colors: Dict,
):
    """Draw generic content blocks."""

    spacing = tokens["spacing"]

    fg_color = hex_to_rgba(colors["fg"])
    accent_color = hex_to_rgba(colors["accent"])

    blocks = []

    # Primary content fields.
    for key in (
        "meaning",
        "definition",
        "subtitle",
        "example",
        "text",
        "relation",
        "explanation",
        "answer",
        "rule",
        "story",
    ):
        if content.get(key):
            blocks.append(str(content[key]))

    # List-like fields.
    for key in (
        "items",
        "steps",
        "points",
        "rows",
        "options",
        "branches",
        "statements",
        "lines",
        "commands",
        "nodes",
        "values",
    ):
        value = content.get(key)

        if isinstance(value, list):
            for index, item in enumerate(value[:7]):
                if isinstance(item, dict):
                    label = (
                        item.get("title")
                        or item.get("text")
                        or item.get("detail")
                        or item.get("label")
                        or item.get("word")
                        or str(item)
                    )

                    detail = (
                        item.get("detail")
                        or item.get("right")
                        or item.get("reason")
                    )

                    block = f"{index + 1}. {label}"

                    if detail and str(detail) != str(label):
                        block += f" — {detail}"

                    blocks.append(block)

                else:
                    blocks.append(f"{index + 1}. {item}")

    # Code.
    if content.get("code"):
        code = content["code"]
        code_lines = code if isinstance(code, list) else str(code).splitlines()
        blocks.extend(str(line) for line in code_lines[:12])

    # Trace.
    if isinstance(content.get("trace"), list):
        for step in content["trace"][:5]:
            block = f"Line {step.get('line')}: {step.get('set', {})}"

            if step.get("output"):
                block += f" → {step['output']}"

            blocks.append(block)

    # Generated steps.
    if isinstance(content.get("generated_steps"), list):
        for index, step in enumerate(content["generated_steps"][:5]):
            block = f"Step {index + 1}: {step.get('values', [])}"

            if step.get("output"):
                block += f" — {step['output']}"

            blocks.append(block)

    # Before / after.
    if content.get("before") or content.get("after"):
        blocks.extend(
            [
                "BEFORE",
                str(content.get("before", "")),
                "AFTER",
                str(content.get("after", "")),
            ]
        )

    if not blocks:
        blocks = [str(content.get("description", ""))]

    body_font = fonts["body"]
    code_font = fonts["code"]

    body_pillow_font = _pillow_font(body_font)
    code_pillow_font = _pillow_font(code_font)

    code = content.get("code", [])
    code_lines = code if isinstance(code, list) else str(code).splitlines()

    # Render blocks.
    for block in blocks[:9]:
        is_code = (
            block in code_lines
            or block in {"BEFORE", "AFTER"}
            or block.startswith("Line ")
            or block.startswith("Step ")
        )

        font_face = code_font if is_code else body_font
        pillow_font = code_pillow_font if is_code else body_pillow_font
        fill = accent_color if is_code else fg_color

        wrapped = _wrap_text(draw, block, pillow_font, maxw)

        for line in wrapped[:3]:
            if y > height * 0.82:
                break

            draw.text(
                (x, y),
                line,
                font=pillow_font,
                fill=fill,
            )

            y += _font_size(font_face) + spacing.xs

        y += spacing.sm


def render_thumbnail(
    config: Dict,
    theme_spec: Dict,
    out: str | Path,
    title: str = "",
    resolution: Optional[Tuple[int, int]] = None,
) -> Path:
    """Render video thumbnail using the design system."""

    preset = theme_spec.get("preset", "midnight_technology")
    theme_name = _resolve_theme(preset)
    width, height = resolution or (1080, 1920)
    text = str(config.get("text") or title or "VideoForge")
    if height > width:
        return _render_reel_card(
            {"template": config.get("template", "concept_intro"), "show_chapter": False,
             "content": {"title": text, "meaning": title if title and title != text else "",
                         "icon": config.get("icon")}},
            theme_spec, width, height, out, 0, theme_name,
        )

    # Keep a 16:9 poster for explicitly requested landscape renders.
    width, height = 1280, 720
    theme = get_theme(theme_name)
    overrides = theme_spec.get("overrides", {}) if isinstance(theme_spec, dict) else {}
    background = overrides.get("bg_1", theme.colors.background)
    surface = overrides.get("bg_2", theme.colors.surface)
    primary = overrides.get("accent_1", theme.colors.primary)
    accent = overrides.get("accent_2", theme.colors.accent)
    text_primary = overrides.get("text_primary", theme.colors.text_primary)
    image = Image.new("RGBA", (width, height), hex_to_rgba(background))
    from engine.design.gradients import render_linear_gradient, get_theme_gradients
    if "bg_1" not in overrides:
        image.alpha_composite(render_linear_gradient(width, height, get_theme_gradients(theme_name.value)["hero"]))
    draw = ImageDraw.Draw(image)
    margin = 72
    draw.rounded_rectangle((margin, 54, width-margin, height-54), radius=36,
                           fill=(*hex_to_rgba(surface)[:3], 232),
                           outline=(*hex_to_rgba(primary)[:3], 140), width=2)
    fm = get_font_manager()
    title_font = _pillow_font(fm.get_font(FontFamily.DISPLAY, FontStyle.BOLD, 82))
    lines = _wrap_text(draw, text, title_font, width-2*margin-80)[:2]
    y = 280-(len(lines)-1)*48
    for line in lines:
        bb = draw.textbbox((0,0), line, font=title_font)
        draw.text(((width-(bb[2]-bb[0]))//2, y), line, font=title_font, fill=text_primary)
        y += 100
    draw.rounded_rectangle((width*.40, 540, width*.60, 552), radius=6, fill=accent)
    out_path = Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    image.convert("RGB").save(out_path, quality=95)
    return out_path

__all__ = [
    "render_card",
    "render_thumbnail",
]
