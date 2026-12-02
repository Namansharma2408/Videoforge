"""
VideoForge Math Symbols

Symbol definitions, Unicode mappings, and replacement utilities.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import re


@dataclass(frozen=True)
class MathSymbol:
    """A mathematical symbol with LaTeX and Unicode representations."""
    name: str
    latex: str
    unicode: str
    category: str
    description: str = ""


# Comprehensive symbol database
MATH_SYMBOLS: Dict[str, MathSymbol] = {
    # Greek letters
    "alpha": MathSymbol("alpha", r"\alpha", "α", "greek", "Greek letter alpha"),
    "beta": MathSymbol("beta", r"\beta", "β", "greek", "Greek letter beta"),
    "gamma": MathSymbol("gamma", r"\gamma", "γ", "greek", "Greek letter gamma"),
    "delta": MathSymbol("delta", r"\delta", "δ", "greek", "Greek letter delta"),
    "epsilon": MathSymbol("epsilon", r"\epsilon", "ε", "greek", "Greek letter epsilon"),
    "varepsilon": MathSymbol("varepsilon", r"\varepsilon", "ε", "greek", "Greek letter varepsilon"),
    "zeta": MathSymbol("zeta", r"\zeta", "ζ", "greek", "Greek letter zeta"),
    "eta": MathSymbol("eta", r"\eta", "η", "greek", "Greek letter eta"),
    "theta": MathSymbol("theta", r"\theta", "θ", "greek", "Greek letter theta"),
    "vartheta": MathSymbol("vartheta", r"\vartheta", "ϑ", "greek", "Greek letter vartheta"),
    "iota": MathSymbol("iota", r"\iota", "ι", "greek", "Greek letter iota"),
    "kappa": MathSymbol("kappa", r"\kappa", "κ", "greek", "Greek letter kappa"),
    "lambda": MathSymbol("lambda", r"\lambda", "λ", "greek", "Greek letter lambda"),
    "mu": MathSymbol("mu", r"\mu", "μ", "greek", "Greek letter mu"),
    "nu": MathSymbol("nu", r"\nu", "ν", "greek", "Greek letter nu"),
    "xi": MathSymbol("xi", r"\xi", "ξ", "greek", "Greek letter xi"),
    "varpi": MathSymbol("varpi", r"\varpi", "ϖ", "greek", "Greek letter varpi"),
    "rho": MathSymbol("rho", r"\rho", "ρ", "greek", "Greek letter rho"),
    "varrho": MathSymbol("varrho", r"\varrho", "ϱ", "greek", "Greek letter varrho"),
    "sigma": MathSymbol("sigma", r"\sigma", "σ", "greek", "Greek letter sigma"),
    "varsigma": MathSymbol("varsigma", r"\varsigma", "ς", "greek", "Greek letter varsigma"),
    "tau": MathSymbol("tau", r"\tau", "τ", "greek", "Greek letter tau"),
    "upsilon": MathSymbol("upsilon", r"\upsilon", "υ", "greek", "Greek letter upsilon"),
    "phi": MathSymbol("phi", r"\phi", "φ", "greek", "Greek letter phi"),
    "varphi": MathSymbol("varphi", r"\varphi", "ϕ", "greek", "Greek letter varphi"),
    "chi": MathSymbol("chi", r"\chi", "χ", "greek", "Greek letter chi"),
    "psi": MathSymbol("psi", r"\psi", "ψ", "greek", "Greek letter psi"),
    "omega": MathSymbol("omega", r"\omega", "ω", "greek", "Greek letter omega"),

    # Capital Greek
    "Gamma": MathSymbol("Gamma", r"\Gamma", "Γ", "greek", "Capital Gamma"),
    "Delta": MathSymbol("Delta", r"\Delta", "Δ", "greek", "Capital Delta"),
    "Theta": MathSymbol("Theta", r"\Theta", "Θ", "greek", "Capital Theta"),
    "Lambda": MathSymbol("Lambda", r"\Lambda", "Λ", "greek", "Capital Lambda"),
    "Xi": MathSymbol("Xi", r"\Xi", "Ξ", "greek", "Capital Xi"),
    "Pi": MathSymbol("Pi", r"\Pi", "Π", "greek", "Capital Pi"),
    "Sigma": MathSymbol("Sigma", r"\Sigma", "Σ", "greek", "Capital Sigma"),
    "Upsilon": MathSymbol("Upsilon", r"\Upsilon", "Υ", "greek", "Capital Upsilon"),
    "Phi": MathSymbol("Phi", r"\Phi", "Φ", "greek", "Capital Phi"),
    "Psi": MathSymbol("Psi", r"\Psi", "Ψ", "greek", "Capital Psi"),
    "Omega": MathSymbol("Omega", r"\Omega", "Ω", "greek", "Capital Omega"),

    # Operators
    "plus": MathSymbol("plus", "+", "+", "operator", "Plus"),
    "minus": MathSymbol("minus", "-", "−", "operator", "Minus"),
    "times": MathSymbol("times", r"\times", "×", "operator", "Multiplication"),
    "div": MathSymbol("div", r"\div", "÷", "operator", "Division"),
    "cdot": MathSymbol("cdot", r"\cdot", "·", "operator", "Centered dot"),
    "star": MathSymbol("star", r"\star", "⋆", "operator", "Star"),
    "circ": MathSymbol("circ", r"\circ", "∘", "operator", "Circle operator"),
    "bullet": MathSymbol("bullet", r"\bullet", "•", "operator", "Bullet"),
    "oplus": MathSymbol("oplus", r"\oplus", "⊕", "operator", "Direct sum"),
    "otimes": MathSymbol("otimes", r"\otimes", "⊗", "operator", "Tensor product"),
    "odot": MathSymbol("odot", r"\odot", "⊙", "operator", "Circle dot"),
    "pm": MathSymbol("pm", r"\pm", "±", "operator", "Plus minus"),
    "mp": MathSymbol("mp", r"\mp", "∓", "operator", "Minus plus"),

    # Relations
    "leq": MathSymbol("leq", r"\le", "≤", "relation", "Less than or equal"),
    "geq": MathSymbol("geq", r"\ge", "≥", "relation", "Greater than or equal"),
    "ll": MathSymbol("ll", r"\ll", "≪", "relation", "Much less than"),
    "gg": MathSymbol("gg", r"\gg", "≫", "relation", "Much greater than"),
    "neq": MathSymbol("neq", r"\neq", "≠", "relation", "Not equal"),
    "equiv": MathSymbol("equiv", r"\equiv", "≡", "relation", "Equivalent"),
    "approx": MathSymbol("approx", r"\approx", "≈", "relation", "Approximately equal"),
    "sim": MathSymbol("sim", r"\sim", "∼", "relation", "Similar"),
    "cong": MathSymbol("cong", r"\cong", "≅", "relation", "Congruent"),
    "propto": MathSymbol("propto", r"\propto", "∝", "relation", "Proportional to"),
    "subset": MathSymbol("subset", r"\subset", "⊂", "relation", "Subset"),
    "supset": MathSymbol("supset", r"\supset", "⊃", "relation", "Superset"),
    "subseteq": MathSymbol("subseteq", r"\subseteq", "⊆", "relation", "Subset or equal"),
    "supseteq": MathSymbol("supseteq", r"\supseteq", "⊇", "relation", "Superset or equal"),
    "in": MathSymbol("in", r"\in", "∈", "relation", "Element of"),
    "notin": MathSymbol("notin", r"\notin", "∉", "relation", "Not element of"),
    "ni": MathSymbol("ni", r"\ni", "∋", "relation", "Contains as member"),
    "emptyset": MathSymbol("emptyset", r"\emptyset", "∅", "relation", "Empty set"),

    # Arrows
    "rightarrow": MathSymbol("rightarrow", r"\rightarrow", "→", "arrow", "Right arrow"),
    "leftarrow": MathSymbol("leftarrow", r"\leftarrow", "←", "arrow", "Left arrow"),
    "leftrightarrow": MathSymbol("leftrightarrow", r"\leftrightarrow", "↔", "arrow", "Left right arrow"),
    "Rightarrow": MathSymbol("Rightarrow", r"\Rightarrow", "⇒", "arrow", "Right double arrow"),
    "Leftarrow": MathSymbol("Leftarrow", r"\Leftarrow", "⇐", "arrow", "Left double arrow"),
    "Leftrightarrow": MathSymbol("Leftrightarrow", r"\Leftrightarrow", "⇔", "arrow", "Left right double arrow"),
    "mapsto": MathSymbol("mapsto", r"\mapsto", "↦", "arrow", "Maps to"),
    "hookrightarrow": MathSymbol("hookrightarrow", r"\hookrightarrow", "↪", "arrow", "Hook right arrow"),
    "hookleftarrow": MathSymbol("hookleftarrow", r"\hookleftarrow", "↩", "arrow", "Hook left arrow"),
    "uparrow": MathSymbol("uparrow", r"\uparrow", "↑", "arrow", "Up arrow"),
    "downarrow": MathSymbol("downarrow", r"\downarrow", "↓", "arrow", "Down arrow"),
    "updownarrow": MathSymbol("updownarrow", r"\updownarrow", "↕", "arrow", "Up down arrow"),

    # Calculus
    "int": MathSymbol("int", r"\int", "∫", "calculus", "Integral"),
    "iint": MathSymbol("iint", r"\iint", "∬", "calculus", "Double integral"),
    "iiint": MathSymbol("iiint", r"\iiint", "∭", "calculus", "Triple integral"),
    "oint": MathSymbol("oint", r"\oint", "∮", "calculus", "Contour integral"),
    "sum": MathSymbol("sum", r"\sum", "∑", "calculus", "Summation"),
    "prod": MathSymbol("prod", r"\prod", "∏", "calculus", "Product"),
    "lim": MathSymbol("lim", r"\lim", "lim", "calculus", "Limit"),
    "infty": MathSymbol("infty", r"\infty", "∞", "calculus", "Infinity"),
    "partial": MathSymbol("partial", r"\partial", "∂", "calculus", "Partial derivative"),
    "nabla": MathSymbol("nabla", r"\nabla", "∇", "calculus", "Nabla"),
    "prime": MathSymbol("prime", r"\prime", "′", "calculus", "Prime"),

    # Set theory
    "cup": MathSymbol("cup", r"\cup", "∪", "set", "Union"),
    "cap": MathSymbol("cap", r"\cap", "∩", "set", "Intersection"),
    "setminus": MathSymbol("setminus", r"\setminus", "∖", "set", "Set difference"),
    "complement": MathSymbol("complement", r"^c", "ᶜ", "set", "Complement"),
    "subsetneq": MathSymbol("subsetneq", r"\subsetneq", "⊊", "set", "Proper subset"),
    "supsetneq": MathSymbol("supsetneq", r"\supsetneq", "⊋", "set", "Proper superset"),
    "forall": MathSymbol("forall", r"\forall", "∀", "logic", "For all"),
    "exists": MathSymbol("exists", r"\exists", "∃", "logic", "There exists"),
    "nexists": MathSymbol("nexists", r"\nexists", "∄", "logic", "There does not exist"),

    # Logic
    "land": MathSymbol("land", r"\land", "∧", "logic", "Logical and"),
    "lor": MathSymbol("lor", r"\lor", "∨", "logic", "Logical or"),
    "lnot": MathSymbol("lnot", r"\lnot", "¬", "logic", "Logical not"),
    "implies": MathSymbol("implies", r"\implies", "⇒", "logic", "Implies"),
    "iff": MathSymbol("iff", r"\iff", "⇔", "logic", "If and only if"),
    "top": MathSymbol("top", r"\top", "⊤", "logic", "True"),
    "bot": MathSymbol("bot", r"\bot", "⊥", "logic", "False"),
    "vdash": MathSymbol("vdash", r"\vdash", "⊢", "logic", "Proves"),
    "models": MathSymbol("models", r"\models", "⊨", "logic", "Models"),

    # Geometry
    "angle": MathSymbol("angle", r"\angle", "∠", "geometry", "Angle"),
    "measuredangle": MathSymbol("measuredangle", r"\measuredangle", "∡", "geometry", "Measured angle"),
    "sphericalangle": MathSymbol("sphericalangle", r"\sphericalangle", "∢", "geometry", "Spherical angle"),
    "perp": MathSymbol("perp", r"\perp", "⟂", "geometry", "Perpendicular"),
    "parallel": MathSymbol("parallel", r"\parallel", "∥", "geometry", "Parallel"),
    "triangle": MathSymbol("triangle", r"\triangle", "△", "geometry", "Triangle"),
    "square": MathSymbol("square", r"\square", "□", "geometry", "Square"),
    "circle": MathSymbol("circle", r"\circ", "○", "geometry", "Circle"),
    "diamond": MathSymbol("diamond", r"\diamond", "◇", "geometry", "Diamond"),

    # Brackets and delimiters
    "langle": MathSymbol("langle", r"\langle", "⟨", "delimiter", "Left angle bracket"),
    "rangle": MathSymbol("rangle", r"\rangle", "⟩", "delimiter", "Right angle bracket"),
    "lfloor": MathSymbol("lfloor", r"\lfloor", "⌊", "delimiter", "Left floor"),
    "rfloor": MathSymbol("rfloor", r"\rfloor", "⌋", "delimiter", "Right floor"),
    "lceil": MathSymbol("lceil", r"\lceil", "⌈", "delimiter", "Left ceiling"),
    "rceil": MathSymbol("rceil", r"\rceil", "⌉", "delimiter", "Right ceiling"),
    "lbrace": MathSymbol("lbrace", r"\{", "{", "delimiter", "Left brace"),
    "rbrace": MathSymbol("rbrace", r"\}", "}", "delimiter", "Right brace"),
    "vert": MathSymbol("vert", r"\vert", "|", "delimiter", "Vertical bar"),
    "Vert": MathSymbol("Vert", r"\Vert", "‖", "delimiter", "Double vertical bar"),

    # Accents
    "hat": MathSymbol("hat", r"\hat", "̂", "accent", "Hat"),
    "tilde": MathSymbol("tilde", r"\tilde", "̃", "accent", "Tilde"),
    "bar": MathSymbol("bar", r"\bar", "̄", "accent", "Bar"),
    "vec": MathSymbol("vec", r"\vec", "⃗", "accent", "Vector"),
    "dot": MathSymbol("dot", r"\dot", "̇", "accent", "Dot"),
    "ddot": MathSymbol("ddot", r"\ddot", "̈", "accent", "Double dot"),
    "dddot": MathSymbol("dddot", r"\dddot", "⃛", "accent", "Triple dot"),

    # Special constants
    "e": MathSymbol("e", r"\mathrm{e}", "e", "constant", "Euler's number"),
    "i": MathSymbol("i", r"\mathrm{i}", "i", "constant", "Imaginary unit"),
    "pi": MathSymbol("pi", r"\pi", "π", "constant", "Pi"),
    "hbar": MathSymbol("hbar", r"\hbar", "ℏ", "constant", "Reduced Planck constant"),

    # Text-style
    "mathrm": MathSymbol("mathrm", r"\mathrm", "", "text", "Roman text"),
    "mathit": MathSymbol("mathit", r"\mathit", "", "text", "Italic text"),
    "mathbf": MathSymbol("mathbf", r"\mathbf", "", "text", "Bold text"),
    "mathtt": MathSymbol("mathtt", r"\mathtt", "", "text", "Typewriter text"),
    "mathcal": MathSymbol("mathcal", r"\mathcal", "", "text", "Calligraphic text"),
    "mathbb": MathSymbol("mathbb", r"\mathbb", "", "text", "Blackboard bold"),
    "mathfrak": MathSymbol("mathfrak", r"\mathfrak", "", "text", "Fraktur"),
    "mathscr": MathSymbol("mathscr", r"\mathscr", "", "text", "Script"),

    # Miscellaneous
    "degree": MathSymbol("degree", r"^\circ", "°", "misc", "Degree"),
    "checkmark": MathSymbol("checkmark", r"\checkmark", "✓", "misc", "Check mark"),
    "xmark": MathSymbol("xmark", r"\times", "✗", "misc", "Cross mark"),
}


# Symbol categories
SYMBOL_CATEGORIES = {
    "greek": "Greek Letters",
    "operator": "Operators",
    "relation": "Relations",
    "arrow": "Arrows",
    "calculus": "Calculus",
    "set": "Set Theory",
    "logic": "Logic",
    "geometry": "Geometry",
    "delimiter": "Delimiters",
    "accent": "Accents",
    "constant": "Constants",
    "text": "Text Styles",
    "misc": "Miscellaneous",
}


def get_symbol(name: str) -> Optional[MathSymbol]:
    """Get symbol by name."""
    return MATH_SYMBOLS.get(name.lower())


def get_symbols_by_category(category: str) -> List[MathSymbol]:
    """Get all symbols in a category."""
    return [s for s in MATH_SYMBOLS.values() if s.category == category]


def search_symbols(query: str) -> List[MathSymbol]:
    """Search symbols by name, latex, or description."""
    query = query.lower()
    results = []
    for symbol in MATH_SYMBOLS.values():
        if (query in symbol.name.lower() or
            query in symbol.latex.lower() or
            query in symbol.description.lower() or
            query == symbol.unicode):
            results.append(symbol)
    return results


def replace_unicode_with_latex(text: str) -> str:
    """Replace Unicode math symbols with LaTeX."""
    result = text
    # Sort by unicode length descending to avoid partial replacements
    symbols = sorted(MATH_SYMBOLS.values(), key=lambda s: len(s.unicode), reverse=True)
    for symbol in symbols:
        if symbol.unicode and symbol.unicode in result:
            result = result.replace(symbol.unicode, symbol.latex)
    return result


def replace_latex_with_unicode(text: str) -> str:
    """Replace LaTeX math symbols with Unicode (for display)."""
    result = text
    # Sort by latex length descending
    symbols = sorted(MATH_SYMBOLS.values(), key=lambda s: len(s.latex), reverse=True)
    for symbol in symbols:
        if symbol.latex in result:
            result = result.replace(symbol.latex, symbol.unicode)
    return result


def validate_latex_symbols(latex: str) -> Tuple[bool, List[str]]:
    """Validate that LaTeX uses known symbols."""
    errors = []
    # Find all LaTeX commands
    commands = re.findall(r'\\[a-zA-Z]+', latex)
    for cmd in commands:
        name = cmd[1:]  # Remove backslash
        if name not in MATH_SYMBOLS and name not in {
            'frac', 'sqrt', 'sum', 'int', 'lim', 'sin', 'cos', 'tan',
            'log', 'ln', 'exp', 'max', 'min', 'sup', 'inf', 'det',
            'dim', 'ker', 'im', 'hom', 'mod', 'pmod', 'bmod',
            'left', 'right', 'big', 'Big', 'bigg', 'Bigg',
            'begin', 'end', 'displaystyle', 'textstyle',
            'scriptstyle', 'scriptscriptstyle', 'quad', 'qquad',
            'thinspace', 'medspace', 'thickspace', 'negthinspace',
            'text', 'mbox', 'textbf', 'textit', 'mathtt',
            'overline', 'underline', 'overbrace', 'underbrace',
            'widehat', 'widetilde', 'overrightarrow', 'overleftarrow',
            'color', 'textcolor', 'boxed', 'fbox',
        }:
            errors.append(f"Unknown LaTeX command: {cmd}")
    return len(errors) == 0, errors


__all__ = [
    "MathSymbol", "MATH_SYMBOLS", "SYMBOL_CATEGORIES",
    "get_symbol", "get_symbols_by_category", "search_symbols",
    "replace_unicode_with_latex", "replace_latex_with_unicode",
    "validate_latex_symbols",
]
