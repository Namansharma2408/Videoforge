"""
VideoForge 3D Geometry Templates

Basic geometric shape templates with educational animations.
"""

from engine.templates.base import Template3D, TemplateParameter, TemplateParameterType, register_template
from engine.scene_ir.models import (
    QualityProfile, GeometryType, MaterialType, LightingPreset,
    CameraType, AnimationOperation, EasingFunction,
    Vector3, Transform, Quaternion, MaterialPreset,
)
from engine.scene_ir.base import SceneBuilder
from engine.scene_ir.geometry import ObjectFactory
from engine.scene_ir.materials import MaterialFactory, EDUCATIONAL_MATERIAL_SETS
from engine.scene_ir.camera import CameraFactory, CameraPreset
from engine.scene_ir.lighting import get_educational_lighting
from engine.scene_ir.animation import AnimationBuilder, AnimationLibrary


class CircleTemplate(Template3D):
    """Circle template with draw animation."""
    template_id = "circle"
    name = "Circle"
    description = "2D circle with configurable radius and draw animation"
    category = "geometry"
    parameters = [
        TemplateParameter("radius", TemplateParameterType.FLOAT, "Circle radius", 1.0, min_value=0.1, max_value=10.0),
        TemplateParameter("segments", TemplateParameterType.INTEGER, "Number of segments", 64, min_value=8, max_value=256),
        TemplateParameter("duration", TemplateParameterType.FLOAT, "Animation duration (seconds)", 3.0, min_value=0.5, max_value=30.0),
        TemplateParameter("draw_animation", TemplateParameterType.BOOLEAN, "Enable draw animation", True),
        TemplateParameter("theme", TemplateParameterType.STRING, "Visual theme", "dark_cinematic_education"),
    ]

    def build_scene(self, builder: SceneBuilder) -> SceneBuilder:
        params = self.parameter_values
        radius = params.get("radius", 1.0)
        segments = params.get("segments", 64)
        duration = params.get("duration", 3.0)
        draw_anim = params.get("draw_animation", True)
        fps = builder.timeline.fps

        # Create circle
        circle = ObjectFactory.create_circle(
            object_id="circle_1",
            radius=radius,
            segments=segments,
        )

        # Material
        theme = params.get("theme", "dark_cinematic_education")
        materials = EDUCATIONAL_MATERIAL_SETS.get(theme, {})
        if "primary" in materials:
            circle.material = MaterialFactory.create_from_preset(materials["primary"], "circle_mat")

        builder.add_object(circle)

        # Draw animation
        if draw_anim:
            frames = int(duration * fps)
            tracks = AnimationBuilder("circle_1").draw(0, frames).build_tracks()
            builder.add_animation_tracks(tracks)

        return builder


