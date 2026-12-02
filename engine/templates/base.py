"""
VideoForge 3D Template Base Classes

Base classes for procedural 3D templates.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Type, Callable
from enum import Enum
from abc import ABC, abstractmethod
import uuid

from engine.scene_ir.models import (
    SceneProperties,
    ObjectProperties,
    AnimationTrack,
    Timeline,
    CameraSettings,
    LightSettings,
    MaterialProperties,
    GeometryParameters,
    AssetReference,
    QualityProfile,
    GeometryType,
    MaterialType,
    LightType,
    CameraType,
    AnimationOperation,
    EasingFunction,
    Vector3,
    Quaternion,
    Transform,
    LightingPreset,
    RendererType,
    generate_id,
)
from engine.scene_ir.base import SceneGraph, SceneIR, SceneBuilder
from engine.scene_ir.geometry import ObjectFactory
from engine.scene_ir.materials import MaterialFactory, MaterialPreset, EDUCATIONAL_MATERIAL_SETS, create_educational_materials
from engine.scene_ir.camera import CameraFactory, CameraPreset
from engine.scene_ir.lighting import LightFactory, LightPreset, get_educational_lighting
from engine.scene_ir.animation import AnimationBuilder, AnimationLibrary


class TemplateParameterType(str, Enum):
    """Types of template parameters."""
    STRING = "string"
    INTEGER = "integer"
    FLOAT = "float"
    BOOLEAN = "boolean"
    COLOR = "color"
    VECTOR3 = "vector3"
    ENUM = "enum"
    ARRAY = "array"
    OBJECT = "object"
    MATERIAL = "material"
    CAMERA_PRESET = "camera_preset"
    LIGHTING_PRESET = "lighting_preset"
    MATERIAL_PRESET = "material_preset"
    EASING = "easing"
    ANIMATION_OPERATION = "animation_operation"


@dataclass
class TemplateParameter:
    """Template parameter definition."""
    name: str
    type: TemplateParameterType
    description: str = ""
    default: Any = None
    required: bool = False
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    enum_values: List[Any] = field(default_factory=list)
    units: str = ""
    group: str = "General"


class Template3D(ABC):
    """Abstract base class for 3D templates."""

    template_id: str = ""
    name: str = ""
    description: str = ""
    category: str = "general"
    supported_renderers: List[RendererType] = [RendererType.BLENDER]
    parameters: List[TemplateParameter] = field(default_factory=list)
    parameter_values: Dict[str, Any] = field(default_factory=dict)
    version: str = "1.0"
    author: str = "VideoForge"
    tags: List[str] = field(default_factory=list)

    def __init__(self, **parameters):
        self.parameter_values = dict(parameters)
        self._validate_parameters()

    def _validate_parameters(self) -> None:
        """Validate provided parameters."""
        for param in self.parameters:  # Class-level list of TemplateParameter
            if param.required and param.name not in self.parameter_values:
                raise ValueError(f"Required parameter missing: {param.name}")
            if param.name in self.parameter_values:
                value = self.parameter_values[param.name]
                if param.min_value is not None and value < param.min_value:
                    raise ValueError(f"Parameter {param.name} below minimum: {param.min_value}")
                if param.max_value is not None and value > param.max_value:
                    raise ValueError(f"Parameter {param.name} above maximum: {param.max_value}")
                if param.enum_values and value not in param.enum_values:
                    raise ValueError(f"Parameter {param.name} not in allowed values: {param.enum_values}")

    @abstractmethod
    def build_scene(self, scene_builder: SceneBuilder) -> SceneBuilder:
        """Build the scene using the builder."""
        pass

    def create_scene_ir(self, scene_id: str = "", **overrides) -> SceneIR:
        """Create complete Scene IR from template."""
        # Merge parameters
        param_values = getattr(self, 'parameter_values', None)
        if param_values is None or not isinstance(param_values, dict):
            # Fallback: build from class parameters with defaults
            param_values = {}
            for p in self.parameters:
                if p.default is not None:
                    param_values[p.name] = p.default
        params = {**param_values, **overrides}

        # Create builder
        builder = SceneBuilder(
            scene_id=scene_id or generate_id(f"{self.template_id}_"),
            template_id=self.template_id,
        )

        # Apply common settings
        builder.set_duration(params.get("duration", 10.0))
        builder.set_fps(params.get("fps", 60))
        builder.set_resolution(params.get("width", 1920), params.get("height", 1080))

        # Theme
        theme = params.get("theme", "dark_cinematic_education")
        builder.set_theme(theme)

        # Quality
        quality = params.get("quality", QualityProfile.PRODUCTION)
        builder.set_quality(quality)

        # Camera
        camera_preset = params.get("camera_preset", CameraPreset.PERSPECTIVE_THREE_QUARTER)
        camera = CameraFactory.create_camera(camera_preset)
        builder.set_camera(camera)

        # Lighting
        lighting_preset = params.get("lighting_preset", LightingPreset.SOFT_STUDIO)
        lights = get_educational_lighting(theme)
        builder.set_lighting(lighting_preset, lights)

        # Build template-specific scene
        self.build_scene(builder)

        return builder.build()

    def get_parameter_schema(self) -> Dict[str, Any]:
        """Get JSON schema for parameters."""
        properties = {}
        required = []
        for param in self.parameters:
            prop = {
                "type": param.type.value,
                "description": param.description,
            }
            if param.default is not None:
                prop["default"] = param.default
            if param.min_value is not None:
                prop["minimum"] = param.min_value
            if param.max_value is not None:
                prop["maximum"] = param.max_value
            if param.enum_values:
                prop["enum"] = param.enum_values
            if param.units:
                prop["units"] = param.units
            properties[param.name] = prop
            if param.required:
                required.append(param.name)

        return {
            "type": "object",
            "properties": properties,
            "required": required,
        }

    def get_example_config(self) -> Dict[str, Any]:
        """Get example configuration."""
        return {param.name: param.default for param in self.parameters if param.default is not None}


class TemplateRegistry:
    """Registry for 3D templates."""

    _templates: Dict[str, Type[Template3D]] = {}
    _instances: Dict[str, Template3D] = {}

    @classmethod
    def register(cls, template_class: Type[Template3D]) -> None:
        """Register a template class."""
        if not template_class.template_id:
            raise ValueError("Template must have template_id")
        cls._templates[template_class.template_id] = template_class

    @classmethod
    def get(cls, template_id: str) -> Optional[Type[Template3D]]:
        """Get template class by ID."""
        return cls._templates.get(template_id)

    @classmethod
    def create(cls, template_id: str, **parameters) -> Optional[Template3D]:
        """Create template instance."""
        template_class = cls.get(template_id)
        if template_class:
            return template_class(**parameters)
        return None

    @classmethod
    def list_templates(cls) -> List[str]:
        """List registered template IDs."""
        return list(cls._templates.keys())

    @classmethod
    def get_by_category(cls, category: str) -> List[Type[Template3D]]:
        """Get templates by category."""
        return [t for t in cls._templates.values() if t.category == category]

    @classmethod
    def get_by_renderer(cls, renderer: RendererType) -> List[Type[Template3D]]:
        """Get templates supporting renderer."""
        return [t for t in cls._templates.values() if renderer in t.supported_renderers]


def register_template(template_class: Type[Template3D]) -> None:
    """Register a template class."""
    TemplateRegistry.register(template_class)


def get_template(template_id: str) -> Optional[Type[Template3D]]:
    """Get template class by ID."""
    return TemplateRegistry.get(template_id)


def list_templates() -> List[str]:
    """List registered template IDs."""
    return TemplateRegistry.list_templates()


__all__ = [
    "TemplateParameterType",
    "TemplateParameter",
    "Template3D",
    "TemplateRegistry",
    "register_template",
    "get_template",
    "list_templates",
]