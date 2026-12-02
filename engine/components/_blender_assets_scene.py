"""Self-contained Blender scene for VideoForge's procedural hardware library."""
import argparse
import json
import math
import sys

import bpy
from mathutils import Vector

p = argparse.ArgumentParser()
p.add_argument("--template", required=True)
p.add_argument("--params", required=True)
p.add_argument("--frames", required=True)
p.add_argument("--width", type=int, required=True)
p.add_argument("--height", type=int, required=True)
p.add_argument("--fps", type=int, required=True)
p.add_argument("--seconds", type=float, required=True)
p.add_argument("--still-frame", type=int)
p.add_argument("--still-path")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
cfg = json.load(open(a.params, encoding="utf-8"))

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.eevee.taa_render_samples = 8 if a.width <= 960 else 16
scene.render.resolution_x, scene.render.resolution_y = a.width, a.height
scene.render.resolution_percentage = 100
scene.render.fps = a.fps
scene.frame_end = max(1, round(a.seconds * a.fps))
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.filepath = a.frames.rstrip("/") + "/"
scene.world.use_nodes = True
theme_name = cfg.get("lighting_theme", "cool_amber")
scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = {
    "cool_amber": (.003, .009, .02, 1), "neutral": (.012, .016, .022, 1),
    "black_red": (.0015, .002, .006, 1),
}.get(theme_name, (.003, .009, .02, 1))
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.view_settings.exposure = float(cfg.get("exposure", 0.0))

def mat(name, color, metal=0, rough=.35, glow=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    s = m.node_tree.nodes.get("Principled BSDF")
    s.inputs["Base Color"].default_value = (*color, 1)
    s.inputs["Metallic"].default_value = metal
    s.inputs["Roughness"].default_value = rough
    s.inputs["Emission Color"].default_value = (*color, 1)
    s.inputs["Emission Strength"].default_value = glow
    return m

graphite = mat("Graphite ceramic", (.022, .036, .051), .48, .3)
aluminum = mat("Satin aluminum", (.28, .39, .49), .8, .27)
black = mat("Deep glass", (.006, .014, .025), .25, .13)
cyan = mat("Signal cyan", (.035, .48, .72), .18, .28, .8)
mint = mat("Optical mint", (.06, .8, .57), .1, .25, 2.2)
amber = mat("Status amber", (1, .31, .055), .05, .32, 1.4)
white = mat("Label ivory", (.78, .87, .93), 0, .55, .65)
dark = mat("Studio floor", (.008, .015, .026), .1, .48)
fiber_colors = [mat("Fiber %02d" % i, color, .1, .28, 1.1 if i in (0, 3) else .18) for i, color in enumerate(
    ((.95,.28,.12),(.15,.48,.95),(.95,.77,.12),(.21,.8,.46),(.8,.26,.7),(.12,.75,.82),(.92,.91,.78),(.5,.65,.98),(.95,.48,.14),(.54,.9,.31),(.93,.35,.5),(.48,.42,.96)))]

def bevel(o, amount=.035, segments=3):
    if amount:
        mod = o.modifiers.new("Soft machined edge", "BEVEL")
        mod.width, mod.segments = amount, segments
        o.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
    return o

def cube(name, dims, loc, material, radius=.03):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.name = name
    o.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(material)
    return bevel(o, min(radius, min(dims) * .22) if radius else 0)

def sphere(name, loc, scale, material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, location=loc)
    o = bpy.context.object
    o.name, o.scale = name, scale
    o.data.materials.append(material)
    bpy.ops.object.shade_smooth()
    return o

def cylinder(name, loc, radius, depth, material, rotation=(0, 0, 0), vertices=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=loc, rotation=rotation)
    o = bpy.context.object
    o.name = name
    o.data.materials.append(material)
    return bevel(o, min(radius * .12, depth * .16))

def rod(name, start, end, radius, material, vertices=16):
    s, e = Vector(start), Vector(end)
    mid = (s + e) * .5
    d = e - s
    o = cylinder(name, mid, radius, d.length, material, vertices=vertices)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = d.to_track_quat("Z", "Y")
    return o

def area(name, loc, target, energy, color, size):
    data = bpy.data.lights.new(name, "AREA")
    data.energy, data.color, data.shape, data.size = energy, color, "DISK", size
    o = bpy.data.objects.new(name, data)
    scene.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - o.location).to_track_quat("-Z", "Y").to_euler()