class SphereTemplate(Template3D):
    """Sphere template with reveal animation."""
    template_id = "sphere"
    name = "Sphere"
    description = "3D UV sphere with configurable radius and reveal animation"
    category = "geometry"
    parameters = [
        TemplateParameter("radius", TemplateParameterType.FLOAT, "Sphere radius", 1.0, min_value=0.1, max_value=10.0),
        TemplateParameter("segments", TemplateParameterType.INTEGER, "Number of segments", 32, min_value=8, max_value=128),
        TemplateParameter("rings", TemplateParameterType.INTEGER, "Number of rings", 16, min_value=4, max_value=64),
        TemplateParameter("duration", TemplateParameterType.FLOAT, "Animation duration (seconds)", 3.0, min_value=0.5, max_value=30.0),
        TemplateParameter("reveal_type", TemplateParameterType.ENUM, "Reveal animation type", "fade_scale",
                         enum_values=["fade_scale", "scale_in", "slide_up", "zoom"]),
        TemplateParameter("theme", TemplateParameterType.STRING, "Visual theme", "dark_cinematic_education"),
    ]

    def build_scene(self, builder: SceneBuilder) -> SceneBuilder:
        params = self.parameter_values
        radius = params.get("radius", 1.0)
        segments = params.get("segments", 32)
        rings = params.get("rings", 16)
        duration = params.get("duration", 3.0)
        reveal_type = params.get("reveal_type", "fade_scale")
        fps = builder.timeline.fps

        sphere = ObjectFactory.create_sphere(
            object_id="sphere_1",
            radius=radius,
            segments=segments,
        )

        theme = params.get("theme", "dark_cinematic_education")
        materials = EDUCATIONAL_MATERIAL_SETS.get(theme, {})
        if "primary" in materials:
            sphere.material = MaterialFactory.create_from_preset(materials["primary"], "sphere_mat")

        builder.add_object(sphere)

        frames = int(duration * fps)
        if reveal_type == "fade_scale":
            tracks = AnimationBuilder("sphere_1").fade_in(0, frames).scale_in(0, frames, 0.0, 1.0).build_tracks()
        elif reveal_type == "scale_in":
            tracks = AnimationBuilder("sphere_1").scale_in(0, frames, 0.0, 1.0, EasingFunction.EASE_OUT_BACK).build_tracks()
        elif reveal_type == "slide_up":
            tracks = AnimationBuilder("sphere_1").fade_in(0, frames).translate(0, frames, Vector3(0, -2, 0), Vector3(0, 0, 0)).build_tracks()
        elif reveal_type == "zoom":
            tracks = AnimationBuilder("sphere_1").fade_in(0, frames).scale_in(0, frames, 2.0, 1.0).build_tracks()
        else:
            tracks = []

        builder.add_animation_tracks(tracks)
        return builder


class CubeTemplate(Template3D):
    """Cube template with rotation animation."""
    template_id = "cube"
    name = "Cube"
    description = "3D cube with configurable size and rotation animation"
    category = "geometry"
    parameters = [
        TemplateParameter("size", TemplateParameterType.FLOAT, "Cube size", 1.0, min_value=0.1, max_value=10.0),
        TemplateParameter("duration", TemplateParameterType.FLOAT, "Animation duration (seconds)", 4.0, min_value=0.5, max_value=30.0),
        TemplateParameter("rotate", TemplateParameterType.BOOLEAN, "Enable rotation", True),
        TemplateParameter("rotation_axis", TemplateParameterType.ENUM, "Rotation axis", "y",
                         enum_values=["x", "y", "z"]),
        TemplateParameter("theme", TemplateParameterType.STRING, "Visual theme", "dark_cinematic_education"),
    ]

    def build_scene(self, builder: SceneBuilder) -> SceneBuilder:
        params = self.parameter_values
        size = params.get("size", 1.0)
        duration = params.get("duration", 4.0)
        rotate = params.get("rotate", True)
        axis = params.get("rotation_axis", "y")
        fps = builder.timeline.fps

        cube = ObjectFactory.create_cube(
            object_id="cube_1",
            size=size,
        )

        theme = params.get("theme", "dark_cinematic_education")
        materials = EDUCATIONAL_MATERIAL_SETS.get(theme, {})
        if "primary" in materials:
            cube.material = MaterialFactory.create_from_preset(materials["primary"], "cube_mat")

        builder.add_object(cube)

        if rotate:
            frames = int(duration * fps)
            tracks = AnimationBuilder("cube_1").rotate(0, frames, 0.0, 360.0, axis).build_tracks()
            builder.add_animation_tracks(tracks)

        return builder


