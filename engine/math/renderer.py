"""
VideoForge Math Renderer

High-level math rendering with caching, layout, and animation support.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from enum import Enum
import hashlib
import json

from PIL import Image

from .latex import LatexRenderer, LatexConfig, LatexResult, get_latex_renderer
from ..icons.loader import get_svg_processor
from ..design.typography import get_font_manager, FontFamily, FontStyle
from ..design.tokens import get_scaled_tokens


class MathStyle(str, Enum):
    INLINE = "inline"
    DISPLAY = "display"
    NUMBERED = "numbered"


class MathAlignment(str, Enum):
    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"
    ALIGN_EQUAL = "align_equal"


@dataclass
class MathFormula:
    """A mathematical formula with metadata."""
    latex: str
    style: MathStyle = MathStyle.INLINE
    label: str = ""
    color: str = "text_primary"
    background: str = "transparent"
    font_size: int = 24  # At 1080p
    alignment: MathAlignment = MathAlignment.CENTER

    def cache_key(self) -> str:
        """Generate cache key."""
        data = f"latex-v2:{self.latex}:{self.style.value}:{self.color}:{self.background}:{self.font_size}:{self.alignment.value}"
        return hashlib.sha256(data.encode()).hexdigest()[:32]


@dataclass
class RenderedFormula:
    """Rendered formula with image and metadata."""
    formula: MathFormula
    image: Image.Image
    svg_content: str
    width: int
    height: int
    baseline: int  # Distance from top to baseline
    cache_key: str


@dataclass
class MathDerivation:
    """Multi-step mathematical derivation."""
    steps: List[MathFormula]
    align_at: str = "="  # Character to align at
    column_spacing: int = 20
    row_spacing: int = 10


@dataclass
class RenderedDerivation:
    """Rendered derivation."""
    steps: List[RenderedFormula]
    total_width: int
    total_height: int
    alignment_offsets: List[int]  # X offset for each step


class MathRenderer:
    """Renders mathematical formulas and derivations."""

    def __init__(self, latex_renderer: Optional[LatexRenderer] = None,
                 cache_dir: Optional[Path] = None):
        self.latex = latex_renderer or get_latex_renderer()
        self.cache_dir = cache_dir or Path("data/cache/math")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._render_cache: Dict[str, RenderedFormula] = {}
        self._derivation_cache: Dict[str, RenderedDerivation] = {}

    def _resolve_color(self, color_token: str, theme_colors) -> Tuple[int, int, int, int]:
        """Resolve semantic color token."""
        from ..design.typography import hex_to_rgba
        color_map = {
            "text_primary": theme_colors.text_primary,
            "text_secondary": theme_colors.text_secondary,
            "text_muted": theme_colors.text_muted,
            "primary": theme_colors.primary,
            "secondary": theme_colors.secondary,
            "accent": theme_colors.accent,
            "success": theme_colors.success,
            "warning": theme_colors.warning,
            "danger": theme_colors.danger,
            "background": theme_colors.background,
            "surface": theme_colors.surface,
            "transparent": "#00000000",
        }
        hex_color = color_map.get(color_token, theme_colors.text_primary)
        return hex_to_rgba(hex_color)

    def render_formula(self, formula: MathFormula,
                       theme_colors,
                       resolution: Tuple[int, int] = (1920, 1080),
                       use_cache: bool = True) -> RenderedFormula:
        """Render a single formula."""
        cache_key = formula.cache_key()

        if use_cache and cache_key in self._render_cache:
            return self._render_cache[cache_key]

        # Check disk cache
        cache_file = self.cache_dir / f"{cache_key}.json"
        if use_cache and cache_file.exists():
            try:
                data = json.loads(cache_file.read_text(encoding="utf-8"))
                # Load image
                img_file = self.cache_dir / f"{cache_key}.png"
                if img_file.exists():
                    image = Image.open(img_file).convert("RGBA")
                    rendered = RenderedFormula(
                        formula=formula,
                        image=image,
                        svg_content=data["svg_content"],
                        width=data["width"],
                        height=data["height"],
                        baseline=data["baseline"],
                        cache_key=cache_key,
                    )
                    self._render_cache[cache_key] = rendered
                    return rendered
            except Exception:
                pass

        # Render via LaTeX
        latex_result = self.latex.render(formula.latex, display=formula.style == MathStyle.DISPLAY)

        if not latex_result.success:
            # Return placeholder
            return self._create_placeholder(formula, theme_colors, resolution, cache_key)

        # Process SVG
        svg_processor = get_svg_processor()
        normalized = svg_processor.normalize(latex_result.svg_content)

        # Determine target size
        # Rasterize at high resolution for quality
        # We'll render at 2x and downscale for crispness
        render_size = (int(normalized.width * 2), int(normalized.height * 2))
        image = svg_processor.rasterize(normalized.content, render_size)

        # TeX emits glyphs in black by default. Always apply the requested
        # semantic token so formulas remain legible on both light and dark themes.
        image = self._recolor_image(image, self._resolve_color(formula.color, theme_colors))

        # Downscale to target size with high quality
        if image.size != (normalized.width, normalized.height):
            image = image.resize((normalized.width, normalized.height), Image.Resampling.LANCZOS)

        # Calculate baseline (approximate - middle of image for math)
        baseline = image.height // 2

        rendered = RenderedFormula(
            formula=formula,
            image=image,
            svg_content=normalized.content,
            width=image.width,
            height=image.height,
            baseline=baseline,
            cache_key=cache_key,
        )

        # Cache
        if use_cache:
            self._render_cache[cache_key] = rendered
            # Save to disk
            cache_data = {
                "svg_content": rendered.svg_content,
                "width": rendered.width,
                "height": rendered.height,
                "baseline": rendered.baseline,
            }
            cache_file.write_text(json.dumps(cache_data), encoding="utf-8")
            image.save(self.cache_dir / f"{cache_key}.png")

        return rendered

    def _create_placeholder(self, formula: MathFormula,
                            theme_colors, resolution: Tuple[int, int],
                            cache_key: str) -> RenderedFormula:
        """Create placeholder for failed LaTeX."""
        from ..design.typography import measure_text

        scaled_tokens = get_scaled_tokens(resolution)
        scale_factor = scaled_tokens["scale_factor"]
        font_size = round(formula.font_size * scale_factor)

        font_manager = get_font_manager()
        font = font_manager.get_font(FontFamily.SERIF, FontStyle.REGULAR, font_size)

        # Render as text fallback
        text = f"[{formula.latex}]"
        metrics = measure_text(text, font)

        from PIL import Image, ImageDraw
        padding = 10
        img = Image.new("RGBA", (metrics.width + 2*padding, metrics.height + 2*padding), (0,0,0,0))
        draw = ImageDraw.Draw(img)
        color = self._resolve_color(formula.color, theme_colors)
        draw.text((padding, padding), text, font=font, fill=color)

        return RenderedFormula(
            formula=formula,
            image=img,
            svg_content="",
            width=img.width,
            height=img.height,
            baseline=img.height // 2,
            cache_key=cache_key,
        )

    def _recolor_image(self, image: Image.Image, color: Tuple[int, int, int, int]) -> Image.Image:
        """Recolor image preserving alpha."""
        # Convert to numpy for efficient recoloring
        import numpy as np
        arr = np.array(image)
        # Only recolor non-transparent pixels
        alpha = arr[:, :, 3]
        if alpha.max() == 0:
            return image
        # Apply color
        arr[:, :, 0] = color[0]
        arr[:, :, 1] = color[1]
        arr[:, :, 2] = color[2]
        return Image.fromarray(arr, "RGBA")

    def render_derivation(self, derivation: MathDerivation,
                          theme_colors,
                          resolution: Tuple[int, int] = (1920, 1080)) -> RenderedDerivation:
        """Render a multi-step derivation with alignment."""
        cache_key = hashlib.sha256(
            f"{[s.latex for s in derivation.steps]}:{derivation.align_at}:{derivation.column_spacing}:{derivation.row_spacing}".encode()
        ).hexdigest()[:32]

        if cache_key in self._derivation_cache:
            return self._derivation_cache[cache_key]

        # Render each step
        rendered_steps = []
        for step in derivation.steps:
            rendered = self.render_formula(step, theme_colors, resolution)
            rendered_steps.append(rendered)

        # Calculate alignment offsets
        if derivation.align_at and len(rendered_steps) > 1:
            # Find alignment character position in each step
            offsets = []
            max_left = 0
            for rendered in rendered_steps:
                # Approximate: find align_at in latex and estimate position
                latex = rendered.formula.latex
                align_pos = latex.find(derivation.align_at)
                if align_pos >= 0:
                    # Rough estimate: character position * average char width
                    char_width = rendered.width / max(1, len(latex))
                    offset = int(align_pos * char_width)
                    offsets.append(offset)
                    max_left = max(max_left, offset)
                else:
                    offsets.append(0)

            # Adjust so all align_at characters line up
            alignment_offsets = [max_left - o for o in offsets]
        else:
            alignment_offsets = [0] * len(rendered_steps)

        # Calculate total dimensions
        max_width = max(r.width + o for r, o in zip(rendered_steps, alignment_offsets))
        total_height = sum(r.height for r in rendered_steps) + derivation.row_spacing * (len(rendered_steps) - 1)

        result = RenderedDerivation(
            steps=rendered_steps,
            total_width=max_width,
            total_height=total_height,
            alignment_offsets=alignment_offsets,
        )

        self._derivation_cache[cache_key] = result
        return result

    def render_aligned(self, formulas: List[MathFormula],
                       alignment_char: str = "=",
                       theme_colors=None,
                       resolution: Tuple[int, int] = (1920, 1080)) -> RenderedDerivation:
        """Render formulas aligned at a character."""
        derivation = MathDerivation(
            steps=formulas,
            align_at=alignment_char,
        )
        return self.render_derivation(derivation, theme_colors, resolution)


# Global renderer
_math_renderer: Optional[MathRenderer] = None


def get_math_renderer() -> MathRenderer:
    """Get global math renderer."""
    global _math_renderer
    if _math_renderer is None:
        _math_renderer = MathRenderer()
    return _math_renderer


def render_formula(latex: str, **kwargs) -> RenderedFormula:
    """Convenience function to render a formula."""
    formula = MathFormula(latex=latex)
    return get_math_renderer().render_formula(formula, **kwargs)


__all__ = [
    "MathStyle", "MathAlignment", "MathFormula", "RenderedFormula",
    "MathDerivation", "RenderedDerivation", "MathRenderer",
    "get_math_renderer", "render_formula",
]
