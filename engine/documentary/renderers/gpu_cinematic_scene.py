"""Procedural GPU and server environments for the documentary Blender adapter."""

import argparse
import math
import sys

import bpy
from mathutils import Vector

parser = argparse.ArgumentParser()
for name in ("width", "height", "fps"):
    parser.add_argument(f"--{name}", type=int, required=True)
parser.add_argument("--seconds", type=float, required=True)
parser.add_argument("--out", required=True)
parser.add_argument("--setup", choices=("board", "layers", "aisle"), required=True)
parser.add_argument("--still-frame", type=int)
parser.add_argument("--still-path")
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.eevee.taa_render_samples = 12 if args.width <= 1280 else 32
scene.render.resolution_x = args.width
scene.render.resolution_y = args.height
scene.render.resolution_percentage = 75 if args.width <= 1280 else 100
scene.render.fps = args.fps
scene.frame_end = round(args.seconds * args.fps)
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.filepath = args.out[:-4] + "_frames/"
scene.world.use_nodes = True
scene.world.node_tree.nodes.get("Background").inputs["Color"].default_value = (.003,.008,.018,1)
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.view_settings.exposure = {"board": .45, "layers": .55, "aisle": .25}[args.setup]


def material(name, rgb, metal=0, rough=.4, emission=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*rgb, 1)
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Roughness"].default_value = rough
    shader.inputs["Emission Color"].default_value = (*rgb, 1)
    shader.inputs["Emission Strength"].default_value = emission
    return mat


def box(name, dims, xyz, mat, radius=.035, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1)
    obj = bpy.context.object
    obj.name = name
    obj.parent = parent
    obj.location = xyz
    obj.scale = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    if radius:
        bevel = obj.modifiers.new("Machined edges", "BEVEL")
        bevel.width = min(radius, min(dims) * .23)
        bevel.segments = 2
        obj.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
    return obj


def batch(name, blocks, mat, parent=None):
    """Bake repeated details into one object with closed rectangular faces."""
    vertices, faces = [], []
    corners = ((-1,-1,-1), (1,-1,-1), (1,1,-1), (-1,1,-1),
               (-1,-1,1), (1,-1,1), (1,1,1), (-1,1,1))
    sides = ((3,2,1,0), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7))
    for xyz, dims in blocks:
        start = len(vertices)
        vertices.extend(tuple(x + d * k / 2 for x, d, k in zip(xyz, dims, corner)) for corner in corners)
        faces.extend(tuple(start + i for i in face) for face in sides)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    obj.parent = parent
    mesh.materials.append(mat)
    return obj


def light(name, position, look, power, color, size, length=None):
    data = bpy.data.lights.new(name, "AREA")
    data.energy, data.color, data.size = power, color, size
    if length:
        data.shape = "RECTANGLE"
        data.size_y = length
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = position
    obj.rotation_euler = (Vector(look) - obj.location).to_track_quat("-Z", "Y").to_euler()


def key(part):
    return 1 + round(part * (scene.frame_end - 1))


def camera(poses, lens):
    data = bpy.data.cameras.new("Documentary lens")
    data.lens = lens
    obj = bpy.data.objects.new("Camera", data)
    scene.collection.objects.link(obj)
    scene.camera = obj
    obj.rotation_mode = "QUATERNION"
    for part, position, look in poses:
        obj.location = position
        obj.rotation_quaternion = (Vector(look) - obj.location).to_track_quat("-Z", "Y")
        obj.keyframe_insert("location", frame=key(part))
        obj.keyframe_insert("rotation_quaternion", frame=key(part))
    return obj


