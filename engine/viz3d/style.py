"""Theme -> 3D look.

Every viz3d scene derives its colors, floor, bloom and lighting from the spec
theme, so a 3D scene sits naturally between the 2D cards of the same video
without the prompt having to say anything about materials or lights.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Tuple

LOOKS = ("auto", "neon", "studio", "glass", "clay", "blueprint")


def _rgb(hex_color: str) -> Tuple[int, int, int]:
    text = hex_color.lstrip("#")
    if len(text) == 3:
        text = "".join(c * 2 for c in text)
    return int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)


def _hex(rgb) -> str:
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(round(c)))) for c in rgb)


def mix(a: str, b: str, t: float) -> str:
    ra, rb = _rgb(a), _rgb(b)
    return _hex([x + (y - x) * t for x, y in zip(ra, rb)])


def luminance(hex_color: str) -> float:
    vals = []
    for c in _rgb(hex_color):
        v = c / 255
        vals.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]


def is_hex(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    text = value.lstrip("#")
    return value.startswith("#") and len(text) in (3, 6) and all(c in "0123456789abcdefABCDEF" for c in text)


def theme_name(spec: Dict[str, Any]) -> str:
    from engine.design.themes import LEGACY_PALETTE_MAP
    theme_spec = spec.get("theme") or {}
    preset = theme_spec.get("preset", "midnight_technology") if isinstance(theme_spec, dict) else theme_spec
    return LEGACY_PALETTE_MAP.get(preset, preset) or "midnight_technology"


def theme_colors(spec: Dict[str, Any]) -> Dict[str, str]:
    from engine.design.themes import get_theme
    try:
        theme = get_theme(theme_name(spec))
    except Exception:
        theme = get_theme("midnight_technology")
    c = theme.colors
    colors = {
        "background": c.background, "surface": c.surface, "surface_elevated": c.surface_elevated,
        "primary": c.primary, "secondary": c.secondary, "accent": c.accent,
        "success": c.success, "warning": c.warning, "danger": c.danger,
        "text": c.text_primary, "text_secondary": c.text_secondary, "muted": c.text_muted,
        "border": c.border, "highlight": c.highlight,
    }
    theme_spec = spec.get("theme") if isinstance(spec.get("theme"), dict) else {}
    overrides = (theme_spec or {}).get("overrides") or {}
    mapping = {"bg_1": "background", "bg_2": "surface", "text_primary": "text",
               "text_secondary": "text_secondary", "text_muted": "muted", "accent_1": "primary", "accent_2": "accent"}
    colors.update(THEME_TUNING.get(str(theme_name(spec)), {}).get("colors", {}))
    for token, key in mapping.items():
        if is_hex(overrides.get(token)):
            colors[key] = overrides[token]
    return colors


def palette(colors: Dict[str, str]) -> List[str]:
    """Distinct series colors, theme brand colors first."""
    seen, out = set(), []
    extra = ["#22d3ee", "#a78bfa", "#f472b6", "#34d399", "#fbbf24", "#fb7185", "#60a5fa", "#f97316"]
    for value in [colors["primary"], colors["accent"], colors["secondary"], colors["success"],
                  colors["warning"], colors["danger"], *extra]:
        key = value.lower()
        if key in seen:
            continue
        # Skip near-black/near-white brand colors (e.g. editorial themes):
        # they read as "missing" on a chart.
        lum = luminance(value)
        if lum < 0.03 or lum > 0.85:
            continue
        seen.add(key)
        out.append(value)
    return out


# Themes that want a restrained series palette instead of the generic one
# (which falls back to saturated extras such as cyan and violet).
THEME_PALETTES: Dict[str, List[str]] = {
    "crimson_neon": ["#FF1F3D", "#C40A26", "#FF5468", "#8A0B1F", "#E3243F", "#6E0818", "#FF7A8A"],
    "crimson_noir": ["#8F2430", "#4A4A52", "#B5646C", "#6A6A73", "#5E2229", "#8C8279", "#33333A"],
}

# Per-theme rig tuning applied after the look. "Premium" themes keep glow
# and grid quiet so the content, not the effects, carries the scene.
THEME_TUNING: Dict[str, Dict[str, Any]] = {
    # Vibrant sibling of crimson_noir: saturated scarlet, neon edges, glowing grid.
    "crimson_neon": {
        "auto_look": "neon",
        "colors": {"muted": "#5E4A4E"},
        "style": {"bloom": 0.7, "grid_strength": 0.75, "floor_roughness": 0.25, "floor_opacity": 0.85,
                  "ambient": 0.22, "ambient_color": "#ffe3e7", "light_energy": 1.05,
                  "lights": "dramatic", "edge_color": "#FF2E4D", "bg_glow": 1.15},
    },
    "crimson_noir": {
        "auto_look": "studio",
        # 3D uses "muted" only to dim objects, never for text, so it keeps a
        # deeper grey than the theme's (accessible) muted text color.
        "colors": {"muted": "#6E6E77"},
        "style": {"bloom": 0.22, "grid_strength": 0.2, "floor_roughness": 0.42, "floor_opacity": 0.7,
                  "ambient": 0.16, "ambient_color": "#f3ece6", "light_energy": 0.95,
                  "lights": "dramatic", "edge_color": "#8A3540", "bg_glow": 0.5},
    },
}


def build_style(spec: Dict[str, Any], look: str = "auto") -> Dict[str, Any]:
    colors = theme_colors(spec)
    name = str(theme_name(spec))
    tuning = THEME_TUNING.get(name, {})
    dark = luminance(colors["background"]) < 0.25
    look = look if look in LOOKS else "auto"
    if look == "auto":
        look = tuning.get("auto_look") or ("neon" if dark else "studio")
    pal = list(THEME_PALETTES[name]) if name in THEME_PALETTES else palette(colors)
    primary = pal[0] if pal else colors["primary"]
    style: Dict[str, Any] = {
        "look": look,
        "dark": dark,
        "background": colors["background"],
        "surface": colors["surface_elevated"] if dark else colors["surface"],
        "primary": primary,
        "accent": colors["accent"],
        "highlight": colors["warning"] if dark else colors["accent"],
        "text": colors["text"],
        "visited": colors["success"],
        "text_secondary": colors["text_secondary"],
        "muted": mix(colors["muted"], colors["background"], 0.35),
        "palette": pal,
        "rim_color": primary,
        "colors": colors,
    }
    if dark:
        style.update({
            "floor": "grid", "floor_color": mix(colors["background"], "#000000", 0.25),
            "grid_color": mix(primary, colors["background"], 0.7), "grid_strength": 0.55, "floor_opacity": 0.9,
            "floor_roughness": 0.22, "bloom": 0.55, "ambient": 0.28, "ambient_color": mix(primary, "#ffffff", 0.6),
            "lights": "studio", "light_energy": 1.0, "edge_color": primary,
        })
    else:
        style.update({
            "floor": "glossy", "floor_color": mix(colors["background"], colors["text"], 0.1), "floor_opacity": 0.55,
            "grid_color": mix(colors["border"], colors["background"], 0.2), "grid_strength": 0.0,
            "floor_roughness": 0.55, "bloom": 0.0, "ambient": 0.65, "ambient_color": "#ffffff",
            "lights": "bright", "light_energy": 0.7, "edge_color": mix(colors["text"], colors["background"], 0.45),
        })
    if look == "glass":
        style.update({"bloom": 0.7 if dark else 0.15, "lights": "dramatic" if dark else "studio"})
    elif look == "clay":
        style.update({"bloom": 0.0, "lights": "bright", "floor": "glossy", "ambient": 0.6})
    elif look == "blueprint":
        style.update({"floor": "grid", "grid_strength": 1.6, "bloom": 0.8 if dark else 0.2})
    elif look == "studio" and dark:
        style.update({"floor": "glossy", "bloom": 0.35})
    style.update(tuning.get("style", {}))
    style["theme"] = name
    return style


def material_for(style: Dict[str, Any], role: str) -> str:
    """Which material preset a role (bar, node, panel, edge...) gets in a look."""
    look = style["look"]
    table = {
        "neon": {"solid": "glossy", "panel": "glossy", "edge": "neon", "accent": "glossy"},
        "studio": {"solid": "glossy", "panel": "soft", "edge": "soft", "accent": "glossy"},
        "glass": {"solid": "frosted", "panel": "frosted", "edge": "neon", "accent": "glossy"},
        "clay": {"solid": "matte", "panel": "matte", "edge": "matte", "accent": "matte"},
        "blueprint": {"solid": "glossy", "panel": "frosted", "edge": "neon", "accent": "neon"},
    }
    return table.get(look, table["neon"]).get(role, "glossy")


def paint_background(style: Dict[str, Any], spec: Dict[str, Any], width: int, height: int, out: Path) -> Path:
    """The same quiet gradient + soft color glow the 2D reel cards use."""
    from PIL import Image, ImageDraw, ImageFilter

    bg = style["background"]
    image = Image.new("RGBA", (width, height), (*_rgb(bg), 255))
    overrides = ((spec.get("theme") or {}).get("overrides") or {}) if isinstance(spec.get("theme"), dict) else {}
    try:
        from engine.design.gradients import get_theme_gradients, render_linear_gradient
        gradients = get_theme_gradients(theme_name(spec))
        if gradients and "bg_1" not in overrides:
            image.alpha_composite(render_linear_gradient(width, height, gradients["hero"]))
    except Exception:
        pass
    glow = Image.new("RGBA", image.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    rgb = _rgb(style["primary"])
    strength = style.get("bg_glow", 1.0 if style["dark"] else 0.5)
    gd.ellipse((int(width * .42), int(height * .22), int(width * 1.14), int(height * .57)), fill=(*rgb, int(48 * strength)))
    gd.ellipse((-int(width * .55), int(height * .62), int(width * .5), int(height * .95)), fill=(*rgb, int(24 * strength)))
    glow = glow.filter(ImageFilter.GaussianBlur(max(24, width // 12)))
    image = Image.alpha_composite(image, glow)
    out.parent.mkdir(parents=True, exist_ok=True)
    image.convert("RGB").save(out)
    return out


__all__ = ["LOOKS", "build_style", "paint_background", "palette", "theme_colors", "material_for", "mix", "luminance", "is_hex"]
