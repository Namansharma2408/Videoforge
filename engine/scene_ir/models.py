"""
VideoForge Scene IR - Base Types

Core enumerations and base classes for the Scene Intermediate Representation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, ConfigDict, Field, field_validator
import uuid


class RendererType(str, Enum):
    """Supported renderer backends."""
    BLENDER = "blender"
    MANIM = "manim"
    TWO_D = "2d"  # Existing 2D renderer


class QualityProfile(str, Enum):
    """Render quality presets."""
    PREVIEW = "preview"
    REVIEW = "review"
    PRODUCTION = "production"
    MASTER = "master"


class GeometryType(str, Enum):
    """Primitive geometry types."""
    # Basic primitives
    CUBE = "cube"
    CUBOID = "cuboid"
    PLANE = "plane"
    CIRCLE = "circle"
    RING = "ring"
    SPHERE = "sphere"
    UV_SPHERE = "uv_sphere"
    ICOSPHERE = "icosphere"
    CYLINDER = "cylinder"
    CONE = "cone"
    TORUS = "torus"
    CAPSULE = "capsule"
    # Curves and lines
    LINE = "line"
    CURVE = "curve"
    ARROW = "arrow"
    AXIS = "axis"
    # Grids and arrays
    GRID = "grid"
    ARRAY = "array"
    RADIAL_ARRAY = "radial_array"
    # Text
    TEXT = "text"
    # Procedural
    MESH = "mesh"
    WIREFRAME = "wireframe"
    CUSTOM_PROCEDURAL = "custom_procedural"
    # Geometry Nodes
    GEOMETRY_NODES = "geometry_nodes"


class MaterialPreset(str, Enum):
    """Predefined material presets."""
    # Basic
    DEFAULT = "default"
    MATTE_WHITE = "matte_white"
    MATTE_BLACK = "matte_black"
    MATTE_GRAY = "matte_gray"

    # Colors
    RED = "red"
    BLUE = "blue"
    GREEN = "green"
    YELLOW = "yellow"
    ORANGE = "orange"
    PURPLE = "purple"
    CYAN = "cyan"
    MAGENTA = "magenta"

    # Metals
    GOLD = "gold"
    SILVER = "silver"
    COPPER = "copper"
    BRASS = "brass"
    BRONZE = "bronze"
    CHROME = "chrome"
    STEEL = "steel"
    IRON = "iron"
    ALUMINUM = "aluminum"
    TITANIUM = "titanium"

    # Glass/Transparent
    CLEAR_GLASS = "clear_glass"
    COLORED_GLASS = "colored_glass"
    FROSTED_GLASS = "frosted_glass"
    WATER = "water"
    DIAMOND = "diamond"

    # Emissive
    EMISSION_WHITE = "emission_white"
    EMISSION_RED = "emission_red"
    EMISSION_BLUE = "emission_blue"
    EMISSION_GREEN = "emission_green"
    NEON_BLUE = "neon_blue"
    NEON_PINK = "neon_pink"
    NEON_GREEN = "neon_green"
    NEON_ORANGE = "neon_orange"

    # Plastics
    PLASTIC_WHITE = "plastic_white"
    PLASTIC_BLACK = "plastic_black"
    PLASTIC_COLOR = "plastic_color"

    # Specialty
    RUBBER = "rubber"
    CERAMIC = "ceramic"
    CERAMIC_GLOSSY = "ceramic_glossy"
    HOLOGRAPHIC = "holographic"
    IRIDESCENT = "iridescent"
    PEARLESCENT = "pearlescent"
    VELVET = "velvet"
    CLOTH = "cloth"
    SCIENTIFIC = "scientific"
    WIREFRAME = "wireframe"
    TOON = "toon"
    XRAY = "xray"

    # Educational themes
    CHALK = "chalk"
    WHITEBOARD = "whiteboard"
    GRAPH_PAPER = "graph_paper"
    CIRCUIT_BOARD = "circuit_board"


class MaterialType(str, Enum):
    """Material types."""
    MATTE = "matte"
    GLOSSY = "glossy"
    METALLIC = "metallic"
    GLASS = "glass"
    TRANSPARENT = "transparent"
    EMISSIVE = "emissive"
    PLASTIC = "plastic"
    RUBBER = "rubber"
    CERAMIC = "ceramic"
    GOLD = "gold"
    SILVER = "silver"
    CHROME = "chrome"
    SCIENTIFIC = "scientific"
    WIREFRAME_MATERIAL = "wireframe_material"
    HOLOGRAPHIC = "holographic"
    CUSTOM = "custom"


class CameraType(str, Enum):
    """Camera projection types."""
    PERSPECTIVE = "perspective"
    ORTHOGRAPHIC = "orthographic"
    ISOMETRIC = "isometric"


class LightType(str, Enum):
    """Light types."""
    POINT = "point"
    SUN = "sun"
    SPOT = "spot"
    AREA = "area"
    HDRI = "hdri"


class AnimationOperation(str, Enum):
    """Animation operations."""
    # Object transforms
    FADE_IN = "fade_in"
    FADE_OUT = "fade_out"
    SCALE_IN = "scale_in"
    SCALE_OUT = "scale_out"
    ROTATE = "rotate"
    TRANSLATE = "translate"
    MOVE_ALONG_PATH = "move_along_path"
    FOLLOW_OBJECT = "follow_object"
    # Visibility
    REVEAL = "reveal"
    HIDE = "hide"
    # Drawing
    DRAW = "draw"
    EXTRUDE = "extrude"
    # Structural
    ASSEMBLE = "assemble"
    EXPLODE = "explode"
    MORPH = "morph"
    TRANSFORM = "transform"
    DUPLICATE = "duplicate"
    DISTRIBUTE = "distribute"
    # Emphasis
    HIGHLIGHT = "highlight"
    PULSE = "pulse"
    BOUNCE = "bounce"
    SHAKE = "shake"
    SPRING = "spring"
    ORBIT = "orbit"
    SPIN = "spin"
    FLIP = "flip"
    DROP = "drop"
    RISE = "rise"
    FLOAT = "float"
    WAVE = "wave"
    # Camera
    CAMERA_ORBIT = "camera_orbit"
    CAMERA_PAN = "camera_pan"
    CAMERA_DOLLY = "camera_dolly"
    CAMERA_ZOOM = "camera_zoom"
    CAMERA_TILT = "camera_tilt"
    CAMERA_TRACK = "camera_track"
    CAMERA_FOLLOW = "camera_follow"
    CAMERA_FLYTHROUGH = "camera_flythrough"
    CAMERA_FOCUS_TRANSITION = "camera_focus_transition"
    # Graph
    REVEAL_NODES = "reveal_nodes"
    REVEAL_EDGES = "reveal_edges"
    HIGHLIGHT_NODE = "highlight_node"
    HIGHLIGHT_EDGE = "highlight_edge"
    TRACE_PATH = "trace_path"
    MOVE_MARKER = "move_marker"
    EXPAND_GRAPH = "expand_graph"
    COLLAPSE_GRAPH = "collapse_graph"
    # Mathematical
    DRAW_EQUATION = "draw_equation"
    REVEAL_EQUATION_TERMS = "reveal_equation_terms"
    TRANSFORM_EQUATION = "transform_equation"
    REVEAL_GRAPH = "reveal_graph"
    MOVE_ALONG_GRAPH = "move_along_graph"
    ROTATE_COORDINATE_SYSTEM = "rotate_coordinate_system"
    TRANSFORM_VECTOR = "transform_vector"
    CHANGE_SURFACE_PARAMETER = "change_surface_parameter"


class EasingFunction(str, Enum):
    """Easing functions for animation."""
    LINEAR = "linear"
    EASE_IN = "ease_in"
    EASE_OUT = "ease_out"
    EASE_IN_OUT = "ease_in_out"
    EASE_IN_QUAD = "ease_in_quad"
    EASE_OUT_QUAD = "ease_out_quad"
    EASE_IN_OUT_QUAD = "ease_in_out_quad"
    EASE_IN_CUBIC = "ease_in_cubic"
    EASE_OUT_CUBIC = "ease_out_cubic"
    EASE_IN_OUT_CUBIC = "ease_in_out_cubic"
    EASE_IN_QUART = "ease_in_quart"
    EASE_OUT_QUART = "ease_out_quart"
    EASE_IN_OUT_QUART = "ease_in_out_quart"
    EASE_IN_QUINT = "ease_in_quint"
    EASE_OUT_QUINT = "ease_out_quint"
    EASE_IN_OUT_QUINT = "ease_in_out_quint"
    EASE_IN_EXPO = "ease_in_expo"
    EASE_OUT_EXPO = "ease_out_expo"
    EASE_IN_OUT_EXPO = "ease_in_out_expo"
    EASE_IN_CIRC = "ease_in_circ"
    EASE_OUT_CIRC = "ease_out_circ"
    EASE_IN_OUT_CIRC = "ease_in_out_circ"
    EASE_IN_BACK = "ease_in_back"
    EASE_OUT_BACK = "ease_out_back"
    EASE_IN_OUT_BACK = "ease_in_out_back"
    EASE_IN_ELASTIC = "ease_in_elastic"
    EASE_OUT_ELASTIC = "ease_out_elastic"
    EASE_IN_OUT_ELASTIC = "ease_in_out_elastic"
    EASE_IN_BOUNCE = "ease_in_bounce"
    EASE_OUT_BOUNCE = "ease_out_bounce"
    EASE_IN_OUT_BOUNCE = "ease_in_out_bounce"
    EASE_IN_SINE = "ease_in_sine"
    EASE_OUT_SINE = "ease_out_sine"
    EASE_IN_OUT_SINE = "ease_in_out_sine"
    SPRING = "spring"
    STEP_START = "step_start"
    STEP_END = "step_end"


class AssetType(str, Enum):
    """Asset types."""
    MESH = "mesh"
    MATERIAL = "material"
    TEXTURE = "texture"
    HDRI = "hdri"
    ENVIRONMENT = "environment"
    CHARACTER = "character"
    RIG = "rig"
    ANIMATION = "animation"
    SVG = "svg"
    FONT = "font"
    GEOMETRY_NODES_GROUP = "geometry_nodes_group"
    BLENDER_PROJECT = "blender_project"
    SCIENTIFIC_DATASET = "scientific_dataset"


@dataclass
class Vector3:
    """3D vector."""
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0

    def __add__(self, other: Vector3) -> Vector3:
        return Vector3(self.x + other.x, self.y + other.y, self.z + other.z)

    def __sub__(self, other: Vector3) -> Vector3:
        return Vector3(self.x - other.x, self.y - other.y, self.z - other.z)

    def __mul__(self, scalar: float) -> Vector3:
        return Vector3(self.x * scalar, self.y * scalar, self.z * scalar)

    def __truediv__(self, scalar: float) -> Vector3:
        return Vector3(self.x / scalar, self.y / scalar, self.z / scalar)

    def dot(self, other: Vector3) -> float:
        return self.x * other.x + self.y * other.y + self.z * other.z

    def cross(self, other: Vector3) -> Vector3:
        return Vector3(
            self.y * other.z - self.z * other.y,
            self.z * other.x - self.x * other.z,
            self.x * other.y - self.y * other.x
        )

    def length(self) -> float:
        return (self.x ** 2 + self.y ** 2 + self.z ** 2) ** 0.5

    def normalized(self) -> Vector3:
        l = self.length()
        if l == 0:
            return Vector3(0, 0, 0)
        return self / l

    def to_tuple(self) -> tuple:
        return (self.x, self.y, self.z)

    @classmethod
    def from_tuple(cls, t: tuple) -> Vector3:
        return cls(t[0], t[1], t[2])


@dataclass
class Quaternion:
    """Quaternion for rotation."""
    w: float = 1.0
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0

    def to_euler(self) -> Vector3:
        """Convert to Euler angles (in degrees)."""
        import math
        # Roll (x-axis rotation)
        sinr_cosp = 2 * (self.w * self.x + self.y * self.z)
        cosr_cosp = 1 - 2 * (self.x * self.x + self.y * self.y)
        roll = math.atan2(sinr_cosp, cosr_cosp)

        # Pitch (y-axis rotation)
        sinp = 2 * (self.w * self.y - self.z * self.x)
        if abs(sinp) >= 1:
            pitch = math.copysign(math.pi / 2, sinp)
        else:
            pitch = math.asin(sinp)

        # Yaw (z-axis rotation)
        siny_cosp = 2 * (self.w * self.z + self.x * self.y)
        cosy_cosp = 1 - 2 * (self.y * self.y + self.z * self.z)
        yaw = math.atan2(siny_cosp, cosy_cosp)

        return Vector3(math.degrees(roll), math.degrees(pitch), math.degrees(yaw))

    @classmethod
    def from_euler(cls, euler: Vector3) -> Quaternion:
        """Create quaternion from Euler angles (in degrees)."""
        import math
        roll = math.radians(euler.x)
        pitch = math.radians(euler.y)
        yaw = math.radians(euler.z)

        cy = math.cos(yaw * 0.5)
        sy = math.sin(yaw * 0.5)
        cp = math.cos(pitch * 0.5)
        sp = math.sin(pitch * 0.5)
        cr = math.cos(roll * 0.5)
        sr = math.sin(roll * 0.5)

        return cls(
            w=cr * cp * cy + sr * sp * sy,
            x=sr * cp * cy - cr * sp * sy,
            y=cr * sp * cy + sr * cp * sy,
            z=cr * cp * sy - sr * sp * cy
        )


@dataclass
class Transform:
    """Complete transform (position, rotation, scale)."""
    position: Vector3 = field(default_factory=Vector3)
    rotation: Quaternion = field(default_factory=Quaternion)
    scale: Vector3 = field(default_factory=lambda: Vector3(1.0, 1.0, 1.0))

    def to_matrix(self) -> list:
        """Convert to 4x4 transformation matrix."""
        import math
        # Scale matrix
        sx, sy, sz = self.scale.x, self.scale.y, self.scale.z

        # Rotation matrix from quaternion
        q = self.rotation
        xx, yy, zz = q.x * q.x, q.y * q.y, q.z * q.z
        xy, xz, yz = q.x * q.y, q.x * q.z, q.y * q.z
        wx, wy, wz = q.w * q.x, q.w * q.y, q.w * q.z

        return [
            [sx * (1 - 2 * (yy + zz)), sx * (2 * (xy - wz)), sx * (2 * (xz + wy)), self.position.x],
            [sy * (2 * (xy + wz)), sy * (1 - 2 * (xx + zz)), sy * (2 * (yz - wx)), self.position.y],
            [sz * (2 * (xz - wy)), sz * (2 * (yz + wx)), sz * (1 - 2 * (xx + yy)), self.position.z],
            [0, 0, 0, 1]
        ]


class StrictModel(BaseModel):
    """Base model with strict validation."""
    model_config = ConfigDict(extra="forbid", arbitrary_types_allowed=True)


class GeometryParameters(StrictModel):
    """Parameters for procedural geometry."""
    # Basic dimensions
    width: float = 1.0
    height: float = 1.0
    depth: float = 1.0
    radius: float = 0.5
    radius_top: float = 0.5
    radius_bottom: float = 0.5

    # Segments for smoothness
    segments: int = 32
    ring_segments: int = 8
    vertical_segments: int = 16

    # Curve parameters
    points: List[List[float]] = field(default_factory=list)
    closed: bool = False
    resolution: int = 12

    # Grid/array parameters
    count_x: int = 1
    count_y: int = 1
    count_z: int = 1
    spacing_x: float = 1.0
    spacing_y: float = 1.0
    spacing_z: float = 1.0

    # Text parameters
    text: str = ""
    font_size: float = 1.0
    extrusion: float = 0.1
    bevel_depth: float = 0.02
    font_family: str = "Inter"

    # Custom procedural
    node_group_name: str = ""
    node_group_inputs: Dict[str, Any] = field(default_factory=dict)


class MaterialProperties(StrictModel):
    """Material properties."""
    type: MaterialType = MaterialType.MATTE
    name: str = ""
    base_color: List[float] = field(default_factory=lambda: [0.8, 0.8, 0.8, 1.0])
    roughness: float = 0.5
    metallic: float = 0.0
    ior: float = 1.45
    transmission: float = 0.0
    emission_color: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0, 1.0])
    emission_strength: float = 0.0
    alpha: float = 1.0
    normal_map: Optional[str] = None
    texture_map: Optional[str] = None
    custom_properties: Dict[str, Any] = field(default_factory=dict)


class TextureProperties(StrictModel):
    """Texture properties."""
    path: str = ""
    color_space: str = "sRGB"
    interpolation: str = "Linear"
    projection: str = "UV"
    scale: Vector3 = field(default_factory=lambda: Vector3(1.0, 1.0, 1.0))
    offset: Vector3 = field(default_factory=Vector3)
    rotation: float = 0.0


class CameraSettings(StrictModel):
    """Camera settings."""
    type: CameraType = CameraType.PERSPECTIVE
    position: Vector3 = field(default_factory=lambda: Vector3(0, -5, 3))
    rotation: Quaternion = field(default_factory=Quaternion)
    focal_length: float = 50.0
    sensor_width: float = 36.0
    clip_start: float = 0.1
    clip_end: float = 1000.0
    target: Optional[Vector3] = None
    depth_of_field: bool = False
    focus_distance: float = 5.0
    aperture_fstop: float = 2.8
    orthographic_scale: float = 5.0


class LightSettings(StrictModel):
    """Light settings."""
    type: LightType = LightType.POINT
    position: Vector3 = field(default_factory=lambda: Vector3(0, 0, 5))
    rotation: Quaternion = field(default_factory=Quaternion)
    energy: float = 100.0
    color: List[float] = field(default_factory=lambda: [1.0, 1.0, 1.0])
    size: float = 0.5
    shadow_soft_size: float = 1.0
    cast_shadows: bool = True
    hdri_path: Optional[str] = None
    hdri_strength: float = 1.0


class LightingPreset(str, Enum):
    """Predefined lighting presets."""
    SOFT_STUDIO = "soft_studio"
    CINEMATIC_THREE_POINT = "cinematic_three_point"
    SCIENTIFIC_LABORATORY = "scientific_laboratory"
    DARK_TECHNOLOGY = "dark_technology"
    NEON = "neon"
    RIM_LIGHTING = "rim_lighting"
    HIGH_KEY = "high_key"
    LOW_KEY = "low_key"
    PRODUCT_STUDIO = "product_studio"
    CLASSROOM = "classroom"
    OUTDOOR = "outdoor"
    ABSTRACT_ENVIRONMENT = "abstract_environment"


class AssetReference(StrictModel):
    """Reference to an asset."""
    id: str
    type: AssetType
    version: str = "1.0"
    local_path: Optional[str] = None
    source: str = ""
    license: str = ""
    attribution: str = ""
    checksum: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


class SceneProperties(StrictModel):
    """Scene-level properties."""
    scene_id: str
    template_id: str
    renderer: RendererType = RendererType.BLENDER
    duration: float = 10.0
    start_time: float = 0.0
    end_time: float = 10.0
    fps: int = 60
    resolution: List[int] = field(default_factory=lambda: [1920, 1080])
    background_color: List[float] = field(default_factory=lambda: [0.05, 0.05, 0.1, 1.0])
    theme: str = "dark_cinematic_education"
    camera: CameraSettings = field(default_factory=CameraSettings)
    lighting_preset: LightingPreset = LightingPreset.SOFT_STUDIO
    lights: List[LightSettings] = field(default_factory=list)
    quality: QualityProfile = QualityProfile.PRODUCTION
    asset_references: List[AssetReference] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


class ObjectProperties(StrictModel):
    """Object properties."""
    object_id: str
    object_type: GeometryType = GeometryType.CUBE
    name: str = ""
    transform: Transform = field(default_factory=Transform)
    geometry: GeometryParameters = field(default_factory=GeometryParameters)
    material: Optional[MaterialProperties] = None
    visible: bool = True
    parent_id: Optional[str] = None
    constraints: Dict[str, Any] = field(default_factory=dict)
    semantic_tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


class AnimationTrack(StrictModel):
    """Animation track for a property."""
    track_id: str
    target_object_id: str
    property_path: str
    operation: AnimationOperation
    start_frame: int
    duration_frames: int
    easing: EasingFunction = EasingFunction.EASE_IN_OUT
    initial_value: Any = None
    final_value: Any = None
    parameters: Dict[str, Any] = field(default_factory=dict)
    dependencies: List[str] = field(default_factory=list)


class TimelineEvent(StrictModel):
    """Timeline event."""
    event_id: str
    frame: int
    event_type: str
    data: Dict[str, Any] = field(default_factory=dict)


class Timeline(StrictModel):
    """Complete timeline."""
    fps: int = 60
    duration_frames: int = 600
    tracks: List[AnimationTrack] = field(default_factory=list)
    events: List[TimelineEvent] = field(default_factory=list)
    markers: Dict[int, str] = field(default_factory=dict)


def generate_id(prefix: str = "") -> str:
    """Generate a unique ID."""
    return f"{prefix}{uuid.uuid4().hex[:12]}"


__all__ = [
    "RendererType",
    "QualityProfile",
    "GeometryType",
    "MaterialType",
    "CameraType",
    "LightType",
    "AnimationOperation",
    "EasingFunction",
    "AssetType",
    "Vector3",
    "Quaternion",
    "Transform",
    "GeometryParameters",
    "MaterialProperties",
    "TextureProperties",
    "CameraSettings",
    "LightSettings",
    "LightingPreset",
    "MaterialPreset",
    "AssetReference",
    "SceneProperties",
    "ObjectProperties",
    "AnimationTrack",
    "TimelineEvent",
    "Timeline",
    "StrictModel",
    "generate_id",
]