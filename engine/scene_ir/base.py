"""
VideoForge Scene IR - Base Classes

Abstract base classes for scene components.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Type, TypeVar
from pydantic import BaseModel, ConfigDict
import uuid

from .models import *

T = TypeVar("T", bound="SceneComponent")


class SceneComponent(BaseModel):
    """Base class for all scene components."""
    model_config = ConfigDict(extra="forbid", arbitrary_types_allowed=True)

    component_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    component_type: str = ""
    enabled: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def create(cls: Type[T], **kwargs) -> T:
        """Factory method to create component."""
        return cls(**kwargs)


class GeometryComponent(SceneComponent):
    """Base class for geometry components."""
    component_type: str = "geometry"
    geometry_type: GeometryType = GeometryType.CUBE
    parameters: GeometryParameters = field(default_factory=GeometryParameters)


class MaterialComponent(SceneComponent):
    """Base class for material components."""
    component_type: str = "material"
    material_type: MaterialType = MaterialType.MATTE
    properties: MaterialProperties = field(default_factory=MaterialProperties)


class CameraComponent(SceneComponent):
    """Base class for camera components."""
    component_type: str = "camera"
    settings: CameraSettings = field(default_factory=CameraSettings)


class LightComponent(SceneComponent):
    """Base class for light components."""
    component_type: str = "light"
    light_type: LightType = LightType.POINT
    settings: LightSettings = field(default_factory=LightSettings)


class AnimationComponent(SceneComponent):
    """Base class for animation components."""
    component_type: str = "animation"
    tracks: List[AnimationTrack] = field(default_factory=list)


class AssetComponent(SceneComponent):
    """Base class for asset references."""
    component_type: str = "asset"
    reference: AssetReference = field(default_factory=AssetReference)


class SceneComponentRegistry:
    """Registry for scene component types."""

    _component_types: Dict[str, Type[SceneComponent]] = {}

    @classmethod
    def register(cls, component_type: str, component_class: Type[SceneComponent]) -> None:
        """Register a component type."""
        cls._component_types[component_type] = component_class

    @classmethod
    def get(cls, component_type: str) -> Optional[Type[SceneComponent]]:
        """Get component class by type."""
        return cls._component_types.get(component_type)

    @classmethod
    def create(cls, component_type: str, **kwargs) -> Optional[SceneComponent]:
        """Create component instance by type."""
        component_class = cls.get(component_type)
        if component_class:
            return component_class(**kwargs)
        return None

    @classmethod
    def list_types(cls) -> List[str]:
        """List registered component types."""
        return list(cls._component_types.keys())


# Register built-in component types
SceneComponentRegistry.register("geometry", GeometryComponent)
SceneComponentRegistry.register("material", MaterialComponent)
SceneComponentRegistry.register("camera", CameraComponent)
SceneComponentRegistry.register("light", LightComponent)
SceneComponentRegistry.register("animation", AnimationComponent)
SceneComponentRegistry.register("asset", AssetComponent)


class SceneGraph:
    """Scene graph for hierarchical object management."""

    def __init__(self):
        self._objects: Dict[str, ObjectProperties] = {}
        self._hierarchy: Dict[str, List[str]] = {}  # parent_id -> [child_ids]
        self._root_objects: List[str] = []

    def add_object(self, obj: ObjectProperties) -> None:
        """Add object to scene graph."""
        self._objects[obj.object_id] = obj
        if obj.parent_id:
            if obj.parent_id not in self._hierarchy:
                self._hierarchy[obj.parent_id] = []
            self._hierarchy[obj.parent_id].append(obj.object_id)
        else:
            self._root_objects.append(obj.object_id)

    def remove_object(self, object_id: str) -> bool:
        """Remove object from scene graph."""
        if object_id not in self._objects:
            return False

        obj = self._objects[object_id]
        if obj.parent_id and obj.parent_id in self._hierarchy:
            self._hierarchy[obj.parent_id].remove(object_id)
        elif object_id in self._root_objects:
            self._root_objects.remove(object_id)

        # Remove children recursively
        children = self._hierarchy.get(object_id, [])
        for child_id in children:
            self.remove_object(child_id)

        del self._objects[object_id]
        if object_id in self._hierarchy:
            del self._hierarchy[object_id]
        return True

    def get_object(self, object_id: str) -> Optional[ObjectProperties]:
        """Get object by ID."""
        return self._objects.get(object_id)

    def get_children(self, object_id: str) -> List[ObjectProperties]:
        """Get direct children of object."""
        child_ids = self._hierarchy.get(object_id, [])
        return [self._objects[cid] for cid in child_ids if cid in self._objects]

    def get_all_descendants(self, object_id: str) -> List[ObjectProperties]:
        """Get all descendants of object."""
        result = []
        children = self.get_children(object_id)
        for child in children:
            result.append(child)
            result.extend(self.get_all_descendants(child.object_id))
        return result

    def get_root_objects(self) -> List[ObjectProperties]:
        """Get all root objects."""
        return [self._objects[oid] for oid in self._root_objects if oid in self._objects]

    def get_all_objects(self) -> List[ObjectProperties]:
        """Get all objects."""
        return list(self._objects.values())

    def set_parent(self, child_id: str, parent_id: Optional[str]) -> bool:
        """Set parent of object."""
        if child_id not in self._objects:
            return False

        child = self._objects[child_id]

        # Remove from current parent
        if child.parent_id and child.parent_id in self._hierarchy:
            self._hierarchy[child.parent_id].remove(child_id)
        elif child_id in self._root_objects:
            self._root_objects.remove(child_id)

        # Set new parent
        child.parent_id = parent_id
        if parent_id:
            if parent_id not in self._hierarchy:
                self._hierarchy[parent_id] = []
            self._hierarchy[parent_id].append(child_id)
        else:
            self._root_objects.append(child_id)

        return True

    def get_world_transform(self, object_id: str) -> Transform:
        """Get world transform of object (including parent transforms)."""
        obj = self.get_object(object_id)
        if not obj:
            return Transform()

        transform = obj.transform
        current_id = obj.parent_id

        while current_id:
            parent = self.get_object(current_id)
            if parent:
                # Combine transforms: parent * child
                transform = self._combine_transforms(parent.transform, transform)
            current_id = parent.parent_id if parent else None

        return transform

    def _combine_transforms(self, parent: Transform, child: Transform) -> Transform:
        """Combine parent and child transforms."""
        # This is simplified - in practice you'd use matrix multiplication
        import math

        # Apply parent rotation to child position
        # Simplified for now - just add positions
        world_pos = Vector3(
            parent.position.x + child.position.x,
            parent.position.y + child.position.y,
            parent.position.z + child.position.z
        )

        # Combine rotations (quaternion multiplication)
        world_rot = self._multiply_quaternions(parent.rotation, child.rotation)

        # Combine scales
        world_scale = Vector3(
            parent.scale.x * child.scale.x,
            parent.scale.y * child.scale.y,
            parent.scale.z * child.scale.z
        )

        return Transform(world_pos, world_rot, world_scale)

    def _multiply_quaternions(self, q1: Quaternion, q2: Quaternion) -> Quaternion:
        """Multiply two quaternions."""
        w1, x1, y1, z1 = q1.w, q1.x, q1.y, q1.z
        w2, x2, y2, z2 = q2.w, q2.x, q2.y, q2.z

        return Quaternion(
            w=w1*w2 - x1*x2 - y1*y2 - z1*z2,
            x=w1*x2 + x1*w2 + y1*z2 - z1*y2,
            y=w1*y2 - x1*z2 + y1*w2 + z1*x2,
            z=w1*z2 + x1*y2 - y1*x2 + z1*w2
        )


class SceneBuilder:
    """Builder pattern for constructing scenes."""

    def __init__(self, scene_id: str, template_id: str):
        self.scene = SceneProperties(scene_id=scene_id, template_id=template_id)
        self.graph = SceneGraph()
        self.timeline = Timeline()
        self._object_counter = 0

    def set_duration(self, duration: float) -> "SceneBuilder":
        self.scene.duration = duration
        self.scene.end_time = duration
        self.timeline.duration_frames = int(duration * self.scene.fps)
        return self

    def set_fps(self, fps: int) -> "SceneBuilder":
        self.scene.fps = fps
        self.timeline.fps = fps
        self.timeline.duration_frames = int(self.scene.duration * fps)
        return self

    def set_resolution(self, width: int, height: int) -> "SceneBuilder":
        self.scene.resolution = [width, height]
        return self

    def set_camera(self, camera: CameraSettings) -> "SceneBuilder":
        self.scene.camera = camera
        return self

    def set_lighting(self, preset: LightingPreset, lights: Optional[List[LightSettings]] = None) -> "SceneBuilder":
        self.scene.lighting_preset = preset
        if lights:
            self.scene.lights = lights
        return self

    def set_theme(self, theme: str) -> "SceneBuilder":
        self.scene.theme = theme
        return self

    def set_quality(self, quality: QualityProfile) -> "SceneBuilder":
        self.scene.quality = quality
        return self

    def add_object(self, obj: ObjectProperties) -> "SceneBuilder":
        self.graph.add_object(obj)
        return self

    def add_objects(self, objects: List[ObjectProperties]) -> "SceneBuilder":
        for obj in objects:
            self.graph.add_object(obj)
        return self

    def add_animation_track(self, track: AnimationTrack) -> "SceneBuilder":
        self.timeline.tracks.append(track)
        return self

    def add_animation_tracks(self, tracks: List[AnimationTrack]) -> "SceneBuilder":
        self.timeline.tracks.extend(tracks)
        return self

    def add_event(self, event: TimelineEvent) -> "SceneBuilder":
        self.timeline.events.append(event)
        return self

    def add_marker(self, frame: int, label: str) -> "SceneBuilder":
        self.timeline.markers[frame] = label
        return self

    def add_asset(self, asset: AssetReference) -> "SceneBuilder":
        self.scene.asset_references.append(asset)
        return self

    def build(self) -> "SceneIR":
        """Build the complete Scene IR."""
        return SceneIR(
            scene=self.scene,
            graph=self.graph,
            timeline=self.timeline,
        )


@dataclass
class SceneIR:
    """Complete Scene Intermediate Representation."""
    scene: SceneProperties
    graph: SceneGraph
    timeline: Timeline

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "scene": self.scene.model_dump(),
            "objects": [obj.model_dump() for obj in self.graph.get_all_objects()],
            "timeline": self.timeline.model_dump(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SceneIR":
        """Deserialize from dictionary."""
        scene = SceneProperties(**data["scene"])
        graph = SceneGraph()
        for obj_data in data.get("objects", []):
            obj = ObjectProperties(**obj_data)
            graph.add_object(obj)
        timeline = Timeline(**data.get("timeline", {}))
        return cls(scene=scene, graph=graph, timeline=timeline)


__all__ = [
    "SceneComponent",
    "GeometryComponent",
    "MaterialComponent",
    "CameraComponent",
    "LightComponent",
    "AnimationComponent",
    "AssetComponent",
    "SceneComponentRegistry",
    "SceneGraph",
    "SceneBuilder",
    "SceneIR",
]