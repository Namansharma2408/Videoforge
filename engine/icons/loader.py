"""
VideoForge SVG Loader and Processor

SVG loading, validation, normalization, and rasterization.
"""

from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple, Dict, Any, List
from xml.etree import ElementTree as ET
import re
import hashlib
import io

from PIL import Image

try:
    import cairosvg
    CAIROSVG_AVAILABLE = True
except ImportError:
    CAIROSVG_AVAILABLE = False


@dataclass
class SVGValidationResult:
    """Result of SVG validation."""
    valid: bool
    errors: List[str] = None
    warnings: List[str] = None
    viewbox: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    has_scripts: bool = False
    has_external_refs: bool = False

    def __post_init__(self):
        if self.errors is None:
            self.errors = []
        if self.warnings is None:
            self.warnings = []


@dataclass
class NormalizedSVG:
    """Normalized SVG with metadata."""
    content: str
    viewbox: Tuple[float, float, float, float]  # x, y, width, height
    width: int
    height: int
    hash: str
    original_size: Tuple[int, int]


class SVGProcessor:
    """Processes SVG files for rendering."""

    # Allowed SVG elements (security)
    ALLOWED_ELEMENTS = {
        'svg', 'g', 'defs', 'use', 'symbol', 'marker', 'pattern',
        'path', 'rect', 'circle', 'ellipse', 'line', 'polyline', 'polygon',
        'text', 'tspan', 'textPath',
        'linearGradient', 'radialGradient', 'stop',
        'clipPath', 'mask',
        'filter', 'feGaussianBlur', 'feOffset', 'feBlend', 'feMerge', 'feMergeNode',
        'title', 'desc', 'metadata',
        'style',
        'animate', 'animateTransform', 'animateMotion',
    }

    # Forbidden elements (security/performance)
    FORBIDDEN_ELEMENTS = {
        'script', 'foreignObject', 'iframe', 'video', 'audio', 'image',
        'canvas', 'object', 'embed', 'applet',
    }

    # Forbidden attributes
    FORBIDDEN_ATTRIBUTES = {
        'onload', 'onerror', 'onclick', 'onmouseover', 'onmouseout',
        'onfocus', 'onblur', 'onchange', 'onsubmit',
        'href', 'xlink:href',  # External references
    }

    def __init__(self, default_size: Tuple[int, int] = (512, 512)):
        self.default_size = default_size
        self._cache: Dict[str, NormalizedSVG] = {}

    def validate(self, svg_content: str) -> SVGValidationResult:
        """Validate SVG content for safety and correctness."""
        errors = []
        warnings = []
        viewbox = None
        width = None
        height = None
        has_scripts = False
        has_external_refs = False

        try:
            # Parse XML
            root = ET.fromstring(svg_content)
        except ET.ParseError as e:
            return SVGValidationResult(
                valid=False, errors=[f"XML parse error: {e}"]
            )

        # Check root is svg
        if root.tag != '{http://www.w3.org/2000/svg}svg' and root.tag != 'svg':
            errors.append("Root element must be <svg>")
            return SVGValidationResult(valid=False, errors=errors)

        # Get viewBox
        viewbox = root.attrib.get('viewBox') or root.attrib.get('viewbox')
        if not viewbox:
            warnings.append("SVG missing viewBox attribute")

        # Get width/height
        width_attr = root.attrib.get('width')
        height_attr = root.attrib.get('height')
        if width_attr:
            try:
                width = int(float(width_attr.replace('px', '')))
            except ValueError:
                pass
        if height_attr:
            try:
                height = int(float(height_attr.replace('px', '')))
            except ValueError:
                pass

        # Walk tree and validate
        for elem in root.iter():
            tag = elem.tag.split('}')[-1]  # Remove namespace

            if tag in self.FORBIDDEN_ELEMENTS:
                errors.append(f"Forbidden element: {tag}")
                continue

            if tag not in self.ALLOWED_ELEMENTS and not tag.startswith('{'):
                warnings.append(f"Unknown element: {tag}")

            # Check attributes
            for attr in elem.attrib:
                attr_lower = attr.lower()
                if attr_lower in self.FORBIDDEN_ATTRIBUTES:
                    errors.append(f"Forbidden attribute: {attr}")
                if attr_lower in ('href', 'xlink:href'):
                    has_external_refs = True
                    # Check if it's an external URL
                    val = elem.attrib[attr]
                    if val.startswith(('http://', 'https://', '//', 'data:')):
                        warnings.append(f"External reference in {attr}: {val}")

            if tag == 'script':
                has_scripts = True
                errors.append("Script elements not allowed")

        return SVGValidationResult(
            valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
            viewbox=viewbox,
            width=width,
            height=height,
            has_scripts=has_scripts,
            has_external_refs=has_external_refs,
        )

    def normalize(self, svg_content: str, target_size: Optional[Tuple[int, int]] = None) -> NormalizedSVG:
        """Normalize SVG to standard format."""
        # Check cache
        content_hash = hashlib.sha256(svg_content.encode()).hexdigest()[:32]
        cache_key = f"{content_hash}:{target_size or self.default_size}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        # Parse
        root = ET.fromstring(svg_content)

        # Ensure namespace
        if 'xmlns' not in root.attrib:
            root.set('xmlns', 'http://www.w3.org/2000/svg')

        # Parse viewBox
        viewbox_str = root.attrib.get('viewBox') or root.attrib.get('viewbox') or "0 0 24 24"
        try:
            vb_parts = [float(x) for x in viewbox_str.split()]
            if len(vb_parts) == 4:
                viewbox = tuple(vb_parts)
            else:
                viewbox = (0, 0, 24, 24)
        except ValueError:
            viewbox = (0, 0, 24, 24)

        # Determine output size
        if target_size:
            out_width, out_height = target_size
        else:
            # Use explicit width/height or viewBox
            w = root.attrib.get('width')
            h = root.attrib.get('height')
            if w and h:
                try:
                    out_width = int(float(w.replace('px', '')))
                    out_height = int(float(h.replace('px', '')))
                except ValueError:
                    out_width, out_height = self.default_size
            else:
                # Calculate from viewBox aspect ratio
                vb_w, vb_h = viewbox[2], viewbox[3]
                if vb_w > vb_h:
                    out_width = self.default_size[0]
                    out_height = int(out_width * vb_h / vb_w)
                else:
                    out_height = self.default_size[1]
                    out_width = int(out_height * vb_w / vb_h)

        # Set explicit width/height
        root.set('width', str(out_width))
        root.set('height', str(out_height))

        # Ensure viewBox is set
        root.set('viewBox', f"{viewbox[0]} {viewbox[1]} {viewbox[2]} {viewbox[3]}")

        # Remove width/height from nested svgs (keep only root)
        for elem in root.iter():
            if elem != root and (elem.tag.endswith('}svg') or elem.tag == 'svg'):
                elem.attrib.pop('width', None)
                elem.attrib.pop('height', None)

        # Serialize
        normalized = ET.tostring(root, encoding='unicode')

        result = NormalizedSVG(
            content=normalized,
            viewbox=viewbox,
            width=out_width,
            height=out_height,
            hash=content_hash,
            original_size=(round(viewbox[2]), round(viewbox[3])),
        )

        self._cache[cache_key] = result
        return result

    def rasterize(self, svg_content: str, size: Tuple[int, int],
                  background: Optional[str] = None) -> Image.Image:
        """Rasterize SVG to PIL Image."""
        if not CAIROSVG_AVAILABLE:
            raise RuntimeError("cairosvg not available for SVG rasterization")

        normalized = self.normalize(svg_content, size)
        png_data = cairosvg.svg2png(
            bytestring=normalized.content.encode('utf-8'),
            output_width=size[0],
            output_height=size[1],
            background_color=background,
        )
        return Image.open(io.BytesIO(png_data)).convert("RGBA")

    def rasterize_to_file(self, svg_content: str, size: Tuple[int, int],
                          output_path: Path, background: Optional[str] = None) -> Path:
        """Rasterize SVG to file."""
        if not CAIROSVG_AVAILABLE:
            raise RuntimeError("cairosvg not available for SVG rasterization")

        normalized = self.normalize(svg_content, size)
        cairosvg.svg2png(
            bytestring=normalized.content.encode('utf-8'),
            output_width=size[0],
            output_height=size[1],
            background_color=background,
            write_to=str(output_path),
        )
        return output_path

    def extract_paths(self, svg_content: str) -> List[Dict[str, Any]]:
        """Extract path data from SVG for programmatic manipulation."""
        root = ET.fromstring(svg_content)
        paths = []

        for elem in root.iter():
            tag = elem.tag.split('}')[-1]
            if tag == 'path':
                path_data = {
                    'd': elem.attrib.get('d', ''),
                    'fill': elem.attrib.get('fill', 'none'),
                    'stroke': elem.attrib.get('stroke', 'none'),
                    'stroke_width': elem.attrib.get('stroke-width', '1'),
                    'transform': elem.attrib.get('transform', ''),
                }
                paths.append(path_data)
            elif tag in ('rect', 'circle', 'ellipse', 'line', 'polyline', 'polygon'):
                # Convert basic shapes to path data (simplified)
                path_data = {
                    'type': tag,
                    'attributes': dict(elem.attrib),
                }
                paths.append(path_data)

        return paths

    def recolor(self, svg_content: str, color_map: Dict[str, str]) -> str:
        """Recolor SVG by replacing fill/stroke colors."""
        root = ET.fromstring(svg_content)

        for elem in root.iter():
            for attr in ('fill', 'stroke'):
                if attr in elem.attrib:
                    current = elem.attrib[attr]
                    if current in color_map:
                        elem.attrib[attr] = color_map[current]
                    elif current != 'none' and current != 'currentColor':
                        # Try to match by prefix
                        for old, new in color_map.items():
                            if current.startswith(old):
                                elem.attrib[attr] = current.replace(old, new)
                                break

        return ET.tostring(root, encoding='unicode')

    def simplify(self, svg_content: str, tolerance: float = 0.1) -> str:
        """Simplify SVG paths (reduce points)."""
        # This would require a path simplification library like simplify.py
        # For now, return as-is
        return svg_content


# Global processor instance
_processor: Optional[SVGProcessor] = None


def get_svg_processor() -> SVGProcessor:
    """Get global SVG processor."""
    global _processor
    if _processor is None:
        _processor = SVGProcessor()
    return _processor


def load_svg_file(path: Path, target_size: Optional[Tuple[int, int]] = None) -> NormalizedSVG:
    """Load and normalize SVG from file."""
    content = path.read_text(encoding='utf-8')
    processor = get_svg_processor()
    validation = processor.validate(content)
    if not validation.valid:
        raise ValueError(f"Invalid SVG: {validation.errors}")
    return processor.normalize(content, target_size)


def rasterize_svg_file(path: Path, size: Tuple[int, int],
                       output_path: Optional[Path] = None,
                       background: Optional[str] = None) -> Image.Image:
    """Rasterize SVG file to image."""
    content = path.read_text(encoding='utf-8')
    processor = get_svg_processor()
    if output_path:
        return processor.rasterize_to_file(content, size, output_path, background)
    return processor.rasterize(content, size, background)


__all__ = [
    "SVGValidationResult", "NormalizedSVG", "SVGProcessor",
    "get_svg_processor", "load_svg_file", "rasterize_svg_file",
]
