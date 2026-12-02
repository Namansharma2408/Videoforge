"""
VideoForge Scene IR - Materials Module

Material definitions, presets, and factory functions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from enum import Enum

from .models import (
    MaterialType,
    MaterialProperties,
    TextureProperties,
    Vector3,
    generate_id,
    StrictModel,
    MaterialPreset,
)


class ShaderType(str, Enum):
    """Shader types for Blender material nodes."""
    PRINCIPLED_BSDF = "principled_bsdf"
    EMISSION = "emission"
    GLASS = "glass"
    TRANSPARENT = "transparent"
    MIX = "mix"
    ADD = "add"
    MULTIPLY = "multiply"
    VECTOR_MATH = "vector_math"
    MATH = "math"
    COLOR_RAMP = "color_ramp"
    TEXTURE_COORDINATE = "texture_coordinate"
    MAPPING = "mapping"
    IMAGE_TEXTURE = "image_texture"
    NOISE_TEXTURE = "noise_texture"
    VORONOI_TEXTURE = "voronoi_texture"
    WAVE_TEXTURE = "wave_texture"
    GRADIENT_TEXTURE = "gradient_texture"
    FRESNEL = "fresnel"
    LAYER_WEIGHT = "layer_weight"
    LIGHT_PATH = "light_path"
    RGB = "rgb"
    VALUE = "value"
    VECTOR = "vector"
    NORMAL_MAP = "normal_map"
    BUMP = "bump"
    DISPLACEMENT = "displacement"
    ATTRIBUTE = "attribute"
    OBJECT_INFO = "object_info"
    GEOMETRY = "geometry"
    TANGENT = "tangent"
    UV_MAP = "uv_map"
    CURVE_RGB = "curve_rgb"
    CURVE_VECTOR = "curve_vector"
    HUE_SATURATION = "hue_saturation"
    GAMMA = "gamma"
    BRIGHTNESS_CONTRAST = "brightness_contrast"
    INVERT = "invert"
    MIX_RGB = "mix_rgb"


@dataclass
class NodeConnection:
    """Connection between shader nodes."""
    from_node: str
    from_socket: str
    to_node: str
    to_socket: str


@dataclass
class ShaderNode:
    """Shader node definition."""
    name: str
    type: ShaderType
    location: Tuple[float, float] = (0, 0)
    inputs: Dict[str, Any] = field(default_factory=dict)
    properties: Dict[str, Any] = field(default_factory=dict)
    label: str = ""
    hide: bool = False


# Color definitions for presets (sRGB, 0-1)
PRESET_COLORS = {
    "red": (0.8, 0.1, 0.1),
    "blue": (0.1, 0.3, 0.8),
    "green": (0.1, 0.7, 0.2),
    "yellow": (0.9, 0.8, 0.1),
    "orange": (0.9, 0.5, 0.1),
    "purple": (0.6, 0.2, 0.8),
    "cyan": (0.1, 0.8, 0.8),
    "magenta": (0.8, 0.1, 0.8),
    "white": (0.95, 0.95, 0.95),
    "black": (0.05, 0.05, 0.05),
    "gray": (0.5, 0.5, 0.5),
    "gold": (1.0, 0.84, 0.0),
    "silver": (0.75, 0.75, 0.75),
    "copper": (0.72, 0.45, 0.20),
    "brass": (0.85, 0.70, 0.30),
    "bronze": (0.80, 0.50, 0.20),
    "neon_blue": (0.0, 0.8, 1.0),
    "neon_pink": (1.0, 0.0, 0.8),
    "neon_green": (0.5, 1.0, 0.0),
    "neon_orange": (1.0, 0.6, 0.0),
}


def srgb_to_linear(c: float) -> float:
    """Convert sRGB to linear color space."""
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def linear_to_srgb(c: float) -> float:
    """Convert linear to sRGB color space."""
    if c <= 0.0031308:
        return c * 12.92
    return 1.055 * (c ** (1/2.4)) - 0.055


def color_srgb_to_linear(rgb: Tuple[float, float, float]) -> Tuple[float, float, float]:
    """Convert sRGB tuple to linear."""
    return tuple(srgb_to_linear(c) for c in rgb)


def color_linear_to_srgb(rgb: Tuple[float, float, float]) -> Tuple[float, float, float]:
    """Convert linear tuple to sRGB."""
    return tuple(linear_to_srgb(c) for c in rgb)


# Base material configurations (linear color space)
MATERIAL_PRESETS: Dict[MaterialPreset, Dict[str, Any]] = {
    MaterialPreset.DEFAULT: {
        "type": MaterialType.MATTE,
        "base_color": [0.8, 0.8, 0.8, 1.0],
        "roughness": 0.5,
        "metallic": 0.0,
    },
    MaterialPreset.MATTE_WHITE: {
        "type": MaterialType.MATTE,
        "base_color": color_srgb_to_linear(PRESET_COLORS["white"]) + (1.0,),
        "roughness": 0.9,
        "metallic": 0.0,
    },
    MaterialPreset.MATTE_BLACK: {
        "type": MaterialType.MATTE,
        "base_color": color_srgb_to_linear(PRESET_COLORS["black"]) + (1.0,),
        "roughness": 0.9,
        "metallic": 0.0,
    },
    MaterialPreset.MATTE_GRAY: {
        "type": MaterialType.MATTE,
        "base_color": color_srgb_to_linear(PRESET_COLORS["gray"]) + (1.0,),
        "roughness": 0.7,
        "metallic": 0.0,
    },
    MaterialPreset.RED: {
        "type": MaterialType.MATTE,
        "base_color": color_srgb_to_linear(PRESET_COLORS["red"]) + (1.0,),
        "roughness": 0.4,
        "metallic": 0.0,
    },
    MaterialPreset.BLUE: {
        "type": MaterialType.MATTE,
        "base_color": color_srgb_to_linear(PRESET_COLORS["blue"]) + (1.0,),
        "roughness": 0.4,
        "metallic": 0.0,
    },
    MaterialPreset.GREEN: {
        "type": MaterialType.MATTE,
        "base_color": color_srgb_to_linear(PRESET_COLORS["green"]) + (1.0,),
        "roughness": 0.4,
        "metallic": 0.0,
    },
    MaterialPreset.YELLOW: {
        "type": MaterialType.MATTE,
        "base_color": color_srgb_to_linear(PRESET_COLORS["yellow"]) + (1.0,),
        "roughness": 0.4,
        "metallic": 0.0,
    },
    MaterialPreset.ORANGE: {
        "type": MaterialType.MATTE,
        "base_color": color_srgb_to_linear(PRESET_COLORS["orange"]) + (1.0,),
        "roughness": 0.4,
        "metallic": 0.0,
    },
    MaterialPreset.PURPLE: {
        "type": MaterialType.MATTE,
        "base_color": color_srgb_to_linear(PRESET_COLORS["purple"]) + (1.0,),
        "roughness": 0.4,
        "metallic": 0.0,
    },
    MaterialPreset.CYAN: {
        "type": MaterialType.MATTE,
        "base_color": color_srgb_to_linear(PRESET_COLORS["cyan"]) + (1.0,),
        "roughness": 0.4,
        "metallic": 0.0,
    },
    MaterialPreset.MAGENTA: {
        "type": MaterialType.MATTE,
        "base_color": color_srgb_to_linear(PRESET_COLORS["magenta"]) + (1.0,),
        "roughness": 0.4,
        "metallic": 0.0,
    },
    MaterialPreset.GOLD: {
        "type": MaterialType.METALLIC,
        "base_color": color_srgb_to_linear(PRESET_COLORS["gold"]) + (1.0,),
        "roughness": 0.2,
        "metallic": 1.0,
    },
    MaterialPreset.SILVER: {
        "type": MaterialType.METALLIC,
        "base_color": color_srgb_to_linear(PRESET_COLORS["silver"]) + (1.0,),
        "roughness": 0.1,
        "metallic": 1.0,
    },
    MaterialPreset.COPPER: {
        "type": MaterialType.METALLIC,
        "base_color": color_srgb_to_linear(PRESET_COLORS["copper"]) + (1.0,),
        "roughness": 0.15,
        "metallic": 1.0,
    },
    MaterialPreset.BRASS: {
        "type": MaterialType.METALLIC,
        "base_color": color_srgb_to_linear(PRESET_COLORS["brass"]) + (1.0,),
        "roughness": 0.15,
        "metallic": 1.0,
    },
    MaterialPreset.BRONZE: {
        "type": MaterialType.METALLIC,
        "base_color": color_srgb_to_linear(PRESET_COLORS["bronze"]) + (1.0,),
        "roughness": 0.2,
        "metallic": 1.0,
    },
    MaterialPreset.CHROME: {
        "type": MaterialType.METALLIC,
        "base_color": [1.0, 1.0, 1.0, 1.0],
        "roughness": 0.0,
        "metallic": 1.0,
    },
    MaterialPreset.STEEL: {
        "type": MaterialType.METALLIC,
        "base_color": [0.6, 0.6, 0.65, 1.0],
        "roughness": 0.3,
        "metallic": 1.0,
    },
    MaterialPreset.IRON: {
        "type": MaterialType.METALLIC,
        "base_color": [0.4, 0.35, 0.3, 1.0],
        "roughness": 0.5,
        "metallic": 1.0,
    },
    MaterialPreset.ALUMINUM: {
        "type": MaterialType.METALLIC,
        "base_color": [0.9, 0.9, 0.92, 1.0],
        "roughness": 0.2,
        "metallic": 1.0,
    },
    MaterialPreset.TITANIUM: {
        "type": MaterialType.METALLIC,
        "base_color": [0.65, 0.65, 0.7, 1.0],
        "roughness": 0.25,
        "metallic": 1.0,
    },
    MaterialPreset.CLEAR_GLASS: {
        "type": MaterialType.GLASS,
        "base_color": [1.0, 1.0, 1.0, 1.0],
        "roughness": 0.0,
        "metallic": 0.0,
        "ior": 1.5,
        "transmission": 1.0,
    },
    MaterialPreset.COLORED_GLASS: {
        "type": MaterialType.GLASS,
        "base_color": color_srgb_to_linear(PRESET_COLORS["blue"]) + (0.8,),
        "roughness": 0.0,
        "metallic": 0.0,
        "ior": 1.5,
        "transmission": 0.9,
    },
    MaterialPreset.FROSTED_GLASS: {
        "type": MaterialType.GLASS,
        "base_color": [1.0, 1.0, 1.0, 0.5],
        "roughness": 0.3,
        "metallic": 0.0,
        "ior": 1.5,
        "transmission": 0.8,
    },
    MaterialPreset.WATER: {
        "type": MaterialType.GLASS,
        "base_color": [0.1, 0.3, 0.6, 0.8],
        "roughness": 0.02,
        "metallic": 0.0,
        "ior": 1.33,
        "transmission": 0.95,
    },
    MaterialPreset.DIAMOND: {
        "type": MaterialType.GLASS,
        "base_color": [1.0, 1.0, 1.0, 1.0],
        "roughness": 0.0,
        "metallic": 0.0,
        "ior": 2.42,
        "transmission": 1.0,
    },
    MaterialPreset.EMISSION_WHITE: {
        "type": MaterialType.EMISSIVE,
        "base_color": [1.0, 1.0, 1.0, 1.0],
        "emission_color": [1.0, 1.0, 1.0, 1.0],
        "emission_strength": 10.0,
    },
    MaterialPreset.EMISSION_RED: {
        "type": MaterialType.EMISSIVE,
        "base_color": color_srgb_to_linear(PRESET_COLORS["red"]) + (1.0,),
        "emission_color": color_srgb_to_linear(PRESET_COLORS["red"]) + (1.0,),
        "emission_strength": 15.0,
    },
    MaterialPreset.EMISSION_BLUE: {
        "type": MaterialType.EMISSIVE,
        "base_color": color_srgb_to_linear(PRESET_COLORS["blue"]) + (1.0,),
        "emission_color": color_srgb_to_linear(PRESET_COLORS["blue"]) + (1.0,),
        "emission_strength": 15.0,
    },
    MaterialPreset.EMISSION_GREEN: {
        "type": MaterialType.EMISSIVE,
        "base_color": color_srgb_to_linear(PRESET_COLORS["green"]) + (1.0,),
        "emission_color": color_srgb_to_linear(PRESET_COLORS["green"]) + (1.0,),
        "emission_strength": 15.0,
    },
    MaterialPreset.NEON_BLUE: {
        "type": MaterialType.EMISSIVE,
        "base_color": color_srgb_to_linear(PRESET_COLORS["neon_blue"]) + (1.0,),
        "emission_color": color_srgb_to_linear(PRESET_COLORS["neon_blue"]) + (1.0,),
        "emission_strength": 30.0,
    },
    MaterialPreset.NEON_PINK: {
        "type": MaterialType.EMISSIVE,
        "base_color": color_srgb_to_linear(PRESET_COLORS["neon_pink"]) + (1.0,),
        "emission_color": color_srgb_to_linear(PRESET_COLORS["neon_pink"]) + (1.0,),
        "emission_strength": 30.0,
    },
    MaterialPreset.NEON_GREEN: {
        "type": MaterialType.EMISSIVE,
        "base_color": color_srgb_to_linear(PRESET_COLORS["neon_green"]) + (1.0,),
        "emission_color": color_srgb_to_linear(PRESET_COLORS["neon_green"]) + (1.0,),
        "emission_strength": 30.0,
    },
    MaterialPreset.NEON_ORANGE: {
        "type": MaterialType.EMISSIVE,
        "base_color": color_srgb_to_linear(PRESET_COLORS["neon_orange"]) + (1.0,),
        "emission_color": color_srgb_to_linear(PRESET_COLORS["neon_orange"]) + (1.0,),
        "emission_strength": 30.0,
    },
    MaterialPreset.PLASTIC_WHITE: {
        "type": MaterialType.PLASTIC,
        "base_color": color_srgb_to_linear(PRESET_COLORS["white"]) + (1.0,),
        "roughness": 0.3,
        "metallic": 0.0,
        "specular": 0.5,
    },
    MaterialPreset.PLASTIC_BLACK: {
        "type": MaterialType.PLASTIC,
        "base_color": color_srgb_to_linear(PRESET_COLORS["black"]) + (1.0,),
        "roughness": 0.3,
        "metallic": 0.0,
        "specular": 0.5,
    },
    MaterialPreset.RUBBER: {
        "type": MaterialType.RUBBER,
        "base_color": [0.1, 0.1, 0.1, 1.0],
        "roughness": 0.8,
        "metallic": 0.0,
    },
    MaterialPreset.CERAMIC: {
        "type": MaterialType.CERAMIC,
        "base_color": [0.95, 0.95, 0.95, 1.0],
        "roughness": 0.1,
        "metallic": 0.0,
    },
    MaterialPreset.CERAMIC_GLOSSY: {
        "type": MaterialType.CERAMIC,
        "base_color": [1.0, 1.0, 1.0, 1.0],
        "roughness": 0.02,
        "metallic": 0.0,
    },
    MaterialPreset.HOLOGRAPHIC: {
        "type": MaterialType.HOLOGRAPHIC,
        "base_color": [0.5, 0.5, 0.5, 0.5],
        "roughness": 0.2,
        "metallic": 0.0,
        "transmission": 0.3,
        "emission_strength": 2.0,
    },
    MaterialPreset.IRIDESCENT: {
        "type": MaterialType.HOLOGRAPHIC,
        "base_color": [0.8, 0.8, 0.8, 0.8],
        "roughness": 0.15,
        "metallic": 0.0,
        "transmission": 0.1,
    },
    MaterialPreset.PEARLESCENT: {
        "type": MaterialType.HOLOGRAPHIC,
        "base_color": [0.9, 0.85, 0.8, 1.0],
        "roughness": 0.2,
        "metallic": 0.1,
    },
    MaterialPreset.VELVET: {
        "type": MaterialType.MATTE,
        "base_color": [0.3, 0.1, 0.3, 1.0],
        "roughness": 0.9,
        "metallic": 0.0,
    },
    MaterialPreset.SCIENTIFIC: {
        "type": MaterialType.SCIENTIFIC,
        "base_color": [0.2, 0.4, 0.8, 1.0],
        "roughness": 0.3,
        "metallic": 0.0,
        "emission_color": [0.0, 0.5, 1.0, 1.0],
        "emission_strength": 1.0,
    },
    MaterialPreset.WIREFRAME: {
        "type": MaterialType.WIREFRAME_MATERIAL,
        "base_color": [1.0, 1.0, 1.0, 1.0],
        "roughness": 0.0,
        "metallic": 0.0,
        "wireframe_width": 0.01,
    },
    MaterialPreset.CHALK: {
        "type": MaterialType.MATTE,
        "base_color": [0.9, 0.9, 0.85, 1.0],
        "roughness": 0.95,
        "metallic": 0.0,
    },
    MaterialPreset.WHITEBOARD: {
        "type": MaterialType.MATTE,
        "base_color": [0.95, 0.95, 0.95, 1.0],
        "roughness": 0.2,
        "metallic": 0.0,
    },
    MaterialPreset.GRAPH_PAPER: {
        "type": MaterialType.MATTE,
        "base_color": [0.95, 0.95, 0.95, 1.0],
        "roughness": 0.5,
        "metallic": 0.0,
    },
    MaterialPreset.CIRCUIT_BOARD: {
        "type": MaterialType.MATTE,
        "base_color": [0.05, 0.3, 0.1, 1.0],
        "roughness": 0.4,
        "metallic": 0.0,
    },
}


class MaterialFactory:
    """Factory for creating materials."""

    @staticmethod
    def create_from_preset(preset: MaterialPreset, name: str = "") -> MaterialProperties:
        """Create material from preset."""
        if preset not in MATERIAL_PRESETS:
            raise ValueError(f"Unknown material preset: {preset}")

        config = MATERIAL_PRESETS[preset].copy()
        if not name:
            name = preset.value

        return MaterialProperties(
            type=config.pop("type", MaterialType.MATTE),
            name=name,
            **config
        )

    @staticmethod
    def create_custom(material_type: MaterialType, name: str,
                      base_color: Tuple[float, float, float, float] = (0.8, 0.8, 0.8, 1.0),
                      roughness: float = 0.5,
                      metallic: float = 0.0,
                      **kwargs) -> MaterialProperties:
        """Create custom material."""
        return MaterialProperties(
            type=material_type,
            name=name,
            base_color=list(base_color),
            roughness=roughness,
            metallic=metallic,
            **kwargs
        )

    @staticmethod
    def create_matte(color: Tuple[float, float, float], roughness: float = 0.5, name: str = "") -> MaterialProperties:
        """Create matte material."""
        return MaterialFactory.create_custom(
            MaterialType.MATTE,
            name or f"matte_{color[0]:.2f}_{color[1]:.2f}_{color[2]:.2f}",
            base_color=(*color, 1.0),
            roughness=roughness,
            metallic=0.0
        )

    @staticmethod
    def create_metallic(color: Tuple[float, float, float], roughness: float = 0.2, name: str = "") -> MaterialProperties:
        """Create metallic material."""
        return MaterialFactory.create_custom(
            MaterialType.METALLIC,
            name or f"metal_{color[0]:.2f}_{color[1]:.2f}_{color[2]:.2f}",
            base_color=(*color, 1.0),
            roughness=roughness,
            metallic=1.0
        )

    @staticmethod
    def create_glass(color: Tuple[float, float, float] = (1.0, 1.0, 1.0),
                     roughness: float = 0.0,
                     ior: float = 1.5,
                     transmission: float = 1.0,
                     name: str = "") -> MaterialProperties:
        """Create glass material."""
        return MaterialFactory.create_custom(
            MaterialType.GLASS,
            name or "glass",
            base_color=(*color, 1.0),
            roughness=roughness,
            metallic=0.0,
            ior=ior,
            transmission=transmission
        )

    @staticmethod
    def create_emissive(color: Tuple[float, float, float],
                        strength: float = 10.0,
                        name: str = "") -> MaterialProperties:
        """Create emissive material."""
        return MaterialFactory.create_custom(
            MaterialType.EMISSIVE,
            name or f"emission_{color[0]:.2f}_{color[1]:.2f}_{color[2]:.2f}",
            base_color=(*color, 1.0),
            emission_color=(*color, 1.0),
            emission_strength=strength
        )

    @staticmethod
    def create_plastic(color: Tuple[float, float, float],
                       roughness: float = 0.3,
                       name: str = "") -> MaterialProperties:
        """Create plastic material."""
        return MaterialFactory.create_custom(
            MaterialType.PLASTIC,
            name or f"plastic_{color[0]:.2f}_{color[1]:.2f}_{color[2]:.2f}",
            base_color=(*color, 1.0),
            roughness=roughness,
            metallic=0.0
        )

    @staticmethod
    def create_holographic(name: str = "holographic") -> MaterialProperties:
        """Create holographic material."""
        return MaterialProperties(
            type=MaterialType.HOLOGRAPHIC,
            name=name,
            base_color=[0.5, 0.5, 0.5, 0.5],
            roughness=0.2,
            metallic=0.0,
            transmission=0.3,
            emission_strength=2.0,
        )

    @staticmethod
    def create_scientific(name: str = "scientific") -> MaterialProperties:
        """Create scientific visualization material."""
        return MaterialProperties(
            type=MaterialType.SCIENTIFIC,
            name=name,
            base_color=[0.2, 0.4, 0.8, 1.0],
            roughness=0.3,
            metallic=0.0,
            emission_color=[0.0, 0.5, 1.0, 1.0],
            emission_strength=1.0,
        )

    @staticmethod
    def create_wireframe(color: Tuple[float, float, float] = (1.0, 1.0, 1.0),
                         width: float = 0.01,
                         name: str = "wireframe") -> MaterialProperties:
        """Create wireframe material."""
        return MaterialProperties(
            type=MaterialType.WIREFRAME_MATERIAL,
            name=name,
            base_color=[*color, 1.0],
            roughness=0.0,
            metallic=0.0,
            custom_properties={"wireframe_width": width}
        )

    @staticmethod
    def create_transparent(color: Tuple[float, float, float] = (1.0, 1.0, 1.0),
                           alpha: float = 0.5,
                           name: str = "") -> MaterialProperties:
        """Create transparent material."""
        return MaterialProperties(
            type=MaterialType.TRANSPARENT,
            name=name or f"transparent_{alpha:.2f}",
            base_color=[*color, alpha],
            roughness=0.1,
            metallic=0.0,
            alpha=alpha,
        )

    @staticmethod
    def mix_materials(mat1: MaterialProperties, mat2: MaterialProperties,
                      factor: float = 0.5, name: str = "") -> MaterialProperties:
        """Create mixed material (conceptual - actual mixing happens in renderer)."""
        return MaterialProperties(
            type=MaterialType.CUSTOM,
            name=name or f"mix_{mat1.name}_{mat2.name}",
            base_color=[
                mat1.base_color[0] * (1 - factor) + mat2.base_color[0] * factor,
                mat1.base_color[1] * (1 - factor) + mat2.base_color[1] * factor,
                mat1.base_color[2] * (1 - factor) + mat2.base_color[2] * factor,
                mat1.base_color[3] * (1 - factor) + mat2.base_color[3] * factor,
            ],
            roughness=mat1.roughness * (1 - factor) + mat2.roughness * factor,
            metallic=mat1.metallic * (1 - factor) + mat2.metallic * factor,
            custom_properties={"mix_factor": factor, "material_a": mat1.name, "material_b": mat2.name}
        )


# Educational theme material collections
EDUCATIONAL_MATERIAL_SETS = {
    "dark_cinematic_education": {
        "primary": MaterialPreset.NEON_BLUE,
        "secondary": MaterialPreset.NEON_PINK,
        "accent": MaterialPreset.GOLD,
        "background": MaterialPreset.MATTE_BLACK,
        "surface": MaterialPreset.MATTE_GRAY,
        "text": MaterialPreset.EMISSION_WHITE,
        "highlight": MaterialPreset.NEON_GREEN,
        "wireframe": MaterialPreset.WIREFRAME,
        "grid": MaterialPreset.WIREFRAME,
    },
    "black_red_technology": {
        "primary": MaterialPreset.NEON_PINK,
        "secondary": MaterialPreset.RED,
        "accent": MaterialPreset.GOLD,
        "background": MaterialPreset.MATTE_BLACK,
        "surface": MaterialPreset.MATTE_GRAY,
        "text": MaterialPreset.EMISSION_WHITE,
        "highlight": MaterialPreset.NEON_ORANGE,
        "wireframe": MaterialPreset.WIREFRAME,
        "grid": MaterialPreset.WIREFRAME,
    },
    "gold_mathematical_studio": {
        "primary": MaterialPreset.GOLD,
        "secondary": MaterialPreset.BRASS,
        "accent": MaterialPreset.EMISSION_GREEN,
        "background": MaterialPreset.MATTE_BLACK,
        "surface": MaterialPreset.CERAMIC_GLOSSY,
        "text": MaterialPreset.EMISSION_WHITE,
        "highlight": MaterialPreset.NEON_BLUE,
        "wireframe": MaterialPreset.GOLD,
        "grid": MaterialPreset.BRASS,
    },
    "clean_scientific_laboratory": {
        "primary": MaterialPreset.BLUE,
        "secondary": MaterialPreset.CYAN,
        "accent": MaterialPreset.EMISSION_GREEN,
        "background": MaterialPreset.MATTE_WHITE,
        "surface": MaterialPreset.PLASTIC_WHITE,
        "text": MaterialPreset.MATTE_BLACK,
        "highlight": MaterialPreset.NEON_ORANGE,
        "wireframe": MaterialPreset.SCIENTIFIC,
        "grid": MaterialPreset.WIREFRAME,
    },
    "minimal_white_studio": {
        "primary": MaterialPreset.MATTE_BLACK,
        "secondary": MaterialPreset.MATTE_GRAY,
        "accent": MaterialPreset.RED,
        "background": MaterialPreset.MATTE_WHITE,
        "surface": MaterialPreset.PLASTIC_WHITE,
        "text": MaterialPreset.MATTE_BLACK,
        "highlight": MaterialPreset.RED,
        "wireframe": MaterialPreset.MATTE_BLACK,
        "grid": MaterialPreset.MATTE_GRAY,
    },
    "neon_technology": {
        "primary": MaterialPreset.NEON_BLUE,
        "secondary": MaterialPreset.NEON_PINK,
        "accent": MaterialPreset.NEON_GREEN,
        "background": MaterialPreset.MATTE_BLACK,
        "surface": MaterialPreset.MATTE_GRAY,
        "text": MaterialPreset.EMISSION_WHITE,
        "highlight": MaterialPreset.NEON_ORANGE,
        "wireframe": MaterialPreset.HOLOGRAPHIC,
        "grid": MaterialPreset.WIREFRAME,
    },
    "blue_scientific": {
        "primary": MaterialPreset.BLUE,
        "secondary": MaterialPreset.CYAN,
        "accent": MaterialPreset.NEON_BLUE,
        "background": MaterialPreset.MATTE_BLACK,
        "surface": MaterialPreset.CLEAR_GLASS,
        "text": MaterialPreset.EMISSION_WHITE,
        "highlight": MaterialPreset.NEON_GREEN,
        "wireframe": MaterialPreset.SCIENTIFIC,
        "grid": MaterialPreset.WIREFRAME,
    },
    "abstract_glass": {
        "primary": MaterialPreset.CLEAR_GLASS,
        "secondary": MaterialPreset.FROSTED_GLASS,
        "accent": MaterialPreset.IRIDESCENT,
        "background": MaterialPreset.MATTE_BLACK,
        "surface": MaterialPreset.CLEAR_GLASS,
        "text": MaterialPreset.EMISSION_WHITE,
        "highlight": MaterialPreset.NEON_PINK,
        "wireframe": MaterialPreset.WIREFRAME,
        "grid": MaterialPreset.WIREFRAME,
    },
    "metallic_product_studio": {
        "primary": MaterialPreset.CHROME,
        "secondary": MaterialPreset.STEEL,
        "accent": MaterialPreset.GOLD,
        "background": MaterialPreset.MATTE_BLACK,
        "surface": MaterialPreset.CHROME,
        "text": MaterialPreset.EMISSION_WHITE,
        "highlight": MaterialPreset.NEON_ORANGE,
        "wireframe": MaterialPreset.CHROME,
        "grid": MaterialPreset.STEEL,
    },
    "chalkboard_mathematics": {
        "primary": MaterialPreset.CHALK,
        "secondary": MaterialPreset.CHALK,
        "accent": MaterialPreset.YELLOW,
        "background": MaterialPreset.MATTE_BLACK,
        "surface": MaterialPreset.MATTE_GRAY,
        "text": MaterialPreset.CHALK,
        "highlight": MaterialPreset.YELLOW,
        "wireframe": MaterialPreset.CHALK,
        "grid": MaterialPreset.CHALK,
    },
    "futuristic_classroom": {
        "primary": MaterialPreset.NEON_BLUE,
        "secondary": MaterialPreset.NEON_GREEN,
        "accent": MaterialPreset.GOLD,
        "background": MaterialPreset.MATTE_BLACK,
        "surface": MaterialPreset.HOLOGRAPHIC,
        "text": MaterialPreset.EMISSION_WHITE,
        "highlight": MaterialPreset.NEON_PINK,
        "wireframe": MaterialPreset.HOLOGRAPHIC,
        "grid": MaterialPreset.WIREFRAME,
    },
}


def get_educational_material_set(theme: str) -> Dict[str, MaterialPreset]:
    """Get material set for educational theme."""
    return EDUCATIONAL_MATERIAL_SETS.get(theme, EDUCATIONAL_MATERIAL_SETS["dark_cinematic_education"])


def create_educational_materials(theme: str) -> Dict[str, MaterialProperties]:
    """Create all materials for an educational theme."""
    preset_map = get_educational_material_set(theme)
    materials = {}
    for role, preset in preset_map.items():
        materials[role] = MaterialFactory.create_from_preset(preset, f"{theme}_{role}")
    return materials


__all__ = [
    "ShaderType",
    "NodeConnection",
    "ShaderNode",
    "MaterialPreset",
    "PRESET_COLORS",
    "MATERIAL_PRESETS",
    "MaterialFactory",
    "EDUCATIONAL_MATERIAL_SETS",
    "get_educational_material_set",
    "create_educational_materials",
    "srgb_to_linear",
    "linear_to_srgb",
    "color_srgb_to_linear",
    "color_linear_to_srgb",
]