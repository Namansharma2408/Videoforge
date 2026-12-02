"""Create an editable master Blender project from approved local templates.

This script only opens files listed in the validated local template catalog. It is
executed with Blender's automatic Python execution disabled.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def _argument(name: str) -> Path:
    values = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    for index, value in enumerate(values):
        if value == name and index + 1 < len(values):
            return Path(values[index + 1])
    raise SystemExit(f"Missing {name}")


def main() -> None:
    import bpy

    plan_path = _argument("--plan")
    output_path = _argument("--out")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    scene = bpy.context.scene
    scene["vf_project_id"] = plan["project_id"]
    scene["vf_style_profile"] = plan["style_profile"]
    scene["vf_source_plan"] = str(plan_path)

    linked = []
    for index, shot in enumerate(plan["shots"], 1):
        blend_path = Path(shot["blend_file"])
        collection_name = shot["collection"]
        with bpy.data.libraries.load(str(blend_path), link=False) as (source, target):
            if collection_name not in source.collections:
                raise RuntimeError(f"{blend_path} does not contain {collection_name}")
            target.collections = [collection_name]
        collection = target.collections[0]
        collection.name = f"SHOT_{index:02d}_{collection.name}"
        collection["vf_shot_id"] = shot["shot_id"]
        collection["vf_template_id"] = shot["template_id"]
        collection.hide_render = True
        scene.collection.children.link(collection)
        linked.append(collection.name)

    if not linked:
        raise RuntimeError("Project plan has no approved Blender shots")
    scene["vf_linked_collections"] = json.dumps(linked)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output_path))
    print(f"PACKAGED {len(linked)} template collections -> {output_path}", flush=True)


if __name__ == "__main__":
    main()

