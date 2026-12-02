"""Headless Blender renderer for `scene3d` template scenes.

Turns a strict spec scene (template ``scene3d``) into a rendered FFV1 video
segment that plugs into the standard render pipeline:

1. ``plan_scene3d`` resolves ``content.assets`` references against the local
   3D cache (Blendkit / BlendSwap downloads, or plain file paths) and builds
   a fully-resolved, JSON-serializable render plan.
2. ``blender_script_source`` generates a self-contained Blender Python script
   from the plan (imports the .blend assets, normalizes scale, builds studio
   lighting, animates the camera, renders a PNG sequence).
3. ``render_blender_segment`` runs ``blender --background`` and encodes the
   frames with the exact same FFV1 settings the 2D pipeline uses, so the
   segment can be concatenated with every other scene.

The Blender binary is discovered from the ``BLENDER_EXE`` environment variable
or ``PATH``. No Blender add-ons are required.
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

DATA_DIR = Path(os.environ.get("VIDEOFORGE_DATA_DIR", "data"))
ASSET_SOURCES = ("blendkit", "blendswap")
CAMERA_SHOTS = ("orbit", "push_in", "pull_out", "static", "top_down", "low_angle", "crane")
LIGHTING_PRESETS = ("studio", "dramatic", "soft", "neon")
ENGINES = ("eevee", "cycles", "workbench")
INTRO_MOVES = ("none", "rise", "pop")
VIEW_TRANSFORMS = ("standard", "agx", "filmic")
MAX_ASSETS = 4


class Render3DError(RuntimeError):
    """Raised when a scene3d plan is invalid or the Blender render fails."""


# --------------------------------------------------------------------- resolve
@dataclass
class ResolvedAsset:
    path: Path
    source: str
    name: str
    license: str
    author: str
    source_url: str


def _read_index(data_dir: Path, source: str) -> List[dict]:
    path = Path(data_dir) / source / "index.json"
    if not path.exists():
        return []
    try:
        entries = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return []
    return entries if isinstance(entries, list) else []


def _match_entry(query: str, entries: List[dict]) -> Optional[dict]:
    """Match an index entry by asset id (or unique prefix), base id, or name."""
    query = query.strip()
    if not query:
        return None
    lowered = query.lower()
    for entry in entries:
        if lowered in {str(entry.get("asset_id", "")).lower(), str(entry.get("base_id", "")).lower()}:
            return entry
    if re.fullmatch(r"[0-9a-f]{6,}", lowered):  # id prefix match
        for entry in entries:
            for key in ("base_id", "asset_id"):
                if str(entry.get(key, "")).lower().startswith(lowered):
                    return entry
    for entry in entries:
        if lowered in str(entry.get("name", "")).lower():
            return entry
    return None


def list_cache_assets(data_dir: Path = DATA_DIR) -> List[dict]:
    """All cached 3D assets across sources, most recent first."""
    found: List[dict] = []
    for source in ASSET_SOURCES:
        for entry in _read_index(data_dir, source):
            entry = dict(entry)
            entry.setdefault("source", source)
            found.append(entry)
    found.sort(key=lambda e: e.get("downloaded_at", ""), reverse=True)
    return found


def resolve_asset_ref(ref: str, data_dir: Optional[Path] = None) -> ResolvedAsset:
    """Resolve a spec ``ref`` to a .blend file on disk.

    Supported forms:
      - ``blendkit:<asset_id|base_id|name substring>`` (or ``blendkit:<#n>`` for
        the n-th row of the last ``python main.py blendkit search``)
      - ``blendswap:<asset_id|name substring>``
      - ``file:relative/or/absolute/path.blend``
    """
    data_dir = Path(data_dir) if data_dir is not None else DATA_DIR
    text = str(ref).strip()
    if not text:
        raise Render3DError("asset ref is empty")
    source, _, query = text.partition(":")
    if source in ASSET_SOURCES and query:
        if query.startswith("#"):
            results_path = Path(data_dir) / source / "last_search.json"
            if not results_path.exists():
                raise Render3DError(
                    f"ref {text!r} uses a search index but no {source} search has run yet; "
                    f"run `python main.py {'blendkit' if source == 'blendkit' else 'blendswap'} search` first")
            try:
                payload = json.loads(results_path.read_text(encoding="utf-8"))
            except ValueError:
                payload = {}
            results = payload.get("results", [])
            index = int(query[1:])
            if not 0 <= index < len(results):
                raise Render3DError(
                    f"ref {text!r} is out of range; the last search returned {len(results)} results")
            raw = results[index]
            entry = {"asset_id": raw.get("id") or raw.get("asset_base_id"),
                     "base_id": raw.get("asset_base_id"), "name": raw.get("name"),
                     "license": raw.get("license"), "author": raw.get("author"),
                     "source_url": "", "source": source}
            path = _search_cache_for(entry, data_dir, source)
        else:
            entry = _match_entry(query, _read_index(data_dir, source))
            if entry is None:
                raise Render3DError(
                    f"ref {text!r} matched no cached {source} asset; "
                    f"see `python main.py {'blendkit' if source == 'blendkit' else 'blendswap'} list`")
            path = Path(entry.get("file", ""))
        return ResolvedAsset(
            path=path, source=source, name=str(entry.get("name") or query),
            license=str(entry.get("license") or "unknown"),
            author=str(entry.get("author") or "unknown"),
            source_url=str(entry.get("source_url") or ""))
    if source == "file" and query:
        path = Path(query)
        if not path.exists():
            path = Path(data_dir).parent / query
        if not path.exists():
            raise Render3DError(f"ref {text!r} points to a missing file")
        return ResolvedAsset(path=path.resolve(), source="file", name=path.stem,
                             license="local", author="local", source_url="")
    # Bare absolute/relative path convenience.
    path = Path(text)
    if path.suffix.lower() == ".blend" and path.exists():
        return ResolvedAsset(path=path.resolve(), source="file", name=path.stem,
                             license="local", author="local", source_url="")
    raise Render3DError(
        f"ref {text!r} is not a valid asset reference; use blendkit:<id|name>, "
        "blendswap:<id|name>, file:<path>, or a direct .blend path")


def _search_cache_for(entry: dict, data_dir: Path, source: str) -> Path:
    """Find the cached file for a raw search result (by base/asset id or name)."""
    candidates = []
    for key in ("base_id", "asset_id"):
        value = str(entry.get(key) or "")
        if value:
            candidates.append(str(value)[:8].lower())
    candidates.append(str(entry.get("name", "")).lower().replace(" ", "-"))
    assets_dir = Path(data_dir) / source / "assets"
    if assets_dir.exists():
        for path in sorted(assets_dir.rglob("*.blend")):
            name = path.name.lower()
            if any(c and c in name for c in candidates):
                return path.resolve()
    raise Render3DError(
        f"search result {entry.get('name')!r} is not downloaded yet; run "
        f"`python main.py {'blendkit' if source == 'blendkit' else 'blendswap'} download` first")


# ----------------------------------------------------------------------- plan
def _hex_to_linear(hex_color: str) -> List[float]:
    """sRGB hex to linear RGB list for Blender materials/worlds."""
    text = hex_color.lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", text):
        raise Render3DError(f"invalid hex color {hex_color!r}")
    linear = []
    for i in (0, 2, 4):
        value = int(text[i:i + 2], 16) / 255.0
        linear.append(value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4)
    return [round(v, 5) for v in linear]


def _theme_colors(spec: Dict[str, Any]) -> Dict[str, str]:
    """Theme color tokens for the scene (with spec overrides applied)."""
    from engine.design.themes import get_theme, LEGACY_PALETTE_MAP

    theme_spec = spec.get("theme") or {}
    preset = theme_spec.get("preset", "midnight_technology") if isinstance(theme_spec, dict) else theme_spec
    preset = LEGACY_PALETTE_MAP.get(preset, preset)
    try:
        theme = get_theme(preset)
    except Exception:
        theme = get_theme("midnight_technology")
    colors = {
        "background": theme.colors.background,
        "surface": theme.colors.surface,
        "text_primary": theme.colors.text_primary,
        "accent": theme.colors.accent,
        "secondary": theme.colors.secondary,
        "primary": theme.colors.primary,
        "border": theme.colors.border,
    }
    if isinstance(theme_spec, dict):
        mapping = {"bg_1": "background", "bg_2": "surface", "text_primary": "text_primary",
                   "accent_1": "accent", "accent_2": "secondary"}
        for token, key in mapping.items():
            if token in (theme_spec.get("overrides") or {}):
                colors[key] = theme_spec["overrides"][token]
    return colors


def plan_scene3d(
    scene: Dict[str, Any],
    spec: Dict[str, Any],
    width: int,
    height: int,
    fps: int,
    total_frames: int,
    data_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Validate a ``scene3d`` scene and produce a resolved render plan (JSON-safe)."""
    data_dir = Path(data_dir) if data_dir is not None else DATA_DIR
    content = scene.get("content", {})
    raw_assets = content.get("assets")
    if not isinstance(raw_assets, list) or not raw_assets:
        raise Render3DError("scene3d requires content.assets with at least one entry")
    if len(raw_assets) > MAX_ASSETS:
        raise Render3DError(f"scene3d supports at most {MAX_ASSETS} assets per scene")

    assets: List[Dict[str, Any]] = []
    for i, item in enumerate(raw_assets):
        if not isinstance(item, dict) or not isinstance(item.get("ref"), str):
            raise Render3DError(f"assets[{i}] must be an object with a 'ref' string")
        resolved = resolve_asset_ref(item["ref"], data_dir)
        position = item.get("position")
        if position is not None and (not isinstance(position, list) or len(position) != 3
                                     or not all(isinstance(v, (int, float)) for v in position)):
            raise Render3DError(f"assets[{i}].position must be [x, y, z] numbers")
        rotation = item.get("rotation")
        if rotation is not None and (not isinstance(rotation, list) or len(rotation) != 3
                                     or not all(isinstance(v, (int, float)) for v in rotation)):
            raise Render3DError(f"assets[{i}].rotation must be [rx, ry, rz] degrees")
        scale = item.get("scale", 1.0)
        if not isinstance(scale, (int, float)) or scale <= 0:
            raise Render3DError(f"assets[{i}].scale must be a positive number")
        fit_size = item.get("fit_size")
        if fit_size is not None and (not isinstance(fit_size, (int, float)) or not 0.5 <= fit_size <= 6.0):
            raise Render3DError(f"assets[{i}].fit_size must be between 0.5 and 6.0 world units")
        assets.append({
            "path": str(resolved.path), "ref": item["ref"], "source": resolved.source,
            "name": item.get("name") or resolved.name, "license": resolved.license,
            "author": resolved.author, "source_url": resolved.source_url,
            "position": position, "rotation": rotation,
            "scale": float(scale), "fit_size": float(fit_size) if fit_size else None,
        })

    camera = content.get("camera") or {}
    if not isinstance(camera, dict):
        raise Render3DError("camera must be an object")
    shot = camera.get("shot", "orbit")
    if shot not in CAMERA_SHOTS:
        raise Render3DError(f"camera.shot {shot!r} is not one of {CAMERA_SHOTS}")
    camera_plan = {
        "shot": shot,
        "distance": float(camera["distance"]) if camera.get("distance") else None,  # None = auto-frame
        "height": float(camera["height"]) if camera.get("height") is not None else None,  # None = auto elevation
        "orbit_degrees": float(camera.get("orbit_degrees", 70.0)),
        "target_z": (float(camera["target_z"]) if camera.get("target_z") is not None else None),
        "fill": min(max(float(camera.get("fill", 0.75)), 0.25), 0.95),
    }

    lighting = content.get("lighting") or {}
    if not isinstance(lighting, dict):
        raise Render3DError("lighting must be an object")
    preset = lighting.get("preset", "studio")
    if preset not in LIGHTING_PRESETS:
        raise Render3DError(f"lighting.preset {preset!r} is not one of {LIGHTING_PRESETS}")

    environment = content.get("environment") or {}
    if not isinstance(environment, dict):
        raise Render3DError("environment must be an object")

    motion = content.get("motion") or {}
    if not isinstance(motion, dict):
        raise Render3DError("motion must be an object")
    intro = motion.get("intro", "none")
    if intro not in INTRO_MOVES:
        raise Render3DError(f"motion.intro {intro!r} is not one of {INTRO_MOVES}")

    engine = content.get("engine", "eevee")
    if engine not in ENGINES:
        raise Render3DError(f"engine {engine!r} is not one of {ENGINES}")
    view_transform = content.get("view_transform", "standard")
    if view_transform not in VIEW_TRANSFORMS:
        raise Render3DError(f"view_transform {view_transform!r} is not one of {VIEW_TRANSFORMS}")

    label = content.get("label") or None
    if label is not None:
        if not isinstance(label, dict) or not isinstance(label.get("text"), str) or not label["text"].strip():
            raise Render3DError("label must be an object with non-empty 'text'")

    colors = _theme_colors(spec)
    environment_plan = {
        "background": _hex_to_linear(environment.get("color", colors["background"])),
        "background_token": environment.get("color_token", "bg_1"),
        "background_hex": environment.get("color", colors["background"]),
        "ground": bool(environment.get("ground", True)),
        "ground_color": _hex_to_linear(environment.get("ground_color", colors["surface"])),
        "ground_color_hex": environment.get("ground_color", colors["surface"]),
        "fog": min(max(float(environment.get("fog", 0.0)), 0.0), 1.0),
    }
    lighting_plan = {
        "preset": preset,
        "key_color": _hex_to_linear(lighting.get("key_color", "#ffffff")),
        "rim_color": _hex_to_linear(lighting.get("rim_color", colors["accent"])),
        "fill_color": _hex_to_linear(lighting.get("fill_color", "#dfe8ff")),
        "energy": min(max(float(lighting.get("energy", 1.0)), 0.2), 3.0),
    }
    motion_plan = {
        "turntable_degrees": float(motion.get("turntable_degrees", 0.0)),
        "intro": intro,
        "intro_seconds": min(max(float(motion.get("intro_seconds", 0.8)), 0.2), 3.0),
    }

    return {
        "scene_id": scene.get("id", "scene3d"),
        "width": int(width), "height": int(height), "fps": int(fps),
        "frames": int(total_frames),
        "engine": engine,
        "samples": int(content.get("samples", 48 if engine == "cycles" else 64)),
        "view_transform": view_transform,
        "assets": assets,
        "camera": camera_plan,
        "lighting": lighting_plan,
        "environment": environment_plan,
        "motion": motion_plan,
        "label": {
            "text": label["text"], "position": label.get("position", "below"),
            "color_hex": label.get("color", colors["text_primary"]),
            "size": min(max(float(label.get("size", 1.0)), 0.4), 3.0),
        } if label else None,
        # Text is drawn as a 2D overlay after Blender renders, so it uses the
        # same fonts as the 2D templates and is never hidden by scene geometry.
        "overlay": {
            "chapter": str(scene.get("chapter") or "").strip(),
            "label_position": label.get("position", "below") if label else "none",
            "progress": True,
        },
        "colors": colors,
    }


