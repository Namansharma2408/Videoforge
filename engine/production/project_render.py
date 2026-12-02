"""Render one preview image per planned Blender shot from trusted .blend files."""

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

    plan = json.loads(_argument("--plan").read_text(encoding="utf-8"))
    output_dir = _argument("--out")
    output_dir.mkdir(parents=True, exist_ok=True)
    width, height = plan["render"]["resolution"]
    for index, shot in enumerate(plan["shots"], 1):
        bpy.ops.wm.open_mainfile(filepath=shot["blend_file"], load_ui=False, use_scripts=False)
        scene = bpy.context.scene
        scene.render.engine = "BLENDER_EEVEE"
        scene.render.resolution_x = width
        scene.render.resolution_y = height
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.render.filepath = str(output_dir / f"{index:03d}_{shot['template_id'].split('.')[-1]}.png")
        scene.frame_set(1)
        bpy.ops.render.render(write_still=True)
        print(f"RENDERED {shot['shot_id']} -> {scene.render.filepath}", flush=True)


if __name__ == "__main__":
    main()
