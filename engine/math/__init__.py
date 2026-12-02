"""
VideoForge Math Package

Mathematical rendering with LaTeX, SVG output, caching, and animation support.
"""

from .latex import (
    LatexConfig, LatexResult, LatexRenderer,
    get_latex_renderer, render_latex,
)

from .renderer import (
    MathStyle, MathAlignment, MathFormula, RenderedFormula,
    MathDerivation, RenderedDerivation, MathRenderer,
    get_math_renderer, render_formula,
)

from .cache import (
    CacheEntry, FormulaCache, get_formula_cache,
)

from .symbols import (
    MathSymbol, MATH_SYMBOLS, SYMBOL_CATEGORIES,
    get_symbol, get_symbols_by_category, search_symbols,
    replace_unicode_with_latex, replace_latex_with_unicode,
    validate_latex_symbols,
)

from .transforms import (
    TransformType, TransformStep, MathAnimation,
    ExpressionParser, TransformEngine,
    get_transform_engine,
)

from .layout import (
    MathLayoutType, MathLayoutOptions, PositionedFormula, MathLayoutResult,
    MathLayoutEngine, layout_formulas,
)

from .validation import (
    ValidationError, ValidationResult, LatexValidator,
    get_validator, validate_latex,
)

__all__ = [
    # LaTeX
    "LatexConfig", "LatexResult", "LatexRenderer",
    "get_latex_renderer", "render_latex", "validate_latex",

    # Renderer
    "MathStyle", "MathAlignment", "MathFormula", "RenderedFormula",
    "MathDerivation", "RenderedDerivation", "MathRenderer",
    "get_math_renderer", "render_formula",

    # Cache
    "CacheEntry", "FormulaCache", "get_formula_cache",

    # Symbols
    "MathSymbol", "MATH_SYMBOLS", "SYMBOL_CATEGORIES",
    "get_symbol", "get_symbols_by_category", "search_symbols",
    "replace_unicode_with_latex", "replace_latex_with_unicode",
    "validate_latex_symbols",

    # Transforms
    "TransformType", "TransformStep", "MathAnimation",
    "ExpressionParser", "TransformEngine",
    "get_transform_engine",

    # Layout
    "MathLayoutType", "MathLayoutOptions", "PositionedFormula", "MathLayoutResult",
    "MathLayoutEngine", "layout_formulas",

    # Validation
    "ValidationError", "ValidationResult", "LatexValidator",
    "get_validator", "validate_latex",
]