def label(text):
    # Camera-attached type remains legible and inside the safe-area in all shots.
    curve = bpy.data.curves.new("Reconstruction notice", "FONT")
    curve.body, curve.size, curve.space_character = text, .22, 1.08
    curve.extrude = .0005
    obj = bpy.data.objects.new("Reconstruction notice", curve)
    scene.collection.objects.link(obj)
    obj.data.materials.append(white)
    obj.parent = camera
    obj.location = (-3.7, -1.94, -8)
    obj.rotation_euler = (0, 0, 0)

# Product-table lighting; every object below is procedural and unbranded.
cube("Infinite dark ground", (200, 200, .1), (0, 0, -.8), dark, 0)
lighting = {
    "cool_amber": ((1000,(.58,.78,1)), (900,(1,.43,.2)), (1250,(.2,.72,1))),
    "neutral": ((1050,(.88,.92,1)), (720,(.68,.78,.92)), (850,(.78,.86,1))),
    "black_red": ((900,(.95,.34,.28)), (680,(.55,.035,.025)), (1100,(.94,.08,.045))),
}[theme_name]
area("Key", (1, -4, 7), (0, 0, 0), lighting[0][0], lighting[0][1], 5)
area("Edge", (-4, 2, 3), (0, 0, 0), lighting[1][0], lighting[1][1], 3)
area("Rim", (4, 4, 4), (0, 0, 0), lighting[2][0], lighting[2][1], 3)
camera_data = bpy.data.cameras.new("Documentary hero camera")
camera = bpy.data.objects.new("Camera", camera_data)
scene.collection.objects.link(camera)
scene.camera = camera
camera_data.type = "ORTHO"
camera_data.ortho_scale = 8.4 if a.template != "operator_console" else 8.0

if a.template == "fiber_link":
    length, count = cfg["cable_length"], cfg["fiber_count"]
    jacket_length = length*.60
    cylinder("Armored jacket, stripped back for cutaway", (-length*.25, 0, 0), .72, jacket_length, graphite, (0, math.pi/2, 0), 64)
    cylinder("Copper shield collar", (length*.075, 0, 0), .61, .16, aluminum, (0, math.pi/2, 0), 64)
    cylinder("Cross-section dark ferrule", (length*.125, 0, 0), .53, .045, black, (0, math.pi/2, 0), 64)
    cylinder("Optical core backing", (length*.155, 0, 0), .45, .035, graphite, (0, math.pi/2, 0), 64)
    radius = .31 if count > 8 else .28
    for i in range(count):
        theta = 2 * math.pi * i / count
        y, z = radius * math.cos(theta), radius * math.sin(theta)
        cylinder("Fiber buffer %02d" % i, (length*.18, y, z), .085, .032, fiber_colors[i], (0, math.pi/2, 0), 20)
        cylinder("Luminous glass core %02d" % i, (length*.202, y, z), .033, .034, mint if i == 0 else fiber_colors[i], (0, math.pi/2, 0), 16)
        rod("Jacket-side fiber run %02d" % i, (-length*.48, y, z), (length*.16, y, z), .055, fiber_colors[i])
    for x in (-length*.44, -length*.34, -length*.24):
        cylinder("Armor band", (x, 0, 0), .735, .04, aluminum, (0, math.pi/2, 0), 64)
    label(cfg["visible_label"])

