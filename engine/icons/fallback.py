"""
VideoForge Icon Fallback System

Meaningful fallback generation when icons are not available.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, Optional, Tuple, List
from pathlib import Path
from enum import Enum
import hashlib
import io

from PIL import Image, ImageDraw, ImageFont

from .registry import IconCategory, get_icon_registry
from ..design.tokens import get_scaled_tokens
from ..design.typography import get_font_manager, FontFamily, FontStyle


class FallbackStyle(str, Enum):
    GEOMETRIC = "geometric"      # Simple geometric shape
    TEXT = "text"                # Text abbreviation
    INITIAL = "initial"          # First letter
    SYMBOLIC = "symbolic"        # Symbolic representation
    COMBINED = "combined"        # Shape + text


@dataclass
class FallbackConfig:
    """Configuration for fallback generation."""
    style: FallbackStyle = FallbackStyle.COMBINED
    background_color: str = "#4263EB"
    foreground_color: str = "#FFFFFF"
    font_family: FontFamily = FontFamily.SANS
    font_style: FontStyle = FontStyle.BOLD
    padding_factor: float = 0.15
    corner_radius_factor: float = 0.15
    include_category_badge: bool = True


# Category-specific fallback designs
CATEGORY_FALLBACKS = {
    IconCategory.NETWORKING: {
        "shape": "hexagon",
        "symbol": "⟳",
        "abbrev": "NET",
        "color": "#06B6D4",
    },
    IconCategory.TECHNOLOGY: {
        "shape": "rounded_rect",
        "symbol": "⚡",
        "abbrev": "TECH",
        "color": "#6366F1",
    },
    IconCategory.SCIENCE: {
        "shape": "circle",
        "symbol": "⚛",
        "abbrev": "SCI",
        "color": "#10B981",
    },
    IconCategory.MATHEMATICS: {
        "shape": "square",
        "symbol": "∑",
        "abbrev": "MATH",
        "color": "#F59E0B",
    },
    IconCategory.EDUCATION: {
        "shape": "rounded_rect",
        "symbol": "📚",
        "abbrev": "EDU",
        "color": "#8B5CF6",
    },
    IconCategory.BIOLOGY: {
        "shape": "hexagon",
        "symbol": "🧬",
        "abbrev": "BIO",
        "color": "#EC4899",
    },
    IconCategory.PHYSICS: {
        "shape": "circle",
        "symbol": "⚛",
        "abbrev": "PHY",
        "color": "#EF4444",
    },
    IconCategory.CHEMISTRY: {
        "shape": "hexagon",
        "symbol": "⚗",
        "abbrev": "CHEM",
        "color": "#F97316",
    },
    IconCategory.COMPUTER_SCIENCE: {
        "shape": "rounded_rect",
        "symbol": "</>",
        "abbrev": "CS",
        "color": "#6366F1",
    },
    IconCategory.BUSINESS: {
        "shape": "square",
        "symbol": "💼",
        "abbrev": "BIZ",
        "color": "#0D9488",
    },
    IconCategory.FINANCE: {
        "shape": "square",
        "symbol": "$",
        "abbrev": "FIN",
        "color": "#10B981",
    },
    IconCategory.GEOGRAPHY: {
        "shape": "circle",
        "symbol": "🌍",
        "abbrev": "GEO",
        "color": "#06B6D4",
    },
    IconCategory.HISTORY: {
        "shape": "rounded_rect",
        "symbol": "📜",
        "abbrev": "HIST",
        "color": "#D97706",
    },
    IconCategory.GENERAL: {
        "shape": "circle",
        "symbol": "●",
        "abbrev": "GEN",
        "color": "#64748B",
    },
    IconCategory.UI: {
        "shape": "rounded_rect",
        "symbol": "□",
        "abbrev": "UI",
        "color": "#6366F1",
    },
    IconCategory.ARROWS: {
        "shape": "triangle",
        "symbol": "→",
        "abbrev": "ARR",
        "color": "#64748B",
    },
    IconCategory.SHAPES: {
        "shape": "square",
        "symbol": "■",
        "abbrev": "SHP",
        "color": "#64748B",
    },
}


# Concept-specific overrides
CONCEPT_FALLBACKS = {
    "internet": {"shape": "circle", "symbol": "🌐", "abbrev": "NET", "color": "#06B6D4"},
    "globe": {"shape": "circle", "symbol": "🌍", "abbrev": "WEB", "color": "#06B6D4"},
    "world": {"shape": "circle", "symbol": "🌍", "abbrev": "WEB", "color": "#06B6D4"},
    "router": {"shape": "hexagon", "symbol": "⟳", "abbrev": "RTR", "color": "#06B6D4"},
    "server": {"shape": "rounded_rect", "symbol": "🖥", "abbrev": "SRV", "color": "#6366F1"},
    "database": {"shape": "cylinder", "symbol": "🗄", "abbrev": "DB", "color": "#8B5CF6"},
    "cloud": {"shape": "cloud", "symbol": "☁", "abbrev": "CLD", "color": "#64748B"},
    "wifi": {"shape": "signal", "symbol": "📶", "abbrev": "WIFI", "color": "#06B6D4"},
    "packet": {"shape": "cube", "symbol": "📦", "abbrev": "PKT", "color": "#F59E0B"},
    "dns": {"shape": "hexagon", "symbol": "🔍", "abbrev": "DNS", "color": "#8B5CF6"},
    "firewall": {"shape": "shield", "symbol": "🛡", "abbrev": "FW", "color": "#EF4444"},
    "encryption": {"shape": "lock", "symbol": "🔒", "abbrev": "ENC", "color": "#10B981"},
    "phone": {"shape": "phone", "symbol": "📱", "abbrev": "PHN", "color": "#10B981"},
    "laptop": {"shape": "laptop", "symbol": "💻", "abbrev": "LTP", "color": "#6366F1"},
    "code": {"shape": "brackets", "symbol": "</>", "abbrev": "CODE", "color": "#F59E0B"},
    "terminal": {"shape": "terminal", "symbol": ">", "abbrev": "TERM", "color": "#10B981"},
    "function": {"shape": "fx", "symbol": "ƒ", "abbrev": "FN", "color": "#8B5CF6"},
    "graph": {"shape": "chart", "symbol": "📊", "abbrev": "GRF", "color": "#06B6D4"},
    "atom": {"shape": "atom", "symbol": "⚛", "abbrev": "ATM", "color": "#EC4899"},
    "molecule": {"shape": "molecule", "symbol": "⚛", "abbrev": "MOL", "color": "#EC4899"},
    "dna": {"shape": "helix", "symbol": "🧬", "abbrev": "DNA", "color": "#EC4899"},
    "book": {"shape": "book", "symbol": "📖", "abbrev": "BOOK", "color": "#8B5CF6"},
    "lightbulb": {"shape": "bulb", "symbol": "💡", "abbrev": "IDEA", "color": "#F59E0B"},
}


def generate_fallback_svg(concept: str, category: IconCategory = IconCategory.GENERAL,
                          size: Tuple[int, int] = (256, 256),
                          config: Optional[FallbackConfig] = None) -> str:
    """Generate a fallback SVG for a concept."""
    if config is None:
        config = FallbackConfig()

    # Get design parameters
    concept_lower = concept.lower()
    design = CONCEPT_FALLBACKS.get(concept_lower, CATEGORY_FALLBACKS.get(category, CATEGORY_FALLBACKS[IconCategory.GENERAL]))

    width, height = size
    cx, cy = width // 2, height // 2
    radius = min(width, height) // 2
    inner_radius = int(radius * (1 - config.padding_factor * 2))

    # Colors
    bg_color = design.get("color", config.background_color)
    fg_color = config.foreground_color

    # Build SVG
    svg_parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
    ]

    # Background shape
    shape = design.get("shape", "circle")
    corner_radius = int(radius * config.corner_radius_factor)

    if shape == "circle":
        svg_parts.append(f'  <circle cx="{cx}" cy="{cy}" r="{inner_radius}" fill="{bg_color}"/>')
    elif shape == "rounded_rect":
        svg_parts.append(f'  <rect x="{width//4}" y="{height//4}" width="{width//2}" height="{height//2}" rx="{corner_radius}" fill="{bg_color}"/>')
    elif shape == "square":
        svg_parts.append(f'  <rect x="{width//4}" y="{height//4}" width="{width//2}" height="{height//2}" fill="{bg_color}"/>')
    elif shape == "hexagon":
        points = []
        for i in range(6):
            angle = i * 60 - 30
            import math
            x = cx + inner_radius * 0.9 * math.cos(math.radians(angle))
            y = cy + inner_radius * 0.9 * math.sin(math.radians(angle))
            points.append(f"{x:.1f},{y:.1f}")
        svg_parts.append(f'  <polygon points="{" ".join(points)}" fill="{bg_color}"/>')
    elif shape == "triangle":
        svg_parts.append(f'  <polygon points="{cx},{height//4} {width*3//4},{height*3//4} {width//4},{height*3//4}" fill="{bg_color}"/>')
    elif shape == "shield":
        # Simplified shield
        svg_parts.append(f'  <path d="M{cx},{height//4} L{width*3//4},{height//2} L{width*3//4},{height*3//4} Q{cx},{height-20} {width//4},{height*3//4} L{width//4},{height//2} Z" fill="{bg_color}"/>')
    elif shape == "cylinder":
        # Simplified cylinder (database)
        svg_parts.append(f'  <ellipse cx="{cx}" cy="{height//4}" rx="{inner_radius//2}" ry="{inner_radius//6}" fill="{bg_color}"/>')
        svg_parts.append(f'  <rect x="{cx-inner_radius//2}" y="{height//4}" width="{inner_radius}" height="{height//2}" fill="{bg_color}"/>')
        svg_parts.append(f'  <ellipse cx="{cx}" cy="{height*3//4}" rx="{inner_radius//2}" ry="{inner_radius//6}" fill="{bg_color}"/>')
    elif shape == "cloud":
        # Simple cloud
        svg_parts.append(f'  <circle cx="{cx-inner_radius//3}" cy="{cy}" r="{inner_radius//2}" fill="{bg_color}"/>')
        svg_parts.append(f'  <circle cx="{cx+inner_radius//3}" cy="{cy-inner_radius//4}" r="{inner_radius//2}" fill="{bg_color}"/>')
        svg_parts.append(f'  <circle cx="{cx}" cy="{cy+inner_radius//4}" r="{inner_radius//2}" fill="{bg_color}"/>')
    elif shape == "signal":
        # WiFi signal bars
        bar_width = inner_radius // 8
        for i in range(4):
            bar_height = inner_radius * (i + 1) // 5
            x = cx - inner_radius//2 + i * (bar_width * 2)
            y = cy + inner_radius//2 - bar_height
            svg_parts.append(f'  <rect x="{x}" y="{y}" width="{bar_width}" height="{bar_height}" fill="{bg_color}" rx="2"/>')
    elif shape == "lock":
        # Lock icon
        svg_parts.append(f'  <rect x="{cx-inner_radius//2}" y="{cy}" width="{inner_radius}" height="{inner_radius}" rx="{corner_radius//2}" fill="{bg_color}"/>')
        svg_parts.append(f'  <path d="M{cx-inner_radius//3},{cy} Q{cx-inner_radius//3},{cy-inner_radius//2} {cx},{cy-inner_radius//2} Q{cx+inner_radius//3},{cy-inner_radius//2} {cx+inner_radius//3},{cy}" fill="none" stroke="{fg_color}" stroke-width="{max(2, radius//20)}"/>')
    elif shape == "brackets":
        # Code brackets
        svg_parts.append(f'  <text x="{cx}" y="{cy+radius//3}" font-family="monospace" font-size="{inner_radius}" fill="{fg_color}" text-anchor="middle" dominant-baseline="middle">{{}}</text>')
        return "\n".join(svg_parts + ['</svg>'])
    elif shape == "terminal":
        svg_parts.append(f'  <text x="{cx}" y="{cy+radius//3}" font-family="monospace" font-size="{inner_radius}" fill="{fg_color}" text-anchor="middle" dominant-baseline="middle">$</text>')
        return "\n".join(svg_parts + ['</svg>'])
    elif shape == "fx":
        svg_parts.append(f'  <text x="{cx}" y="{cy+radius//3}" font-family="serif" font-size="{inner_radius}" fill="{fg_color}" text-anchor="middle" dominant-baseline="middle">ƒ</text>')
        return "\n".join(svg_parts + ['</svg>'])
    elif shape == "chart":
        # Bar chart
        for i in range(3):
            bar_h = inner_radius * (i + 1) // 4
            x = cx - inner_radius//2 + i * (inner_radius//2)
            y = cy + inner_radius//2 - bar_h
            svg_parts.append(f'  <rect x="{x}" y="{y}" width="{inner_radius//3}" height="{bar_h}" fill="{fg_color}" opacity="0.7"/>')
        return "\n".join(svg_parts + ['</svg>'])
    elif shape == "atom":
        # Atom symbol
        svg_parts.append(f'  <circle cx="{cx}" cy="{cy}" r="{inner_radius//2}" fill="none" stroke="{fg_color}" stroke-width="{max(2, radius//20)}"/>')
        svg_parts.append(f'  <ellipse cx="{cx}" cy="{cy}" rx="{inner_radius//2}" ry="{inner_radius//6}" fill="none" stroke="{fg_color}" stroke-width="{max(2, radius//20)}" transform="rotate(60 {cx} {cy})"/>')
        svg_parts.append(f'  <ellipse cx="{cx}" cy="{cy}" rx="{inner_radius//2}" ry="{inner_radius//6}" fill="none" stroke="{fg_color}" stroke-width="{max(2, radius//20)}" transform="rotate(-60 {cx} {cy})"/>')
        svg_parts.append(f'  <circle cx="{cx}" cy="{cy}" r="{inner_radius//6}" fill="{fg_color}"/>')
        return "\n".join(svg_parts + ['</svg>'])
    elif shape == "molecule":
        # Molecule
        for dx, dy in [(-inner_radius//3, 0), (inner_radius//3, 0), (0, -inner_radius//3), (0, inner_radius//3)]:
            svg_parts.append(f'  <circle cx="{cx+dx}" cy="{cy+dy}" r="{inner_radius//4}" fill="{bg_color}" stroke="{fg_color}" stroke-width="2"/>')
            svg_parts.append(f'  <line x1="{cx}" y1="{cy}" x2="{cx+dx}" y2="{cy+dy}" stroke="{fg_color}" stroke-width="2"/>')
        return "\n".join(svg_parts + ['</svg>'])
    elif shape == "helix":
        # DNA helix simplified
        svg_parts.append(f'  <path d="M{cx-inner_radius//3},{cy-inner_radius//2} Q{cx},{cy} {cx+inner_radius//3},{cy+inner_radius//2}" fill="none" stroke="{fg_color}" stroke-width="{max(2, radius//20)}"/>')
        svg_parts.append(f'  <path d="M{cx+inner_radius//3},{cy-inner_radius//2} Q{cx},{cy} {cx-inner_radius//3},{cy+inner_radius//2}" fill="none" stroke="{fg_color}" stroke-width="{max(2, radius//20)}"/>')
        return "\n".join(svg_parts + ['</svg>'])
    elif shape == "book":
        # Book
        svg_parts.append(f'  <path d="M{cx-inner_radius//2},{cy-inner_radius//2} L{cx+inner_radius//2},{cy-inner_radius//2} L{cx+inner_radius//3},{cy+inner_radius//2} L{cx-inner_radius//3},{cy+inner_radius//2} Z" fill="{bg_color}"/>')
        svg_parts.append(f'  <line x1="{cx}" y1="{cy-inner_radius//2}" x2="{cx}" y2="{cy+inner_radius//2}" stroke="{fg_color}" stroke-width="2"/>')
        return "\n".join(svg_parts + ['</svg>'])
    elif shape == "bulb":
        # Lightbulb
        svg_parts.append(f'  <path d="M{cx},{cy-inner_radius//2} Q{cx-inner_radius//2},{cy} {cx},{cy+inner_radius//3} Q{cx+inner_radius//2},{cy} {cx},{cy-inner_radius//2}" fill="{bg_color}"/>')
        svg_parts.append(f'  <rect x="{cx-inner_radius//6}" y="{cy+inner_radius//3}" width="{inner_radius//3}" height="{inner_radius//4}" fill="{bg_color}"/>')
        return "\n".join(svg_parts + ['</svg>'])
    elif shape == "cube":
        # 3D cube
        svg_parts.append(f'  <polygon points="{cx},{cy-inner_radius//2} {cx+inner_radius//2},{cy-inner_radius//6} {cx+inner_radius//2},{cy+inner_radius//3} {cx},{cy+inner_radius//2}" fill="{bg_color}"/>')
        svg_parts.append(f'  <polygon points="{cx},{cy-inner_radius//2} {cx-inner_radius//2},{cy-inner_radius//6} {cx-inner_radius//2},{cy+inner_radius//3} {cx},{cy+inner_radius//2}" fill="{bg_color}" opacity="0.8"/>')
        svg_parts.append(f'  <polygon points="{cx-inner_radius//2},{cy-inner_radius//6} {cx},{cy-inner_radius//2} {cx+inner_radius//2},{cy-inner_radius//6}" fill="{bg_color}" opacity="0.6"/>')
        return "\n".join(svg_parts + ['</svg>'])
    else:
        # Default circle
        svg_parts.append(f'  <circle cx="{cx}" cy="{cy}" r="{inner_radius}" fill="{bg_color}"/>')

    # Add symbol/text
    symbol = design.get("symbol", "")
    abbrev = design.get("abbrev", concept.upper()[:3])

    if config.style in (FallbackStyle.SYMBOLIC, FallbackStyle.COMBINED) and symbol:
        # Try to render symbol as text
        font_size = inner_radius // 2
        svg_parts.append(f'  <text x="{cx}" y="{cy+font_size//3}" font-size="{font_size}" fill="{fg_color}" text-anchor="middle" dominant-baseline="middle">{symbol}</text>')
    elif config.style in (FallbackStyle.TEXT, FallbackStyle.INITIAL, FallbackStyle.COMBINED):
        text = abbrev if config.style != FallbackStyle.INITIAL else concept[0].upper()
        font_size = inner_radius // 3
        svg_parts.append(f'  <text x="{cx}" y="{cy+font_size//3}" font-size="{font_size}" fill="{fg_color}" text-anchor="middle" dominant-baseline="middle" font-weight="bold">{text}</text>')

    # Category badge
    if config.include_category_badge and category != IconCategory.GENERAL:
        badge_radius = max(12, radius // 10)
        badge_x = width - badge_radius - 4
        badge_y = height - badge_radius - 4
        cat_abbrev = category.value[:2].upper()
        svg_parts.append(f'  <circle cx="{badge_x}" cy="{badge_y}" r="{badge_radius}" fill="{fg_color}" opacity="0.8"/>')
        svg_parts.append(f'  <text x="{badge_x}" y="{badge_y+badge_radius//3}" font-size="{badge_radius//2}" fill="{bg_color}" text-anchor="middle" dominant-baseline="middle">{cat_abbrev}</text>')

    svg_parts.append('</svg>')
    return "\n".join(svg_parts)


def render_fallback_image(concept: str, category: IconCategory = IconCategory.GENERAL,
                          size: Tuple[int, int] = (256, 256),
                          config: Optional[FallbackConfig] = None) -> Image.Image:
    """Render fallback as PIL Image."""
    svg = generate_fallback_svg(concept, category, size, config)
    
    # Use cairosvg if available
    try:
        import cairosvg
        png_data = cairosvg.svg2png(bytestring=svg.encode('utf-8'),
                                    output_width=size[0], output_height=size[1])
        return Image.open(io.BytesIO(png_data)).convert("RGBA")
    except ImportError:
        # Fallback to PIL drawing
        return _render_fallback_pil(concept, category, size, config)


def _render_fallback_pil(concept: str, category: IconCategory,
                         size: Tuple[int, int], config: FallbackConfig) -> Image.Image:
    """Render fallback using PIL only."""
    width, height = size
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    cx, cy = width // 2, height // 2
    radius = min(width, height) // 2
    inner_radius = int(radius * (1 - config.padding_factor * 2))

    design = CONCEPT_FALLBACKS.get(concept.lower(), CATEGORY_FALLBACKS.get(category, CATEGORY_FALLBACKS[IconCategory.GENERAL]))
    bg_color = design.get("color", config.background_color)
    fg_color = config.foreground_color

    # Draw background shape
    shape = design.get("shape", "circle")
    corner_radius = int(radius * config.corner_radius_factor)

    if shape == "circle":
        draw.ellipse([cx-inner_radius, cy-inner_radius, cx+inner_radius, cy+inner_radius], fill=bg_color)
    elif shape == "rounded_rect":
        draw.rounded_rectangle([cx-inner_radius, cy-inner_radius, cx+inner_radius, cy+inner_radius],
                               radius=corner_radius, fill=bg_color)
    elif shape == "square":
        draw.rectangle([cx-inner_radius, cy-inner_radius, cx+inner_radius, cy+inner_radius], fill=bg_color)
    elif shape == "hexagon":
        import math
        points = []
        for i in range(6):
            angle = i * 60 - 30
            x = cx + inner_radius * 0.9 * math.cos(math.radians(angle))
            y = cy + inner_radius * 0.9 * math.sin(math.radians(angle))
            points.append((x, y))
        draw.polygon(points, fill=bg_color)

    # Draw symbol/text
    symbol = design.get("symbol", "")
    abbrev = design.get("abbrev", concept.upper()[:3])

    font_manager = get_font_manager()
    font_size = inner_radius // 2
    try:
        font = font_manager.get_font(config.font_family, config.font_style, font_size)
    except Exception:
        font = ImageFont.load_default()

    if config.style in (FallbackStyle.SYMBOLIC, FallbackStyle.COMBINED) and symbol:
        text = symbol
    elif config.style in (FallbackStyle.TEXT, FallbackStyle.INITIAL, FallbackStyle.COMBINED):
        text = abbrev if config.style != FallbackStyle.INITIAL else concept[0].upper()
    else:
        text = ""

    if text:
        bbox = draw.textbbox((0, 0), text, font=font)
        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]
        draw.text((cx - text_w//2, cy - text_h//2), text, font=font, fill=fg_color)

    # Category badge
    if config.include_category_badge and category != IconCategory.GENERAL:
        badge_radius = max(12, radius // 10)
        badge_x = width - badge_radius - 4
        badge_y = height - badge_radius - 4
        cat_abbrev = category.value[:2].upper()
        draw.ellipse([badge_x-badge_radius, badge_y-badge_radius, badge_x+badge_radius, badge_y+badge_radius],
                     fill=fg_color + "CC")
        # Badge text
        try:
            badge_font = font_manager.get_font(config.font_family, config.font_style, badge_radius//2)
        except Exception:
            badge_font = ImageFont.load_default()
        bbox = draw.textbbox((0, 0), cat_abbrev, font=badge_font)
        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]
        draw.text((badge_x - text_w//2, badge_y - text_h//2), cat_abbrev, font=badge_font, fill=bg_color)

    return img


class FallbackGenerator:
    """Generates fallbacks with caching."""

    def __init__(self, cache_dir: Optional[Path] = None):
        self.cache_dir = cache_dir or Path("data/cache/icons/fallbacks")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._svg_cache: Dict[str, str] = {}
        self._image_cache: Dict[str, Image.Image] = {}

    def _cache_key(self, concept: str, category: IconCategory, size: Tuple[int, int],
                   config: FallbackConfig) -> str:
        key_data = f"{concept}:{category.value}:{size[0]}x{size[1]}:{config.style.value}"
        return hashlib.md5(key_data.encode()).hexdigest()[:16]

    def get_svg(self, concept: str, category: IconCategory = IconCategory.GENERAL,
                size: Tuple[int, int] = (256, 256),
                config: Optional[FallbackConfig] = None) -> str:
        """Get fallback SVG with caching."""
        key = self._cache_key(concept, category, size, config or FallbackConfig())
        if key in self._svg_cache:
            return self._svg_cache[key]

        svg = generate_fallback_svg(concept, category, size, config)
        self._svg_cache[key] = svg

        # Cache to disk
        cache_file = self.cache_dir / f"{key}.svg"
        cache_file.write_text(svg, encoding="utf-8")

        return svg

    def get_image(self, concept: str, category: IconCategory = IconCategory.GENERAL,
                  size: Tuple[int, int] = (256, 256),
                  config: Optional[FallbackConfig] = None) -> Image.Image:
        """Get fallback image with caching."""
        key = self._cache_key(concept, category, size, config or FallbackConfig())
        if key in self._image_cache:
            return self._image_cache[key]

        image = render_fallback_image(concept, category, size, config)
        self._image_cache[key] = image

        # Cache to disk
        cache_file = self.cache_dir / f"{key}.png"
        image.save(cache_file)

        return image


# Global fallback generator
_fallback_generator: Optional[FallbackGenerator] = None


def get_fallback_generator() -> FallbackGenerator:
    """Get global fallback generator."""
    global _fallback_generator
    if _fallback_generator is None:
        _fallback_generator = FallbackGenerator()
    return _fallback_generator


def get_icon_or_fallback(concept: str, category: IconCategory = IconCategory.GENERAL,
                         size: Tuple[int, int] = (256, 256)) -> Tuple[Image.Image, bool]:
    """Get icon from registry or generate fallback. Returns (image, is_fallback)."""
    registry = get_icon_registry()
    entry = registry.get_semantic(concept)

    if entry and entry.file_path and entry.file_path.exists():
        try:
            from .loader import rasterize_svg_file
            return rasterize_svg_file(entry.file_path, size), False
        except Exception:
            pass

    # Generate fallback
    generator = get_fallback_generator()
    return generator.get_image(concept, category, size), True


__all__ = [
    "FallbackStyle", "FallbackConfig", "CATEGORY_FALLBACKS", "CONCEPT_FALLBACKS",
    "generate_fallback_svg", "render_fallback_image", "FallbackGenerator",
    "get_fallback_generator", "get_icon_or_fallback",
]