class CylinderTemplate(Template3D):
    """Cylinder template."""
    template_id = "cylinder"
    name = "Cylinder"
    description = "3D cylinder with configurable radius and height"
    category = "geometry"
    parameters = [
        TemplateParameter("radius", TemplateParameterType.FLOAT, "Cylinder radius", 0.5, min_value=0.05, max_value=5.0),
        TemplateParameter("height", TemplateParameterType.FLOAT, "Cylinder height", 2.0, min_value=0.1, max_value=10.0),
        TemplateParameter("segments", TemplateParameterType.INTEGER, "Number of segments", 32, min_value=8, max_value=128),
        TemplateParameter("capped", TemplateParameterType.BOOLEAN, "Cap ends", True),
        TemplateParameter("duration", TemplateParameterType.FLOAT, "Animation duration (seconds)", 3.0, min_value=0.5, max_value=30.0),
        TemplateParameter("theme", TemplateParameterType.STRING, "Visual theme", "dark_cinematic_education"),
    ]

    def build_scene(self, builder: SceneBuilder) -> SceneBuilder:
        params = self.parameter_values
        radius = params.get("radius", 0.5)
        height = params.get("height", 2.0)
        segments = params.get("segments", 32)
        duration = params.get("duration", 3.0)
        fps = builder.timeline.fps

        cylinder = ObjectFactory.create_primitive(
            GeometryType.CYLINDER,
            object_id="cylinder_1",
            radius=radius,
            height=height,
            segments=segments,
        )

        theme = params.get("theme", "dark_cinematic_education")
        materials = EDUCATIONAL_MATERIAL_SETS.get(theme, {})
        if "primary" in materials:
            cylinder.material = MaterialFactory.create_from_preset(materials["primary"], "cylinder_mat")

        builder.add_object(cylinder)

        frames = int(duration * fps)
        tracks = AnimationBuilder("cylinder_1").fade_in(0, frames).scale_in(0, frames, 0.0, 1.0, EasingFunction.EASE_OUT_BACK).build_tracks()
        builder.add_animation_tracks(tracks)

        return builder


class TorusTemplate(Template3D):
    """Torus template."""
    template_id = "torus"
    name = "Torus"
    description = "3D torus with configurable major and minor radius"
    category = "geometry"
    parameters = [
        TemplateParameter("major_radius", TemplateParameterType.FLOAT, "Major radius", 1.0, min_value=0.1, max_value=5.0),
        TemplateParameter("minor_radius", TemplateParameterType.FLOAT, "Minor radius", 0.3, min_value=0.05, max_value=2.0),
        TemplateParameter("major_segments", TemplateParameterType.INTEGER, "Major segments", 32, min_value=8, max_value=128),
        TemplateParameter("minor_segments", TemplateParameterType.INTEGER, "Minor segments", 16, min_value=4, max_value=64),
        TemplateParameter("duration", TemplateParameterType.FLOAT, "Animation duration (seconds)", 4.0, min_value=0.5, max_value=30.0),
        TemplateParameter("theme", TemplateParameterType.STRING, "Visual theme", "dark_cinematic_education"),
    ]

    def build_scene(self, builder: SceneBuilder) -> SceneBuilder:
        params = self.parameter_values
        major = params.get("major_radius", 1.0)
        minor = params.get("minor_radius", 0.3)
        duration = params.get("duration", 4.0)
        fps = builder.timeline.fps

        torus = ObjectFactory.create_torus(
            object_id="torus_1",
            major_radius=major,
            minor_radius=minor,
        )

        theme = params.get("theme", "dark_cinematic_education")
        materials = EDUCATIONAL_MATERIAL_SETS.get(theme, {})
        if "primary" in materials:
            torus.material = MaterialFactory.create_from_preset(materials["primary"], "torus_mat")

        builder.add_object(torus)

        frames = int(duration * fps)
        tracks = AnimationBuilder("torus_1").rotate(0, frames, 0.0, 360.0, "y").build_tracks()
        builder.add_animation_tracks(tracks)

        return builder


# Register all geometry templates
register_template(CircleTemplate)
register_template(SphereTemplate)
register_template(CubeTemplate)
register_template(CylinderTemplate)
register_template(TorusTemplate)


__all__ = [
    "CircleTemplate",
    "SphereTemplate",
    "CubeTemplate",
    "CylinderTemplate",
    "TorusTemplate",
]