def caption(rig, title, detail):
    width = .63 * rig.data.sensor_width / rig.data.lens
    top = args.setup == "board"
    baseline = .165 if top else -.151
    for content, y, size, mat, start in [
        (title, baseline, .048, ivory, .07),
        (detail, baseline - .041, .023, warm, 0),
    ]:
        curve = bpy.data.curves.new(content, "FONT")
        curve.body, curve.size = content, size * width
        obj = bpy.data.objects.new(content, curve)
        scene.collection.objects.link(obj)
        obj.parent = rig
        obj.location = (-.42 * width, y * width, -.63)
        curve.materials.append(mat)
        if not start:
            continue
        obj.location.y -= .035 * width
        obj.scale = (0, 0, 0)
        obj.keyframe_insert("scale", frame=key(start))
        obj.keyframe_insert("location", frame=key(start))
        obj.scale = (1, 1, 1)
        obj.location.y = y * width
        obj.keyframe_insert("scale", frame=key(start + .10))
        obj.keyframe_insert("location", frame=key(start + .10))
    rule = batch("Title accent rule", [((.052 * width, 0, 0), (.104 * width, .003 * width, .001))], warm, rig)
    rule.location = (-.42 * width, (baseline + .071) * width, -.63)
    rule.scale.x = 0
    rule.keyframe_insert("scale", frame=key(.04))
    rule.scale.x = 1
    rule.keyframe_insert("scale", frame=key(.17))


graphite = material("Anodized graphite", (.025,.037,.049), .65, .3)
silver = material("Machined aluminum", (.32,.40,.49), .83, .28)
copper = material("Copper foil", (.46,.19,.055), .78, .26)
solder = material("Solder mask", (.012,.105,.092), .27, .38)
ceramic = material("Ceramic packages", (.025,.028,.034), .12, .32)
silicon = material("Patterned silicon", (.075,.19,.26), .7, .24)
cyan = material("Signal cyan", (.055,.68,.82), .15, .36, 3)
warm = material("Signal amber", (1,.48,.12), .18, .38, 1.3)
ivory = material("Title white", (.76,.85,.92), 0, .5, 1.1)

if args.setup in {"board", "layers"}:
    box("Multilayer printed circuit board", (8.4, 5.4,.16), (0,0,-.20), solder, .12)
    box("Copper ground plane", (8.35,5.35,.033),(0,0,-.24),copper)
    block_rows = []
    traces = []
    for side in (-1, 1):
        for i in range(45):
            y = (i - 22) * .058
            reach = 1.25 + .65 * (.5 + .5 * math.sin(i * 1.55))
            traces.extend([
                ((side * (1.22 + reach / 2),y,-.114),(reach,.015,.008)),
                ((side * (1.22 + reach),y,-.108),(.04,.034,.013)),
            ])
        for i in range(32):
            x = (i - 15.5) * .19
            block_rows.append(((x, side*(2.18 + .09 * (i%3)),-.058),(.09,.19,.10)))
        for y in (-1.31, 0, 1.31):
            box("Memory package", (.77,.9,.21), (side * 2.25,y,.01), ceramic)
            for i in range(12):
                for dy in (-.49,.49):
                    traces.append(((side*2.25+(i-5.5)*.056,y+dy,-.096),(.031,.13,.018)))
    batch("Copper fanout and vias", traces, copper)
    batch("Board capacitors and resistors", block_rows, silver)
    batch("Edge connector", [((i*.086,-2.57,-.103),(.058,.22,.026)) for i in range(-43,44)], copper)

    substrate = box("GPU carrier substrate",(3.1,2.75,.24),(0,0,.04),graphite,.08)
    interposer = box("Interconnect layer",(2.8,2.43,.13),(0,0,.24),silver)
    die = box("Silicon die",(2.37,2.03,.14),(0,0,.38),silicon)
    batch("Substrate pads", [((i*.15,side*1.27,.117),(.09,.09,.04))
                             for i in range(-8,9) for side in (-1,1)], copper, substrate)
    tiles = [
        (((x-5.5)*.175,(y-4.5)*.177,.075),(.135,.133,.028))
        for x in range(12) for y in range(10)
    ]
    batch("Compute regions", tiles, silicon, die)
    batch("Die interconnect", [((0,(i-5)*.177,.078),(2.17,.019,.03)) for i in range(11)], copper, die)
    batch("Highlighted regions", [tiles[i] for i in range(0,len(tiles),11)], cyan, die)
    if args.setup == "board":
        box("Ribbed studio plinth",(12,8,.18),(0,0,-.47),graphite,.08)
        batch("Workbench grooves", [((0,i*.095,-.375),(12,.014,.022)) for i in range(-42,43)], ceramic)
        rig = camera([(0,(7,-9,5.9),(0,0,.22)), (1,(3.7,-7.6,4.9),(0,0,.3))], 42)
        light("Soft blue key",(0,-4,6),(0,0,0),1550,(.62,.82,1),5)
        light("Cyan rim",(1,5,3),(0,0,0),1550,(.18,.64,1),3,6)
        light("Copper edge",(-5,0,2),(0,0,0),750,(1,.53,.27),2,5)
        caption(rig,"INSIDE THE GPU","ILLUSTRATIVE HARDWARE RECONSTRUCTION")
    else:
        box("Warm stage", (200,200,.1),(0,0,-.55),material("Umber stage",(.083,.039,.018),.12,.44))
        batch("Stage inlays", [((0,i*.6,-.495),(25,.016,.005)) for i in range(-20,21)], copper)
        for obj, lift in ((substrate,.37),(interposer,1.18),(die,2.35)):
            obj.keyframe_insert("location", frame=1)
            obj.keyframe_insert("location", frame=key(.13))
            obj.location.z += lift
            obj.keyframe_insert("location", frame=key(.72))
        rig = camera([(0,(6.15,-8.35,4.9),(0,0,.6)), (1,(5.3,-8.7,5.05),(0,0,1.23))], 45)
        light("Amber softbox",(-3,-5,6),(0,0,1),1950,(1,.60,.29),5,4)
        light("White edge",(3,4,6),(0,0,1),2300,(1,.86,.65),3)
        light("Cool separation",(5,-1,3),(0,0,1),720,(.32,.74,1),4)
        caption(rig,"PACKAGE / INTERCONNECT / DIE","EXPLODED SCHEMATIC  •  NOT TO SCALE")
    shader = cyan.node_tree.nodes.get("Principled BSDF").inputs["Emission Strength"]
    for part, level in ((0,.3),(.30,.5),(.57,3.5),(.72,1.3),(1,2.7)):
        shader.default_value = level
        shader.keyframe_insert("default_value", frame=key(part))
