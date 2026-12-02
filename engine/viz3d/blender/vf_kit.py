"""VideoForge 3D kit: the Blender-side builder for ``viz3d`` render plans.

This module runs *inside* Blender (``blender --background --python``). It
reads a fully resolved plan (layout, colors, timing all decided in plain
Python by ``engine.viz3d``) and turns it into a lit, animated, rendered scene.

The plan is a flat list of *things* (box, sphere, tube, text, icon, image,
wedge, surface, points, ...), each with an optional list of animations. The
kit owns every look decision that should never depend on the prompt:

* rounded, bevelled geometry with hardened normals (no faceted boxes),
* a small set of tuned materials (glossy, soft, matte, metal, glass, neon),
* SVG icons imported as real curves and rendered as glossy tubes,
* images as rounded cards with exact (emissive) colors,
* a reflective floor that fades into the 2D theme background,
* a three-light rig scaled to the subject, bloom, optional depth of field,
* a camera that auto-frames the subject into the safe content region and
  moves slowly for the whole shot.

Only ``bpy``, ``bmesh``, ``mathutils`` and the standard library are used.
"""

from __future__ import annotations

import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

SVG_UNIT = 0.0254 / 96.0  # Blender's SVG importer maps 1 px to this many metres.


# ----------------------------------------------------------------- math utils
def clamp01(t):
    return 0.0 if t < 0.0 else 1.0 if t > 1.0 else t


def ease_out_cubic(t):
    t = clamp01(t)
    return 1.0 - (1.0 - t) ** 3


def ease_in_cubic(t):
    t = clamp01(t)
    return t * t * t


def ease_in_out(t):
    t = clamp01(t)
    return 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def ease_out_back(t, s=1.70158):
    t = clamp01(t)
    t -= 1.0
    return t * t * ((s + 1) * t + s) + 1.0


def hex_to_linear(value, alpha=1.0):
    text = str(value).lstrip("#")
    if len(text) == 3:
        text = "".join(c * 2 for c in text)
    rgb = []
    for i in (0, 2, 4):
        c = int(text[i:i + 2], 16) / 255.0
        rgb.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return [rgb[0], rgb[1], rgb[2], alpha]


def lerp(a, b, t):
    return [x + (y - x) * t for x, y in zip(a, b)]


# ------------------------------------------------------------- keyframe utils
def _fcurves_of(id_data):
    anim = getattr(id_data, "animation_data", None)
    action = anim.action if anim else None
    if action is None:
        return []
    if hasattr(action, "fcurves") and not hasattr(action, "layers"):
        return list(action.fcurves)
    curves = []
    try:
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    curves.extend(bag.fcurves)
    except AttributeError:
        curves = list(getattr(action, "fcurves", []))
    return curves


def bake(owner, id_data, prop, frames, values, index=-1):
    """Write one key per frame onto ``owner.prop`` quickly (LINEAR keys).

    ``owner`` is the struct holding the property (object, socket, key block);
    ``id_data`` is the ID that stores the animation. ``values`` holds one
    scalar or one vector per frame.
    """
    if not frames:
        return
    first = values[0]
    vector = isinstance(first, (list, tuple, Vector))
    size = len(first) if vector else 1
    if vector:
        setattr(owner, prop, first)
    else:
        setattr(owner, prop, first)
    owner.keyframe_insert(prop, frame=frames[0])
    path = owner.path_from_id(prop)
    curves = [fc for fc in _fcurves_of(id_data) if fc.data_path == path]
    curves.sort(key=lambda fc: fc.array_index)
    for fc in curves:
        comp = fc.array_index
        fc.keyframe_points.clear()
        fc.keyframe_points.add(len(frames))
        flat = []
        for f, v in zip(frames, values):
            flat.extend((float(f), float(v[comp] if vector else v)))
        fc.keyframe_points.foreach_set("co", flat)
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
        fc.update()
    del size


