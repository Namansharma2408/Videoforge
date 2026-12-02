"""Native 3D template library (``*_3d`` templates) rendered with Blender.

Python side: ``plan_viz3d`` (normalize -> layout -> timeline -> JSON plan).
Blender side: ``blender/vf_kit.py`` (geometry, materials, icons, images,
lights, camera framing, bloom). See docs/VIZ3D.md.
"""

from .render import Viz3DError, plan_fingerprint, plan_viz3d, render_still, render_viz3d_segment
from .templates import TEMPLATES_3D


def is_viz3d(template: str) -> bool:
    return template in TEMPLATES_3D


__all__ = ["TEMPLATES_3D", "Viz3DError", "is_viz3d", "plan_viz3d", "plan_fingerprint",
           "render_still", "render_viz3d_segment"]
