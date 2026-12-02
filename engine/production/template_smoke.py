"""Validate and preview every trusted local Blender template.

Run inside Blender:
  blender -b --disable-autoexec --python engine/production/template_smoke.py -- --templates assets/blender_templates --out data/template_smoke
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def _argument(name: str, default: str) -> str:
    values = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    for index, value in enumerate(values):
        if value == name and index + 1 < len(values):
            return values[index + 1]
    return default


def main(template_dir: Path, output_dir: Path) -> int:
    import bpy

    output_dir.mkdir(parents=True, exist_ok=True)
    catalog = json.loads((template_dir / "catalog.json").read_text(encoding="utf-8"))
    results = []
    for record in catalog["templates"]:
        blend_path = template_dir / record["blend_file"]
        entry = {"id": record["id"], "blend_file": str(blend_path), "passed": False, "errors": []}
        if not blend_path.is_file():
            entry["errors"].append("missing blend file")
            results.append(entry)
            continue
        bpy.ops.wm.open_mainfile(filepath=str(blend_path), load_ui=False, use_scripts=False)
        collection = bpy.data.collections.get(record["collection"])
        if collection is None:
            entry["errors"].append("named template collection is missing")
        elif collection.get("vf_template_id") != record["id"]:
            entry["errors"].append("template collection ID does not match catalog")
        elif not collection.objects:
            entry["errors"].append("template collection has no objects")
        if bpy.context.scene.camera is None:
            entry["errors"].append("scene camera is missing")
        if not [obj for obj in bpy.context.scene.objects if obj.type == "LIGHT"]:
            entry["errors"].append("scene lights are missing")
        if not [material for material in bpy.data.materials if material.use_nodes]:
            entry["errors"].append("node materials are missing")
        scene = bpy.context.scene
        scene.render.engine = "BLENDER_EEVEE"
        scene.render.resolution_x = 240
        scene.render.resolution_y = 426
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.render.filepath = str(output_dir / f"{record['id'].replace('.', '_')}.png")
        scene.frame_set(1)
        if not entry["errors"]:
            bpy.ops.render.render(write_still=True)
            if not Path(scene.render.filepath).is_file():
                entry["errors"].append("preview render was not written")
        entry["passed"] = not entry["errors"]
        results.append(entry)
        print(f"SMOKE {record['id']}: {'PASS' if entry['passed'] else 'FAIL'}", flush=True)
    report = {"templates": results, "passed": sum(item["passed"] for item in results), "total": len(results)}
    (output_dir / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0 if report["passed"] == report["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main(Path(_argument("--templates", "assets/blender_templates")), Path(_argument("--out", "data/template_smoke"))))

