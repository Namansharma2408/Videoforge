"""
VideoForge 3D Math Templates

Mathematical visualization templates for calculus, vectors, and surfaces.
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


class FunctionSurfaceTemplate(Template3D):
    """3D function surface z = f(x, y) visualization."""
    template_id = "function_surface"
    name = "Function Surface"
    description = "3D surface plot of a mathematical function z = f(x, y)"
    category = "calculus"
    parameters = [
        TemplateParameter("function", TemplateParameterType.STRING, "Function expression (x, y)", "sin(x) * cos(y)"),
        TemplateParameter("x_min", TemplateParameterType.FLOAT, "X minimum", -3.0, min_value=-10.0, max_value=0.0),
        TemplateParameter("x_max", TemplateParameterType.FLOAT, "X maximum", 3.0, min_value=0.0, max_value=10.0),
        TemplateParameter("y_min", TemplateParameterType.FLOAT, "Y minimum", -3.0, min_value=-10.0, max_value=0.0),
        TemplateParameter("y_max", TemplateParameterType.FLOAT, "Y maximum", 3.0, min_value=0.0, max_value=10.0),
        TemplateParameter("resolution", TemplateParameterType.INTEGER, "Grid resolution", 50, min_value=10, max_value=200),
        TemplateParameter("duration", TemplateParameterType.FLOAT, "Animation duration (seconds)", 5.0, min_value=1.0, max_value=30.0),
        TemplateParameter("animate_build", TemplateParameterType.BOOLEAN, "Animate surface build", True),
        TemplateParameter("show_axes", TemplateParameterType.BOOLEAN, "Show coordinate axes", True),
        TemplateParameter("show_contours", TemplateParameterType.BOOLEAN, "Show contour lines", False),
        TemplateParameter("theme", TemplateParameterType.STRING, "Visual theme", "clean_scientific_laboratory"),
    ]

    def build_scene(self, builder: SceneBuilder) -> SceneBuilder:
        params = self.parameter_values
        func = params.get("function", "sin(x) * cos(y)")
        x_min = params.get("x_min", -3.0)
        x_max = params.get("x_max", 3.0)
        y_min = params.get("y_min", -3.0)
        y_max = params.get("y_max", 3.0)
        resolution = params.get("resolution", 50)
        duration = params.get("duration", 5.0)
        animate = params.get("animate_build", True)
        show_axes = params.get("show_axes", True)
        fps = builder.timeline.fps

        # Create surface using Geometry Nodes concept
        # For now, create as a grid-based mesh
        surface = ObjectFactory.create_primitive(
            GeometryType.GEOMETRY_NODES,
            object_id="surface_1",
            node_group_name="GN_FunctionSurface",
            node_group_inputs={
                "Function": func,
                "X Range": [x_min, x_max],
                "Y Range": [y_min, y_max],
                "Resolution": resolution,
            }
        )

        theme = params.get("theme", "clean_scientific_laboratory")
        materials = EDUCATIONAL_MATERIAL_SETS.get(theme, {})
        if "primary" in materials:
            surface.material = MaterialFactory.create_from_preset(materials["primary"], "surface_mat")

        builder.add_object(surface)

        # Coordinate axes
        if show_axes:
            axes = ObjectFactory.create_axis(object_id="axes_1", length=max(x_max, y_max) + 1)
            axes.material = MaterialFactory.create_wireframe()
            builder.add_object(axes)

        # Animation
        if animate:
            frames = int(duration * fps)
            tracks = AnimationBuilder("surface_1").draw(0, frames).build_tracks()
            builder.add_animation_tracks(tracks)

        return builder


class VectorFieldTemplate(Template3D):
    """3D vector field visualization."""
    template_id = "vector_field"
    name = "Vector Field"
    description = "3D vector field visualization with arrows"
    category = "calculus"
    parameters = [
        TemplateParameter("x_function", TemplateParameterType.STRING, "X component", "y"),
        TemplateParameter("y_function", TemplateParameterType.STRING, "Y component", "-x"),
        TemplateParameter("z_function", TemplateParameterType.STRING, "Z component", "0"),
        TemplateParameter("grid_size", TemplateParameterType.INTEGER, "Grid size per dimension", 5, min_value=2, max_value=20),
        TemplateParameter("spacing", TemplateParameterType.FLOAT, "Vector spacing", 1.0, min_value=0.2, max_value=3.0),
        TemplateParameter("scale", TemplateParameterType.FLOAT, "Vector scale", 0.5, min_value=0.1, max_value=2.0),
        TemplateParameter("duration", TemplateParameterType.FLOAT, "Animation duration (seconds)", 4.0, min_value=1.0, max_value=30.0),
        TemplateParameter("animate_flow", TemplateParameterType.BOOLEAN, "Animate vector flow", False),
        TemplateParameter("theme", TemplateParameterType.STRING, "Visual theme", "clean_scientific_laboratory"),
    ]

    def build_scene(self, builder: SceneBuilder) -> SceneBuilder:
        params = self.parameter_values
        grid_size = params.get("grid_size", 5)
        spacing = params.get("spacing", 1.0)
        scale = params.get("scale", 0.5)
        duration = params.get("duration", 4.0)
        fps = builder.timeline.fps

        # Create vector field using Geometry Nodes
        field = ObjectFactory.create_primitive(
            GeometryType.GEOMETRY_NODES,
            object_id="vector_field_1",
            node_group_name="GN_VectorField",
            node_group_inputs={
                "Grid Size": grid_size,
                "Spacing": spacing,
                "Vector Function": f"{params.get('x_function', 'y')}, {params.get('y_function', '-x')}, {params.get('z_function', '0')}",
                "Scale": scale,
            }
        )

        theme = params.get("theme", "clean_scientific_laboratory")
        materials = EDUCATIONAL_MATERIAL_SETS.get(theme, {})
        if "accent" in materials:
            field.material = MaterialFactory.create_from_preset(materials["accent"], "vector_mat")

        builder.add_object(field)

        frames = int(duration * fps)
        tracks = AnimationBuilder("vector_field_1").fade_in(0, frames).build_tracks()
        builder.add_animation_tracks(tracks)

        return builder


class ParametricCurveTemplate(Template3D):
    """3D parametric curve visualization."""
    template_id = "parametric_curve"
    name = "Parametric Curve"
    description = "3D parametric curve x(t), y(t), z(t)"
    category = "calculus"
    parameters = [
        TemplateParameter("x_function", TemplateParameterType.STRING, "X(t)", "cos(t)"),
        TemplateParameter("y_function", TemplateParameterType.STRING, "Y(t)", "sin(t)"),
        TemplateParameter("z_function", TemplateParameterType.STRING, "Z(t)", "0.2*t"),
        TemplateParameter("t_min", TemplateParameterType.FLOAT, "T minimum", 0.0, min_value=-20.0, max_value=0.0),
        TemplateParameter("t_max", TemplateParameterType.FLOAT, "T maximum", 12.56, min_value=0.0, max_value=50.0),
        TemplateParameter("resolution", TemplateParameterType.INTEGER, "Curve resolution", 200, min_value=20, max_value=1000),
        TemplateParameter("thickness", TemplateParameterType.FLOAT, "Curve thickness", 0.05, min_value=0.01, max_value=0.5),
        TemplateParameter("duration", TemplateParameterType.FLOAT, "Animation duration (seconds)", 5.0, min_value=1.0, max_value=30.0),
        TemplateParameter("animate_draw", TemplateParameterType.BOOLEAN, "Animate curve drawing", True),
        TemplateParameter("show_tangent", TemplateParameterType.BOOLEAN, "Show tangent vector", False),
        TemplateParameter("theme", TemplateParameterType.STRING, "Visual theme", "dark_cinematic_education"),
    ]

    def build_scene(self, builder: SceneBuilder) -> SceneBuilder:
        params = self.parameter_values
        t_min = params.get("t_min", 0.0)
        t_max = params.get("t_max", 12.56)
        resolution = params.get("resolution", 200)
        thickness = params.get("thickness", 0.05)
        duration = params.get("duration", 5.0)
        animate = params.get("animate_draw", True)
        fps = builder.timeline.fps

        curve = ObjectFactory.create_primitive(
            GeometryType.GEOMETRY_NODES,
            object_id="curve_1",
            node_group_name="GN_ParametricCurve",
            node_group_inputs={
                "X Function": params.get("x_function", "cos(t)"),
                "Y Function": params.get("y_function", "sin(t)"),
                "Z Function": params.get("z_function", "0.2*t"),
                "T Min": t_min,
                "T Max": t_max,
                "Resolution": resolution,
                "Thickness": thickness,
            }
        )

        theme = params.get("theme", "dark_cinematic_education")
        materials = EDUCATIONAL_MATERIAL_SETS.get(theme, {})
        if "primary" in materials:
            curve.material = MaterialFactory.create_from_preset(materials["primary"], "curve_mat")

        builder.add_object(curve)

        if animate:
            frames = int(duration * fps)
            tracks = AnimationBuilder("curve_1").draw(0, frames).build_tracks()
            builder.add_animation_tracks(tracks)

        return builder


class ParametricSurfaceTemplate(Template3D):
    """3D parametric surface visualization."""
    template_id = "parametric_surface"
    name = "Parametric Surface"
    description = "3D parametric surface x(u,v), y(u,v), z(u,v)"
    category = "calculus"
    parameters = [
        TemplateParameter("x_function", TemplateParameterType.STRING, "X(u,v)", "cos(u) * sin(v)"),
        TemplateParameter("y_function", TemplateParameterType.STRING, "Y(u,v)", "sin(u) * sin(v)"),
        TemplateParameter("z_function", TemplateParameterType.STRING, "Z(u,v)", "cos(v)"),
        TemplateParameter("u_min", TemplateParameterType.FLOAT, "U minimum", 0.0),
        TemplateParameter("u_max", TemplateParameterType.FLOAT, "U maximum", 6.28),
        TemplateParameter("v_min", TemplateParameterType.FLOAT, "V minimum", 0.0),
        TemplateParameter("v_max", TemplateParameterType.FLOAT, "V maximum", 3.14),
        TemplateParameter("u_resolution", TemplateParameterType.INTEGER, "U resolution", 32, min_value=4, max_value=128),
        TemplateParameter("v_resolution", TemplateParameterType.INTEGER, "V resolution", 16, min_value=4, max_value=64),
        TemplateParameter("duration", TemplateParameterType.FLOAT, "Animation duration (seconds)", 5.0, min_value=1.0, max_value=30.0),
        TemplateParameter("theme", TemplateParameterType.STRING, "Visual theme", "clean_scientific_laboratory"),
    ]

    def build_scene(self, builder: SceneBuilder) -> SceneBuilder:
        params = self.parameter_values
        fps = builder.timeline.fps

        surface = ObjectFactory.create_primitive(
            GeometryType.GEOMETRY_NODES,
            object_id="param_surface_1",
            node_group_name="GN_ParametricSurface",
            node_group_inputs={
                "X Function": params.get("x_function", "cos(u) * sin(v)"),
                "Y Function": params.get("y_function", "sin(u) * sin(v)"),
                "Z Function": params.get("z_function", "cos(v)"),
                "U Min": params.get("u_min", 0.0),
                "U Max": params.get("u_max", 6.28),
                "V Min": params.get("v_min", 0.0),
                "V Max": params.get("v_max", 3.14),
                "U Resolution": params.get("u_resolution", 32),
                "V Resolution": params.get("v_resolution", 16),
            }
        )

        theme = params.get("theme", "clean_scientific_laboratory")
        materials = EDUCATIONAL_MATERIAL_SETS.get(theme, {})
        if "primary" in materials:
            surface.material = MaterialFactory.create_from_preset(materials["primary"], "surface_mat")

        builder.add_object(surface)

        frames = int(params.get("duration", 5.0) * fps)
        tracks = AnimationBuilder("param_surface_1").fade_in(0, frames).scale_in(0, frames, 0.0, 1.0).build_tracks()
        builder.add_animation_tracks(tracks)

        return builder


# Register math templates
register_template(FunctionSurfaceTemplate)
register_template(VectorFieldTemplate)
register_template(ParametricCurveTemplate)
register_template(ParametricSurfaceTemplate)


__all__ = [
    "FunctionSurfaceTemplate",
    "VectorFieldTemplate",
    "ParametricCurveTemplate",
    "ParametricSurfaceTemplate",
]