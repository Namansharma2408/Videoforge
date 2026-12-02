"""Create the owned, procedural Blender template library.

Run inside Blender with:
  blender -b --disable-autoexec --python engine/production/template_builder.py -- --out assets/blender_templates
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


TEMPLATES = (
    ("blender.hero_reveal", "hero_reveal.blend", "VF_HeroReveal", "hero"),
    ("blender.product_showcase", "product_showcase.blend", "VF_ProductShowcase", "product"),
    ("blender.token_stream", "token_stream.blend", "VF_TokenStream", "tokens"),
    ("blender.neural_network", "neural_network.blend", "VF_NeuralNetwork", "network"),
    ("blender.data_flow", "data_flow.blend", "VF_DataFlow", "flow"),
    ("blender.server_environment", "server_environment.blend", "VF_ServerEnvironment", "servers"),
    ("blender.robot_mechanics", "robot_mechanics.blend", "VF_RobotMechanics", "robot"),
    ("blender.holographic_ui", "holographic_ui.blend", "VF_HolographicUI", "ui"),
    ("blender.particle_environment", "particle_environment.blend", "VF_ParticleEnvironment", "particles"),
    ("blender.technology_transition", "technology_transition.blend", "VF_TechnologyTransition", "transition"),
)


def _argument(name: str, default: str) -> str:
    values = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    for index, value in enumerate(values):
        if value == name and index + 1 < len(values):
            return values[index + 1]
    return default


def _clean_scene(bpy) -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for collection in list(bpy.data.collections):
        bpy.data.collections.remove(collection)


def _material(bpy, name, color, metallic=0.0, roughness=0.35, emission=0.0):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    node = material.node_tree.nodes.get("Principled BSDF")
    node.inputs["Base Color"].default_value = (*color, 1)
    node.inputs["Metallic"].default_value = metallic
    node.inputs["Roughness"].default_value = roughness
    if emission:
        node.inputs["Emission Color"].default_value = (*color, 1)
        node.inputs["Emission Strength"].default_value = emission
    return material


def _move_to_collection(obj, collection) -> None:
    for current in list(obj.users_collection):
        current.objects.unlink(obj)
    collection.objects.link(obj)


def _cube(bpy, collection, name, location, scale, material):
    bpy.ops.mesh.primitive_cube_add(location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bevel = obj.modifiers.new("VF_SoftEdges", "BEVEL")
    bevel.width = 0.08
    bevel.segments = 3
    obj.data.materials.append(material)
    _move_to_collection(obj, collection)
    return obj


def _sphere(bpy, collection, name, location, radius, material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, location=location, radius=radius)
    obj = bpy.context.object
    obj.name = name
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    obj.data.materials.append(material)
    _move_to_collection(obj, collection)
    return obj


def _torus(bpy, collection, name, location, major, minor, material, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major, minor_radius=minor, major_segments=64, minor_segments=12,
        location=location, rotation=rotation,
    )
    obj = bpy.context.object
    obj.name = name
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    obj.data.materials.append(material)
    _move_to_collection(obj, collection)
    return obj


def _text(bpy, collection, body, location, size, material):
    curve = bpy.data.curves.new(f"VF_Text_{body}", "FONT")
    curve.body = body
    curve.align_x = "CENTER"
    curve.size = size
    curve.extrude = 0.01
    obj = bpy.data.objects.new(f"VF_Text_{body}", curve)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (1.5708, 0, 0)
    obj.data.materials.append(material)
    _move_to_collection(obj, collection)
    return obj


def _camera_and_lights(bpy, collection):
    scene = bpy.context.scene
    bpy.ops.object.camera_add(location=(0, -14, 1.5))
    camera = bpy.context.object
    camera.name = "VF_Camera_Hero50mm"
    camera.data.lens = 50
    camera.rotation_euler = (1.49, 0, 0)
    scene.camera = camera
    _move_to_collection(camera, collection)

    for name, location, energy, color in (
        ("VF_KeyLight", (4, -5, 6), 1100, (0.75, 0.83, 1.0)),
        ("VF_RimLight", (-4, 1, 4), 1400, (1.0, 0.015, 0.04)),
        ("VF_FillLight", (0, -4, -3), 500, (0.3, 0.4, 0.65)),
    ):
        bpy.ops.object.light_add(type="AREA", location=location)
        light = bpy.context.object
        light.name = name
        light.data.energy = energy
        light.data.color = color
        light.data.shape = "DISK"
        light.data.size = 4
        _move_to_collection(light, collection)

    world = bpy.data.worlds.new("VF_CinematicBlackRedWorld")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.002, 0.003, 0.006, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.15
    scene.world = world


def _add_content(bpy, collection, kind, steel, red, white, black):
    primary = None
    if kind == "hero":
        primary = _sphere(bpy, collection, "VF_NeuralCore", (0, 0, 0), 1.8, black)
        for index, rotation in enumerate(((0.4, 0.0, 0.2), (1.1, 0.3, 0.0), (0.0, 1.0, 0.4))):
            _torus(bpy, collection, f"VF_MechanicalRing_{index}", (0, 0, 0), 2.2 + index * 0.3, 0.035, red if index != 1 else steel, rotation)
        _text(bpy, collection, "HERO REVEAL", (0, -1.0, 3.5), 0.55, white)
    elif kind == "product":
        primary = _cube(bpy, collection, "VF_Product", (0, 0, 0), (1.8, 0.6, 1.2), steel)
        _torus(bpy, collection, "VF_ProductOrbit", (0, 0, 0), 2.4, 0.035, red, (0.6, 0.1, 0.3))
    elif kind == "tokens":
        primary = _cube(bpy, collection, "VF_Token_THE", (-2.2, 0, 0), (0.8, 0.18, 0.4), steel)
        for index, label in enumerate(("THE", "CAT", "SLEEPS")):
            tile = primary if index == 0 else _cube(bpy, collection, f"VF_Token_{label}", (-2.2 + index * 2.2, 0, 0), (0.8, 0.18, 0.4), steel)
            _text(bpy, collection, label, (tile.location.x, -0.25, 0), 0.28, white)
            _sphere(bpy, collection, f"VF_TokenParticle_{index}", (tile.location.x, 0.1, -1.5), 0.16, red)
    elif kind == "network":
        primary = _sphere(bpy, collection, "VF_NetworkNode_0", (0, 0, 0), 0.33, red)
        points = [(-2, 0, 1.5), (-1, 0, -1.4), (1.2, 0, 1.4), (2.1, 0, -0.8), (0, 0, -2.2)]
        for index, point in enumerate(points, 1):
            node = _sphere(bpy, collection, f"VF_NetworkNode_{index}", point, 0.24, red if index % 2 else steel)
            _torus(bpy, collection, f"VF_NetworkHalo_{index}", point, 0.38, 0.015, white, (1.57, 0, 0))
    elif kind == "flow":
        primary = _cube(bpy, collection, "VF_DataSource", (-3.5, 0, 0), (0.6, 0.4, 1.2), steel)
        for index in range(7):
            _sphere(bpy, collection, f"VF_Packet_{index}", (-2.5 + index * 0.75, 0, 0), 0.16, red)
        _cube(bpy, collection, "VF_DataDestination", (3.5, 0, 0), (0.6, 0.4, 1.2), steel)
    elif kind == "servers":
        primary = _cube(bpy, collection, "VF_ServerRack_0", (-2.0, 0, 0), (0.8, 0.7, 2.6), steel)
        for index in range(1, 4):
            _cube(bpy, collection, f"VF_ServerRack_{index}", (-2.0 + index * 1.35, 0, 0), (0.55, 0.55, 2.2), steel)
        for index in range(10):
            _sphere(bpy, collection, f"VF_StatusLED_{index}", (-2.5 + (index % 5) * 1.25, -0.6, 1.7 - (index // 5) * 1.0), 0.07, red)
    elif kind == "robot":
        primary = _sphere(bpy, collection, "VF_RobotHead", (0, 0, 1.6), 0.9, steel)
        _cube(bpy, collection, "VF_RobotBody", (0, 0, -0.2), (1.5, 0.8, 1.2), black)
        for side in (-1, 1):
            _cube(bpy, collection, f"VF_RobotArm_{side}", (side * 1.45, 0, 0), (0.35, 0.35, 1.7), steel)
    elif kind == "ui":
        primary = _cube(bpy, collection, "VF_InterfacePanel_0", (0, 0, 0), (3.4, 0.08, 2.1), black)
        for index in range(3):
            _cube(bpy, collection, f"VF_InterfacePanel_{index + 1}", (-2.2 + index * 2.2, 0.2, -1.6), (0.8, 0.06, 0.55), steel)
            _torus(bpy, collection, f"VF_InterfaceMarker_{index}", (-2.2 + index * 2.2, -0.1, -1.6), 0.24, 0.02, red, (1.57, 0, 0))
    elif kind == "particles":
        primary = _sphere(bpy, collection, "VF_ParticleCore", (0, 0, 0), 0.65, steel)
        for index in range(32):
            angle = index * 0.55
            _sphere(bpy, collection, f"VF_Particle_{index}", (2.7 * __import__('math').cos(angle), 0, 2.1 * __import__('math').sin(angle)), 0.07, red if index % 4 == 0 else white)
    else:
        primary = _torus(bpy, collection, "VF_TransitionRing", (0, 0, 0), 2.6, 0.12, red, (0.2, 0.6, 0))
        _torus(bpy, collection, "VF_TransitionRingInner", (0, 0, 0), 1.8, 0.05, steel, (1.0, 0.1, 0.3))
    return primary


def build_all(output_dir: Path) -> None:
    import bpy

    output_dir.mkdir(parents=True, exist_ok=True)
    for template_id, filename, collection_name, kind in TEMPLATES:
        _clean_scene(bpy)
        scene = bpy.context.scene
        scene.render.engine = "BLENDER_EEVEE"
        scene.render.resolution_x = 720
        scene.render.resolution_y = 1280
        scene.render.resolution_percentage = 50
        scene.render.fps = 30
        scene.frame_start = 1
        scene.frame_end = 180
        scene.render.image_settings.file_format = "PNG"
        scene.view_settings.view_transform = "AgX"

        collection = bpy.data.collections.new(collection_name)
        scene.collection.children.link(collection)
        collection["vf_template_id"] = template_id
        collection["vf_template_version"] = "1.0.0"
        collection["vf_style_profile"] = "cinematic_black_red_v1"
        collection["vf_parameter_interface"] = json.dumps({"source": "assets/blender_templates/catalog.json"})

        black = _material(bpy, "VF_Obsidian", (0.027, 0.031, 0.043), 0.75, 0.22)
        steel = _material(bpy, "VF_Gunmetal", (0.204, 0.227, 0.263), 0.8, 0.28)
        red = _material(bpy, "VF_EmissiveCrimson", (0.757, 0.071, 0.184), 0.3, 0.25, 4.0)
        white = _material(bpy, "VF_SoftWhite", (0.957, 0.945, 0.941), 0.1, 0.3, 0.2)
        primary = _add_content(bpy, collection, kind, steel, red, white, black)
        _camera_and_lights(bpy, collection)

        if primary:
            primary.rotation_euler.z = 0
            primary.keyframe_insert(data_path="rotation_euler", frame=1)
            primary.rotation_euler.z = 6.283
            primary.keyframe_insert(data_path="rotation_euler", frame=180)

        bpy.ops.wm.save_as_mainfile(filepath=str(output_dir / filename))
        print(f"BUILT {template_id} -> {filename}", flush=True)


if __name__ == "__main__":
    build_all(Path(_argument("--out", "assets/blender_templates")))

