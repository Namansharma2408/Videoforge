"""
VideoForge Icons Package

Icon registry, SVG loading, fallback generation, and semantic mapping.
"""

from .registry import (
    IconCategory, IconSource, IconMetadata, IconEntry,
    IconRegistry, get_icon_registry, register_icon,
    DEFAULT_SEMANTIC_MAP, initialize_default_mappings,
)

from .loader import (
    SVGValidationResult, NormalizedSVG, SVGProcessor,
    get_svg_processor, load_svg_file, rasterize_svg_file,
)

from .fallback import (
    FallbackStyle, FallbackConfig, CATEGORY_FALLBACKS, CONCEPT_FALLBACKS,
    generate_fallback_svg, render_fallback_image, FallbackGenerator,
    get_fallback_generator, get_icon_or_fallback,
)

__all__ = [
    # Registry
    "IconCategory", "IconSource", "IconMetadata", "IconEntry",
    "IconRegistry", "get_icon_registry", "register_icon",
    "DEFAULT_SEMANTIC_MAP", "initialize_default_mappings",

    # Loader
    "SVGValidationResult", "NormalizedSVG", "SVGProcessor",
    "get_svg_processor", "load_svg_file", "rasterize_svg_file",

    # Fallback
    "FallbackStyle", "FallbackConfig", "CATEGORY_FALLBACKS", "CONCEPT_FALLBACKS",
    "generate_fallback_svg", "render_fallback_image", "FallbackGenerator",
    "get_fallback_generator", "get_icon_or_fallback",
]