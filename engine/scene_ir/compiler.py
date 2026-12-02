"""
VideoForge Scene IR - Compiler Module

Compiles Scene IR to renderer-specific formats.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple
from enum import Enum
from pathlib import Path
import json
import math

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
    Vector3,
    Quaternion,
    Transform,
    LightingPreset,
    StrictModel,
)
from .base import SceneGraph, SceneIR
from .validation import ValidationResult, SceneIRValidator


class CompileTarget(str, Enum):
    """Compilation targets."""
    BLENDER_PYTHON = "blender_python"
    BLENDER_JSON = "blender_json"
    MANIM_PYTHON = "manim_python"
    THREE_JS = "three_js"
    USD = "usd"
    GLTF = "gltf"


@dataclass
class CompileOptions:
    """Options for compilation."""
    target: CompileTarget = CompileTarget.BLENDER_PYTHON
    include_comments: bool = True
    optimize: bool = True
    validate: bool = True
    asset_quality: str = "medium"
    frame_range: Optional[Tuple[int, int]] = None
    custom_templates: Dict[str, str] = field(default_factory=dict)


@dataclass
class CompileResult:
    """Result of compilation."""
    success: bool
    output: str = ""
    files: Dict[str, str] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


class SceneIRCompiler:
    """Compiles Scene IR to target format."""

    def __init__(self, options: CompileOptions = None):
        self.options = options or CompileOptions()
        self.validator = SceneIRValidator()

    def compile(self, scene_ir: SceneIR) -> CompileResult:
        """Compile Scene IR to target format."""
        result = CompileResult(success=True)

        # Validate if requested
        if self.options.validate:
            validation = self.validator.validate_complete_scene(
                scene_ir.scene,
                scene_ir.graph.get_all_objects(),
                scene_ir.timeline,
                scene_ir.scene.asset_references,
            )
            if not validation.valid:
                result.success = False
                result.errors = [e["message"] for e in validation.errors]
            result.warnings = [w["message"] for w in validation.warnings]

        if not result.success:
            return result

        # Compile based on target
        if self.options.target == CompileTarget.BLENDER_PYTHON:
            result.output = self._compile_to_blender_python(scene_ir)
        elif self.options.target == CompileTarget.BLENDER_JSON:
            result.output = self._compile_to_blender_json(scene_ir)
        elif self.options.target == CompileTarget.MANIM_PYTHON:
            result.output = self._compile_to_manim_python(scene_ir)
        elif self.options.target == CompileTarget.THREE_JS:
            result.output = self._compile_to_three_js(scene_ir)
        else:
            result.success = False
            result.errors.append(f"Unsupported compile target: {self.options.target}")

        return result

    def _compile_to_blender_python(self, scene_ir: SceneIR) -> str:
        """Compile to Blender Python script."""
        lines = []
        lines.append(self._get_blender_header())
        lines.append("")

        # Scene setup
        lines.append(self._compile_scene_setup(scene_ir.scene))
        lines.append("")

        # Create materials
        lines.append("# Materials")
        materials = self._collect_materials(scene_ir)
        for mat_name, mat in materials.items():
            lines.append(self._compile_material(mat_name, mat))
        lines.append("")

        # Create objects
        lines.append("# Objects")
        for obj in scene_ir.graph.get_all_objects():
            lines.append(self._compile_object(obj))
        lines.append("")

        # Set up hierarchy
        lines.append("# Hierarchy")
        lines.append(self._compile_hierarchy(scene_ir.graph))
        lines.append("")

        # Camera
        lines.append("# Camera")
        lines.append(self._compile_camera(scene_ir.scene.camera))
        lines.append("")

        # Lighting
        lines.append("# Lighting")
        lines.append(self._compile_lighting(scene_ir.scene))
        lines.append("")

        # Animation
        lines.append("# Animation")
        lines.append(self._compile_animation(scene_ir.timeline, scene_ir.scene.fps))
        lines.append("")

        # Render settings
        lines.append("# Render Settings")
        lines.append(self._compile_render_settings(scene_ir.scene))
        lines.append("")

        # Main execution
        lines.append(self._get_blender_footer())

        return "\n".join(lines)

    def _get_blender_header(self) -> str:
        return '''import bpy
import math
import mathutils
from mathutils import Vector, Quaternion, Euler, Matrix

# Clear existing scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Set up scene
scene = bpy.context.scene
scene.frame_start = 1
scene.frame_end = {frame_end}
scene.render.fps = {fps}
scene.render.resolution_x = {res_x}
scene.render.resolution_y = {res_y}
scene.render.engine = 'CYCLES'
scene.cycles.device = 'GPU'
scene.view_settings.view_transform = 'AgX'
'''.format(
            frame_end=self._get_scene_duration(),
            fps=60,  # Will be replaced
            res_x=1920,
            res_y=1080,
        )

    def _get_scene_duration(self) -> int:
        return 600  # Default, will be overridden

    def _compile_scene_setup(self, scene: SceneProperties) -> str:
        return f'''# Scene setup
scene.frame_start = 1
scene.frame_end = {int(scene.duration * scene.fps)}
scene.render.fps = {scene.fps}
scene.render.resolution_x = {scene.resolution[0]}
scene.render.resolution_y = {scene.resolution[1]}
scene.render.engine = 'CYCLES'
scene.cycles.samples = {self._get_samples_for_quality(scene.quality)}
scene.cycles.use_denoising = True
scene.view_settings.view_transform = 'AgX'

# World background
world = scene.world
if not world:
    world = bpy.data.worlds.new("World")
    scene.world = world
world.use_nodes = True
bg_node = world.node_tree.nodes.get("Background")
if bg_node:
    bg_node.inputs[0].default_value = ({scene.background_color[0]}, {scene.background_color[1]}, {scene.background_color[2]}, {scene.background_color[3]})
    bg_node.inputs[1].default_value = 1.0
'''

    def _get_samples_for_quality(self, quality: QualityProfile) -> int:
        samples = {
            QualityProfile.PREVIEW: 64,
            QualityProfile.REVIEW: 128,
            QualityProfile.PRODUCTION: 256,
            QualityProfile.MASTER: 512,
        }
        return samples.get(quality, 256)

    def _collect_materials(self, scene_ir: SceneIR) -> Dict[str, MaterialProperties]:
        """Collect unique materials from objects."""
        materials = {}
        for obj in scene_ir.graph.get_all_objects():
            if obj.material and obj.material.name:
                materials[obj.material.name] = obj.material
        return materials

    def _compile_material(self, name: str, material: MaterialProperties) -> str:
        mat_type = material.type.value
        color = material.base_color
        rough = material.roughness
        metal = material.metallic
        ior = material.ior
        transmission = material.transmission
        emission_color = material.emission_color
        emission_strength = material.emission_strength
        alpha = material.alpha

        return f'''# Material: {name}
mat_{name} = bpy.data.materials.new(name="{name}")
mat_{name}.use_nodes = True
nodes = mat_{name}.node_tree.nodes
links = mat_{name}.node_tree.links
nodes.clear()

# Output
output = nodes.new('ShaderNodeOutputMaterial')
output.location = (400, 0)

# Principled BSDF
principled = nodes.new('ShaderNodeBsdfPrincipled')
principled.location = (0, 0)
principled.inputs['Base Color'].default_value = {tuple(color)}
principled.inputs['Roughness'].default_value = {rough}
principled.inputs['Metallic'].default_value = {metal}
principled.inputs['IOR'].default_value = {ior}
principled.inputs['Transmission'].default_value = {transmission}
principled.inputs['Alpha'].default_value = {alpha}
''' + (f'''
principled.inputs['Emission Color'].default_value = {tuple(emission_color)}
principled.inputs['Emission Strength'].default_value = {emission_strength}
''' if emission_strength > 0 else '') + f'''
links.new(principled.outputs['BSDF'], output.inputs['Surface'])

# Set blend method for transparency
if {alpha} < 1.0:
    mat_{name}.blend_method = 'BLENDED'
    mat_{name}.shadow_method = 'HASHED'
'''

    def _compile_object(self, obj: ObjectProperties) -> str:
        geom = obj.geometry
        obj_id = obj.object_id
        name = obj.name or obj_id
        transform = obj.transform

        pos = transform.position
        rot = transform.rotation.to_euler()
        scale = transform.scale

        # Generate geometry creation code based on type
        geom_code = self._generate_geometry_code(obj.object_type, geom, obj_id)

        return f'''# Object: {name} ({obj_id})
{geom_code}
obj_{obj_id}.location = ({pos.x}, {pos.y}, {pos.z})
obj_{obj_id}.rotation_euler = ({math.radians(rot.x)}, {math.radians(rot.y)}, {math.radians(rot.z)})
obj_{obj_id}.scale = ({scale.x}, {scale.y}, {scale.z})
'''

    def _generate_geometry_code(self, geom_type: GeometryType, geom: GeometryParameters, obj_id: str) -> str:
        if geom_type == GeometryType.CUBE:
            return f'''bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
obj_{obj_id} = bpy.context.active_object
obj_{obj_id}.name = "{obj_id}"
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
bpy.ops.transform.resize(value=({geom.width}, {geom.height}, {geom.depth}))
'''
        elif geom_type == GeometryType.SPHERE:
            return f'''bpy.ops.mesh.primitive_uv_sphere_add(radius={geom.radius}, segments={geom.segments}, ring_count={geom.vertical_segments})
obj_{obj_id} = bpy.context.active_object
obj_{obj_id}.name = "{obj_id}"
'''
        elif geom_type == GeometryType.CYLINDER:
            return f'''bpy.ops.mesh.primitive_cylinder_add(radius={geom.radius}, depth={geom.height}, vertices={geom.segments})
obj_{obj_id} = bpy.context.active_object
obj_{obj_id}.name = "{obj_id}"
'''
        elif geom_type == GeometryType.CONE:
            return f'''bpy.ops.mesh.primitive_cone_add(radius1={geom.radius}, depth={geom.height}, vertices={geom.segments})
obj_{obj_id} = bpy.context.active_object
obj_{obj_id}.name = "{obj_id}"
'''
        elif geom_type == GeometryType.TORUS:
            return f'''bpy.ops.mesh.primitive_torus_add(major_radius={geom.radius}, minor_radius={geom.radius_top}, major_segments={geom.segments}, minor_segments={geom.ring_segments})
obj_{obj_id} = bpy.context.active_object
obj_{obj_id}.name = "{obj_id}"
'''
        elif geom_type == GeometryType.PLANE:
            return f'''bpy.ops.mesh.primitive_plane_add(size=1)
obj_{obj_id} = bpy.context.active_object
obj_{obj_id}.name = "{obj_id}"
bpy.ops.transform.resize(value=({geom.width}, {geom.height}, 1))
'''
        elif geom_type == GeometryType.CIRCLE:
            return f'''bpy.ops.mesh.primitive_circle_add(radius={geom.radius}, vertices={geom.segments})
obj_{obj_id} = bpy.context.active_object
obj_{obj_id}.name = "{obj_id}"
'''
        else:
            return f'''# Unknown geometry type: {geom_type}
bpy.ops.mesh.primitive_cube_add()
obj_{obj_id} = bpy.context.active_object
obj_{obj_id}.name = "{obj_id}"
'''

    def _compile_hierarchy(self, graph: SceneGraph) -> str:
        lines = []
        for obj in graph.get_all_objects():
            if obj.parent_id:
                lines.append(f"obj_{obj.object_id}.parent = obj_{obj.parent_id}")
        return "\n".join(lines) if lines else "# No hierarchy"

    def _compile_camera(self, camera: CameraSettings) -> str:
        pos = camera.position
        rot = camera.rotation.to_euler()

        cam_type = "PERSP" if camera.type == CameraType.PERSPECTIVE else "ORTHO"

        code = f'''# Camera
bpy.ops.object.camera_add(location=({pos.x}, {pos.y}, {pos.z}))
camera = bpy.context.active_object
camera.name = "Camera_Main"
camera.rotation_euler = ({math.radians(rot.x)}, {math.radians(rot.y)}, {math.radians(rot.z)})
camera.data.type = '{cam_type}'
'''

        if camera.type == CameraType.PERSPECTIVE:
            code += f"camera.data.lens = {camera.focal_length}\n"
        else:
            code += f"camera.data.ortho_scale = {camera.orthographic_scale}\n"

        code += f'''camera.data.clip_start = {camera.clip_start}
camera.data.clip_end = {camera.clip_end}
bpy.context.scene.camera = camera
'''

        if camera.depth_of_field:
            code += f'''camera.data.dof.use_dof = True
camera.data.dof.focus_distance = {camera.focus_distance}
camera.data.dof.aperture_fstop = {camera.aperture_fstop}
'''

        return code

    def _compile_lighting(self, scene: SceneProperties) -> str:
        lines = []

        # Apply lighting preset
        if scene.lighting_preset:
            preset = scene.lighting_preset.value
            lines.append(f"# Lighting preset: {preset}")

            if preset == "soft_studio":
                lines.extend(self._compile_soft_studio_lighting())
            elif preset == "cinematic_three_point":
                lines.extend(self._compile_three_point_lighting())
            # ... other presets

        # Custom lights
        for i, light in enumerate(scene.lights):
            lines.append(self._compile_light(light, i))

        return "\n".join(lines)

    def _compile_soft_studio_lighting(self) -> List[str]:
        return [
            "# Key light",
            "bpy.ops.object.light_add(type='AREA', location=(3, -3, 4))",
            "key_light = bpy.context.active_object",
            "key_light.data.energy = 500",
            "key_light.data.color = (1.0, 0.95, 0.9)",
            "key_light.data.size = 2.0",
            "key_light.rotation_euler = (math.radians(-45), 0, math.radians(30))",
            "",
            "# Fill light",
            "bpy.ops.object.light_add(type='AREA', location=(-3, -3, 2))",
            "fill_light = bpy.context.active_object",
            "fill_light.data.energy = 200",
            "fill_light.data.color = (0.9, 0.95, 1.0)",
            "fill_light.data.size = 3.0",
            "fill_light.rotation_euler = (math.radians(-30), 0, math.radians(-30))",
            "",
            "# Rim light",
            "bpy.ops.object.light_add(type='SPOT', location=(0, 3, 3))",
            "rim_light = bpy.context.active_object",
            "rim_light.data.energy = 300",
            "rim_light.data.color = (0.9, 0.9, 1.0)",
            "rim_light.data.spot_size = math.radians(45)",
            "rim_light.rotation_euler = (math.radians(45), 0, math.radians(180))",
        ]

    def _compile_three_point_lighting(self) -> List[str]:
        return [
            "# Key light",
            "bpy.ops.object.light_add(type='AREA', location=(4, -4, 5))",
            "key_light = bpy.context.active_object",
            "key_light.data.energy = 800",
            "key_light.data.color = (1.0, 0.9, 0.8)",
            "key_light.data.size = 2.0",
            "key_light.rotation_euler = (math.radians(-45), 0, math.radians(30))",
            "",
            "# Fill light",
            "bpy.ops.object.light_add(type='AREA', location=(-3, -3, 2))",
            "fill_light = bpy.context.active_object",
            "fill_light.data.energy = 200",
            "fill_light.data.color = (0.8, 0.9, 1.0)",
            "fill_light.data.size = 3.0",
            "fill_light.rotation_euler = (math.radians(-30), 0, math.radians(-30))",
            "",
            "# Rim light",
            "bpy.ops.object.light_add(type='SPOT', location=(0, 4, 3))",
            "rim_light = bpy.context.active_object",
            "rim_light.data.energy = 400",
            "rim_light.data.color = (0.9, 0.9, 1.0)",
            "rim_light.data.spot_size = math.radians(40)",
            "rim_light.rotation_euler = (math.radians(60), 0, math.radians(180))",
        ]

    def _compile_light(self, light: LightSettings, index: int) -> str:
        pos = light.position
        rot = light.rotation.to_euler()
        color = light.color if len(light.color) == 3 else light.color[:3]

        light_type_map = {
            LightType.POINT: "POINT",
            LightType.SUN: "SUN",
            LightType.SPOT: "SPOT",
            LightType.AREA: "AREA",
        }

        code = f'''# Light {index}
bpy.ops.object.light_add(type='{light_type_map.get(light.type, "POINT")}', location=({pos.x}, {pos.y}, {pos.z}))
light_{index} = bpy.context.active_object
light_{index}.data.energy = {light.energy}
light_{index}.data.color = {tuple(color)}
'''

        if light.type in (LightType.SPOT, LightType.AREA):
            code += f"light_{index}.rotation_euler = ({math.radians(rot.x)}, {math.radians(rot.y)}, {math.radians(rot.z)})\n"

        if light.type == LightType.AREA:
            code += f"light_{index}.data.size = {light.size}\n"
        elif light.type == LightType.SPOT:
            code += f"light_{index}.data.spot_size = math.radians({light.size * 90})\n"

        if light.type == LightType.HDRI and light.hdri_path:
            code += f"# HDRI: {light.hdri_path}\n"

        return code

    def _compile_animation(self, timeline: Timeline, fps: int) -> str:
        lines = [f"scene.frame_start = 1", f"scene.frame_end = {timeline.duration_frames}", ""]

        for track in timeline.tracks:
            lines.append(self._compile_animation_track(track, fps))

        return "\n".join(lines)

    def _compile_animation_track(self, track: AnimationTrack, fps: int) -> str:
        obj_id = track.target_object_id
        prop = track.property_path
        start = track.start_frame + 1
        end = start + max(1, track.duration_frames)
        initial = track.initial_value
        final = track.final_value

        if prop in ("position", "scale", "rotation") and initial is not None and final is not None:
            blender_prop = {"position": "location", "scale": "scale", "rotation": "rotation_euler"}[prop]
            if prop == "rotation":
                initial = tuple(math.radians(float(v)) for v in initial)
                final = tuple(math.radians(float(v)) for v in final)
            elif prop == "scale":
                initial = (float(initial),) * 3 if isinstance(initial, (int, float)) else tuple(initial)
                final = (float(final),) * 3 if isinstance(final, (int, float)) else tuple(final)
            else:
                initial, final = tuple(initial), tuple(final)
            return "\n".join([
                f"# Transform animation: {track.track_id}",
                f"obj = bpy.data.objects.get({obj_id!r})",
                "if obj:",
                f"    obj.{blender_prop} = {tuple(initial)!r}",
                f"    obj.keyframe_insert(data_path={blender_prop!r}, frame={start})",
                f"    obj.{blender_prop} = {tuple(final)!r}",
                f"    obj.keyframe_insert(data_path={blender_prop!r}, frame={end})",
            ])

        if prop.startswith("rotation.") and initial is not None and final is not None:
            axis = prop.rsplit(".", 1)[-1]
            axis_index = {"x": 0, "y": 1, "z": 2}.get(axis)
            if axis_index is not None:
                return "\n".join([
                    f"# Rotation animation: {track.track_id}",
                    f"obj = bpy.data.objects.get({obj_id!r})",
                    "if obj:",
                    f"    obj.rotation_euler[{axis_index}] = math.radians(float({initial!r}))",
                    f"    obj.keyframe_insert(data_path='rotation_euler', index={axis_index}, frame={start})",
                    f"    obj.rotation_euler[{axis_index}] = math.radians(float({final!r}))",
                    f"    obj.keyframe_insert(data_path='rotation_euler', index={axis_index}, frame={end})",
                ])

        if prop == "visible" and initial is not None and final is not None:
            return "\n".join([
                f"# Visibility animation: {track.track_id}",
                f"obj = bpy.data.objects.get({obj_id!r})",
                "if obj:",
                f"    obj.hide_render = not bool({initial!r})",
                f"    obj.keyframe_insert(data_path='hide_render', frame={start})",
                f"    obj.hide_render = not bool({final!r})",
                f"    obj.keyframe_insert(data_path='hide_render', frame={end})",
            ])

        return f"# Unsupported or incomplete animation track: {track.track_id} ({prop})"

    def _compile_render_settings(self, scene: SceneProperties) -> str:
        return f'''# Render settings
scene.render.image_settings.file_format = 'FFMPEG'
scene.render.ffmpeg.format = 'MPEG4'
scene.render.ffmpeg.codec = 'H264'
scene.render.ffmpeg.constant_rate_factor = 'MEDIUM'
scene.render.ffmpeg.ffmpeg_preset = 'GOOD'
scene.render.fps = {scene.fps}
scene.render.resolution_x = {scene.resolution[0]}
scene.render.resolution_y = {scene.resolution[1]}
scene.render.resolution_percentage = 100
'''

    def _get_blender_footer(self) -> str:
        return '''# Render
bpy.ops.render.render(animation=True, write_still=False)
print("Render complete")
'''

    def _compile_to_blender_json(self, scene_ir: SceneIR) -> str:
        """Compile to JSON for Blender addon consumption."""
        data = {
            "scene": scene_ir.scene.model_dump(),
            "objects": [obj.model_dump() for obj in scene_ir.graph.get_all_objects()],
            "timeline": scene_ir.timeline.model_dump(),
        }
        return json.dumps(data, indent=2, default=str)

    def _compile_to_manim_python(self, scene_ir: SceneIR) -> str:
        """Compile to Manim Python script."""
        lines = []
        lines.append("from manim import *")
        lines.append("")
        lines.append(f"class VideoForgeScene(ThreeDScene):")
        lines.append(f"    def construct(self):")
        lines.append(f"        # Auto-generated from VideoForge Scene IR")
        lines.append(f"        self.set_camera_orientation(phi=75*DEGREES, theta=30*DEGREES)")
        lines.append("")

        # Create objects
        for obj in scene_ir.graph.get_all_objects():
            lines.append(f"        # {obj.name} ({obj.object_id})")
            lines.append(f"        # Geometry: {obj.object_type.value}")
            lines.append("")

        lines.append("        # TODO: Implement Manim object creation")
        lines.append("        self.wait(1)")

        return "\n".join(lines)

    def _compile_to_three_js(self, scene_ir: SceneIR) -> str:
        """Compile to Three.js JavaScript."""
        return "// Three.js export not yet implemented"


def compile_scene_ir(scene_ir: SceneIR,
                     target: CompileTarget = CompileTarget.BLENDER_PYTHON,
                     **options) -> CompileResult:
    """Convenience function to compile Scene IR."""
    compile_options = CompileOptions(target=target, **options)
    compiler = SceneIRCompiler(compile_options)
    return compiler.compile(scene_ir)


__all__ = [
    "CompileTarget",
    "CompileOptions",
    "CompileResult",
    "SceneIRCompiler",
    "compile_scene_ir",
]