def asset_fingerprint(plan: Dict[str, Any]) -> str:
    """Cheap change-detector for scene caching (path, size, mtime per asset)."""
    parts = []
    for asset in plan.get("assets", []):
        try:
            stat = Path(asset["path"]).stat()
            parts.append(f"{asset['path']}:{stat.st_size}:{stat.st_mtime_ns}")
        except OSError:
            parts.append(f"{asset['path']}:missing")
    return "|".join(parts) or "no-assets"


def find_blender_exe() -> str:
    exe = os.environ.get("BLENDER_EXE") or shutil.which("blender")
    if not exe or not Path(exe).exists():
        raise Render3DError(
            "Blender was not found. Install it (or set BLENDER_EXE) to render scene3d segments.")
    return exe


# --------------------------------------------------------------------- script
_SCRIPT_TEMPLATE = r'''#!/usr/bin/env python3
"""Auto-generated by VideoForge engine.render.render3d — do not edit."""
import json, math, sys
import bpy
from mathutils import Vector

plan = json.loads(open(ARGS_FILE).read())
frames = plan["frames"]
fps = plan["fps"]
scene = bpy.context.scene
scene.render.engine = {"eevee": "BLENDER_EEVEE", "cycles": "CYCLES",
                       "workbench": "BLENDER_WORKBENCH"}[plan["engine"]]

# -- clean the default scene -------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for block in (bpy.data.meshes, bpy.data.materials, bpy.data.lights,
              bpy.data.cameras, bpy.data.curves):
    for item in list(block):
        if item.users == 0:
            block.remove(item)

# -- output ------------------------------------------------------------------
scene.render.resolution_x = plan["width"]
scene.render.resolution_y = plan["height"]
scene.render.resolution_percentage = 100
scene.render.fps = fps
scene.render.fps_base = 1.0
scene.frame_start = 1
scene.frame_end = frames
scene.render.use_motion_blur = False
scene.render.film_transparent = False
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.image_settings.compression = 15
scene.view_settings.view_transform = {"standard": "Standard", "agx": "AgX",
                                      "filmic": "Filmic"}[plan["view_transform"]]
scene.view_settings.look = "None"

# -- helpers ------------------------------------------------------------------
def ease_out_cubic(t):
    t = min(max(t, 0.0), 1.0)
    return 1.0 - (1.0 - t) ** 3

def ease_in_out(t):
    t = min(max(t, 0.0), 1.0)
    return 3.0 * t * t - 2.0 * t * t * t

def frame_ratio(frame, total):
    return 0.0 if total <= 1 else (frame - 1) / (total - 1)

def node_tree(owner):
    # Node trees are always on in Blender 5; the flag is only needed on 4.x.
    if getattr(owner, "node_tree", None) is None or not getattr(owner, "use_nodes", True):
        owner.use_nodes = True
    return owner.node_tree

GEOMETRY_TYPES = {"MESH", "CURVE", "FONT", "SURFACE", "META", "CURVES", "POINTCLOUD", "VOLUME"}

# -- world: exact theme background for the camera, separate ambient light -----
env = plan["environment"]
lights_plan = plan["lighting"]
AMBIENT = {"studio": 0.35, "dramatic": 0.05, "soft": 0.6, "neon": 0.1}[lights_plan["preset"]]

world = bpy.data.worlds.new("VFWorld")
scene.world = world
wt = node_tree(world)
wt.nodes.clear()
w_out = wt.nodes.new("ShaderNodeOutputWorld")
w_light = wt.nodes.new("ShaderNodeLightPath")
w_cam_bg = wt.nodes.new("ShaderNodeBackground")
w_cam_bg.inputs["Color"].default_value = env["background"] + [1.0]
w_cam_bg.inputs["Strength"].default_value = 1.0
w_amb = wt.nodes.new("ShaderNodeBackground")
w_amb.inputs["Color"].default_value = lights_plan["fill_color"] + [1.0]
w_amb.inputs["Strength"].default_value = AMBIENT * lights_plan["energy"]
w_mix = wt.nodes.new("ShaderNodeMixShader")
wt.links.new(w_light.outputs["Is Camera Ray"], w_mix.inputs[0])
wt.links.new(w_amb.outputs[0], w_mix.inputs[1])
wt.links.new(w_cam_bg.outputs[0], w_mix.inputs[2])
wt.links.new(w_mix.outputs[0], w_out.inputs["Surface"])

def make_material(name, linear_rgb, roughness=0.65):
    mat = bpy.data.materials.new(name)
    tree = node_tree(mat)
    bsdf = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = linear_rgb + [1.0]
    bsdf.inputs["Roughness"].default_value = roughness
    return mat

# -- import assets -------------------------------------------------------------
def import_blend(path):
    """Append the asset's geometry (and the empties that hold it together).

    Cameras and lights shipped inside downloaded .blend files are dropped: they
    would fight the engine's own camera and lighting rig.
    """
    with bpy.data.libraries.load(path, link=False, relative=False) as (src, dst):
        dst.objects = list(src.objects)
    imported = [o for o in dst.objects if o is not None]
    keep = [o for o in imported if o.type in GEOMETRY_TYPES or o.type == "EMPTY"]
    drop = [o for o in imported if o not in keep]
    for obj in drop:
        bpy.data.objects.remove(obj, do_unlink=True)
    for obj in keep:
        scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    roots = [o for o in keep if o.parent is None or o.parent not in keep]
    if not any(o.type in GEOMETRY_TYPES for o in keep):
        raise RuntimeError(f"no renderable geometry in {path}")
    return roots

def renderable(obj):
    return obj.type in GEOMETRY_TYPES and not obj.hide_render

def world_bbox(objs):
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    low = Vector((1e9, 1e9, 1e9)); high = Vector((-1e9, -1e9, -1e9))
    for obj in objs:
        if not renderable(obj):
            continue
        eval_obj = obj.evaluated_get(deps)
        for corner in eval_obj.bound_box:
            p = eval_obj.matrix_world @ Vector(corner)
            low = Vector(map(min, low, p)); high = Vector(map(max, high, p))
    if low.x > high.x:
        return Vector((-0.5, -0.5, 0)), Vector((0.5, 0.5, 1.0))
    return low, high

def descendants(roots):
    out = []
    for root in roots:
        out.append(root)
        out.extend(root.children_recursive)
    return out

pivots = []   # (pivot, width)
for i, asset in enumerate(plan["assets"]):
    roots = import_blend(asset["path"])
    low, high = world_bbox(descendants(roots))
    size = [high.x - low.x, high.y - low.y, high.z - low.z]
    fit = asset["fit_size"] or (2.2 if len(plan["assets"]) == 1 else 1.6)
    factor = (fit / max(size) if max(size) > 1e-6 else 1.0) * asset["scale"]
    center = Vector(((low.x + high.x) / 2, (low.y + high.y) / 2, low.z))
    # "inner" normalizes: uniform scale + recenter so the bbox bottom-center
    # sits on the pivot origin. Roots keep their own world transform.
    inner = bpy.data.objects.new(f"vf_center_{i}", None)
    scene.collection.objects.link(inner)
    inner.scale = (factor, factor, factor)
    inner.location = (-center.x * factor, -center.y * factor, -center.z * factor)
    bpy.context.view_layer.update()
    for root in roots:
        world_matrix = root.matrix_world.copy()
        root.parent = inner
        root.matrix_parent_inverse.identity()
        root.matrix_basis = world_matrix
    # "pivot" carries placement, rotation, turntable and intro motion.
    pivot = bpy.data.objects.new(f"vf_asset_{i}", None)
    scene.collection.objects.link(pivot)
    pivot.rotation_euler = [math.radians(a) for a in (asset.get("rotation") or [0, 0, 0])]
    inner.parent = pivot
    pos = asset.get("position")
    if pos is not None:
        pivot.location = pos
    width = max(size[0], size[1]) * factor
    pivots.append((pivot, width if pos is None else None))

# Arrange assets without an explicit position in a centered row.
auto = [(p, w) for p, w in pivots if w is not None]
if auto:
    spacing = 0.5
    total = sum(w for _, w in auto) + spacing * (len(auto) - 1)
    cursor = -total / 2
    for pivot, width in auto:
        pivot.location = (cursor + width / 2, 0, 0)
        cursor += width + spacing

subject = descendants([p for p, _ in pivots])
scene_low, scene_high = world_bbox(subject)
scene_center = (scene_low + scene_high) / 2
extent = max(scene_high.x - scene_low.x, scene_high.y - scene_low.y, scene_high.z - scene_low.z, 1.0)
target_z = plan["camera"]["target_z"]
if target_z is None:
    target_z = scene_center.z

target = bpy.data.objects.new("vf_target", None)
target.location = (scene_center.x, scene_center.y, target_z)
scene.collection.objects.link(target)

# -- ground: fades into the exact background color, so there is no horizon ---
if env["ground"]:
    bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, min(0.0, scene_low.z) - 0.001))
    ground = bpy.context.active_object
    ground.name = "vf_ground"
    mat = bpy.data.materials.new("vf_ground")
    gt = node_tree(mat)
    gt.nodes.clear()
    g_out = gt.nodes.new("ShaderNodeOutputMaterial")
    g_bsdf = gt.nodes.new("ShaderNodeBsdfPrincipled")
    g_bsdf.inputs["Base Color"].default_value = env["ground_color"] + [1.0]
    g_bsdf.inputs["Roughness"].default_value = 0.9
    g_bg = gt.nodes.new("ShaderNodeEmission")
    g_bg.inputs["Color"].default_value = env["background"] + [1.0]
    g_bg.inputs["Strength"].default_value = 1.0
    g_coord = gt.nodes.new("ShaderNodeTexCoord")
    g_len = gt.nodes.new("ShaderNodeVectorMath")
    g_len.operation = "LENGTH"
    g_map = gt.nodes.new("ShaderNodeMapRange")
    g_map.interpolation_type = "SMOOTHERSTEP"
    fade_start = extent * (0.9 - 0.4 * env["fog"])
    g_map.inputs["From Min"].default_value = fade_start
    g_map.inputs["From Max"].default_value = fade_start + extent * (1.8 - 0.8 * env["fog"])
    g_mix = gt.nodes.new("ShaderNodeMixShader")
    gt.links.new(g_coord.outputs["Object"], g_len.inputs[0])
    gt.links.new(g_len.outputs["Value"], g_map.inputs["Value"])
    gt.links.new(g_map.outputs["Result"], g_mix.inputs[0])
    gt.links.new(g_bsdf.outputs[0], g_mix.inputs[1])
    gt.links.new(g_bg.outputs[0], g_mix.inputs[2])
    gt.links.new(g_mix.outputs[0], g_out.inputs["Surface"])
    ground.data.materials.append(mat)

# -- lighting: every light is aimed at the subject and scaled to its size -----
energy = lights_plan["energy"]
light_scale = max(1.0, extent / 2.2)

def add_light(name, kind, location, power, color, size=3.0):
    data = bpy.data.lights.new(name, type=kind)
    data.energy = power * light_scale * light_scale
    data.color = color
    if kind == "AREA":
        data.shape = "DISK"
        data.size = size * light_scale
    elif kind == "SPOT":
        data.spot_size = math.radians(55)
        data.spot_blend = 0.6
        data.shadow_soft_size = 0.6 * light_scale
    obj = bpy.data.objects.new(name, data)
    obj.location = Vector(location) * light_scale + Vector((scene_center.x, scene_center.y, 0))
    scene.collection.objects.link(obj)
    aim = obj.constraints.new("TRACK_TO")
    aim.target = target
    aim.track_axis = "TRACK_NEGATIVE_Z"
    aim.up_axis = "UP_Y"
    return obj

preset = lights_plan["preset"]
if preset == "studio":
    add_light("vf_key", "AREA", (3.5, -4.0, 4.5), 700 * energy, lights_plan["key_color"], 4.0)
    add_light("vf_fill", "AREA", (-4.5, -3.0, 2.5), 110 * energy, lights_plan["fill_color"], 6.0)
    add_light("vf_rim", "AREA", (-1.5, 4.5, 3.5), 350 * energy, lights_plan["rim_color"], 3.0)
elif preset == "dramatic":
    add_light("vf_key", "AREA", (4.0, -2.5, 4.0), 900 * energy, lights_plan["key_color"], 2.5)
    add_light("vf_rim", "SPOT", (-2.5, 4.0, 4.0), 1500 * energy, lights_plan["rim_color"])
    add_light("vf_kick", "AREA", (-4.0, -1.0, 1.5), 120 * energy, lights_plan["fill_color"], 3.0)
elif preset == "soft":
    add_light("vf_key", "AREA", (2.5, -4.5, 5.0), 500 * energy, lights_plan["key_color"], 9.0)
    add_light("vf_fill", "AREA", (-3.5, -3.5, 4.0), 320 * energy, lights_plan["fill_color"], 9.0)
    add_light("vf_top", "AREA", (0.0, 0.5, 6.5), 260 * energy, [1, 1, 1], 8.0)
elif preset == "neon":
    add_light("vf_key", "AREA", (3.0, -3.5, 3.0), 500 * energy, lights_plan["rim_color"], 4.0)
    add_light("vf_fill", "AREA", (-3.5, -2.5, 2.0), 500 * energy, lights_plan["fill_color"], 4.0)
    add_light("vf_rim", "AREA", (0.0, 4.5, 2.0), 420 * energy, lights_plan["key_color"], 5.0)

# -- render engine ------------------------------------------------------------
if plan["engine"] == "cycles":
    scene.cycles.samples = plan["samples"]
    scene.cycles.use_denoising = True
    prefs = bpy.context.preferences.addons["cycles"].preferences
    scene.cycles.device = "CPU"
    for backend in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
        try:
            prefs.compute_device_type = backend
            prefs.refresh_devices()
            gpus = [d for d in prefs.devices if d.type == backend]
        except Exception:
            continue
        if gpus:
            for d in prefs.devices:
                d.use = d.type == backend
            scene.cycles.device = "GPU"
            break
elif plan["engine"] == "eevee":
    scene.eevee.taa_render_samples = plan["samples"]
    for attr, value in (("use_shadows", True), ("use_gtao", True)):
        if hasattr(scene.eevee, attr):
            setattr(scene.eevee, attr, value)
elif plan["engine"] == "workbench":
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.render_aa = "8"

# -- camera -----------------------------------------------------------------------
sensor_mm = 36.0
focal_mm = 50.0
cam_data = bpy.data.cameras.new("vf_camera")
cam_data.lens = focal_mm
cam_data.sensor_fit = "AUTO"
cam_data.sensor_width = sensor_mm
cam_data.clip_start = 0.05
cam_data.clip_end = 1000.0
# Leave room for the 2D overlays: lift the subject when a lower-third label
# sits below it, lower it when the label is above.
safe_shift = {"below": -0.06, "above": 0.05}.get(plan["overlay"]["label_position"], 0.0)
cam_data.shift_y = safe_shift
cam = bpy.data.objects.new("vf_camera", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
look = cam.constraints.new("TRACK_TO")
look.target = target
look.track_axis = "TRACK_NEGATIVE_Z"
look.up_axis = "UP_Y"

aspect = plan["width"] / plan["height"]
# AUTO sensor fit spans the larger image dimension.
if aspect >= 1:
    half_hfov = math.atan((sensor_mm / 2) / focal_mm)
    half_vfov = math.atan(math.tan(half_hfov) / aspect)
else:
    half_vfov = math.atan((sensor_mm / 2) / focal_mm)
    half_hfov = math.atan(math.tan(half_vfov) * aspect)

size_x = scene_high.x - scene_low.x
size_y = scene_high.y - scene_low.y
size_z = scene_high.z - scene_low.z
flatness = size_z / max(size_x, size_y, 1e-6)
# Flat subjects (boards, maps, mazes) need a higher camera to show their top.
auto_elevation = math.radians(34 if flatness < 0.3 else 24 if flatness < 0.8 else 14)
fixed_height = plan["camera"]["height"]

def camera_position(azimuth, distance, z_offset=0.0):
    tgt = target.location
    if fixed_height is not None:
        horizontal, z = distance, tgt.z + fixed_height * extent / 2.2
    else:
        horizontal, z = distance * math.cos(auto_elevation), tgt.z + distance * math.sin(auto_elevation)
    return Vector((tgt.x + math.sin(azimuth) * horizontal, tgt.y - math.cos(azimuth) * horizontal, z + z_offset))

def framing_distance(azimuth, z_offset=0.0):
    """Smallest distance that keeps every bbox corner inside the fill box."""
    fill = plan["camera"]["fill"]
    tan_h = math.tan(half_hfov) * fill
    tan_v = math.tan(half_vfov) * fill * (1.0 - abs(safe_shift) * 2.0)
    corners = [Vector((x, y, z)) for x in (scene_low.x, scene_high.x)
               for y in (scene_low.y, scene_high.y) for z in (scene_low.z, scene_high.z)]
    tgt = target.location
    best = 0.5
    for d in [0.5 + 0.1 * k for k in range(600)]:
        pos = camera_position(azimuth, d, z_offset)
        fwd = (tgt - pos).normalized()
        right = fwd.cross(Vector((0, 0, 1)))
        if right.length < 1e-6:
            right = Vector((1, 0, 0))
        right.normalize()
        up = right.cross(fwd)
        ok = True
        for c in corners:
            rel = c - pos
            depth = rel.dot(fwd)
            if depth <= 0.05 or abs(rel.dot(right)) / depth > tan_h or abs(rel.dot(up)) / depth > tan_v:
                ok = False
                break
        if ok:
            return d
        best = d
    return best

shot = plan["camera"]["shot"]
orbit = math.radians(plan["camera"]["orbit_degrees"])
if plan["camera"]["distance"]:
    base_distance = plan["camera"]["distance"]
else:
    # Fit the widest view the shot will use (orbit ends and middle).
    angles = (-orbit / 2, -orbit / 4, 0.0, orbit / 4, orbit / 2) if shot == "orbit" else (0.0,)
    base_distance = max(framing_distance(a) for a in angles)

def camera_pose(frame):
    t = ease_in_out(frame_ratio(frame, frames))
    tgt = target.location
    if shot == "orbit":
        return camera_position(-orbit / 2 + orbit * t, base_distance)
    if shot == "push_in":
        return camera_position(0.0, base_distance * (1.15 - 0.25 * t))
    if shot == "pull_out":
        return camera_position(0.0, base_distance * (0.9 + 0.25 * t))
    if shot == "crane":
        return camera_position(0.0, base_distance * 1.1, extent * (0.9 - 0.9 * t))
    if shot == "top_down":
        return Vector((tgt.x, tgt.y - base_distance * 0.25, tgt.z + base_distance * 1.1))
    if shot == "low_angle":
        d = base_distance * 1.05
        return Vector((tgt.x, tgt.y - d, tgt.z - extent * 0.2))
    return camera_position(0.0, base_distance)

# -- animation: keyframe everything, then render the sequence in one pass -----
turn = math.radians(plan["motion"]["turntable_degrees"])
intro = plan["motion"]["intro"]
intro_frames = max(1, int(plan["motion"]["intro_seconds"] * fps))
rest = {p.name: (p.location.copy(), p.rotation_euler.copy()) for p, _ in pivots}

for frame in range(1, frames + 1):
    t = frame_ratio(frame, frames)
    k = ease_out_cubic(min(1.0, (frame - 1) / intro_frames))
    for index, (pivot, _) in enumerate(pivots):
        loc, rot = rest[pivot.name]
        # Stagger multi-asset intros slightly.
        delay = index * 0.15
        k_i = ease_out_cubic(min(1.0, max(0.0, (frame - 1) / intro_frames - delay)))
        pivot.rotation_euler = (rot.x, rot.y, rot.z + turn * ease_in_out(t))
        pivot.keyframe_insert("rotation_euler", frame=frame)
        if intro == "rise":
            pivot.location = (loc.x, loc.y, loc.z - extent * 0.6 * (1.0 - k_i))
            pivot.keyframe_insert("location", frame=frame)
        elif intro == "pop":
            overshoot = 1.0 + 0.12 * math.sin(k_i * math.pi)
            s = max(k_i * overshoot, 1e-4)
            pivot.scale = (s, s, s)
            pivot.keyframe_insert("scale", frame=frame)
    cam.location = camera_pose(frame)
    cam.keyframe_insert("location", frame=frame)

# Constant interpolation between per-frame keys keeps the math above exact.
for obj in [cam] + [p for p, _ in pivots]:
    action = obj.animation_data.action if obj.animation_data else None
    curves = []
    if action is not None:
        if hasattr(action, "fcurves"):
            curves = list(action.fcurves)
        else:  # Blender 5 layered actions
            for layer in action.layers:
                for strip in layer.strips:
                    for bag in strip.channelbags:
                        curves.extend(bag.fcurves)
    for fc in curves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"

scene.frame_set(1)
scene.render.filepath = str(FRAMES_DIR) + "/f" + "#" * PLAN_DIGITS
bpy.ops.render.render(animation=True)
'''