else:
    floor = material("Aisle floor",(.045,.061,.082),.32,.24)
    box("Aisle floor",(13,32,.24),(0,0,-.12),floor)
    box("Far wall",(13,.3,5),(0,12,2.4),graphite)
    rack_units, perforations, leds = [], [], []
    for side in (-1,1):
        x = side * 2.85
        for i in range(8):
            y = -9 + i*2.57
            box("Rack enclosure",(1.65,2.12,4.08),(x,y,2.05),graphite)
            for row in range(15):
                z = .28 + row*.24
                front = x - side*.845
                rack_units.append(((front,y,z),(.10,1.95,.196)))
                leds.append(((front-side*.065,y-.81,z),(.026,.032,.026)))
                for col in range(17):
                    perforations.append(((front-side*.065,y+(col-8)*.072,z),(.026,.043,.052)))
    batch("Rack-mounted server units",rack_units,silver)
    batch("Vent apertures",perforations,ceramic)
    batch("Server status indicators",leds,cyan)
    batch("Overhead luminaires", [((0,-9+i*3.0,4.5),(1.4,.12,.035)) for i in range(8)],ivory)
    for i in range(6):
        light("Ceiling practical",(0,-8+i*3.6,4.43),(0,-8+i*3.6,0),290,(.62,.76,1),1.6,2.1)
    light("Exit backlight",(0,10,3.9),(0,2,1.8),1300,(1,.34,.12),2.2)
    rig = camera([(0,(.22,-9.8,1.28),(0,5,1.7)),(1,(-.35,-3.9,1.65),(0,7,1.9))], 32)
    caption(rig,"FROM CHIP TO SYSTEM","ILLUSTRATIVE SERVER AISLE")

scene.frame_set(1)
if args.still_frame is not None:
    scene.frame_set(min(scene.frame_end, max(scene.frame_start, args.still_frame)))
    scene.render.filepath = args.still_path
    bpy.ops.render.render(write_still=True)
else:
    bpy.ops.render.render(animation=True)
