"""Shared building blocks for viz3d templates (nodes, edges, cards, badges)."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence

from ..builder import Builder, fit_size, wrap
from ..icons import guess_icon, resolve_icon
from ..style import is_hex, material_for


def pick_icon(item: Dict[str, Any], auto: bool) -> Optional[str]:
    """Explicit icon, else (when ``auto``) a guess from the label."""
    icon = item.get("icon")
    if icon:
        path = resolve_icon(str(icon))
        if path:
            return str(path)
    if auto:
        path = guess_icon(str(item.get("label", "")) + " " + str(item.get("detail", "")))
        return str(path) if path else None
    return None


def item_color(b: Builder, item: Dict[str, Any], i: int, mono: bool = False) -> str:
    c = item.get("color")
    if is_hex(c):
        return c
    pal = b.style["palette"]
    return pal[0] if mono else pal[i % len(pal)]


def node(b: Builder, name: str, label: str, loc: Sequence[float], color: str, radius: float = 0.38,
         icon: Optional[str] = None, label_mode: str = "auto", label_size: float = 0.24,
         billboard: bool = False) -> Dict[str, Optional[str]]:
    """A node token: a glossy coin facing the camera, text or icon on its face.

    ``label_mode``: "face" (text on the coin), "below" (label under it) or
    "auto" (face for short labels without an icon, below otherwise).
    Returns ids: body, face (text/icon on the coin), label (text under it).
    """
    x, y, z = loc
    if label_mode == "auto":
        label_mode = "face" if (not icon and len(label) <= 4) else "below"
    body = b.add("cylinder", name, loc=[x, y, z], rot=[90, 0, 0], radius=radius, height=radius * 0.55,
                 color=color, material=material_for(b.style, "solid"), emission=0.12, bevel=radius * 0.18,
                 billboard=billboard)
    face = None
    front = y - radius * 0.29
    if icon:
        face = b.add("icon", name + "_icon", svg=icon, size=radius * 1.15, loc=[x, front - 0.01, z],
                     color="#ffffff", material="text", emission=0.8, billboard=billboard)
    else:
        # Long labels go under the coin; the face shows the initial so a node
        # never looks empty.
        glyph = label if label_mode == "face" else (label[:1].upper() if label else "")
        if glyph:
            size = fit_size(glyph, radius * 1.55, radius * 0.78, radius * 0.35)
            face = b.text(name + "_face", glyph, [x, front - 0.01, z], size=size, color="#ffffff",
                          billboard=billboard)
    lab = None
    if label_mode == "below" and label:
        text = wrap(label, 12, 2)
        lab = b.text(name + "_label", text, [x, y - 0.05, z - radius - 0.12], size=fit_size(text, 2.2, label_size),
                     color=b.style["text"], valign="top", billboard=billboard)
    return {"body": body, "face": face, "label": lab}


def reveal_node(b: Builder, ids: Dict[str, Optional[str]], frame: int) -> None:
    b.anim(ids["body"], "pop", frame, b.timing.seconds(0.45))
    if ids.get("face"):
        b.anim(ids["face"], "pop", frame + b.timing.seconds(0.12), b.timing.seconds(0.4))
    if ids.get("label"):
        b.anim(ids["label"], "rise", frame + b.timing.seconds(0.15), b.timing.seconds(0.4), distance=0.2)


def highlight_node(b: Builder, ids: Dict[str, Optional[str]], frame: int, loc: Sequence[float],
                   radius: float = 0.38, ring: bool = True, color: Optional[str] = None) -> None:
    color = color or b.style["highlight"]
    b.anim(ids["body"], "highlight", frame, b.timing.seconds(0.4), color=color, emission=0.15)
    b.anim(ids["body"], "pulse", frame, b.timing.seconds(0.5), amp=0.12)
    if ids.get("face"):
        # Bright highlight colors need dark glyphs to stay readable.
        b.anim(ids["face"], "color", frame, b.timing.seconds(0.4), color="#10131f", emission=0.0)
    if ring:
        r = b.add("torus", ids["body"] + "_ring", loc=[loc[0], loc[1] + 0.02, loc[2]], rot=[90, 0, 0],
                  radius=radius * 1.32, thickness=radius * 0.06, color=color, material="neon", emission=3.5,
                  frame=False)
        b.anim(r, "pop", frame, b.timing.seconds(0.4))
        b.anim(r, "pulse", frame + b.timing.seconds(0.4), b.timing.seconds(0.7), amp=0.15)


def visit_node(b: Builder, ids: Dict[str, Optional[str]], frame: int, color: Optional[str] = None) -> None:
    """After a highlight: settle into the "visited" color.

    Face text/icon stays dark on a light visited color, white otherwise, so
    a visited node's label is always readable.
    """
    from ..style import luminance
    color = color or b.style["visited"]
    b.anim(ids["body"], "color", frame, b.timing.seconds(0.35), color=color, emission=0.15)
    if ids.get("face"):
        face = "#10131f" if luminance(color) > 0.35 else "#ffffff"
        b.anim(ids["face"], "color", frame, b.timing.seconds(0.35), color=face, emission=0.0 if face != "#ffffff" else 0.85)


def edge_points(a: Sequence[float], c: Sequence[float], ra: float, rc: float, bend: float = 0.0) -> List[List[float]]:
    """Segment between two node centers, trimmed to their rims (optionally bent)."""
    d = [c[i] - a[i] for i in range(3)]
    L = math.sqrt(sum(v * v for v in d)) or 1.0
    u = [v / L for v in d]
    p0 = [a[i] + u[i] * ra for i in range(3)]
    p1 = [c[i] - u[i] * rc for i in range(3)]
    if not bend:
        return [p0, p1]
    mid = [(p0[i] + p1[i]) / 2 for i in range(3)]
    # Bend sideways in the board plane (perpendicular in X-Z).
    perp = [-u[2], 0.0, u[0]]
    mid = [mid[i] + perp[i] * bend * L for i in range(3)]
    pts = []
    for k in range(9):
        t = k / 8
        pts.append([(1 - t) ** 2 * p0[i] + 2 * (1 - t) * t * mid[i] + t * t * p1[i] for i in range(3)])
    return pts


def badge(b: Builder, name: str, text: str, loc: Sequence[float], color: str, size: float = 0.17) -> List[str]:
    """Small numbered circle (e.g. visit order)."""
    disc = b.add("cylinder", name, loc=list(loc), rot=[90, 0, 0], radius=size * 1.05, height=0.06,
                 color=color, material="glossy", emission=0.6, bevel=0.02)
    t = b.text(name + "_t", text, [loc[0], loc[1] - 0.045, loc[2]], size=size * 1.05,
               color="#0b0d18" if b.style["dark"] else "#ffffff")
    return [disc, t]


def packet(b: Builder, name: str, path: Sequence[Sequence[float]], start: int, dur: int,
           color: Optional[str] = None, radius: float = 0.075) -> str:
    """A glowing dot that travels along a path, appearing and vanishing at the ends."""
    color = color or b.style["highlight"]
    pid = b.add("sphere", name, loc=list(path[0]), radius=radius, color=color, material="neon",
                emission=6.0, frame=False, no_shadow=True)
    b.anim(pid, "pop", start, b.timing.seconds(0.15))
    b.anim(pid, "move", start, dur, path=[list(p) for p in path])
    b.anim(pid, "shrink", start + dur, b.timing.seconds(0.15))
    return pid


def card(b: Builder, name: str, title: str, loc: Sequence[float], width: float, color: str,
         detail: str = "", icon: Optional[str] = None, height: Optional[float] = None,
         accent_edge: bool = True) -> Dict[str, Any]:
    """A rounded 3D card: slab, colored edge strip, icon tile and text."""
    x, y, z = loc
    title_size = 0.3
    detail_text = wrap(detail, max(12, int(width / 0.15)), 2) if detail else ""
    h = height or (0.95 if not detail_text else 1.35)
    slab = b.add("box", name, loc=[x, y, z], size=[width, 0.18, h], radius=0.1,
                 color=b.style["surface"], material=material_for(b.style, "panel"))
    ids: Dict[str, Any] = {"slab": slab, "parts": []}
    if accent_edge:
        strip = b.add("box", name + "_edge", loc=[x, y - 0.06, z - h / 2 + 0.035], size=[width * 0.94, 0.1, 0.06],
                      radius=0.025, color=color, material="neon", emission=2.2)
        ids["parts"].append(strip)
    text_x = x
    align = "center"
    if icon:
        tile = b.add("box", name + "_tile", loc=[x - width / 2 + 0.55, y - 0.1, z], size=[0.72, 0.12, 0.72],
                     radius=0.16, color=color, material="glossy", emission=0.15)
        ic = b.add("icon", name + "_icon", svg=icon, size=0.46, loc=[x - width / 2 + 0.55, y - 0.18, z],
                   color="#ffffff", material="text", emission=0.8)
        ids["parts"] += [tile, ic]
        text_x = x - width / 2 + 1.05
        align = "left"
    avail = width - (1.2 if icon else 0.4)
    ttl = wrap(title, max(8, int(avail / (title_size * 0.56))), 2)
    tsize = fit_size(ttl, avail, title_size, 0.18)
    tz = z + (0.17 if detail_text else 0.0)
    t = b.text(name + "_title", ttl, [text_x, y - 0.1, tz], size=tsize, color=b.style["text"], align=align)
    ids["parts"].append(t)
    if detail_text:
        d = b.text(name + "_detail", detail_text, [text_x, y - 0.1, z - 0.25], size=fit_size(detail_text, avail, 0.18, 0.13),
                   color=b.style["text_secondary"], font="regular", align=align)
        ids["parts"].append(d)
    ids["height"] = h
    return ids


def reveal_card(b: Builder, ids: Dict[str, Any], frame: int, kind: str = "pop") -> None:
    if kind == "rise":
        b.anim(ids["slab"], "rise", frame, b.timing.seconds(0.5), distance=0.5)
        for p in ids["parts"]:
            b.anim(p, "rise", frame + b.timing.seconds(0.08), b.timing.seconds(0.5), distance=0.5)
        return
    b.anim(ids["slab"], "pop", frame, b.timing.seconds(0.45), overshoot=1.0)
    for k, p in enumerate(ids["parts"]):
        b.anim(p, "pop", frame + b.timing.seconds(0.1 + 0.04 * k), b.timing.seconds(0.35))


__all__ = ["pick_icon", "item_color", "node", "reveal_node", "highlight_node", "visit_node", "edge_points", "badge",
           "packet", "card", "reveal_card"]
