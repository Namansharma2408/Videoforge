"""
VideoForge 3D Physics Templates

Physics simulation templates for mechanics, kinematics, and dynamics.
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


class ProjectileMotionTemplate(Template3D):
    """Projectile motion with trajectory, velocity, and acceleration visualization."""
    template_id = "projectile_motion"
    name = "Projectile Motion"
    description = "Projectile motion with trajectory, velocity/acceleration vectors, and motion graphs"
    category = "physics"
    parameters = [
        TemplateParameter("initial_velocity", TemplateParameterType.FLOAT, "Initial velocity magnitude", 10.0, min_value=1.0, max_value=50.0),
        TemplateParameter("launch_angle", TemplateParameterType.FLOAT, "Launch angle (degrees)", 45.0, min_value=0.0, max_value=90.0),
        TemplateParameter("gravity", TemplateParameterType.FLOAT, "Gravity (m/s²)", 9.81, min_value=1.0, max_value=20.0),
        TemplateParameter("initial_height", TemplateParameterType.FLOAT, "Initial height", 0.0, min_value=0.0, max_value=20.0),
        TemplateParameter("mass", TemplateParameterType.FLOAT, "Mass (kg)", 1.0, min_value=0.1, max_value=10.0),
        TemplateParameter("duration", TemplateParameterType.FLOAT, "Simulation duration (seconds)", 5.0, min_value=1.0, max_value=30.0),
        TemplateParameter("time_step", TemplateParameterType.FLOAT, "Time step", 0.05, min_value=0.01, max_value=0.5),
        TemplateParameter("show_trajectory", TemplateParameterType.BOOLEAN, "Show trajectory path", True),
        TemplateParameter("show_velocity", TemplateParameterType.BOOLEAN, "Show velocity vector", True),
        TemplateParameter("show_acceleration", TemplateParameterType.BOOLEAN, "Show acceleration vector", True),
        TemplateParameter("show_graphs", TemplateParameterType.BOOLEAN, "Show motion graphs", False),
        TemplateParameter("theme", TemplateParameterType.STRING, "Visual theme", "clean_scientific_laboratory"),
    ]

    def build_scene(self, builder: SceneBuilder) -> SceneBuilder:
        params = self.parameter_values
        v0 = params.get("initial_velocity", 10.0)
        angle = params.get("launch_angle", 45.0)
        g = params.get("gravity", 9.81)
        h0 = params.get("initial_height", 0.0)
        mass = params.get("mass", 1.0)
        duration = params.get("duration", 5.0)
        dt = params.get("time_step", 0.05)
        show_traj = params.get("show_trajectory", True)
        show_vel = params.get("show_velocity", True)
        show_acc = params.get("show_acceleration", True)
        fps = builder.timeline.fps

        import math
        angle_rad = math.radians(angle)
        v0x = v0 * math.cos(angle_rad)
        v0y = v0 * math.sin(angle_rad)

        # Calculate flight time
        # y = h0 + v0y*t - 0.5*g*t^2 = 0
        disc = v0y**2 + 2*g*h0
        if disc > 0:
            t_flight = (v0y + math.sqrt(disc)) / g
        else:
            t_flight = 2 * v0y / g if v0y > 0 else 0

        sim_duration = min(duration, t_flight)
        num_steps = int(sim_duration / dt)

        # Create projectile
        projectile = ObjectFactory.create_sphere(
            object_id="projectile_1",
            radius=0.15,
        )

        theme = params.get("theme", "clean_scientific_laboratory")
        materials = EDUCATIONAL_MATERIAL_SETS.get(theme, {})
        if "primary" in materials:
            projectile.material = MaterialFactory.create_from_preset(materials["primary"], "projectile_mat")

        builder.add_object(projectile)

        # Ground plane
        ground = ObjectFactory.create_plane(
            object_id="ground_1",
            width=max(v0 * sim_duration * 1.5, 10),
            height=5,
        )
        ground.transform.position = Vector3(0, 0, -0.05)
        ground.material = MaterialFactory.create_from_preset(MaterialPreset.MATTE_GRAY, "ground_mat")
        builder.add_object(ground)

        # Launch point marker
        launch_point = ObjectFactory.create_cylinder(
            object_id="launch_point_1",
            radius=0.1,
            height=0.05,
        )
        launch_point.transform.position = Vector3(0, 0, h0 + 0.05)
        launch_point.material = MaterialFactory.create_from_preset(MaterialPreset.EMISSION_GREEN, "launch_mat")
        builder.add_object(launch_point)

        # Trajectory path (using Geometry Nodes)
        if show_traj:
            trajectory = ObjectFactory.create_primitive(
                GeometryType.GEOMETRY_NODES,
                object_id="trajectory_1",
                node_group_name="GN_Trajectory",
                node_group_inputs={
                    "Initial Position": [0, 0, h0],
                    "Initial Velocity": [v0x, v0y, 0],
                    "Acceleration": [0, -g, 0],
                    "Time Steps": min(num_steps, 200),
                    "Time Step": dt,
                }
            )
            trajectory.material = MaterialFactory.create_wireframe((0, 1, 1), 0.02)
            builder.add_object(trajectory)

        # Velocity vector
        if show_vel:
            vel_vector = ObjectFactory.create_primitive(
                GeometryType.GEOMETRY_NODES,
                object_id="velocity_vector_1",
                node_group_name="GN_Vector",
                node_group_inputs={
                    "Origin": [0, 0, h0],
                    "Direction": [v0x, v0y, 0],
                    "Length": 1.0,
                    "Shaft Radius": 0.03,
                    "Head Radius": 0.1,
                    "Head Length": 0.2,
                }
            )
            vel_vector.material = MaterialFactory.create_from_preset(MaterialPreset.EMISSION_BLUE, "vel_mat")
            builder.add_object(vel_vector)

        # Acceleration vector (gravity)
        if show_acc:
            acc_vector = ObjectFactory.create_primitive(
                GeometryType.GEOMETRY_NODES,
                object_id="acceleration_vector_1",
                node_group_name="GN_Vector",
                node_group_inputs={
                    "Origin": [0, 0, h0],
                    "Direction": [0, -1, 0],
                    "Length": 0.5,
                    "Shaft Radius": 0.03,
                    "Head Radius": 0.1,
                    "Head Length": 0.2,
                }
            )
            acc_vector.material = MaterialFactory.create_from_preset(MaterialPreset.EMISSION_RED, "acc_mat")
            builder.add_object(acc_vector)

        # Animation - move projectile along trajectory
        frames = int(sim_duration * fps)
        # Create position keyframes for projectile
        track = AnimationBuilder("projectile_1")
        end_x = v0x * sim_duration
        end_y = h0 + v0y * sim_duration - 0.5 * g * sim_duration**2
        track.translate(
            0, max(frames, 1),
            Vector3(0, h0, 0),
            Vector3(end_x, max(end_y, 0.0), 0),
            EasingFunction.LINEAR,
        )
        builder.add_animation_tracks(track.build_tracks())

        return builder


class PendulumTemplate(Template3D):
    """Simple pendulum simulation."""
    template_id = "pendulum"
    name = "Pendulum"
    description = "Simple pendulum with period visualization"
    category = "physics"
    parameters = [
        TemplateParameter("length", TemplateParameterType.FLOAT, "Pendulum length", 2.0, min_value=0.5, max_value=10.0),
        TemplateParameter("initial_angle", TemplateParameterType.FLOAT, "Initial angle (degrees)", 30.0, min_value=1.0, max_value=90.0),
        TemplateParameter("gravity", TemplateParameterType.FLOAT, "Gravity (m/s²)", 9.81, min_value=1.0, max_value=20.0),
        TemplateParameter("mass", TemplateParameterType.FLOAT, "Bob mass", 1.0, min_value=0.1, max_value=10.0),
        TemplateParameter("damping", TemplateParameterType.FLOAT, "Damping coefficient", 0.0, min_value=0.0, max_value=1.0),
        TemplateParameter("duration", TemplateParameterType.FLOAT, "Simulation duration (seconds)", 10.0, min_value=2.0, max_value=60.0),
        TemplateParameter("show_period", TemplateParameterType.BOOLEAN, "Show period marker", True),
        TemplateParameter("theme", TemplateParameterType.STRING, "Visual theme", "clean_scientific_laboratory"),
    ]

    def build_scene(self, builder: SceneBuilder) -> SceneBuilder:
        params = self.parameter_values
        length = params.get("length", 2.0)
        angle = params.get("initial_angle", 30.0)
        g = params.get("gravity", 9.81)
        duration = params.get("duration", 10.0)
        fps = builder.timeline.fps

        import math
        # Period T = 2*pi*sqrt(L/g)
        period = 2 * math.pi * math.sqrt(length / g)

        # Pivot point
        pivot = ObjectFactory.create_sphere(
            object_id="pivot_1",
            radius=0.05,
        )
        pivot.transform.position = Vector3(0, 0, 0)
        pivot.material = MaterialFactory.create_from_preset(MaterialPreset.CHROME, "pivot_mat")
        builder.add_object(pivot)

        # Rod
        rod = ObjectFactory.create_cylinder(
            object_id="rod_1",
            radius=0.02,
            height=length,
        )
        rod.transform.position = Vector3(0, 0, -length / 2)
        rod.transform.rotation = Quaternion.from_euler(Vector3(90, 0, 0))
        rod.material = MaterialFactory.create_from_preset(MaterialPreset.MATTE_GRAY, "rod_mat")
        builder.add_object(rod)

        # Bob
        bob = ObjectFactory.create_sphere(
            object_id="bob_1",
            radius=0.2,
        )
        angle_rad = math.radians(angle)
        bob.transform.position = Vector3(
            length * math.sin(angle_rad),
            0,
            -length * math.cos(angle_rad)
        )
        bob.material = MaterialFactory.create_from_preset(MaterialPreset.GOLD, "bob_mat")
        builder.add_object(bob)

        # Parent bob to rod
        builder.graph.set_parent("bob_1", "rod_1")

        # Animation - oscillate
        frames = int(duration * fps)
        track = AnimationBuilder("rod_1")
        # Oscillate rotation around x-axis
        track.rotate(0, frames, 0, angle, "x", EasingFunction.EASE_IN_OUT_SINE)
        track.rotate(frames, frames, angle, -angle, "x", EasingFunction.EASE_IN_OUT_SINE)
        # This is simplified - real implementation would use proper pendulum physics
        builder.add_animation_tracks(track.build_tracks())

        return builder


class SpringTemplate(Template3D):
    """Mass-spring system simulation."""
    template_id = "spring"
    name = "Mass-Spring System"
    description = "Vertical mass-spring oscillator with energy visualization"
    category = "physics"
    parameters = [
        TemplateParameter("spring_constant", TemplateParameterType.FLOAT, "Spring constant k", 10.0, min_value=1.0, max_value=100.0),
        TemplateParameter("mass", TemplateParameterType.FLOAT, "Mass", 1.0, min_value=0.1, max_value=10.0),
        TemplateParameter("initial_displacement", TemplateParameterType.FLOAT, "Initial displacement", 1.0, min_value=0.1, max_value=5.0),
        TemplateParameter("damping", TemplateParameterType.FLOAT, "Damping coefficient", 0.0, min_value=0.0, max_value=5.0),
        TemplateParameter("gravity", TemplateParameterType.FLOAT, "Gravity", 9.81, min_value=0.0, max_value=20.0),
        TemplateParameter("duration", TemplateParameterType.FLOAT, "Simulation duration", 10.0, min_value=2.0, max_value=60.0),
        TemplateParameter("show_energy", TemplateParameterType.BOOLEAN, "Show energy graphs", False),
        TemplateParameter("theme", TemplateParameterType.STRING, "Visual theme", "clean_scientific_laboratory"),
    ]

    def build_scene(self, builder: SceneBuilder) -> SceneBuilder:
        params = self.parameter_values
        k = params.get("spring_constant", 10.0)
        m = params.get("mass", 1.0)
        x0 = params.get("initial_displacement", 1.0)
        damping = params.get("damping", 0.0)
        g = params.get("gravity", 9.81)
        duration = params.get("duration", 10.0)
        fps = builder.timeline.fps

        import math
        omega = math.sqrt(k / m)
        period = 2 * math.pi / omega

        # Ceiling anchor
        anchor = ObjectFactory.create_cube(
            object_id="anchor_1",
            size=0.5,
        )
        anchor.transform.position = Vector3(0, 0, 3)
        anchor.material = MaterialFactory.create_from_preset(MaterialPreset.MATTE_GRAY, "anchor_mat")
        builder.add_object(anchor)

        # Spring (visualized as helix/cylinder)
        spring = ObjectFactory.create_cylinder(
            object_id="spring_1",
            radius=0.15,
            height=2.0,
        )
        spring.transform.position = Vector3(0, 0, 2)
        spring.material = MaterialFactory.create_from_preset(MaterialPreset.STEEL, "spring_mat")
        builder.add_object(spring)

        # Mass
        mass_obj = ObjectFactory.create_sphere(
            object_id="mass_1",
            radius=0.3,
        )
        mass_obj.transform.position = Vector3(0, 0, 1)  # At equilibrium + displacement
        mass_obj.material = MaterialFactory.create_from_preset(MaterialPreset.GOLD, "mass_mat")
        builder.add_object(mass_obj)

        # Animation - oscillate
        frames = int(duration * fps)
        track = AnimationBuilder("mass_1")
        track.translate(0, frames, Vector3(0, 0, 1), Vector3(0, 0, 1 - x0), EasingFunction.EASE_IN_OUT_SINE)
        track.translate(frames, frames, Vector3(0, 0, 1 - x0), Vector3(0, 0, 1), EasingFunction.EASE_IN_OUT_SINE)
        builder.add_animation_tracks(track.build_tracks())

        return builder


class InclinedPlaneTemplate(Template3D):
    """Block on inclined plane with forces."""
    template_id = "inclined_plane"
    name = "Inclined Plane"
    description = "Block on inclined plane showing gravity, normal, and friction forces"
    category = "physics"
    parameters = [
        TemplateParameter("angle", TemplateParameterType.FLOAT, "Incline angle (degrees)", 30.0, min_value=0.0, max_value=80.0),
        TemplateParameter("mass", TemplateParameterType.FLOAT, "Block mass", 1.0, min_value=0.1, max_value=10.0),
        TemplateParameter("friction_coefficient", TemplateParameterType.FLOAT, "Friction coefficient", 0.2, min_value=0.0, max_value=1.0),
        TemplateParameter("gravity", TemplateParameterType.FLOAT, "Gravity", 9.81, min_value=1.0, max_value=20.0),
        TemplateParameter("show_forces", TemplateParameterType.BOOLEAN, "Show force vectors", True),
        TemplateParameter("animate_slide", TemplateParameterType.BOOLEAN, "Animate sliding", True),
        TemplateParameter("duration", TemplateParameterType.FLOAT, "Animation duration", 5.0, min_value=1.0, max_value=30.0),
        TemplateParameter("theme", TemplateParameterType.STRING, "Visual theme", "clean_scientific_laboratory"),
    ]

    def build_scene(self, builder: SceneBuilder) -> SceneBuilder:
        params = self.parameter_values
        angle = params.get("angle", 30.0)
        mass = params.get("mass", 1.0)
        mu = params.get("friction_coefficient", 0.2)
        g = params.get("gravity", 9.81)
        show_forces = params.get("show_forces", True)
        animate = params.get("animate_slide", True)
        duration = params.get("duration", 5.0)
        fps = builder.timeline.fps

        import math
        angle_rad = math.radians(angle)

        # Forces
        Fg = mass * g
        Fn = Fg * math.cos(angle_rad)
        F_parallel = Fg * math.sin(angle_rad)
        F_friction = mu * Fn
        F_net = F_parallel - F_friction
        a = F_net / mass if mass > 0 else 0

        # Inclined plane
        plane = ObjectFactory.create_cube(
            object_id="plane_1",
            size=1.0,
        )
        plane.transform.scale = Vector3(5, 2, 0.2)
        plane.transform.rotation = Quaternion.from_euler(Vector3(angle, 0, 0))
        plane.transform.position = Vector3(0, 0, -0.1)
        plane.material = MaterialFactory.create_from_preset(MaterialPreset.MATTE_GRAY, "plane_mat")
        builder.add_object(plane)

        # Block
        block = ObjectFactory.create_cube(
            object_id="block_1",
            size=1.0,
        )
        block.transform.scale = Vector3(0.8, 0.8, 0.8)
        block.transform.rotation = Quaternion.from_euler(Vector3(angle, 0, 0))
        # Position at top of plane
        plane_length = 4.0
        block.transform.position = Vector3(
            (plane_length / 2) * math.cos(angle_rad),
            0,
            (plane_length / 2) * math.sin(angle_rad) + 0.5
        )
        block.material = MaterialFactory.create_from_preset(MaterialPreset.BLUE, "block_mat")
        builder.add_object(block)

        # Force vectors
        if show_forces:
            # Gravity
            Fg_vec = ObjectFactory.create_primitive(
                GeometryType.GEOMETRY_NODES,
                object_id="Fg_vector_1",
                node_group_name="GN_Vector",
                node_group_inputs={
                    "Origin": [0, 0, 0],
                    "Direction": [0, -1, 0],
                    "Length": min(Fg / 10, 2),
                    "Shaft Radius": 0.05,
                    "Head Radius": 0.15,
                    "Head Length": 0.3,
                }
            )
            Fg_vec.material = MaterialFactory.create_from_preset(MaterialPreset.EMISSION_RED, "Fg_mat")
            builder.add_object(Fg_vec)

            # Normal force
            Fn_vec = ObjectFactory.create_primitive(
                GeometryType.GEOMETRY_NODES,
                object_id="Fn_vector_1",
                node_group_name="GN_Vector",
                node_group_inputs={
                    "Origin": [0, 0, 0],
                    "Direction": [math.sin(angle_rad), 0, math.cos(angle_rad)],
                    "Length": min(Fn / 10, 2),
                    "Shaft Radius": 0.05,
                    "Head Radius": 0.15,
                    "Head Length": 0.3,
                }
            )
            Fn_vec.material = MaterialFactory.create_from_preset(MaterialPreset.EMISSION_BLUE, "Fn_mat")
            builder.add_object(Fn_vec)

            # Friction
            if F_friction > 0:
                Ff_vec = ObjectFactory.create_primitive(
                    GeometryType.GEOMETRY_NODES,
                    object_id="Ff_vector_1",
                    node_group_name="GN_Vector",
                    node_group_inputs={
                        "Origin": [0, 0, 0],
                        "Direction": [-math.cos(angle_rad), 0, math.sin(angle_rad)],
                        "Length": min(F_friction / 10, 2),
                        "Shaft Radius": 0.05,
                        "Head Radius": 0.15,
                        "Head Length": 0.3,
                    }
                )
                Ff_vec.material = MaterialFactory.create_from_preset(MaterialPreset.NEON_ORANGE, "Ff_mat")
                builder.add_object(Ff_vec)

        # Animation
        if animate:
            frames = int(duration * fps)
            # Slide down plane
            distance = 0.5 * a * duration**2
            track = AnimationBuilder("block_1")
            track.translate(0, frames,
                          Vector3(0, 0, 0),
                          Vector3(-distance * math.cos(angle_rad), 0, -distance * math.sin(angle_rad)),
                          EasingFunction.EASE_IN)
            builder.add_animation_tracks(track.build_tracks())

        return builder


# Register physics templates
register_template(ProjectileMotionTemplate)
register_template(PendulumTemplate)
register_template(SpringTemplate)
register_template(InclinedPlaneTemplate)


__all__ = [
    "ProjectileMotionTemplate",
    "PendulumTemplate",
    "SpringTemplate",
    "InclinedPlaneTemplate",
]