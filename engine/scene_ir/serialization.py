"""
VideoForge Scene IR - Serialization Module

Serialization and deserialization of Scene IR to/from various formats.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union, Type
from pathlib import Path
import json
import yaml
from enum import Enum

from .models import (
    SceneProperties,
    ObjectProperties,
    AnimationTrack,
    Timeline,
    CameraSettings,
    LightSettings,
    MaterialProperties,
    GeometryParameters,
    AssetReference,
    Vector3,
    Quaternion,
    Transform,
    LightingPreset,
    QualityProfile,
    RendererType,
    GeometryType,
    MaterialType,
    LightType,
    CameraType,
    AnimationOperation,
    EasingFunction,
    AssetType,
    StrictModel,
)
from .base import SceneGraph, SceneIR, SceneBuilder


class SerializationFormat(str, Enum):
    JSON = "json"
    YAML = "yaml"
    BINARY = "binary"  # MessagePack or similar


class SceneIRSerializer:
    """Serializes Scene IR to various formats."""

    def __init__(self, format: SerializationFormat = SerializationFormat.JSON):
        self.format = format

    def serialize(self, scene_ir: SceneIR, filepath: Optional[Path] = None) -> str:
        """Serialize Scene IR to string."""
        data = self._scene_ir_to_dict(scene_ir)

        if self.format == SerializationFormat.JSON:
            output = json.dumps(data, indent=2, default=self._json_default)
        elif self.format == SerializationFormat.YAML:
            output = yaml.dump(data, default_flow_style=False, sort_keys=False)
        else:
            raise ValueError(f"Unsupported format: {self.format}")

        if filepath:
            filepath.write_text(output, encoding="utf-8")

        return output

    def deserialize(self, data: Union[str, Dict], filepath: Optional[Path] = None) -> SceneIR:
        """Deserialize Scene IR from string or file."""
        if filepath:
            content = filepath.read_text(encoding="utf-8")
        elif isinstance(data, str):
            content = data
        else:
            content = json.dumps(data)

        if self.format == SerializationFormat.JSON:
            parsed = json.loads(content)
        elif self.format == SerializationFormat.YAML:
            parsed = yaml.safe_load(content)
        else:
            raise ValueError(f"Unsupported format: {self.format}")

        return self._dict_to_scene_ir(parsed)

    def _scene_ir_to_dict(self, scene_ir: SceneIR) -> Dict[str, Any]:
        """Convert Scene IR to dictionary."""
        return {
            "version": "1.0",
            "scene": scene_ir.scene.model_dump(mode="json"),
            "objects": [obj.model_dump(mode="json") for obj in scene_ir.graph.get_all_objects()],
            "timeline": scene_ir.timeline.model_dump(mode="json"),
        }

    def _dict_to_scene_ir(self, data: Dict[str, Any]) -> SceneIR:
        """Convert dictionary to Scene IR."""
        scene = SceneProperties(**data["scene"])
        graph = SceneGraph()
        for obj_data in data.get("objects", []):
            obj = ObjectProperties(**obj_data)
            graph.add_object(obj)
        timeline = Timeline(**data.get("timeline", {}))
        return SceneIR(scene=scene, graph=graph, timeline=timeline)

    def _json_default(self, obj: Any) -> Any:
        """Default JSON serializer for custom types."""
        if hasattr(obj, "model_dump"):
            return obj.model_dump(mode="json")
        if hasattr(obj, "to_tuple"):
            return obj.to_tuple()
        if isinstance(obj, (Vector3, Quaternion, Transform)):
            return obj.__dict__
        if isinstance(obj, Enum):
            return obj.value
        if isinstance(obj, Path):
            return str(obj)
        raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


class SceneIRSchema:
    """JSON Schema for Scene IR validation."""

    @staticmethod
    def get_schema() -> Dict[str, Any]:
        """Get JSON Schema for Scene IR."""
        return {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "title": "VideoForge Scene IR",
            "type": "object",
            "properties": {
                "version": {"type": "string", "const": "1.0"},
                "scene": SceneIRSchema._scene_schema(),
                "objects": {
                    "type": "array",
                    "items": SceneIRSchema._object_schema(),
                },
                "timeline": SceneIRSchema._timeline_schema(),
            },
            "required": ["version", "scene", "objects", "timeline"],
        }

    @staticmethod
    def _scene_schema() -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "scene_id": {"type": "string"},
                "template_id": {"type": "string"},
                "renderer": {"type": "string", "enum": [r.value for r in RendererType]},
                "duration": {"type": "number", "minimum": 0},
                "start_time": {"type": "number"},
                "end_time": {"type": "number"},
                "fps": {"type": "integer", "minimum": 1},
                "resolution": {"type": "array", "items": {"type": "integer"}, "minItems": 2, "maxItems": 2},
                "background_color": {"type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4},
                "theme": {"type": "string"},
                "camera": SceneIRSchema._camera_schema(),
                "lighting_preset": {"type": "string", "enum": [p.value for p in LightingPreset]},
                "lights": {"type": "array", "items": SceneIRSchema._light_schema()},
                "quality": {"type": "string", "enum": [q.value for q in QualityProfile]},
                "asset_references": {"type": "array", "items": SceneIRSchema._asset_ref_schema()},
            },
            "required": ["scene_id", "template_id"],
        }

    @staticmethod
    def _camera_schema() -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "type": {"type": "string", "enum": [c.value for c in CameraType]},
                "position": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3},
                "rotation": {"type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4},
                "focal_length": {"type": "number", "minimum": 0},
                "sensor_width": {"type": "number"},
                "clip_start": {"type": "number", "minimum": 0},
                "clip_end": {"type": "number", "minimum": 0},
                "orthographic_scale": {"type": "number"},
                "depth_of_field": {"type": "boolean"},
                "focus_distance": {"type": "number"},
                "aperture_fstop": {"type": "number"},
            },
            "required": ["type"],
        }

    @staticmethod
    def _light_schema() -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "type": {"type": "string", "enum": [l.value for l in LightType]},
                "position": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3},
                "rotation": {"type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4},
                "energy": {"type": "number"},
                "color": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 4},
                "size": {"type": "number"},
                "cast_shadows": {"type": "boolean"},
                "hdri_path": {"type": "string"},
                "hdri_strength": {"type": "number"},
            },
            "required": ["type"],
        }

    @staticmethod
    def _object_schema() -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "object_id": {"type": "string"},
                "object_type": {"type": "string", "enum": [g.value for g in GeometryType]},
                "name": {"type": "string"},
                "transform": SceneIRSchema._transform_schema(),
                "geometry": SceneIRSchema._geometry_schema(),
                "material": SceneIRSchema._material_schema(),
                "visible": {"type": "boolean"},
                "parent_id": {"type": ["string", "null"]},
                "semantic_tags": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["object_id", "object_type"],
        }

    @staticmethod
    def _transform_schema() -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "position": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3},
                "rotation": {"type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4},
                "scale": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3},
            },
        }

    @staticmethod
    def _geometry_schema() -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "width": {"type": "number"},
                "height": {"type": "number"},
                "depth": {"type": "number"},
                "radius": {"type": "number"},
                "radius_top": {"type": "number"},
                "radius_bottom": {"type": "number"},
                "segments": {"type": "integer", "minimum": 3},
                "vertical_segments": {"type": "integer", "minimum": 2},
                "points": {"type": "array", "items": {"type": "array", "items": {"type": "number"}}},
                "count_x": {"type": "integer"},
                "count_y": {"type": "integer"},
                "count_z": {"type": "integer"},
                "spacing_x": {"type": "number"},
                "spacing_y": {"type": "number"},
                "spacing_z": {"type": "number"},
                "text": {"type": "string"},
                "font_size": {"type": "number"},
                "extrusion": {"type": "number"},
                "font_family": {"type": "string"},
            },
        }

    @staticmethod
    def _material_schema() -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "type": {"type": "string", "enum": [m.value for m in MaterialType]},
                "name": {"type": "string"},
                "base_color": {"type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4},
                "roughness": {"type": "number", "minimum": 0, "maximum": 1},
                "metallic": {"type": "number", "minimum": 0, "maximum": 1},
                "ior": {"type": "number", "minimum": 1},
                "transmission": {"type": "number", "minimum": 0, "maximum": 1},
                "emission_color": {"type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4},
                "emission_strength": {"type": "number", "minimum": 0},
                "alpha": {"type": "number", "minimum": 0, "maximum": 1},
            },
            "required": ["type"],
        }

    @staticmethod
    def _asset_ref_schema() -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "type": {"type": "string", "enum": [a.value for a in AssetType]},
                "version": {"type": "string"},
                "local_path": {"type": "string"},
                "source": {"type": "string"},
                "license": {"type": "string"},
                "attribution": {"type": "string"},
                "checksum": {"type": "string"},
            },
            "required": ["id", "type"],
        }

    @staticmethod
    def _timeline_schema() -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "fps": {"type": "integer", "minimum": 1},
                "duration_frames": {"type": "integer", "minimum": 0},
                "tracks": {"type": "array", "items": SceneIRSchema._track_schema()},
                "events": {"type": "array", "items": SceneIRSchema._event_schema()},
                "markers": {"type": "object"},
            },
            "required": ["fps", "duration_frames"],
        }

    @staticmethod
    def _track_schema() -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "track_id": {"type": "string"},
                "target_object_id": {"type": "string"},
                "property_path": {"type": "string"},
                "operation": {"type": "string", "enum": [o.value for o in AnimationOperation]},
                "start_frame": {"type": "integer", "minimum": 0},
                "duration_frames": {"type": "integer", "minimum": 1},
                "easing": {"type": "string", "enum": [e.value for e in EasingFunction]},
                "parameters": {"type": "object"},
            },
            "required": ["track_id", "target_object_id", "operation"],
        }

    @staticmethod
    def _event_schema() -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "event_id": {"type": "string"},
                "frame": {"type": "integer"},
                "event_type": {"type": "string"},
                "data": {"type": "object"},
            },
            "required": ["event_id", "frame", "event_type"],
        }


def save_scene_ir(scene_ir: SceneIR, filepath: Path, format: SerializationFormat = SerializationFormat.JSON) -> None:
    """Save Scene IR to file."""
    serializer = SceneIRSerializer(format)
    serializer.serialize(scene_ir, filepath)


def load_scene_ir(filepath: Path, format: SerializationFormat = SerializationFormat.JSON) -> SceneIR:
    """Load Scene IR from file."""
    serializer = SceneIRSerializer(format)
    return serializer.deserialize("", filepath)


def validate_scene_ir_file(filepath: Path) -> Dict[str, Any]:
    """Validate Scene IR file against schema."""
    import jsonschema

    content = filepath.read_text(encoding="utf-8")
    data = json.loads(content)
    schema = SceneIRSchema.get_schema()

    try:
        jsonschema.validate(data, schema)
        return {"valid": True, "errors": []}
    except jsonschema.ValidationError as e:
        return {"valid": False, "errors": [str(e)]}


# Export/Import utilities for interoperability
class SceneIRExporter:
    """Exports Scene IR to various interchange formats."""

    @staticmethod
    def to_usd(scene_ir: SceneIR, filepath: Path) -> bool:
        """Export to USD (Universal Scene Description)."""
        # Requires pxr.Usd - placeholder
        return False

    @staticmethod
    def to_gltf(scene_ir: SceneIR, filepath: Path) -> bool:
        """Export to glTF."""
        # Would use pygltflib - placeholder
        return False

    @staticmethod
    def to_fbx(scene_ir: SceneIR, filepath: Path) -> bool:
        """Export to FBX."""
        # Requires Blender or FBX SDK - placeholder
        return False

    @staticmethod
    def to_obj(scene_ir: SceneIR, filepath: Path) -> bool:
        """Export to OBJ (geometry only)."""
        # Placeholder
        return False


class SceneIRImporter:
    """Imports Scene IR from various formats."""

    @staticmethod
    def from_usd(filepath: Path) -> Optional[SceneIR]:
        """Import from USD."""
        return None

    @staticmethod
    def from_gltf(filepath: Path) -> Optional[SceneIR]:
        """Import from glTF."""
        return None

    @staticmethod
    def from_blend(filepath: Path) -> Optional[SceneIR]:
        """Import from .blend file."""
        # Would require Blender to run - placeholder
        return None


__all__ = [
    "SerializationFormat",
    "SceneIRSerializer",
    "SceneIRSchema",
    "save_scene_ir",
    "load_scene_ir",
    "validate_scene_ir_file",
    "SceneIRExporter",
    "SceneIRImporter",
]