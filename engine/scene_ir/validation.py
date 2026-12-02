"""
VideoForge Scene IR - Validation Module

Validation for Scene IR components.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Callable
from enum import Enum
from pathlib import Path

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
    RendererType,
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
    StrictModel,
)
from .assets import AssetRegistry


class ValidationSeverity(str, Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass
class ValidationResult:
    """Result of validation."""
    valid: bool
    errors: List[Dict[str, Any]] = field(default_factory=list)
    warnings: List[Dict[str, Any]] = field(default_factory=list)
    info: List[Dict[str, Any]] = field(default_factory=list)

    def add_error(self, code: str, message: str, path: str = "", details: Dict = None) -> None:
        self.valid = False
        self.errors.append({
            "code": code,
            "message": message,
            "path": path,
            "details": details or {},
        })

    def add_warning(self, code: str, message: str, path: str = "", details: Dict = None) -> None:
        self.warnings.append({
            "code": code,
            "message": message,
            "path": path,
            "details": details or {},
        })

    def add_info(self, code: str, message: str, path: str = "", details: Dict = None) -> None:
        self.info.append({
            "code": code,
            "message": message,
            "path": path,
            "details": details or {},
        })

    def merge(self, other: "ValidationResult") -> None:
        self.errors.extend(other.errors)
        self.warnings.extend(other.warnings)
        self.info.extend(other.info)
        if not other.valid:
            self.valid = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "valid": self.valid,
            "errors": self.errors,
            "warnings": self.warnings,
            "info": self.info,
        }


class SceneIRValidator:
    """Validates Scene IR components."""

    def __init__(self, asset_registry: Optional[AssetRegistry] = None):
        self.asset_registry = asset_registry

    def validate_scene(self, scene: SceneProperties) -> ValidationResult:
        """Validate scene properties."""
        result = ValidationResult(valid=True)

        # Required fields
        if not scene.scene_id:
            result.add_error("SCENE_001", "Scene ID is required", "scene_id")
        if not scene.template_id:
            result.add_error("SCENE_002", "Template ID is required", "template_id")

        # Duration validation
        if scene.duration <= 0:
            result.add_error("SCENE_003", "Duration must be positive", "duration")
        if scene.end_time <= scene.start_time:
            result.add_error("SCENE_004", "End time must be after start time", "end_time")

        # FPS validation
        if scene.fps not in [15, 24, 30, 48, 60, 120]:
            result.add_warning("SCENE_005", f"Unusual FPS: {scene.fps}", "fps")

        # Resolution validation
        if len(scene.resolution) != 2:
            result.add_error("SCENE_006", "Resolution must be [width, height]", "resolution")
        elif scene.resolution[0] <= 0 or scene.resolution[1] <= 0:
            result.add_error("SCENE_007", "Resolution dimensions must be positive", "resolution")

        # Quality validation
        try:
            QualityProfile(scene.quality)
        except ValueError:
            result.add_error("SCENE_008", f"Invalid quality profile: {scene.quality}", "quality")

        # Renderer validation
        try:
            RendererType(scene.renderer)
        except ValueError:
            result.add_error("SCENE_009", f"Invalid renderer: {scene.renderer}", "renderer")

        # Background color validation
        if len(scene.background_color) != 4:
            result.add_warning("SCENE_010", "Background color should be RGBA", "background_color")
        else:
            for i, c in enumerate(scene.background_color):
                if c < 0 or c > 1:
                    result.add_warning("SCENE_011", f"Background color component {i} out of range [0,1]", "background_color")

        # Camera validation
        camera_result = self.validate_camera(scene.camera)
        result.merge(camera_result)

        # Lighting validation
        for i, light in enumerate(scene.lights):
            light_result = self.validate_light(light)
            for msg in light_result.errors:
                msg["path"] = f"lights[{i}].{msg.get('path', '')}"
            for msg in light_result.warnings:
                msg["path"] = f"lights[{i}].{msg.get('path', '')}"
            result.merge(light_result)

        return result

    def validate_object(self, obj: ObjectProperties, all_objects: Dict[str, ObjectProperties] = None) -> ValidationResult:
        """Validate object properties."""
        result = ValidationResult(valid=True)

        if not obj.object_id:
            result.add_error("OBJ_001", "Object ID is required", "object_id")

        # Geometry type validation
        try:
            GeometryType(obj.object_type)
        except ValueError:
            result.add_error("OBJ_002", f"Invalid geometry type: {obj.object_type}", "object_type")

        # Transform validation
        transform_result = self.validate_transform(obj.transform)
        result.merge(transform_result)

        # Geometry parameters validation
        geom_result = self.validate_geometry_parameters(obj.geometry, obj.object_type)
        result.merge(geom_result)

        # Material validation
        if obj.material:
            mat_result = self.validate_material(obj.material)
            result.merge(mat_result)

        # Parent validation
        if obj.parent_id and all_objects:
            if obj.parent_id not in all_objects:
                result.add_error("OBJ_003", f"Parent object not found: {obj.parent_id}", "parent_id")
            elif obj.parent_id == obj.object_id:
                result.add_error("OBJ_004", "Object cannot be its own parent", "parent_id")

        # Check for circular parent references
        if obj.parent_id and all_objects:
            visited = set()
            current = obj.parent_id
            while current and current not in visited:
                visited.add(current)
                parent_obj = all_objects.get(current)
                if parent_obj:
                    current = parent_obj.parent_id
                else:
                    break
            if current == obj.object_id:
                result.add_error("OBJ_005", "Circular parent reference detected", "parent_id")

        return result

    def validate_transform(self, transform: Transform) -> ValidationResult:
        """Validate transform."""
        result = ValidationResult(valid=True)

        # Position - check for NaN/inf
        for coord, name in [(transform.position.x, "x"), (transform.position.y, "y"), (transform.position.z, "z")]:
            if not isinstance(coord, (int, float)) or coord != coord or coord == float('inf') or coord == float('-inf'):
                result.add_error("TRANSFORM_001", f"Invalid position {name}: {coord}", f"position.{name}")

        # Scale - should not be zero
        for coord, name in [(transform.scale.x, "x"), (transform.scale.y, "y"), (transform.scale.z, "z")]:
            if coord == 0:
                result.add_warning("TRANSFORM_002", f"Scale {name} is zero", f"scale.{name}")
            elif coord < 0:
                result.add_warning("TRANSFORM_003", f"Negative scale {name}: {coord}", f"scale.{name}")

        # Rotation - validate quaternion
        q = transform.rotation
        norm = (q.w ** 2 + q.x ** 2 + q.y ** 2 + q.z ** 2) ** 0.5
        if abs(norm - 1.0) > 0.001:
            result.add_warning("TRANSFORM_004", f"Quaternion not normalized: length={norm}", "rotation")

        return result

    def validate_geometry_parameters(self, params: GeometryParameters, geom_type: GeometryType) -> ValidationResult:
        """Validate geometry parameters for type."""
        result = ValidationResult(valid=True)

        if geom_type in (GeometryType.CUBE, GeometryType.CUBOID):
            if params.width <= 0:
                result.add_error("GEOM_001", "Width must be positive", "width")
            if params.height <= 0:
                result.add_error("GEOM_002", "Height must be positive", "height")
            if params.depth <= 0:
                result.add_error("GEOM_003", "Depth must be positive", "depth")

        elif geom_type in (GeometryType.SPHERE, GeometryType.UV_SPHERE, GeometryType.ICOSPHERE):
            if params.radius <= 0:
                result.add_error("GEOM_004", "Radius must be positive", "radius")
            if params.segments < 3:
                result.add_warning("GEOM_005", "Segments should be >= 3", "segments")

        elif geom_type == GeometryType.CYLINDER:
            if params.radius <= 0:
                result.add_error("GEOM_006", "Radius must be positive", "radius")
            if params.height <= 0:
                result.add_error("GEOM_007", "Height must be positive", "height")
            if params.segments < 3:
                result.add_warning("GEOM_008", "Segments should be >= 3", "segments")

        elif geom_type == GeometryType.CONE:
            if params.radius <= 0:
                result.add_error("GEOM_009", "Radius must be positive", "radius")
            if params.height <= 0:
                result.add_error("GEOM_010", "Height must be positive", "height")

        elif geom_type == GeometryType.TORUS:
            if params.radius <= 0:
                result.add_error("GEOM_011", "Major radius must be positive", "radius")
            if params.radius_top <= 0:
                result.add_error("GEOM_012", "Minor radius must be positive", "radius_top")

        elif geom_type == GeometryType.TEXT:
            if not params.text:
                result.add_warning("GEOM_013", "Text is empty", "text")
            if params.font_size <= 0:
                result.add_error("GEOM_014", "Font size must be positive", "font_size")

        elif geom_type == GeometryType.GEOMETRY_NODES:
            if not params.node_group_name:
                result.add_warning("GEOM_015", "No geometry nodes group specified", "node_group_name")

        return result

    def validate_material(self, material: MaterialProperties) -> ValidationResult:
        """Validate material properties."""
        result = ValidationResult(valid=True)

        try:
            MaterialType(material.type)
        except ValueError:
            result.add_error("MAT_001", f"Invalid material type: {material.type}", "type")

        # Color validation
        if len(material.base_color) != 4:
            result.add_error("MAT_002", "Base color must be RGBA", "base_color")
        else:
            for i, c in enumerate(material.base_color):
                if c < 0 or c > 1:
                    result.add_warning("MAT_003", f"Base color component {i} out of range", "base_color")

        if material.roughness < 0 or material.roughness > 1:
            result.add_warning("MAT_004", "Roughness should be in [0, 1]", "roughness")

        if material.metallic < 0 or material.metallic > 1:
            result.add_warning("MAT_005", "Metallic should be in [0, 1]", "metallic")

        if material.ior < 1.0:
            result.add_warning("MAT_006", "IOR should be >= 1.0", "ior")

        if material.transmission < 0 or material.transmission > 1:
            result.add_warning("MAT_007", "Transmission should be in [0, 1]", "transmission")

        if material.alpha < 0 or material.alpha > 1:
            result.add_warning("MAT_008", "Alpha should be in [0, 1]", "alpha")

        # Emission validation
        if material.emission_strength > 0:
            if len(material.emission_color) != 4:
                result.add_warning("MAT_009", "Emission color should be RGBA", "emission_color")

        return result

    def validate_camera(self, camera: CameraSettings) -> ValidationResult:
        """Validate camera settings."""
        result = ValidationResult(valid=True)

        try:
            CameraType(camera.type)
        except ValueError:
            result.add_error("CAM_001", f"Invalid camera type: {camera.type}", "type")

        if camera.focal_length <= 0:
            result.add_error("CAM_002", "Focal length must be positive", "focal_length")

        if camera.clip_start <= 0:
            result.add_error("CAM_003", "Clip start must be positive", "clip_start")

        if camera.clip_end <= camera.clip_start:
            result.add_error("CAM_004", "Clip end must be > clip start", "clip_end")

        if camera.type == CameraType.ORTHOGRAPHIC and camera.orthographic_scale <= 0:
            result.add_error("CAM_005", "Orthographic scale must be positive", "orthographic_scale")

        if camera.depth_of_field:
            if camera.focus_distance <= 0:
                result.add_warning("CAM_006", "Focus distance should be positive for DOF", "focus_distance")
            if camera.aperture_fstop <= 0:
                result.add_warning("CAM_007", "Aperture f-stop should be positive", "aperture_fstop")

        return result

    def validate_light(self, light: LightSettings) -> ValidationResult:
        """Validate light settings."""
        result = ValidationResult(valid=True)

        try:
            LightType(light.type)
        except ValueError:
            result.add_error("LIGHT_001", f"Invalid light type: {light.type}", "type")

        if light.energy < 0:
            result.add_warning("LIGHT_002", "Light energy should be >= 0", "energy")

        if len(light.color) != 3 and len(light.color) != 4:
            result.add_error("LIGHT_003", "Light color must be RGB or RGBA", "color")

        if light.size < 0:
            result.add_warning("LIGHT_004", "Light size should be >= 0", "size")

        if light.type == LightType.HDRI and not light.hdri_path:
            result.add_warning("LIGHT_005", "HDRI light requires hdri_path", "hdri_path")

        return result

    def validate_animation_track(self, track: AnimationTrack) -> ValidationResult:
        """Validate animation track."""
        result = ValidationResult(valid=True)

        if not track.track_id:
            result.add_error("ANIM_001", "Track ID is required", "track_id")

        if not track.target_object_id:
            result.add_error("ANIM_002", "Target object ID is required", "target_object_id")

        try:
            AnimationOperation(track.operation)
        except ValueError:
            result.add_error("ANIM_003", f"Invalid animation operation: {track.operation}", "operation")

        try:
            EasingFunction(track.easing)
        except ValueError:
            result.add_error("ANIM_004", f"Invalid easing function: {track.easing}", "easing")

        if track.start_frame < 0:
            result.add_error("ANIM_005", "Start frame cannot be negative", "start_frame")

        if track.duration_frames <= 0:
            result.add_error("ANIM_006", "Duration must be positive", "duration_frames")

        return result

    def validate_timeline(self, timeline: Timeline) -> ValidationResult:
        """Validate timeline."""
        result = ValidationResult(valid=True)

        if timeline.fps <= 0:
            result.add_error("TL_001", "FPS must be positive", "fps")

        if timeline.duration_frames <= 0:
            result.add_error("TL_002", "Duration frames must be positive", "duration_frames")

        # Check for overlapping tracks on same target/property
        track_map: Dict[str, List[AnimationTrack]] = {}
        for track in timeline.tracks:
            key = f"{track.target_object_id}.{track.property_path}"
            if key not in track_map:
                track_map[key] = []
            track_map[key].append(track)

        for key, tracks in track_map.items():
            if len(tracks) > 1:
                # Check for overlaps
                for i, t1 in enumerate(tracks):
                    for t2 in tracks[i+1:]:
                        t1_start = t1.start_frame
                        t1_end = t1.start_frame + t1.duration_frames
                        t2_start = t2.start_frame
                        t2_end = t2.start_frame + t2.duration_frames

                        if not (t1_end <= t2_start or t2_end <= t1_start):
                            result.add_warning("TL_003", f"Overlapping animation tracks on {key}", "tracks")

        # Validate each track
        for track in timeline.tracks:
            track_result = self.validate_animation_track(track)
            result.merge(track_result)

        return result

    def validate_asset_references(self, references: List[AssetReference]) -> ValidationResult:
        """Validate asset references."""
        result = ValidationResult(valid=True)

        if not self.asset_registry:
            result.add_info("ASSET_001", "No asset registry available for validation")
            return result

        for ref in references:
            asset = self.asset_registry.get(ref.id)
            if not asset:
                result.add_error("ASSET_002", f"Asset not found in registry: {ref.id}", ref.id)
            elif asset.category != ref.type.value and asset.category != ref.type:
                result.add_warning("ASSET_003", f"Asset type mismatch: expected {ref.type}, found {asset.category}", ref.id)

        return result

    def validate_complete_scene(self, scene: SceneProperties,
                                 objects: List[ObjectProperties],
                                 timeline: Timeline,
                                 assets: List[AssetReference]) -> ValidationResult:
        """Validate complete scene with all components."""
        result = ValidationResult(valid=True)

        # Validate scene
        result.merge(self.validate_scene(scene))

        # Validate objects
        obj_map = {obj.object_id: obj for obj in objects}
        for obj in objects:
            result.merge(self.validate_object(obj, obj_map))

        # Validate timeline
        result.merge(self.validate_timeline(timeline))

        # Check timeline references objects
        for track in timeline.tracks:
            if track.target_object_id not in obj_map:
                result.add_warning("SCENE_012", f"Animation track references unknown object: {track.target_object_id}", f"tracks.{track.track_id}")

        # Validate assets
        result.merge(self.validate_asset_references(assets))

        return result


def validate_scene_ir(scene: SceneProperties,
                      objects: List[ObjectProperties],
                      timeline: Timeline,
                      assets: List[AssetReference],
                      asset_registry: Optional[AssetRegistry] = None) -> ValidationResult:
    """Convenience function to validate complete Scene IR."""
    validator = SceneIRValidator(asset_registry)
    return validator.validate_complete_scene(scene, objects, timeline, assets)


__all__ = [
    "ValidationSeverity",
    "ValidationResult",
    "SceneIRValidator",
    "validate_scene_ir",
]