# ------------------------------------------------------------------ the kit
class Kit:
    def __init__(self, plan):
        self.plan = plan
        self.style = plan["style"]
        self.scene = bpy.context.scene
        self.fps = plan["fps"]
        self.frames = plan["frames"]
        self.things = {}
        self.fonts = {}
        self.camera = None
        self.target = None
        self.extent = 1.0

    # --------------------------------------------------------------- setup
    def reset(self):
        for obj in list(bpy.data.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        for block in (bpy.data.meshes, bpy.data.materials, bpy.data.lights,
                      bpy.data.cameras, bpy.data.curves):
            for item in list(block):
                if item.users == 0:
                    block.remove(item)

    def setup_render(self):
        sc = self.scene
        p = self.plan
        sc.render.engine = "BLENDER_EEVEE"
        sc.render.resolution_x = p["width"]
        sc.render.resolution_y = p["height"]
        sc.render.resolution_percentage = 100
        sc.render.fps = self.fps
        sc.render.fps_base = 1.0
        sc.frame_start = 1
        sc.frame_end = self.frames
        sc.render.film_transparent = True
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGB"
        sc.render.image_settings.compression = 15
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.look = "None"
        sc.view_settings.exposure = 0.0
        ee = sc.eevee
        ee.taa_render_samples = int(p.get("samples", 32))
        for attr, value in (("use_shadows", True), ("use_raytracing", True),
                            ("use_fast_gi", True), ("shadow_ray_count", 2),
                            ("shadow_step_count", 8)):
            if hasattr(ee, attr):
                try:
                    setattr(ee, attr, value)
                except (TypeError, AttributeError):
                    pass
        if hasattr(ee, "ray_tracing_method"):
            ee.ray_tracing_method = "SCREEN"
        sc.render.use_motion_blur = bool(p.get("motion_blur", False))
        if sc.render.use_motion_blur:
            # A short shutter: smooths pops and moving packets without
            # smearing the slow camera drift or the text.
            sc.render.motion_blur_shutter = 0.35

    def setup_world(self):
        world = bpy.data.worlds.new("VFWorld")
        self.scene.world = world
        tree = world.node_tree
        tree.nodes.clear()
        out = tree.nodes.new("ShaderNodeOutputWorld")
        bg = tree.nodes.new("ShaderNodeBackground")
        amb = self.style.get("ambient_color", "#9fb4ff" if self.style["dark"] else "#ffffff")
        bg.inputs["Color"].default_value = hex_to_linear(amb)
        bg.inputs["Strength"].default_value = float(self.style.get("ambient", 0.35))
        tree.links.new(bg.outputs[0], out.inputs["Surface"])

    def setup_compositor(self, background_png):
        sc = self.scene
        tree = bpy.data.node_groups.new("VFComp", "CompositorNodeTree")
        if hasattr(sc, "compositing_node_group"):
            sc.compositing_node_group = tree
        else:  # Blender 4.x
            sc.use_nodes = True
            tree = sc.node_tree
            tree.nodes.clear()
        nodes, links = tree.nodes, tree.links
        rl = nodes.new("CompositorNodeRLayers")
        last = rl.outputs["Image"]
        if background_png and os.path.exists(background_png):
            img_node = nodes.new("CompositorNodeImage")
            img_node.image = bpy.data.images.load(background_png, check_existing=True)
            over = nodes.new("CompositorNodeAlphaOver")
            ins = [i for i in over.inputs if i.type in {"RGBA", "VECTOR"} or i.name in {"Background", "Foreground", "Image"}]
            bg_in = over.inputs.get("Background") or ins[0]
            fg_in = over.inputs.get("Foreground") or ins[1]
            links.new(img_node.outputs["Image"], bg_in)
            links.new(last, fg_in)
            last = over.outputs[0]
        bloom = float(self.style.get("bloom", 0.0))
        if bloom > 0:
            glare = nodes.new("CompositorNodeGlare")
            settings = {"Type": "Bloom", "Quality": "High", "Threshold": 0.85 if self.style["dark"] else 1.2,
                        "Smoothness": 0.3, "Strength": bloom, "Size": 0.55, "Saturation": 1.0}
            for name, value in settings.items():
                sock = glare.inputs.get(name)
                if sock is None:
                    continue
                try:
                    sock.default_value = value
                except (TypeError, ValueError):
                    pass
            links.new(last, glare.inputs["Image"])
            last = glare.outputs[0]
        if hasattr(sc, "compositing_node_group"):
            out = nodes.new("NodeGroupOutput")
            tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
            links.new(last, out.inputs[0])
        else:
            comp = nodes.new("CompositorNodeComposite")
            links.new(last, comp.inputs["Image"])

    # ----------------------------------------------------------- materials
    def material(self, name, color, kind="glossy", emission=0.0, alpha=1.0, emission_color=None):
        mat = bpy.data.materials.new(name)
        tree = mat.node_tree
        bsdf = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
        base = hex_to_linear(color)
        inp = bsdf.inputs
        inp["Base Color"].default_value = base
        presets = {
            # roughness, metallic, coat, coat_rough, specular
            "glossy": (0.32, 0.0, 0.55, 0.08, 0.5),
            "soft": (0.45, 0.0, 0.25, 0.2, 0.5),
            "matte": (0.75, 0.0, 0.0, 0.3, 0.35),
            "metal": (0.22, 1.0, 0.2, 0.1, 0.5),
            "glass": (0.06, 0.0, 0.0, 0.1, 0.5),
            "frosted": (0.35, 0.0, 0.0, 0.1, 0.5),
            "neon": (0.4, 0.0, 0.0, 0.1, 0.3),
            "text": (0.5, 0.0, 0.0, 0.1, 0.3),
            "floor": (0.32, 0.0, 0.0, 0.1, 0.5),
        }
        rough, metal, coat, coat_rough, spec = presets.get(kind, presets["glossy"])
        inp["Roughness"].default_value = rough
        inp["Metallic"].default_value = metal
        inp["Coat Weight"].default_value = coat
        inp["Coat Roughness"].default_value = coat_rough
        inp["Specular IOR Level"].default_value = spec
        if kind in {"glass", "frosted"}:
            inp["Transmission Weight"].default_value = 1.0 if kind == "glass" else 0.9
            inp["IOR"].default_value = 1.45
            if hasattr(mat, "use_raytrace_refraction"):
                mat.use_raytrace_refraction = True
        em_col = hex_to_linear(emission_color) if emission_color else base
        default_em = {"neon": 4.0, "text": 0.85}.get(kind, 0.0)
        inp["Emission Color"].default_value = em_col
        inp["Emission Strength"].default_value = emission if emission else default_em
        inp["Alpha"].default_value = alpha
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "DITHERED"
        return mat

    def bsdf(self, mat):
        return next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")

    def font(self, key):
        key = key or "bold"
        if key in self.fonts:
            return self.fonts[key]
        path = (self.plan.get("fonts") or {}).get(key)
        font = None
        if path and os.path.exists(path):
            try:
                font = bpy.data.fonts.load(path, check_existing=True)
            except RuntimeError:
                font = None
        self.fonts[key] = font
        return font

    # ---------------------------------------------------------- primitives
    def _link(self, obj):
        self.scene.collection.objects.link(obj)
        return obj

    def _smooth(self, mesh):
        for poly in mesh.polygons:
            poly.use_smooth = True

    def _bevel(self, obj, width, segments=5):
        if width <= 0:
            return
        mod = obj.modifiers.new("vf_bevel", "BEVEL")
        mod.width = width
        mod.segments = segments
        mod.limit_method = "NONE"
        mod.harden_normals = True
        mod.miter_outer = "MITER_ARC"

    def _box_mesh(self, name, w, d, h, anchor="center"):
        z0 = 0.0 if anchor == "bottom" else -h / 2
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co = Vector((v.co.x * w, v.co.y * d, (v.co.z + 0.5) * h + z0))
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        self._smooth(me)
        return me

    def make_box(self, spec):
        w, d, h = spec.get("size", [1, 1, 1])
        anchor = spec.get("anchor", "center")
        radius = min(float(spec.get("radius", 0.08)), 0.49 * min(w, d, h))
        me = self._box_mesh(spec["id"], w, d, h, anchor)
        obj = self._link(bpy.data.objects.new(spec["id"], me))
        if spec.get("growable"):
            # Shape key: the bar collapses to a thin rounded slab at its base.
            obj.shape_key_add(name="Basis")
            key = obj.shape_key_add(name="flat")
            floor_h = max(2.05 * radius, h * 0.02)
            for v in key.data:
                if v.co.z > floor_h:
                    v.co.z = floor_h
            obj.data.shape_keys.use_relative = True
            key.value = 0.0
        self._bevel(obj, radius, int(spec.get("segments", 5)))
        return obj

    def make_cylinder(self, spec):
        r = float(spec.get("radius", 0.5))
        h = float(spec.get("height", 1.0))
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=int(spec.get("verts", 64)),
                              radius1=r, radius2=float(spec.get("radius_top", r)), depth=h)
        z0 = h / 2 if spec.get("anchor", "center") == "bottom" else 0.0
        for v in bm.verts:
            v.co.z += z0
        me = bpy.data.meshes.new(spec["id"])
        bm.to_mesh(me)
        bm.free()
        self._smooth(me)
        obj = self._link(bpy.data.objects.new(spec["id"], me))
        self._bevel(obj, min(float(spec.get("bevel", 0.03)), r * 0.4, h * 0.4), 4)
        return obj

    def make_sphere(self, spec):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=float(spec.get("radius", 0.5)))
        me = bpy.data.meshes.new(spec["id"])
        bm.to_mesh(me)
        bm.free()
        self._smooth(me)
        return self._link(bpy.data.objects.new(spec["id"], me))

    def make_torus(self, spec):
        R = float(spec.get("radius", 0.6))
        r = float(spec.get("thickness", 0.04))
        bm = bmesh.new()
        major, minor = 96, 16
        rings = []
        for i in range(major):
            a = 2 * math.pi * i / major
            ring = []
            for j in range(minor):
                b = 2 * math.pi * j / minor
                x = (R + r * math.cos(b)) * math.cos(a)
                y = (R + r * math.cos(b)) * math.sin(a)
                z = r * math.sin(b)
                ring.append(bm.verts.new((x, y, z)))
            rings.append(ring)
        for i in range(major):
            for j in range(minor):
                a, b = rings[i][j], rings[(i + 1) % major][j]
                c, d = rings[(i + 1) % major][(j + 1) % minor], rings[i][(j + 1) % minor]
                bm.faces.new((a, b, c, d))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(spec["id"])
        bm.to_mesh(me)
        bm.free()
        self._smooth(me)
        return self._link(bpy.data.objects.new(spec["id"], me))

    def make_tube(self, spec):
        pts = [Vector(p) for p in spec["points"]]
        cu = bpy.data.curves.new(spec["id"], "CURVE")
        cu.dimensions = "3D"
        cu.bevel_mode = "ROUND"
        cu.bevel_depth = float(spec.get("radius", 0.03))
        cu.bevel_resolution = 6
        cu.use_fill_caps = True
        cu.bevel_factor_mapping_end = "SPLINE"
        cu.bevel_factor_mapping_start = "SPLINE"
        if spec.get("smooth") and len(pts) > 2:
            sp = cu.splines.new("BEZIER")
            sp.bezier_points.add(len(pts) - 1)
            for bp, p in zip(sp.bezier_points, pts):
                bp.co = p
                bp.handle_left_type = bp.handle_right_type = "AUTO"
        else:
            sp = cu.splines.new("POLY")
            sp.points.add(len(pts) - 1)
            for sp_pt, p in zip(sp.points, pts):
                sp_pt.co = (p.x, p.y, p.z, 1.0)
        sp.resolution_u = 24
        obj = self._link(bpy.data.objects.new(spec["id"], cu))
        return obj

    def make_cone(self, spec):
        r = float(spec.get("radius", 0.08))
        h = float(spec.get("height", 0.2))
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=r, radius2=0.0, depth=h)
        for v in bm.verts:
            v.co.z += h / 2  # base at origin, tip at +z
        me = bpy.data.meshes.new(spec["id"])
        bm.to_mesh(me)
        bm.free()
        self._smooth(me)
        obj = self._link(bpy.data.objects.new(spec["id"], me))
        direction = Vector(spec.get("direction", [0, 0, 1])).normalized()
        obj.rotation_mode = "QUATERNION"
        obj.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(direction)
        return obj

    def make_text(self, spec):
        cu = bpy.data.curves.new(spec["id"], "FONT")
        cu.body = str(spec.get("text", ""))
        font = self.font(spec.get("font", "bold"))
        if font is not None:
            cu.font = font
            cu.font_bold = font
        cu.size = float(spec.get("size", 0.3))
        cu.align_x = {"left": "LEFT", "right": "RIGHT"}.get(spec.get("align"), "CENTER")
        cu.align_y = {"top": "TOP", "bottom": "BOTTOM", "baseline": "BOTTOM_BASELINE"}.get(spec.get("valign"), "CENTER")
        cu.extrude = float(spec.get("extrude", cu.size * 0.06))
        cu.bevel_depth = float(spec.get("bevel", cu.size * 0.012))
        cu.bevel_resolution = 2
        cu.space_line = float(spec.get("line_spacing", 1.05))
        obj = self._link(bpy.data.objects.new(spec["id"], cu))
        if not spec.get("flat_on_floor"):
            obj.rotation_euler = (math.radians(90), 0, 0)  # face -Y (towards camera)
        return obj

    def make_icon(self, spec):
        """Import an SVG icon as curves, render strokes as round glossy tubes."""
        path = spec["svg"]
        before = set(bpy.data.objects)
        before_cols = set(bpy.data.collections)
        bpy.ops.import_curve.svg(filepath=path)
        new = [o for o in bpy.data.objects if o not in before and o.type == "CURVE"]
        for col in set(bpy.data.collections) - before_cols:
            for o in list(col.objects):
                col.objects.unlink(o)
            bpy.data.collections.remove(col)
        size = float(spec.get("size", 1.0))
        view = float(spec.get("viewbox", 24.0))
        style = spec.get("icon_style", "tube")
        stroke = float(spec.get("stroke", 2.0))
        root = self._link(bpy.data.objects.new(spec["id"], None))
        # Normalize the 24 px viewBox to ``size`` metres, centered on the root.
        k = size / (view * SVG_UNIT)
        holder = self._link(bpy.data.objects.new(spec["id"] + "_svg", None))
        holder.parent = root
        holder.scale = (k, k, k)
        # The importer flips SVG y so the viewBox spans x, y in [0, view] px
        # with y up. Rotating +90 deg about X stands it up facing -Y (local
        # y -> world z); shifting by half a size centers it on the root.
        holder.rotation_euler = (math.radians(90), 0, 0)
        holder.location = (-size / 2, 0, -size / 2)
        for obj in new:
            if obj.name not in self.scene.collection.objects:
                self.scene.collection.objects.link(obj)
            cu = obj.data
            cu.dimensions = "3D"
            if style == "tube":
                cu.fill_mode = "FULL"
                cu.bevel_mode = "ROUND"
                cu.bevel_depth = stroke / 2 * SVG_UNIT
                cu.bevel_resolution = 4
                cu.use_fill_caps = True
                cu.extrude = 0.0
            else:
                cu.fill_mode = "BOTH"
                cu.extrude = stroke * SVG_UNIT
                cu.bevel_depth = stroke * 0.25 * SVG_UNIT
            obj.parent = holder
        bpy.context.view_layer.update()
        self.things.setdefault("_icon_parts", {})[spec["id"]] = new
        return root

    def make_image(self, spec):
        """A rounded image card: backing slab + emissive picture with rounded alpha."""
        w = float(spec.get("width", 1.6))
        h = float(spec.get("height", 1.0))
        r = min(float(spec.get("radius", 0.08)), 0.45 * min(w, h))
        border = float(spec.get("border", 0.04))
        root = self._link(bpy.data.objects.new(spec["id"], None))
        slab = self.make_box({"id": spec["id"] + "_frame", "size": [w + 2 * border, 0.06, h + 2 * border],
                              "radius": r + border * 0.6})
        slab.location = (0, 0.035, 0)
        slab.parent = root
        slab_mat = self.material(spec["id"] + "_frame_mat", spec.get("frame_color", self.style["surface"]), "glossy")
        slab.data.materials.append(slab_mat)
        verts = [(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)]
        me = bpy.data.meshes.new(spec["id"] + "_pic")
        me.from_pydata(verts, [], [(0, 1, 2, 3)])
        uv = me.uv_layers.new(name="UVMap")
        for loop, co in zip(uv.data, [(0, 0), (1, 0), (1, 1), (0, 1)]):
            loop.uv = co
        pic = self._link(bpy.data.objects.new(spec["id"] + "_pic", me))
        pic.parent = root
        pic.location = (0, -0.002, 0)
        mat = bpy.data.materials.new(spec["id"] + "_pic_mat")
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "DITHERED"
        t = mat.node_tree
        t.nodes.clear()
        out = t.nodes.new("ShaderNodeOutputMaterial")
        tex = t.nodes.new("ShaderNodeTexImage")
        try:
            tex.image = bpy.data.images.load(spec["path"], check_existing=True)
        except RuntimeError:
            tex.image = None
        tex.interpolation = "Cubic"
        emit = t.nodes.new("ShaderNodeEmission")
        emit.inputs["Strength"].default_value = float(spec.get("brightness", 1.0))
        t.links.new(tex.outputs["Color"], emit.inputs["Color"])
        transp = t.nodes.new("ShaderNodeBsdfTransparent")
        mix = t.nodes.new("ShaderNodeMixShader")
        coord = t.nodes.new("ShaderNodeTexCoord")
        # Rounded-rectangle signed distance on UV space -> alpha mask.
        sub = t.nodes.new("ShaderNodeVectorMath"); sub.operation = "SUBTRACT"
        sub.inputs[1].default_value = (0.5, 0.5, 0.0)
        ab = t.nodes.new("ShaderNodeVectorMath"); ab.operation = "ABSOLUTE"
        mul = t.nodes.new("ShaderNodeVectorMath"); mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = (w, h, 0.0)
        sub2 = t.nodes.new("ShaderNodeVectorMath"); sub2.operation = "SUBTRACT"
        sub2.inputs[1].default_value = (w / 2 - r, h / 2 - r, 0.0)
        mx = t.nodes.new("ShaderNodeVectorMath"); mx.operation = "MAXIMUM"
        mx.inputs[1].default_value = (0.0, 0.0, 0.0)
        ln = t.nodes.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"
        rng = t.nodes.new("ShaderNodeMapRange")
        rng.inputs["From Min"].default_value = r - 0.004
        rng.inputs["From Max"].default_value = r + 0.004
        rng.inputs["To Min"].default_value = 1.0
        rng.inputs["To Max"].default_value = 0.0
        t.links.new(coord.outputs["UV"], sub.inputs[0])
        t.links.new(sub.outputs[0], ab.inputs[0])
        t.links.new(ab.outputs[0], mul.inputs[0])
        t.links.new(mul.outputs[0], sub2.inputs[0])
        t.links.new(sub2.outputs[0], mx.inputs[0])
        t.links.new(mx.outputs[0], ln.inputs[0])
        t.links.new(ln.outputs["Value"], rng.inputs["Value"])
        alpha = t.nodes.new("ShaderNodeMath"); alpha.operation = "MULTIPLY"
        alpha.inputs[1].default_value = 1.0
        alpha.name = "vf_alpha"
        tex_a = t.nodes.new("ShaderNodeMath"); tex_a.operation = "MULTIPLY"
        t.links.new(rng.outputs["Result"], tex_a.inputs[0])
        t.links.new(tex.outputs["Alpha"], tex_a.inputs[1])
        t.links.new(tex_a.outputs[0], alpha.inputs[0])
        t.links.new(alpha.outputs[0], mix.inputs["Fac"])
        t.links.new(transp.outputs[0], mix.inputs[1])
        t.links.new(emit.outputs[0], mix.inputs[2])
        t.links.new(mix.outputs[0], out.inputs["Surface"])
        me.materials.append(mat)
        self.things.setdefault("_extra_mats", {})[spec["id"]] = [slab_mat]
        return root

    def make_wedge(self, spec):
        ri, ro = float(spec.get("inner", 0.6)), float(spec.get("outer", 1.2))
        h = float(spec.get("height", 0.3))
        a0, a1 = math.radians(spec.get("start", 0)), math.radians(spec.get("end", 90))
        n = max(4, int(abs(a1 - a0) / math.radians(3)))
        bm = bmesh.new()
        sections = []
        for i in range(n + 1):
            a = a0 + (a1 - a0) * i / n
            c, s = math.cos(a), math.sin(a)
            sections.append([bm.verts.new((ri * c, ri * s, 0)), bm.verts.new((ro * c, ro * s, 0)),
                             bm.verts.new((ro * c, ro * s, h)), bm.verts.new((ri * c, ri * s, h))])
        for i in range(n):
            A, B = sections[i], sections[i + 1]
            for k in range(4):
                bm.faces.new((A[k], B[k], B[(k + 1) % 4], A[(k + 1) % 4]))
        bm.faces.new(tuple(reversed(sections[0])))
        bm.faces.new(tuple(sections[-1]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(spec["id"])
        bm.to_mesh(me)
        bm.free()
        self._smooth(me)
        obj = self._link(bpy.data.objects.new(spec["id"], me))
        self._bevel(obj, min(0.025, h * 0.2, (ro - ri) * 0.2), 3)
        obj.shape_key_add(name="Basis")
        key = obj.shape_key_add(name="flat")
        for v in key.data:
            v.co.z = min(v.co.z, 0.01)
        return obj

    def make_surface(self, spec):
        grid = spec["z"]
        nx, ny = len(grid[0]), len(grid)
        x0, x1 = spec["x_range"]
        y0, y1 = spec["y_range"]
        verts = []
        for j in range(ny):
            for i in range(nx):
                verts.append((x0 + (x1 - x0) * i / (nx - 1), y0 + (y1 - y0) * j / (ny - 1), grid[j][i]))
        faces = []
        for j in range(ny - 1):
            for i in range(nx - 1):
                a = j * nx + i
                faces.append((a, a + 1, a + nx + 1, a + nx))
        me = bpy.data.meshes.new(spec["id"])
        me.from_pydata(verts, [], faces)
        self._smooth(me)
        colors = spec.get("colors")
        if colors:
            attr = me.color_attributes.new("vf_col", "FLOAT_COLOR", "POINT")
            for k, col in enumerate(colors):
                attr.data[k].color = hex_to_linear(col)
        obj = self._link(bpy.data.objects.new(spec["id"], me))
        obj.shape_key_add(name="Basis")
        key = obj.shape_key_add(name="flat")
        for v in key.data:
            v.co.z = 0.0
        sol = obj.modifiers.new("vf_solid", "SOLIDIFY")
        sol.thickness = 0.02
        return obj

    def make_area(self, spec):
        """Filled region under a polyline in the X-Z plane (grows up from base)."""
        pts = spec["points"]  # [[x, z], ...]
        base = float(spec.get("base", 0.0))
        depth = float(spec.get("depth", 0.03))
        verts, faces = [], []
        for x, z in pts:
            verts.append((x, 0.0, base))
            verts.append((x, 0.0, max(z, base + 1e-4)))
        for i in range(len(pts) - 1):
            a = 2 * i
            faces.append((a, a + 2, a + 3, a + 1))
        me = bpy.data.meshes.new(spec["id"])
        me.from_pydata(verts, [], faces)
        obj = self._link(bpy.data.objects.new(spec["id"], me))
        obj.shape_key_add(name="Basis")
        key = obj.shape_key_add(name="flat")
        for k, v in enumerate(key.data):
            if k % 2 == 1:
                v.co.z = base + 1e-4
        sol = obj.modifiers.new("vf_solid", "SOLIDIFY")
        sol.thickness = depth
        sol.offset = 0.0
        return obj

    def make_points(self, spec):
        bm = bmesh.new()
        r = float(spec.get("radius", 0.02))
        for p in spec["positions"]:
            ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r * float(p[3] if len(p) > 3 else 1.0))
            bmesh.ops.translate(bm, verts=ret["verts"], vec=Vector(p[:3]))
        me = bpy.data.meshes.new(spec["id"])
        bm.to_mesh(me)
        bm.free()
        self._smooth(me)
        return self._link(bpy.data.objects.new(spec["id"], me))

    def make_empty(self, spec):
        return self._link(bpy.data.objects.new(spec["id"], None))

    # ------------------------------------------------------------- build
    def build(self):
        makers = {
            "box": self.make_box, "cylinder": self.make_cylinder, "sphere": self.make_sphere,
            "torus": self.make_torus, "tube": self.make_tube, "cone": self.make_cone,
            "text": self.make_text, "icon": self.make_icon, "image": self.make_image,
            "wedge": self.make_wedge, "surface": self.make_surface, "area": self.make_area, "points": self.make_points,
            "group": self.make_empty,
        }
        for spec in self.plan["objects"]:
            kind = spec["type"]
            obj = makers[kind](spec)
            mats = []
            if kind not in {"image", "group"}:
                mat = self.material(spec["id"] + "_mat", spec.get("color", self.style["primary"]),
                                    spec.get("material", "glossy"), float(spec.get("emission", 0.0)),
                                    emission_color=spec.get("emission_color"))
                if kind == "surface" and spec.get("colors"):
                    t = mat.node_tree
                    attr = t.nodes.new("ShaderNodeVertexColor")
                    attr.layer_name = "vf_col"
                    t.links.new(attr.outputs["Color"], self.bsdf(mat).inputs["Base Color"])
                    t.links.new(attr.outputs["Color"], self.bsdf(mat).inputs["Emission Color"])
                if kind == "icon":
                    for part in self.things["_icon_parts"][spec["id"]]:
                        part.data.materials.clear()
                        part.data.materials.append(mat)
                else:
                    obj.data.materials.append(mat)
                mats.append(mat)
            mats.extend(self.things.get("_extra_mats", {}).get(spec["id"], []))
            parent = spec.get("parent")
            if parent and parent in self.things:
                obj.parent = self.things[parent]["obj"]
            loc = spec.get("loc")
            if loc is not None:
                obj.location = loc
            rot = spec.get("rot")
            if rot is not None:
                if obj.rotation_mode == "QUATERNION":
                    obj.rotation_mode = "XYZ"
                obj.rotation_euler = [math.radians(a) for a in rot]
            s = spec.get("scale", 1.0)
            obj.scale = (s, s, s) if isinstance(s, (int, float)) else s
            obj.hide_render = bool(spec.get("hidden", False))
            if kind in {"points", "text"} or spec.get("no_shadow"):
                if hasattr(obj, "visible_shadow"):
                    obj.visible_shadow = kind != "text" and not spec.get("no_shadow")
            self.things[spec["id"]] = {
                "obj": obj, "spec": spec, "mats": mats,
                "base_loc": obj.location.copy(), "base_scale": obj.scale.copy(),
                "base_rot": obj.rotation_euler.copy(),
            }
        bpy.context.view_layer.update()

    # ------------------------------------------------------------ floor
    def build_floor(self, low, high):
        floor = self.style.get("floor", "glossy")
        if floor == "none":
            return
        extent = max(high.x - low.x, high.y - low.y, high.z - low.z, 1.0)
        z = low.z - float(self.style.get("floor_gap", 0.0))
        bpy.ops.mesh.primitive_plane_add(size=extent * 14, location=((low.x + high.x) / 2, (low.y + high.y) / 2 + extent * 0.5, z - 0.002))
        plane = bpy.context.active_object
        plane.name = "vf_floor"
        mat = bpy.data.materials.new("vf_floor")
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "DITHERED"
        t = mat.node_tree
        t.nodes.clear()
        out = t.nodes.new("ShaderNodeOutputMaterial")
        bsdf = t.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = hex_to_linear(self.style["floor_color"])
        bsdf.inputs["Roughness"].default_value = float(self.style.get("floor_roughness", 0.3))
        bsdf.inputs["Specular IOR Level"].default_value = 0.5
        shader = bsdf.outputs[0]
        coord = t.nodes.new("ShaderNodeTexCoord")
        if floor == "grid":
            spacing = float(self.style.get("grid_spacing", 0.5))
            sep = t.nodes.new("ShaderNodeSeparateXYZ")
            t.links.new(coord.outputs["Object"], sep.inputs[0])
            masks = []
            for axis in ("X", "Y"):
                div = t.nodes.new("ShaderNodeMath"); div.operation = "DIVIDE"
                div.inputs[1].default_value = spacing
                t.links.new(sep.outputs[axis], div.inputs[0])
                fr = t.nodes.new("ShaderNodeMath"); fr.operation = "PINGPONG"
                fr.inputs[1].default_value = 0.5
                t.links.new(div.outputs[0], fr.inputs[0])
                lt = t.nodes.new("ShaderNodeMath"); lt.operation = "LESS_THAN"
                lt.inputs[1].default_value = 0.018
                t.links.new(fr.outputs[0], lt.inputs[0])
                masks.append(lt)
            mx = t.nodes.new("ShaderNodeMath"); mx.operation = "MAXIMUM"
            t.links.new(masks[0].outputs[0], mx.inputs[0])
            t.links.new(masks[1].outputs[0], mx.inputs[1])
            # Lines also fade with distance so the grid never looks busy.
            em = t.nodes.new("ShaderNodeEmission")
            em.inputs["Color"].default_value = hex_to_linear(self.style["grid_color"])
            em.inputs["Strength"].default_value = float(self.style.get("grid_strength", 1.2))
            mixg = t.nodes.new("ShaderNodeMixShader")
            t.links.new(mx.outputs[0], mixg.inputs["Fac"])
            t.links.new(shader, mixg.inputs[1])
            t.links.new(em.outputs[0], mixg.inputs[2])
            shader = mixg.outputs[0]
        # Radial fade to fully transparent: the 2D background shows through.
        center = t.nodes.new("ShaderNodeVectorMath"); center.operation = "LENGTH"
        t.links.new(coord.outputs["Object"], center.inputs[0])
        rng = t.nodes.new("ShaderNodeMapRange")
        rng.interpolation_type = "SMOOTHERSTEP"
        rng.inputs["From Min"].default_value = extent * float(self.style.get("floor_fade_start", 0.35))
        rng.inputs["From Max"].default_value = extent * float(self.style.get("floor_fade_end", 1.25))
        rng.inputs["To Min"].default_value = float(self.style.get("floor_opacity", 1.0))
        rng.inputs["To Max"].default_value = 0.0
        t.links.new(center.outputs["Value"], rng.inputs["Value"])
        transp = t.nodes.new("ShaderNodeBsdfTransparent")
        mix = t.nodes.new("ShaderNodeMixShader")
        t.links.new(rng.outputs["Result"], mix.inputs["Fac"])
        t.links.new(transp.outputs[0], mix.inputs[1])
        t.links.new(shader, mix.inputs[2])
        t.links.new(mix.outputs[0], out.inputs["Surface"])
        plane.data.materials.append(mat)

    # ----------------------------------------------------------- lights
    def build_lights(self, center, extent):
        target = self.target
        k = max(1.0, extent / 2.5)
        rig = self.style.get("lights", "studio")
        energy = float(self.style.get("light_energy", 1.0))
        warm, cool = hex_to_linear("#fff4e6")[:3], hex_to_linear("#dfe9ff")[:3]
        rim = hex_to_linear(self.style.get("rim_color", self.style["primary"]))[:3]

        def add(name, loc, power, color, size):
            data = bpy.data.lights.new(name, "AREA")
            data.shape = "DISK"
            data.size = size * k
            data.energy = power * energy * k * k
            data.color = color
            obj = self._link(bpy.data.objects.new(name, data))
            obj.location = center + Vector(loc) * k
            c = obj.constraints.new("TRACK_TO")
            c.target = target
            c.track_axis = "TRACK_NEGATIVE_Z"
            c.up_axis = "UP_Y"

        if rig == "dramatic":
            add("vf_key", (3.0, -3.5, 4.5), 900, warm, 2.5)
            add("vf_rim", (-3.0, 4.0, 3.0), 900, rim, 3.0)
            add("vf_fill", (-4.0, -2.0, 1.0), 80, cool, 4.0)
        elif rig == "bright":
            add("vf_key", (3.0, -4.5, 5.0), 700, warm, 6.0)
            add("vf_fill", (-4.0, -4.0, 3.0), 400, cool, 7.0)
            add("vf_top", (0.0, 0.0, 6.0), 300, (1, 1, 1), 8.0)
            add("vf_rim", (-1.0, 4.5, 3.0), 300, rim, 4.0)
        else:  # studio
            add("vf_key", (3.2, -4.2, 4.8), 650, warm, 4.5)
            add("vf_fill", (-4.5, -3.0, 2.2), 170, cool, 6.0)
            add("vf_rim", (-1.5, 4.5, 3.6), 520, rim, 3.5)
            add("vf_top", (0.0, 0.5, 6.5), 140, (1, 1, 1), 7.0)

    # ----------------------------------------------------------- camera
    def subject_bbox(self):
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        low = Vector((1e9, 1e9, 1e9))
        high = Vector((-1e9, -1e9, -1e9))
        for thing in self.things.values():
            if not isinstance(thing, dict) or "obj" not in thing:
                continue
            if not thing["spec"].get("frame", True):
                continue
            stack = [thing["obj"]] + list(thing["obj"].children_recursive)
            for obj in stack:
                if obj.type not in {"MESH", "CURVE", "FONT", "SURFACE"}:
                    continue
                ev = obj.evaluated_get(deps)
                if obj.type in {"CURVE", "FONT", "SURFACE"}:
                    # Evaluated curve bound boxes are unreliable in Blender 5:
                    # measure the tessellated mesh instead.
                    try:
                        mesh = ev.to_mesh()
                    except RuntimeError:
                        mesh = None
                    if mesh is None or len(mesh.vertices) == 0:
                        if mesh is not None:
                            ev.to_mesh_clear()
                        continue
                    mw = ev.matrix_world
                    for v in mesh.vertices:
                        p = mw @ v.co
                        low = Vector(map(min, low, p))
                        high = Vector(map(max, high, p))
                    ev.to_mesh_clear()
                    continue
                for corner in ev.bound_box:
                    p = ev.matrix_world @ Vector(corner)
                    low = Vector(map(min, low, p))
                    high = Vector(map(max, high, p))
        if low.x > high.x:
            return Vector((-1, -1, -1)), Vector((1, 1, 1))
        if os.environ.get("VF_KIT_DEBUG"):
            print("VF bbox", tuple(low), tuple(high))
        return low, high

    def build_camera(self):
        cam_plan = self.plan["camera"]
        low, high = self.subject_bbox()
        if cam_plan.get("bbox"):
            low, high = Vector(cam_plan["bbox"][0]), Vector(cam_plan["bbox"][1])
        center = (low + high) / 2
        if cam_plan.get("target"):
            center = Vector(cam_plan["target"])
        self.extent = max((high - low).length, 1.0)
        self.target = self._link(bpy.data.objects.new("vf_target", None))
        self.target.location = center

        data = bpy.data.cameras.new("vf_camera")
        data.lens = float(cam_plan.get("lens", 45))
        data.sensor_fit = "AUTO"
        data.sensor_width = 36.0
        data.clip_start = 0.05
        data.clip_end = 2000
        W, H = self.plan["width"], self.plan["height"]
        top, bottom = cam_plan.get("region", [0.1, 0.9])
        left, right = cam_plan.get("region_x", [0.06, 0.94])
        center_frac = (top + bottom) / 2
        maxdim = max(W, H)
        data.shift_y = (center_frac - 0.5) * H / maxdim
        data.shift_x = ((left + right) / 2 - 0.5) * W / maxdim * -1
        cam = self._link(bpy.data.objects.new("vf_camera", data))
        self.scene.camera = cam
        self.camera = cam

        half = math.atan(18.0 / data.lens)  # half-FOV along the larger dimension
        if W >= H:
            tan_x, tan_y = math.tan(half), math.tan(half) * H / W
        else:
            tan_y, tan_x = math.tan(half), math.tan(half) * W / H

        az0 = math.radians(cam_plan.get("azimuth", 0.0))
        el0 = math.radians(cam_plan.get("elevation", 15.0))
        move = cam_plan.get("move", "drift")
        swing = math.radians(cam_plan.get("orbit", 14.0))
        push = float(cam_plan.get("push", 0.08))

        def pose(t):
            """(azimuth, elevation, distance multiplier) at shot time t in [0, 1]."""
            e = ease_in_out(t)
            if move == "orbit":
                return az0 - swing / 2 + swing * e, el0, 1.0
            if move == "push_in":
                return az0, el0, 1.0 + push * 1.6 * (1 - e)
            if move == "pull_out":
                return az0, el0, 1.0 + push * 1.6 * e
            if move == "crane":
                return az0, el0 + math.radians(14) * (1 - e), 1.0 + push * (1 - e)
            if move == "static":
                return az0, el0, 1.0
            # drift: a slow lateral arc with a gentle push in.
            return az0 - swing / 2 + swing * e, el0, 1.0 + push * (1 - e)

        def position(az, el, dist):
            return center + Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * dist

        corners = [Vector((x, y, z)) for x in (low.x, high.x) for y in (low.y, high.y) for z in (low.z, high.z)]
        # Extra framing points (e.g. label positions) supplied by the planner.
        for p in cam_plan.get("frame_points", []):
            corners.append(Vector(p))

        def fits(dist):
            for t in (0.0, 0.25, 0.5, 0.75, 1.0):
                az, el, mult = pose(t)
                pos = position(az, el, dist * mult)
                fwd = (center - pos).normalized()
                right_v = fwd.cross(Vector((0, 0, 1)))
                if right_v.length < 1e-6:
                    right_v = Vector((1, 0, 0))
                right_v.normalize()
                up = right_v.cross(fwd)
                for c in corners:
                    rel = c - pos
                    depth = rel.dot(fwd)
                    if depth <= data.clip_start * 2:
                        return False
                    nx = rel.dot(right_v) / depth / tan_x  # -1..1 across width
                    ny = rel.dot(up) / depth / tan_y       # -1..1 across height
                    fx = 0.5 + nx / 2 + (data.shift_x * maxdim / W)
                    fy = 0.5 - ny / 2 + (data.shift_y * maxdim / H)
                    if not (left <= fx <= right and top <= fy <= bottom):
                        return False
            return True

        lo_d, hi_d = 0.2, 2000.0
        if not fits(hi_d):
            hi_d = self.extent * 6
        for _ in range(48):
            mid = (lo_d + hi_d) / 2
            if fits(mid):
                hi_d = mid
            else:
                lo_d = mid
        base = hi_d * float(cam_plan.get("breathing", 1.0))

        frames = list(range(1, self.frames + 1))
        locs = []
        for f in frames:
            t = 0.0 if self.frames <= 1 else (f - 1) / (self.frames - 1)
            az, el, mult = pose(t)
            locs.append(position(az, el, base * mult))
        bake(cam, cam, "location", frames, [tuple(v) for v in locs])
        look = cam.constraints.new("TRACK_TO")
        look.target = self.target
        look.track_axis = "TRACK_NEGATIVE_Z"
        look.up_axis = "UP_Y"
        if cam_plan.get("dof"):
            data.dof.use_dof = True
            data.dof.focus_object = self.target
            data.dof.aperture_fstop = float(cam_plan.get("fstop", 4.0)) * max(1.0, base / 6)
        return low, high, center

    # ---------------------------------------------------------- billboard
    def apply_billboards(self):
        for thing in self.things.values():
            if not isinstance(thing, dict) or "obj" not in thing:
                continue
            if thing["spec"].get("billboard"):
                obj = thing["obj"]
                c = obj.constraints.new("TRACK_TO")
                c.target = self.camera
                c.track_axis = "TRACK_Z"
                c.up_axis = "UP_Y"
                if thing["spec"]["type"] == "icon":
                    # Icons are built facing -Y via a child rotation; undo it.
                    for child in obj.children:
                        child.rotation_euler = (0, 0, 0)
                        child.location = Vector((child.location.x, child.location.z, 0))

    # ------------------------------------------------------------ animate
    def animate(self):
        F = self.frames
        frames = list(range(1, F + 1))
        for tid, thing in self.things.items():
            if not isinstance(thing, dict) or "obj" not in thing:
                continue
            anims = sorted(thing["spec"].get("anims", []), key=lambda a: a.get("start", 0))
            if not anims:
                continue
            obj = thing["obj"]
            spec = thing["spec"]
            base_loc, base_scale, base_rot = thing["base_loc"], thing["base_scale"], thing["base_rot"]
            mats = thing["mats"]
            base_col = hex_to_linear(spec.get("color", self.style["primary"]))
            base_em = float(spec.get("emission", 0.0)) or {"neon": 4.0, "text": 0.85}.get(spec.get("material"), 0.0)
            kinds = {a["kind"] for a in anims}
            need_scale = bool(kinds & {"pop", "shrink", "pulse", "grow"}) and not (kinds <= {"grow"} and self._has_key(obj))
            need_loc = bool(kinds & {"rise", "slide", "move", "float", "drop"})
            need_rot = bool(kinds & {"spin"})
            need_color = bool(kinds & {"highlight", "dim", "color", "pulse", "flash"}) and mats
            need_alpha = bool(kinds & {"fade_in", "fade_out", "rise"}) and (mats or spec["type"] == "image")
            need_key = "grow" in kinds and self._has_key(obj)
            need_draw = "draw" in kinds and spec["type"] == "tube"

            scales, locs, rots, cols, ems, alphas, keys, draws = [], [], [], [], [], [], [], []
            for f in frames:
                s, off, rz = 1.0, Vector((0, 0, 0)), 0.0
                col, em, alpha, grow, draw = list(base_col), base_em, 1.0, 1.0, 1.0
                loc_override = None
                for a in anims:
                    start = float(a.get("start", 0))
                    dur = max(1.0, float(a.get("dur", 12)))
                    p = (f - start) / dur
                    kind = a["kind"]
                    if kind == "pop":
                        s *= max(0.0, ease_out_back(p, float(a.get("overshoot", 1.7)))) if p < 1 else 1.0
                        if p <= 0:
                            s = 0.0
                    elif kind == "grow":
                        if need_key:
                            grow = ease_out_cubic(p)
                        else:
                            s *= ease_out_cubic(p) if p > 0 else 0.0
                    elif kind == "shrink":
                        s *= 1.0 - ease_in_cubic(p)
                    elif kind == "draw":
                        draw = ease_in_out(p) if p > 0 else 0.0
                    elif kind == "fade_in":
                        alpha *= ease_out_cubic(p) if p > 0 else 0.0
                    elif kind == "fade_out":
                        alpha *= 1.0 - ease_in_out(p)
                    elif kind == "rise":
                        k = ease_out_cubic(p) if p > 0 else 0.0
                        off.z -= float(a.get("distance", 0.4)) * (1 - k)
                        alpha *= k
                    elif kind == "drop":
                        k = ease_out_back(p, 1.2) if p > 0 else 0.0
                        off.z += float(a.get("distance", 1.5)) * (1 - k)
                        if p <= 0:
                            s = 0.0
                    elif kind == "slide":
                        k = ease_out_cubic(p) if p > 0 else 0.0
                        vec = Vector(a.get("offset", [0, 0, -0.4]))
                        if a.get("persist"):
                            off += vec * k
                        else:
                            off += vec * (1 - k)
                    elif kind == "move":
                        path = [Vector(q) for q in a["path"]]
                        k = ease_in_out(p) if a.get("ease", True) else clamp01(p)
                        loc_override = self._along(path, k)
                    elif kind == "float":
                        period = float(a.get("period", 3.0))
                        off.z += float(a.get("amp", 0.04)) * math.sin(2 * math.pi * (f / self.fps) / period + float(a.get("phase", 0)))
                    elif kind == "spin":
                        if f > start:
                            rz += math.radians(float(a.get("deg_per_sec", 30))) * (f - start) / self.fps
                    elif kind in {"highlight", "color", "dim"}:
                        target = hex_to_linear(a.get("color", self.style["highlight"] if kind == "highlight" else self.style["muted"]))
                        k = ease_in_out(p) if p > 0 else 0.0
                        col = lerp(col, target, k)
                        if kind == "highlight" or "emission" in a:
                            em = em + (float(a.get("emission", 1.2)) - em) * k
                        elif kind == "dim":
                            em = em * (1 - k)
                    elif kind in {"pulse", "flash"}:
                        if 0 < p < 1:
                            bump = math.sin(math.pi * p)
                            if kind == "pulse":
                                s *= 1.0 + float(a.get("amp", 0.18)) * bump
                            em = em + float(a.get("emission", 2.5)) * bump
                scales.append(max(s, 1e-4))
                if loc_override is not None:
                    locs.append(tuple(loc_override + off))
                else:
                    locs.append(tuple(base_loc + off))
                rots.append((base_rot.x, base_rot.y, base_rot.z + rz))
                cols.append(col)
                ems.append(em)
                alphas.append(alpha)
                keys.append(grow)
                draws.append(draw)

            if need_scale:
                bake(obj, obj, "scale", frames, [tuple(v * s for v in base_scale) for s in scales])
            if need_loc:
                bake(obj, obj, "location", frames, locs)
            if need_rot:
                bake(obj, obj, "rotation_euler", frames, rots)
            if need_key:
                for kb_name in ("flat",):
                    kb = obj.data.shape_keys.key_blocks[kb_name]
                    bake(kb, obj.data.shape_keys, "value", frames, [1.0 - g for g in keys])
            if need_draw:
                bake(obj.data, obj.data, "bevel_factor_end", frames, draws)
                head = self.things.get(tid + "_head")
                if head is not None and not head["spec"].get("anims"):
                    pass
            if need_color:
                for mat in mats[:1]:
                    bsdf = self.bsdf(mat)
                    bake(bsdf.inputs["Base Color"], mat.node_tree, "default_value", frames, cols)
                    if not spec.get("emission_color"):
                        bake(bsdf.inputs["Emission Color"], mat.node_tree, "default_value", frames, cols)
                    bake(bsdf.inputs["Emission Strength"], mat.node_tree, "default_value", frames, ems)
            if need_alpha:
                if spec["type"] == "image":
                    pic = bpy.data.objects.get(tid + "_pic")
                    if pic and pic.data.materials:
                        node = pic.data.materials[0].node_tree.nodes.get("vf_alpha")
                        if node:
                            bake(node.inputs[1], pic.data.materials[0].node_tree, "default_value", frames, alphas)
                    for mat in mats:
                        bake(self.bsdf(mat).inputs["Alpha"], mat.node_tree, "default_value", frames, alphas)
                else:
                    for mat in mats:
                        bake(self.bsdf(mat).inputs["Alpha"], mat.node_tree, "default_value", frames, alphas)

    def _has_key(self, obj):
        return obj.type == "MESH" and obj.data.shape_keys is not None and "flat" in obj.data.shape_keys.key_blocks

    @staticmethod
    def _along(path, k):
        if len(path) == 1:
            return path[0].copy()
        lengths = [(path[i + 1] - path[i]).length for i in range(len(path) - 1)]
        total = sum(lengths) or 1.0
        dist = k * total
        for i, seg in enumerate(lengths):
            if dist <= seg or i == len(lengths) - 1:
                u = 0.0 if seg == 0 else min(1.0, dist / seg)
                return path[i].lerp(path[i + 1], u)
            dist -= seg
        return path[-1].copy()

    # ------------------------------------------------------------- run
    def run(self, frames_dir, background_png, still_frame=None):
        self.reset()
        self.setup_render()
        self.setup_world()
        self.build()
        low, high, center = self.build_camera()
        self.build_floor(low, high)
        self.build_lights(center, self.extent)
        self.apply_billboards()
        self.animate()
        self.setup_compositor(background_png)
        digits = max(4, len(str(self.frames)))
        if still_frame is not None:
            self.scene.frame_set(int(still_frame))
            self.scene.render.filepath = os.path.join(frames_dir, "still.png")
            bpy.ops.render.render(write_still=True)
            return
        # VF_GPU_DUTY < 1 renders frame by frame and rests the GPU between
        # frames (0.75 = busy ~75% of the time), so long renders don't
        # saturate the card and freeze the desktop.
        try:
            duty = float(os.environ.get("VF_GPU_DUTY", "1") or 1)
        except ValueError:
            duty = 1.0
        if duty >= 0.999:
            self.scene.frame_set(1)
            self.scene.render.filepath = os.path.join(frames_dir, "f" + "#" * digits)
            bpy.ops.render.render(animation=True)
            return
        import time
        duty = max(0.2, duty)
        for f in range(1, self.frames + 1):
            started = time.monotonic()
            self.scene.frame_set(f)
            self.scene.render.filepath = os.path.join(frames_dir, f"f{f:0{digits}d}.png")
            bpy.ops.render.render(write_still=True)
            busy = time.monotonic() - started
            time.sleep(busy * (1.0 / duty - 1.0))


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    plan_path, frames_dir = argv[0], argv[1]
    background = argv[2] if len(argv) > 2 and argv[2] != "-" else None
    still = int(argv[3]) if len(argv) > 3 else None
    with open(plan_path, encoding="utf-8") as fh:
        plan = json.load(fh)
    Kit(plan).run(frames_dir, background, still)


if __name__ == "__main__":
    main()