_PLAN_DIGITS_MARKER = "PLAN_DIGITS"
_ARGS_FILE_MARKER = "ARGS_FILE"
_FRAMES_DIR_MARKER = "FRAMES_DIR"


def blender_script_source(plan: Dict[str, Any], frames_dir: Path, args_file: Path) -> str:
    """Materialize the Blender script with plan-specific constants baked in."""
    digits = max(4, len(str(max(1, plan["frames"]))))
    source = _SCRIPT_TEMPLATE
    source = source.replace(_PLAN_DIGITS_MARKER, str(digits))
    source = source.replace(_ARGS_FILE_MARKER, repr(str(args_file.resolve())))
    source = source.replace(_FRAMES_DIR_MARKER, repr(str(frames_dir.resolve())))
    return source


# --------------------------------------------------------------------- overlay
def _rgba(hex_color: str, alpha: int = 255) -> tuple:
    text = hex_color.lstrip("#")
    return (int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16), alpha)


def _overlay_layers(plan: Dict[str, Any]):
    """Build the static 2D layers (chapter chip, label card) once per segment.

    Returns ``(chip_layer, label_layer, label_offset_px)``; either layer may be
    ``None``. Styling mirrors the 2D card renderer so 3D scenes sit naturally
    between 2D scenes.
    """
    from PIL import Image, ImageDraw
    from engine.design.typography import FontFamily, FontStyle, get_font_manager
    from engine.render.visual import _pillow_font

    width, height = plan["width"], plan["height"]
    colors = plan["colors"]
    scale = min(width, height) / 1080.0
    fm = get_font_manager()

    def font(family, style, size):
        return _pillow_font(fm.get_font(family, style, int(size)))

    chip_layer = None
    chapter = plan.get("overlay", {}).get("chapter")
    if chapter and height > width:
        # Portrait: the full-width chapter pill used by the 2D reel cards.
        chip_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(chip_layer)
        reel_scale = width / 1080.0
        margin = int(76 * reel_scale)
        top = int(height * 0.115)
        pill_h = int(58 * reel_scale)
        label_font = font(FontFamily.SANS, FontStyle.SEMIBOLD, 27 * reel_scale)
        text = chapter.upper()
        draw.rounded_rectangle((margin, top, width - margin, top + pill_h), radius=int(30 * reel_scale),
                               fill=_rgba(colors["surface"], 235), outline=_rgba(colors["primary"], 180),
                               width=max(1, int(2 * reel_scale)))
        bb = draw.textbbox((0, 0), text, font=label_font)
        draw.text(((width - (bb[2] - bb[0])) // 2, top + int(14 * reel_scale)), text,
                  font=label_font, fill=_rgba(colors["accent"]))
    elif chapter:
        chip_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(chip_layer)
        margin = int(72 * scale)
        top = int(44 * scale)
        chip_font = font(FontFamily.SANS, FontStyle.MEDIUM, 22 * scale)
        chip_h = int(34 * scale)
        text = chapter.upper()
        chip_w = int(draw.textbbox((0, 0), text, font=chip_font)[2]) + int(28 * scale)
        draw.rounded_rectangle((margin, top, margin + chip_w, top + chip_h), radius=chip_h // 2,
                               fill=_rgba(colors["primary"], 46), outline=_rgba(colors["primary"], 190),
                               width=max(1, int(2 * scale)))
        draw.text((margin + int(14 * scale), top + int(7 * scale)), text, font=chip_font,
                  fill=_rgba(colors["accent"]))

    label_layer, offset = None, 0
    label = plan.get("label")
    if label:
        label_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(label_layer)
        size = 64 * scale * label["size"]
        max_w = int(width * 0.82)
        label_font = font(FontFamily.DISPLAY, FontStyle.BOLD, size)
        while draw.textbbox((0, 0), label["text"], font=label_font)[2] > max_w - int(64 * scale) and size > 24 * scale:
            size -= 2 * scale
            label_font = font(FontFamily.DISPLAY, FontStyle.BOLD, size)
        box = draw.textbbox((0, 0), label["text"], font=label_font)
        text_w, text_h = box[2] - box[0], box[3] - box[1]
        pad_x, pad_y = int(32 * scale), int(22 * scale)
        card_w, card_h = text_w + 2 * pad_x, text_h + 2 * pad_y + int(8 * scale)
        portrait = height > width
        if label["position"] == "above":
            card_top = int(height * (0.12 if portrait else 0.1))
        else:
            card_top = int(height * (0.80 if portrait else 0.78)) - card_h
        left = (width - card_w) // 2
        draw.rounded_rectangle((left, card_top, left + card_w, card_top + card_h),
                               radius=int(20 * scale), fill=_rgba(colors["surface"], 215),
                               outline=_rgba(colors["border"], 200), width=max(1, int(2 * scale)))
        draw.text((left + pad_x - box[0], card_top + pad_y - box[1]), label["text"],
                  font=label_font, fill=_rgba(label["color_hex"]))
        bar_w = int(min(card_w * 0.35, 160 * scale))
        bar_y = card_top + card_h - int(10 * scale)
        draw.rounded_rectangle(((width - bar_w) // 2, bar_y - int(4 * scale), (width + bar_w) // 2, bar_y),
                               radius=int(2 * scale), fill=_rgba(colors["accent"]))
        offset = int(24 * scale)
    return chip_layer, label_layer, offset


def apply_overlays(frame_files: List[Path], plan: Dict[str, Any]) -> None:
    """Composite the 2D chapter chip, label card and progress bar onto frames."""
    from concurrent.futures import ThreadPoolExecutor
    from PIL import Image, ImageChops, ImageDraw

    overlay = plan.get("overlay") or {}
    chip_layer, label_layer, slide = _overlay_layers(plan)
    show_progress = overlay.get("progress", True)
    if chip_layer is None and label_layer is None and not show_progress:
        return
    width, height, fps = plan["width"], plan["height"], plan["fps"]
    total = len(frame_files)
    colors = plan["colors"]
    # The label arrives as the intro settles, over ~0.45 s.
    label_start = (plan["motion"]["intro_seconds"] * 0.6 if plan["motion"]["intro"] != "none" else 0.25) * fps
    label_frames = max(1, int(0.45 * fps))

    def faded(layer, alpha: float):
        if alpha >= 0.999:
            return layer
        a = layer.getchannel("A").point(lambda v: int(v * alpha))
        out = layer.copy()
        out.putalpha(a)
        return out

    def process(index_path):
        index, path = index_path
        frame = Image.open(path).convert("RGBA")
        if chip_layer is not None:
            k = min(1.0, index / max(1, int(0.3 * fps)))
            frame.alpha_composite(faded(chip_layer, k))
        if label_layer is not None:
            k = min(1.0, max(0.0, (index - label_start) / label_frames))
            if k > 0:
                k = 1.0 - (1.0 - k) ** 3
                shift = int(slide * (1.0 - k))
                layer = faded(label_layer, k)
                if shift:
                    layer = ImageChops.offset(layer, 0, shift)
                frame.alpha_composite(layer)
        if show_progress and total > 1:
            draw = ImageDraw.Draw(frame)
            left, right = int(width * 0.055), int(width * 0.945)
            y = int(height * (0.93 if height > width else 0.99))
            bar_h = max(3, height // 240)
            radius = max(2, height // 360)
            progress = index / (total - 1)
            draw.rounded_rectangle((left, y, right, y + bar_h), radius=radius, fill=_rgba(colors["border"]))
            head = left + round((right - left) * progress)
            draw.rounded_rectangle((left, y, head, y + bar_h), radius=radius, fill=_rgba(colors["primary"]))
            knob = max(6, int(height * 0.012))
            draw.ellipse((head - knob // 2, y + bar_h // 2 - knob // 2, head + knob // 2, y + bar_h // 2 + knob // 2),
                         fill=_rgba(colors["accent"]))
        frame.convert("RGB").save(path, compress_level=1)

    workers = max(1, min(8, (os.cpu_count() or 2) // 2))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(process, enumerate(frame_files)))


# ---------------------------------------------------------------------- render
def _blender_env() -> Dict[str, str]:
    """Environment for the Blender child process.

    On hybrid-graphics laptops headless Blender picks the integrated GPU for
    EEVEE, which is ~4x slower. When an NVIDIA driver is present we ask it to
    take the render (PRIME offload). ``VIDEOFORGE_BLENDER_PRIME=0`` disables
    this, ``=1`` forces it.
    """
    env = dict(os.environ)
    mode = env.get("VIDEOFORGE_BLENDER_PRIME", "auto")
    use_prime = mode == "1" or (mode == "auto" and shutil.which("nvidia-smi") is not None)
    if use_prime:
        env.setdefault("__NV_PRIME_RENDER_OFFLOAD", "1")
        env.setdefault("__GLX_VENDOR_LIBRARY_NAME", "nvidia")
        env.setdefault("__VK_LAYER_NV_optimus", "NVIDIA_only")
    return env


def render_blender_segment(
    plan: Dict[str, Any],
    segment_path: Path,
    work_dir: Optional[Path] = None,
    timeout: float = 3600.0,
) -> Path:
    """Render one scene3d segment: Blender PNG frames -> FFV1 .mkv segment."""
    segment_path = Path(segment_path)
    work_dir = Path(work_dir) if work_dir else segment_path.parent / "render3d"
    frames_dir = work_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    for stale in frames_dir.glob("f*.png"):
        stale.unlink()

    args_file = work_dir / "plan.json"
    args_file.write_text(json.dumps(plan), encoding="utf-8")
    script_file = work_dir / "blender_scene.py"
    script_file.write_text(blender_script_source(plan, frames_dir, args_file), encoding="utf-8")

    exe = find_blender_exe()
    cmd = [exe, "--background", "--factory-startup", "--python", str(script_file)]
    log_path = work_dir / "blender.log"
    with open(log_path, "w", encoding="utf-8") as log:
        proc = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, timeout=timeout,
                              env=_blender_env())
    if proc.returncode != 0:
        tail = log_path.read_text(encoding="utf-8", errors="replace")[-2000:]
        raise Render3DError(f"Blender exited with code {proc.returncode}; log tail:\n{tail}")

    frame_files = sorted(frames_dir.glob("f*.png"))
    expected = plan["frames"]
    if len(frame_files) != expected:
        raise Render3DError(
            f"Blender produced {len(frame_files)} frames, expected {expected}; see {log_path}")

    apply_overlays(frame_files, plan)

    from engine.render.frames import _encode_frames_to_video
    _encode_frames_to_video([str(p) for p in frame_files], str(segment_path),
                            plan["fps"], "medium", 18, plan["width"], plan["height"])
    return segment_path


__all__ = [
    "Render3DError", "ResolvedAsset", "CAMERA_SHOTS", "LIGHTING_PRESETS", "ENGINES",
    "INTRO_MOVES", "MAX_ASSETS", "list_cache_assets", "resolve_asset_ref",
    "plan_scene3d", "asset_fingerprint", "find_blender_exe",
    "blender_script_source", "render_blender_segment",
]