elif a.template == "phone_device":
    b = cfg["bezel"]
    body = cube("Unbranded handset frame", (2.35, 4.6, .27), (0, 0, .15), aluminum, .23)
    cube("Graphite rear shell", (2.30, 4.55, .19), (0, 0, .23), graphite, .21)
    cube("Front glass", (2.20-2*b, 4.48-2*b, .055), (0, 0, .34), black, .17)
    # Abstract interface blocks have no logos or legible claims.
    cube("Screen header", (1.45, .19, .012), (0, 1.49, .377), cyan, .035)
    for row in range(3):
        cube("Interface panel", (1.56, .62, .014), (0, .75-row*.83, .378), graphite if row != 1 else cyan, .07)
        for col in range(3):
            sphere("Interface indicator", (-.48+col*.48, .87-row*.83, .394), (.075,.075,.018), amber if col == 2 else mint)
    cylinder("Front camera", (.77, 1.9, .39), .075, .026, aluminum, vertices=24)
    for i in range(3):
        cylinder("Rear camera lens", (.70, 1.60-i*.24, .34), .10, .03, black, vertices=24)
        cylinder("Camera glass", (.70, 1.60-i*.24, .36), .048, .018, cyan, vertices=24)
    for y in (-1.2, -.65, -.1):
        cube("Side control", ( .05, .29, .08), (1.18, y, .2), aluminum, .02)
    scene.camera.data.lens = 55
    label(cfg["visible_label"])

