"""
VideoForge Scene Intermediate Representation (Scene IR)

A renderer-independent scene description format that can be consumed by
multiple renderers (Blender, Manim, etc.).
"""

from __future__ import annotations

from .models import *
from .base import *
from .geometry import *
from .materials import *
from .camera import *
from .lighting import *
from .animation import *
from .timeline import *
from .assets import *
from .validation import *
from .compiler import *
from .serialization import *

__all__ = [
    # Base types
    "RendererType",
    "QualityProfile",
    "SceneProperties",
    "ObjectProperties",
    "AnimationProperties",
    "CameraProperties",
    "LightingProperties",
    # Geometry
    "GeometryType",
    "GeometryParameters",
    "Vector3",
    "Quaternion",
    "Transform",
    # Materials
    "MaterialType",
    "MaterialProperties",
    "TextureProperties",
    # Camera
    "CameraType",
    "CameraSettings",
    "CameraAnimation",
    # Lighting
    "LightType",
    "LightSettings",
    "LightingPreset",
    # Animation
    "AnimationOperation",
    "AnimationTrack",
    "EasingFunction",
    # Timeline
    "Timeline",
    "TimelineEvent",
    # Assets
    "AssetReference",
    "AssetType",
    # Validation
    "validate_scene_ir",
    "SceneIRValidator",
    # Compiler
    "SceneIRCompiler",
    # Serialization
    "serialize_scene_ir",
    "deserialize_scene_ir",
]