elif a.template == "laptop_workstation":
    rows, tilt = cfg["key_rows"], math.radians(cfg["screen_tilt"])
    cube("Notebook lower chassis", (5.1, 3.2, .20), (0, 0, 0), aluminum, .13)
    cube("Keyboard deck", (4.82, 2.91, .075), (0, 0, .13), graphite, .10)
    for row in range(rows):
        count = 13 if row < rows-1 else 10
        span = 4.20 if count == 13 else 3.12
        for col in range(count):
            x = (col-(count-1)/2) * span/count
            y = .83-row*(1.38/max(rows-1, 1))
            cube("Keycap %d-%d" % (row,col), (span/count*.79, .19, .055), (x,y,.20), aluminum if (row+col)%11 == 0 else black, .025)
    cube("Trackpad", (1.46, .77, .025), (0, -1.05, .19), aluminum, .08)
    hinge_y = 1.43
    hinge = cube("Display hinge", (4.6, .13, .13), (0, hinge_y, .19), graphite, .05)
    # Display panel built in a local frame; tilt acts around the hinge.
    pivot = bpy.data.objects.new("Screen tilt pivot", None)
    scene.collection.objects.link(pivot)
    pivot.location = (0, hinge_y, .2)
    pivot.rotation_euler.x = tilt-math.pi/2
    for name, dims, loc, material, radius in [
        ("Display rear shell", (4.72, .14, 2.78), (0,0,1.39), graphite,.12),
        ("Display glass", (4.48, .045, 2.54), (0,-.09,1.39), black,.08),
        ("Schematic display header", (3.75, .015, .12), (0,-.12,2.25), cyan,.02),
    ]:
        o = cube(name,dims,(0,0,0),material,radius)
        o.parent = pivot
        o.location = loc
    for i in range(4):
        o = cube("Abstract screen panel", (1.60,.018,.53), (-1.13+(i%2)*2.18,-.12,1.63-(i//2)*.78), cyan if i==0 else graphite,.055)
        o.parent = pivot
    label(cfg["visible_label"])

elif a.template == "operator_console":
    width, n = cfg["console_width"], cfg["monitor_count"]
    cube("Control-room desk", (width, 1.3, .20), (0, 0, .95), graphite, .12)
    rod("Desk pedestal", (0,0,.15),(0,0,.85),.11,aluminum)
    cube("Operator chair seat", (1.05,.82,.13), (0,.16,1.20), graphite,.10)
    cylinder("Chair pedestal", (0,.18,.56), .085, 1.12, aluminum)
    for angle in (0, 2.09, 4.18):
        rod("Chair base spoke", (0,.18,.12), (.52*math.cos(angle),.18+.52*math.sin(angle),.12),.045,graphite)
    head = sphere("Anonymous operator head", (0,-.16,2.62), (.28,.30,.36), graphite)
    # A low-profile visor gives the otherwise neutral silhouette a readable gaze direction.
    visor = cube("Unmarked visor", (.29,.025,.075), (0,-.447,2.64), black,.025)
    glints = [sphere("Visor glint",(x,-.464,2.648),(.024,.014,.014),cyan) for x in (-.078,.078)]
    sphere("Operator torso", (0,-.15,1.88), (.42,.30,.64), aluminum)
    wrist_parts = []
    for side in (-1,1):
        shoulder=(side*.31,-.1,2.12); elbow=(side*.57,-.33,1.68); hand=(side*.52,-.45,1.15)
        rod("Operator upper arm",shoulder,elbow,.12,graphite)
        sphere("Operator elbow",elbow,(.14,.14,.14),aluminum)
        forearm = rod("Operator forearm",elbow,hand,.095,graphite)
        palm = sphere("Operator hand",hand,(.12,.13,.09),aluminum)
        wrist_parts.append((forearm,palm,side))
        # Three simplified fingers extend toward the keyboard; they keep the hand pose readable at review size.
        for digit in (-1,0,1):
            x = side*.52 + digit*.052
            rod("Typing finger",(x,-.48,1.13),(x,-.21,1.075),.026,aluminum,12)
        hip=(side*.20,.02,1.34); knee=(side*.44,-.70,.78); ankle=(side*.44,-.73,-.58)
        rod("Operator thigh",hip,knee,.145,graphite)
        sphere("Operator knee",knee,(.16,.16,.15),aluminum)
        rod("Operator shin",knee,ankle,.11,graphite)
        sphere("Operator shoe",(side*.44,-.88,-.62),(.14,.27,.08),graphite)
    for i in range(n):
        x=(i-(n-1)/2)*.91
        cube("Monitor housing", (.82,.15,.72), (x,.62,1.88), aluminum,.06)
        cube("Monitor glass", (.73,.04,.62), (x,.525,1.88), black,.035)
        cube("Monitor signal strip", (.48,.015,.045), (x,.495,2.05), cyan,.01)
        for j in range(3):
            cube("Abstract monitor chart", (.045,.013,.12+.06*((i+j)%3)), (x-.18+j*.15,.49,1.73), mint if j==1 else amber,.008)
    for i in range(10):
        x=(i-4.5)*.19
        cube("Console key", (.13,.14,.035), (x,-.2,1.07), amber if i in (2,7) else aluminum,.025)
    cylinder("Task light stem", (-width*.37,.1,1.8), .035, 1.2, aluminum)
    sphere("Task light",(-width*.37,.1,2.42),(.24,.16,.08),amber)
    # Work is staged in short, restrained cycles. The operator remains seated and
    # planted while both wrists make small alternating key presses and the head
    # checks adjacent monitors. Explicit keyed poses make the action deterministic.
    end = max(2, scene.frame_end)
    phases = ((0.0, 0.0), (.20, -.13), (.38, .10), (.58, -.11), (.78, .12), (1.0, 0.0))
    for fraction, yaw in phases:
        frame = 1 + round(fraction * (end-1))
        dx = -.075 if yaw < 0 else .075 if yaw > 0 else 0.0
        head.location = (dx,-.16,2.62 + (.015 if yaw else 0))
        visor.location = (dx,-.447,2.64 + (.015 if yaw else 0))
        for obj, x in zip(glints, (-.078,.078)):
            obj.location = (dx+x,-.464,2.648 + (.015 if yaw else 0))
        head.rotation_euler.z = yaw
        visor.rotation_euler.z = yaw
        for obj in glints:
            obj.rotation_euler.z = yaw
        head.keyframe_insert(data_path="location", frame=frame)
        head.keyframe_insert(data_path="rotation_euler", frame=frame)
        visor.keyframe_insert(data_path="location", frame=frame)
        visor.keyframe_insert(data_path="rotation_euler", frame=frame)
        for obj in glints:
            obj.keyframe_insert(data_path="location", frame=frame)
            obj.keyframe_insert(data_path="rotation_euler", frame=frame)
    typing = ((0.0,0.0),(.13,.06),(.24,0.0),(.36,.07),(.48,.005),(.61,.065),(.73,0.0),(.86,.06),(1.0,0.0))
    for index, (forearm, palm, side) in enumerate(wrist_parts):
        for fraction, lift in typing:
            frame = 1 + round(fraction * (end-1))
            alternating = lift * (1 if index == 0 else .72)
            forearm.location.z = alternating
            palm.location.z = 1.15 + alternating + (.018 if lift else 0)
            palm.location.x = side*.52 + (alternating*.25)
            forearm.keyframe_insert(data_path="location", frame=frame)
            palm.keyframe_insert(data_path="location", frame=frame)
    label(cfg["visible_label"])

elif a.template == "server_rack":
    count, flow = cfg["server_count"], cfg["airflow_strength"]
    cube("Rack side frame", (2.65, 1.65, 5.7), (0,0,2.15), graphite,.08)
    cube("Open rack cavity", (2.48, 1.67, 5.48), (0,-.01,2.17), black,.04)
    for side in (-1,1):
        for x in (-1.16,1.16):
            rod("Rack upright",(x,-.94,-.55),(x,-.94,4.82),.055,aluminum)
            for z in range(16):
                cube("Rack rail slot",(.07,.035,.026),(x,-.98,-.35+z*.33),amber if z%5==0 else aluminum,.006)
    for i in range(count):
        z=.05+i*.60
        cube("Server tray", (2.12,1.33,.48), (0,-.26,z), aluminum,.055)
        cube("Tray face", (1.98,.055,.36), (0,-.946,z), graphite,.025)
        for k in range(7):
            x=-.81+k*.27
            cylinder("Vent aperture", (x,-.982,z), .045,.018,black,(math.pi/2,0,0),16)
        for k in range(4):
            sphere("Drive activity LED",(.79+k*.10,-.99,z-.12),(.027,.018,.027),mint if k<2 else amber)
        for side in (-1,1):
            cylinder("Hot-swap fan",(side*.45,-.99,z),.11,.022,black,(math.pi/2,0,0),24)
            sphere("Fan hub",(side*.45,-1.01,z),(.045,.02,.045),cyan)
    # Airflow ribbons are translucent stylized paths, not a CFD result.
    air = mat("Illustrative airflow",(.03,.55,.84),.05,.3,.5)
    air.diffuse_color=(.03,.55,.84,.30)
    for i in range(3):
        z=.65+i*1.35
        rod("Illustrative airflow path",(-2.3,-.2,z),(-1.47,-.2,z),.035*flow,air,12)
        rod("Illustrative airflow path",(1.47,-.2,z),(2.25,-.2,z),.035*flow,amber if i==2 else air,12)
    label(cfg["visible_label"])

# Orthographic hero camera, keyed for a gentle 2.5% push across the shot.
start = Vector((8,-6,4.4)) if a.template == "fiber_link" else Vector((6.5,-9,6.1))
target = Vector((0,0,.12)) if a.template == "fiber_link" else Vector((0,0,.9))
camera_move = cfg.get("camera_move", "model_default")
if camera_move == "locked" or (camera_move == "model_default" and a.template == "operator_console"):
    end_camera_pos = start
elif camera_move == "orbit":
    angle = math.radians(11)
    offset = start-target
    end_camera_pos = target + Vector((offset.x*math.cos(angle)-offset.y*math.sin(angle),
                                     offset.x*math.sin(angle)+offset.y*math.cos(angle), offset.z))
elif camera_move == "push":
    end_camera_pos = start.lerp(target, .035)
else:
    end_camera_pos = start*0.975
for frame, pos in ((1,start),(scene.frame_end,end_camera_pos)):
    camera.location = pos
    camera.rotation_euler = (target-camera.location).to_track_quat("-Z","Y").to_euler()
    camera.keyframe_insert(data_path="location", frame=frame)
    camera.keyframe_insert(data_path="rotation_euler", frame=frame)
scene.camera.data.dof.use_dof = False
scene.render.image_settings.color_mode = "RGB"
if a.still_frame is not None:
    scene.frame_set(min(scene.frame_end, max(scene.frame_start, a.still_frame)))
    scene.render.filepath = a.still_path
    bpy.ops.render.render(write_still=True)
else:
    bpy.ops.render.render(animation=True)
