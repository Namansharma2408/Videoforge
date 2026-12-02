"""Concept templates: flow/pipeline, icon hero, compare, timeline, image gallery, surface."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

from ..builder import Builder, fit_size, wrap
from ..icons import guess_icon, resolve_icon
from ..images import resolve_image
from ..normalize import as_bool, as_items, as_nodes_edges, as_number, label_of
from ..style import material_for, mix
from .common import card, item_color, packet, pick_icon, reveal_card


def _focus_targets(b: Builder, c: Dict[str, Any]):
    targets = [(cue.frame, cue.args.get("item", cue.args.get("index", cue.args.get("id"))))
               for cue in b.cue_frames({"focus_item", "highlight"})]
    if not targets and c.get("highlight") not in (None, "", False):
        targets = [(b.timing.focus_start, c["highlight"])]
    return targets


def _match(items: List[Dict[str, Any]], ref: Any) -> Optional[int]:
    if isinstance(ref, (int, float)) and not isinstance(ref, bool):
        i = int(ref)
        return i if 0 <= i < len(items) else None
    text = str(ref).strip().lower()
    for i, it in enumerate(items):
        if it["label"].lower() == text:
            return i
    for i, it in enumerate(items):
        if text and text in it["label"].lower():
            return i
    return None


# ------------------------------------------------------------------- flow
def build_flow(b: Builder, c: Dict[str, Any]) -> None:
    items = as_items(c.get("steps") or c.get("items") or c.get("nodes") or [], max_items=6)
    if not items:
        items = as_items(["Client", "API", "Database"])
    n = len(items)
    auto_icons = as_bool(c.get("icons"), True)
    vertical = b.portrait if c.get("direction") in (None, "auto") else str(c.get("direction")).lower() in {"down", "vertical"}
    has_detail = any(it["detail"] for it in items)
    if vertical:
        width = 4.6
        gap = 0.85
        h = 1.35 if has_detail else 1.0
        pos = [[0.0, 0.0, -i * (h + gap)] for i in range(n)]
    else:
        width = 2.9 if n <= 4 else 2.4
        gap = 0.9
        h = 1.6 if has_detail else 1.25
        span = n * width + (n - 1) * gap
        pos = [[-span / 2 + width / 2 + i * (width + gap), 0.0, 0.0] for i in range(n)]
    starts = b.stagger(n)
    override = b.reveal_override()
    if override:
        starts = [override + i * b.timing.seconds(0.2) for i in range(n)]
    cards = []
    for i, it in enumerate(items):
        color = item_color(b, it, i)
        icon = pick_icon(it, auto_icons)
        if vertical:
            ids = card(b, f"step_{i}", it["label"], pos[i], width, color, detail=it["detail"], icon=icon, height=h)
        else:
            ids = _vertical_card(b, f"step_{i}", it, pos[i], width, h, color, icon)
        reveal_card(b, ids, starts[i])
        if as_bool(c.get("numbered"), False):
            num = b.text(f"step_num_{i}", str(i + 1), [pos[i][0] + (width / 2 - 0.25), -0.2, pos[i][2] + h / 2 - 0.25],
                         size=0.24, color=color, font="mono")
            b.anim(num, "pop", starts[i], b.timing.seconds(0.3))
        cards.append(ids)
    arrows = []
    for i in range(n - 1):
        a, d = pos[i], pos[i + 1]
        if vertical:
            pts = [[a[0], -0.05, a[2] - h / 2 - 0.08], [d[0], -0.05, d[2] + h / 2 + 0.08]]
        else:
            pts = [[a[0] + width / 2 + 0.06, -0.05, a[2]], [d[0] - width / 2 - 0.06, -0.05, d[2]]]
        frame = starts[i + 1] - b.timing.seconds(0.15)
        tid, hid = b.arrow(f"flow_arrow_{i}", pts, radius=0.03, color=b.style["edge_color"], head=0.12,
                           material=material_for(b.style, "edge"), emission=1.5, start=frame,
                           dur=b.timing.seconds(0.35))
        arrows.append(pts)
    # Packets keep flowing through the whole pipeline after the reveal.
    if as_bool(c.get("packets"), True) and n > 1:
        full = []
        for i, pts in enumerate(arrows):
            full.extend(pts)
        hop = b.timing.seconds(0.55)
        t = b.timing.reveal_end + b.timing.seconds(0.3)
        k = 0
        while t + hop * (n - 1) < b.timing.total - 2 and k < 6:
            for i, pts in enumerate(arrows):
                packet(b, f"flow_pkt_{k}_{i}", pts, t + i * hop, int(hop * 0.8))
            t += int(hop * 1.6)
            k += 1
    for frame, ref in _focus_targets(b, c):
        i = _match(items, ref)
        if i is None:
            continue
        ids = cards[i]
        b.anim(ids["slab"], "highlight", frame, b.timing.seconds(0.4), color=mix(b.style["surface"], b.style["primary"], 0.22),
               emission=0.12)
        b.anim(ids["slab"], "pulse", frame, b.timing.seconds(0.5), amp=0.05)
        for k, p in enumerate(ids["parts"]):
            b.anim(p, "pulse", frame, b.timing.seconds(0.5), amp=0.05)
            if k == 0:  # the neon edge strip
                b.anim(p, "highlight", frame, b.timing.seconds(0.4), color=b.style["highlight"], emission=4.0)
    zs = [p[2] for p in pos]
    xs = [p[0] for p in pos]
    b.ambient_dust([0, 0, (min(zs) + max(zs)) / 2], max(max(xs) - min(xs) + width, max(zs) - min(zs) + 2, 3))
    b.set_camera(azimuth=-14 if not vertical else -18, elevation=10, orbit=12)
    b.style["floor_gap"] = 0.4


def _vertical_card(b: Builder, name: str, it: Dict[str, Any], loc, width: float, h: float, color: str,
                   icon: Optional[str]) -> Dict[str, Any]:
    """Card with the icon tile on top and the label under it (row layouts)."""
    x, y, z = loc
    slab = b.add("box", name, loc=[x, y, z], size=[width, 0.18, h + (0.75 if icon else 0)], radius=0.12,
                 color=b.style["surface"], material=material_for(b.style, "panel"))
    full_h = h + (0.75 if icon else 0)
    parts = []
    strip = b.add("box", name + "_edge", loc=[x, y - 0.06, z - full_h / 2 + 0.035], size=[width * 0.92, 0.1, 0.06],
                  radius=0.025, color=color, material="neon", emission=2.2)
    parts.append(strip)
    top = z + full_h / 2
    if icon:
        tile = b.add("box", name + "_tile", loc=[x, y - 0.1, top - 0.62], size=[0.86, 0.12, 0.86], radius=0.2,
                     color=color, material="glossy", emission=0.15)
        ic = b.add("icon", name + "_icon", svg=icon, size=0.54, loc=[x, y - 0.18, top - 0.62], color="#ffffff",
                   material="text", emission=0.8)
        parts += [tile, ic]
        ty = top - 1.35
    else:
        ty = z + 0.15
    label = wrap(it["label"], 12, 2)
    t = b.text(name + "_title", label, [x, y - 0.1, ty], size=fit_size(label, width - 0.35, 0.3, 0.17), color=b.style["text"])
    parts.append(t)
    if it.get("detail"):
        d = wrap(it["detail"], 16, 2)
        parts.append(b.text(name + "_detail", d, [x, y - 0.1, ty - 0.45], size=fit_size(d, width - 0.35, 0.19, 0.13),
                            color=b.style["text_secondary"], font="regular"))
    return {"slab": slab, "parts": parts, "height": full_h}


# --------------------------------------------------------------- icon hero
def build_icon_hero(b: Builder, c: Dict[str, Any]) -> None:
    label = str(c.get("label") or c.get("term") or c.get("text") or "")
    icon = resolve_icon(c.get("icon")) if c.get("icon") else None
    if icon is None:
        icon = guess_icon(label + " " + str(c.get("title") or "")) or resolve_icon("sparkles")
    color = c.get("color") if isinstance(c.get("color"), str) and c["color"].startswith("#") else b.style["primary"]
    S = 2.2
    tile = b.add("box", "hero_tile", loc=[0, 0, 0], size=[S, 0.5, S], radius=0.42, color=color,
                 material="glossy", emission=0.2)
    ic = b.add("icon", "hero_icon", svg=str(icon), size=S * 0.6, loc=[0, -0.3, 0], color="#ffffff",
               material="text", emission=1.0, stroke=2.2)
    start = b.timing.reveal_start
    for oid in (tile, ic):
        b.anim(oid, "pop", start, b.timing.seconds(0.6), overshoot=2.0)
        b.anim(oid, "float", 1, b.timing.total, amp=0.06, period=4.0)
    ring = b.add("torus", "hero_ring", loc=[0, 0.25, 0], rot=[90, 0, 0], radius=S * 0.95, thickness=0.03,
                 color=color, material="neon", emission=3.0, frame=False)
    b.anim(ring, "pop", start + b.timing.seconds(0.25), b.timing.seconds(0.6))
    ring2 = b.add("torus", "hero_ring2", loc=[0, 0.35, 0], rot=[90, 0, 0], radius=S * 1.2, thickness=0.012,
                  color=b.style["accent"], material="neon", emission=2.0, frame=False)
    b.anim(ring2, "pop", start + b.timing.seconds(0.4), b.timing.seconds(0.6))
    # Satellites: related concepts orbit-placed around the hero.
    sats = as_items(c.get("related") or c.get("items") or [], max_items=6)
    R = S * 1.2
    starts = b.stagger(len(sats), start + b.timing.seconds(0.6)) if sats else []
    sat_ids: List[Any] = []
    for i, it in enumerate(sats):
        a = math.pi / 2 + 2 * math.pi * i / len(sats) + (math.pi / len(sats) if len(sats) % 2 == 0 else 0)
        x, z = R * math.cos(a), R * math.sin(a)
        sic = pick_icon(it, True) or str(resolve_icon("circle"))
        scol = item_color(b, it, i + 1)
        st = b.add("box", f"sat_{i}", loc=[x, -0.2, z], size=[0.8, 0.22, 0.8], radius=0.2, color=scol,
                   material="glossy", emission=0.15)
        si = b.add("icon", f"sat_icon_{i}", svg=sic, size=0.5, loc=[x, -0.33, z], color="#ffffff", material="text",
                   emission=0.8)
        sl = b.text(f"sat_label_{i}", wrap(it["label"], 12, 2), [x, -0.3, z - 0.62], size=0.22, color=b.style["text"],
                    valign="top")
        for oid in (st, si):
            b.anim(oid, "pop", starts[i], b.timing.seconds(0.4))
            b.anim(oid, "float", 1, b.timing.total, amp=0.05, period=3.0 + i * 0.4, phase=i)
        sat_ids.append((st, si, scol))
        b.anim(sl, "fade_in", starts[i] + b.timing.seconds(0.15), b.timing.seconds(0.4))
        link = b.tube(f"sat_link_{i}", [[x * 0.62, 0.05, z * 0.62], [x * 0.82, 0.05, z * 0.82]], radius=0.012,
                      color=scol, material="neon", emission=1.5, frame=False)
        b.anim(link, "draw", starts[i], b.timing.seconds(0.3))
    if label:
        lz = -S / 2 - 0.55 if not sats else -R - 1.15
        text = wrap(label, 18, 2)
        lt = b.text("hero_label", text, [0, -0.3, lz], size=fit_size(text, 5.0, 0.55, 0.3), color=b.style["text"],
                    valign="top")
        b.anim(lt, "rise", start + b.timing.seconds(0.5), b.timing.seconds(0.5), distance=0.3)
        caption = str(c.get("caption") or c.get("meaning") or "")
        if caption:
            ct = wrap(caption, 30, 3)
            cap = b.text("hero_caption", ct, [0, -0.3, lz - 0.75 * text.count("\n") - 0.75], size=0.26,
                         color=b.style["text_secondary"], font="regular", valign="top")
            b.anim(cap, "fade_in", start + b.timing.seconds(0.9), b.timing.seconds(0.5))
    for frame, ref in _focus_targets(b, c):
        idx = _match(sats, ref) if sats and ref is not None else None
        if idx is None:
            b.anim(tile, "pulse", frame, b.timing.seconds(0.6), amp=0.1)
            b.anim(ring, "flash", frame, b.timing.seconds(0.6), emission=5)
            continue
        # A named related concept lights up; the hero answers with a soft pulse.
        st, si, _ = sat_ids[idx]
        b.anim(st, "color", frame, b.timing.seconds(0.35), color=b.style["highlight"], emission=0.35)
        for oid in (st, si):
            b.anim(oid, "pulse", frame, b.timing.seconds(0.6), amp=0.22)
        b.anim(ring, "flash", frame, b.timing.seconds(0.6), emission=4)
    b.ambient_dust([0, 0, 0], 4, count=60)
    b.set_camera(azimuth=-8, elevation=6, orbit=16, move="drift", dof=False)
    b.style["floor_gap"] = 0.6


# ----------------------------------------------------------------- compare
def build_compare(b: Builder, c: Dict[str, Any]) -> None:
    sides = []
    for key, fallback in (("left", "Option A"), ("right", "Option B")):
        raw = c.get(key) or {}
        if isinstance(raw, str):
            raw = {"label": raw}
        it = dict(raw)
        it["label"] = label_of(raw, fallback)
        pts = raw.get("points") or raw.get("pros") or raw.get("items") or []
        it["points"] = [label_of(p) for p in (pts if isinstance(pts, list) else [pts])][:3]
        it["value_num"] = as_number(raw.get("value")) if raw.get("value") is not None else None
        sides.append(it)
    winner = str(c.get("winner") or "").lower()
    win_idx = 0 if winner in {"left", "0", sides[0]["label"].lower()} else 1 if winner in {"right", "1", sides[1]["label"].lower()} else None
    X = 1.75 if b.portrait else 2.6
    pal = b.style["palette"]
    cols = [sides[0].get("color") or pal[0], sides[1].get("color") or (pal[1] if len(pal) > 1 else pal[0])]
    start = b.timing.reveal_start
    vals = [s["value_num"] for s in sides]
    has_vals = all(v is not None for v in vals) and max(vals) > 0
    side_ids = []
    for k, s in enumerate(sides):
        x = -X if k == 0 else X
        f = start + k * b.timing.seconds(0.5)
        ped_h = 0.5 + (1.6 * s["value_num"] / max(vals) if has_vals else 0.0)
        ped = b.add("cylinder", f"pedestal_{k}", loc=[x, 0, 0], radius=1.05, height=ped_h, anchor="bottom",
                    color=b.style["surface"], material=material_for(b.style, "panel"), bevel=0.06)
        rim = b.add("torus", f"pedestal_rim_{k}", loc=[x, 0, ped_h], radius=1.02, thickness=0.025, color=cols[k],
                    material="neon", emission=2.5)
        b.anim(ped, "grow", f, b.timing.seconds(0.6))
        b.anim(rim, "pop", f + b.timing.seconds(0.4), b.timing.seconds(0.4))
        icon = pick_icon(s, True) or str(resolve_icon("box"))
        tz = ped_h + 0.95
        tile = b.add("box", f"tile_{k}", loc=[x, 0, tz], size=[1.3, 0.34, 1.3], radius=0.28, color=cols[k],
                     material="glossy", emission=0.18)
        ic = b.add("icon", f"tile_icon_{k}", svg=icon, size=0.8, loc=[x, -0.2, tz], color="#ffffff", material="text",
                   emission=0.9)
        for oid in (tile, ic):
            b.anim(oid, "drop", f + b.timing.seconds(0.3), b.timing.seconds(0.6), distance=1.5)
            b.anim(oid, "float", 1, b.timing.total, amp=0.04, period=3.5 + k)
        label = wrap(s["label"], 14, 2)
        lt = b.text(f"side_label_{k}", label, [x, -1.15, -0.25], size=fit_size(label, 2.6, 0.36, 0.2),
                    color=b.style["text"], valign="top")
        b.anim(lt, "rise", f + b.timing.seconds(0.4), b.timing.seconds(0.4))
        if has_vals or s.get("value") is not None:
            vt = b.text(f"side_value_{k}", str(s.get("value")), [x, -1.1, ped_h * 0.5], size=0.34, color=cols[k])
            b.anim(vt, "pop", f + b.timing.seconds(0.6), b.timing.seconds(0.3))
        for j, p in enumerate(s["points"]):
            pz = -0.95 - 0.42 * j - 0.4 * label.count("\n")
            pt = b.text(f"side_point_{k}_{j}", "• " + wrap(p, 18, 1), [x, -1.15, pz], size=0.2,
                        color=b.style["text_secondary"], font="regular")
            b.anim(pt, "fade_in", b.timing.reveal_end + j * b.timing.seconds(0.3) + k * b.timing.seconds(0.15),
                   b.timing.seconds(0.35))
        side_ids.append((ped, tile, ic, rim, tz, x))
    vs = b.text("vs", str(c.get("vs_text") or "VS"), [0, -0.4, 1.4], size=0.6, color=b.style["accent"])
    b.anim(vs, "pop", start + b.timing.seconds(0.9), b.timing.seconds(0.4), overshoot=2.5)
    if win_idx is not None:
        frame = b.timing.focus_start
        ped, tile, ic, rim, tz, x = side_ids[win_idx]
        for oid in (tile, ic):
            b.anim(oid, "slide", frame, b.timing.seconds(0.5), offset=[0, 0, 0.35], persist=True)
            b.anim(oid, "pulse", frame, b.timing.seconds(0.5), amp=0.1)
        b.anim(rim, "flash", frame, b.timing.seconds(0.8), emission=6)
        trophy = b.add("icon", "winner_icon", svg=str(resolve_icon("trophy")), size=0.6, loc=[x, -0.2, tz + 1.25],
                       color=b.style["highlight"], material="neon", emission=3.0)
        b.anim(trophy, "pop", frame + b.timing.seconds(0.3), b.timing.seconds(0.4))
        loser = side_ids[1 - win_idx]
        b.anim(loser[1], "dim", frame, b.timing.seconds(0.5), color=mix(cols[1 - win_idx], b.style["background"], 0.5))
    for frame, ref in _focus_targets(b, c):
        if not b.cue_frames({"focus_item", "highlight"}) and win_idx is not None:
            break  # content highlight + winner: the winner reveal already covers it
        text = str(ref).strip().lower()
        k = 0 if text in {"left", "0", sides[0]["label"].lower()} else 1 if text in {"right", "1", sides[1]["label"].lower()} else None
        if k is None:
            continue
        ped, tile, ic, rim, tz, x = side_ids[k]
        for oid in (tile, ic):
            b.anim(oid, "slide", frame, b.timing.seconds(0.5), offset=[0, 0, 0.3], persist=True)
            b.anim(oid, "pulse", frame, b.timing.seconds(0.5), amp=0.1)
        b.anim(tile, "color", frame, b.timing.seconds(0.4), color=b.style["highlight"], emission=0.3)
        b.anim(rim, "flash", frame, b.timing.seconds(0.8), emission=6)
        other = side_ids[1 - k]
        b.anim(other[1], "dim", frame, b.timing.seconds(0.5), color=mix(cols[1 - k], b.style["background"], 0.45))
    b.ambient_dust([0, 0, 1], 4)
    b.set_camera(azimuth=0, elevation=12, orbit=14, frame_points=[[0, -1.2, -1.9]])
    b.style["floor_gap"] = 0.0


# ---------------------------------------------------------------- timeline
def build_timeline(b: Builder, c: Dict[str, Any]) -> None:
    events = as_items(c.get("events") or c.get("items") or [], max_items=7)
    for ev, raw in zip(events, (c.get("events") or c.get("items") or [])):
        if isinstance(raw, dict):
            ev["when"] = str(raw.get("date") or raw.get("year") or raw.get("when") or raw.get("time") or "")
        else:
            text = str(raw)
            if ":" in text:
                when, _, rest = text.partition(":")
                ev["when"], ev["label"] = when.strip(), rest.strip()
    if not events:
        events = [{"label": "Start", "when": "2020", "detail": ""}, {"label": "Today", "when": "2025", "detail": ""}]
    n = len(events)
    vertical = b.portrait
    gap = 1.55 if vertical else 2.3
    L = (n - 1) * gap
    auto_icons = as_bool(c.get("icons"), True)
    if vertical:
        rail = [[0, 0.1, L / 2 + 0.6], [0, 0.1, -L / 2 - 0.6]]
        pos = [[0, 0.1, L / 2 - i * gap] for i in range(n)]
    else:
        rail = [[-L / 2 - 0.8, 0.1, 0], [L / 2 + 0.8, 0.1, 0]]
        pos = [[-L / 2 + i * gap, 0.1, 0] for i in range(n)]
    start = b.timing.reveal_start
    rid = b.tube("rail", rail, radius=0.04, color=b.style["primary"], material="neon", emission=2.0)
    b.anim(rid, "draw", start, max(b.timing.seconds(1.0), b.timing.reveal_end - start))
    starts = b.stagger(n, start + b.timing.seconds(0.2))
    for i, ev in enumerate(events):
        p = pos[i]
        color = item_color(b, ev, i)
        dot = b.add("sphere", f"ev_dot_{i}", loc=p, radius=0.16, color=color, material="glossy", emission=0.6)
        halo = b.add("torus", f"ev_halo_{i}", loc=[p[0], p[1] - 0.02, p[2]], rot=[90, 0, 0], radius=0.27, thickness=0.018,
                     color=color, material="neon", emission=2.5, frame=False)
        b.anim(dot, "pop", starts[i], b.timing.seconds(0.35))
        b.anim(halo, "pop", starts[i] + b.timing.seconds(0.1), b.timing.seconds(0.4))
        side = 1 if i % 2 == 0 else -1
        icon = pick_icon(ev, auto_icons)
        if vertical:
            cx = side * 1.75
            ids = card(b, f"ev_card_{i}", ev["label"], [cx, 0.0, p[2]], 2.6, color, detail=ev.get("detail", ""),
                       icon=None, height=1.0 if not ev.get("detail") else 1.3)
            when_loc = [-side * 0.65, -0.1, p[2]]
            when_align = "right" if side > 0 else "left"
            when_loc[0] = -side * 0.4
        else:
            cz = side * 1.35
            ids = card(b, f"ev_card_{i}", ev["label"], [p[0], 0.0, cz], 2.0, color, detail=ev.get("detail", ""),
                       icon=None, height=1.0 if not ev.get("detail") else 1.3)
            when_loc = [p[0], -0.1, -side * 0.55]
            when_align = "center"
        reveal_card(b, ids, starts[i] + b.timing.seconds(0.1), kind="rise")
        if ev.get("when"):
            wt = b.text(f"ev_when_{i}", ev["when"], when_loc, size=0.3, color=color, font="mono", align=when_align)
            b.anim(wt, "fade_in", starts[i], b.timing.seconds(0.35))
        if icon and not vertical:
            pass
    for frame, ref in _focus_targets(b, c):
        i = _match(events, ref)
        if i is None:
            continue
        b.anim(f"ev_dot_{i}", "pulse", frame, b.timing.seconds(0.6), amp=0.5)
        b.anim(f"ev_halo_{i}", "flash", frame, b.timing.seconds(0.8), emission=6)
    b.ambient_dust([0, 0, 0], max(L, 3))
    b.set_camera(azimuth=-10 if vertical else -14, elevation=10, orbit=12)
    b.style["floor_gap"] = 0.5


# ------------------------------------------------------------- image gallery
def build_image_gallery(b: Builder, c: Dict[str, Any]) -> None:
    raw = c.get("images") or c.get("items") or []
    if isinstance(raw, (str, dict)):
        raw = [raw]
    items = []
    for r in raw[:6]:
        src = r.get("src") or r.get("image") or r.get("path") or r.get("icon") if isinstance(r, dict) else r
        caption = (r.get("caption") or r.get("label") or "") if isinstance(r, dict) else ""
        color = b.style["palette"][len(items) % len(b.style["palette"])]
        found = resolve_image(str(src), tile_color=color, max_edge=b.texture_limit) if src else None
        if found is None:
            b.notes.append(f"image {src!r} could not be resolved; skipped")
            continue
        items.append({"path": str(found[0]), "w": found[1], "h": found[2], "caption": str(caption),
                      "is_icon": found[0].suffix == ".png" and "viz3d_images" in found[0].parts and not found[0].name.startswith("preview_")})
    if not items:
        found = resolve_image("img:local/placeholder") or resolve_image("image")
        items = [{"path": str(found[0]), "w": found[1], "h": found[2], "caption": "", "is_icon": False}] if found else []
    n = len(items)
    layout = str(c.get("layout", "auto")).lower()
    if layout == "auto":
        if n == 1:
            layout = "single"
        elif b.portrait:
            layout = "column" if n == 2 else "grid"
        else:
            layout = "fan" if n <= 5 else "grid"
    cols = 1 if layout in {"single", "column"} else (2 if (b.portrait or n == 4) else 3)
    H = {"single": 3.2, "column": 2.3}.get(layout, 1.9 if layout == "grid" else 2.2)
    starts = b.stagger(n)
    cards = []
    for i, it in enumerate(items):
        aspect = it["w"] / max(1, it["h"])
        h = H
        w = min(H * aspect, H * 1.6)
        if w < H * aspect:
            h = w / aspect
        cap_space = 0.6 if any(x["caption"] for x in items) else 0.15
        if layout == "fan":
            spread = 24 if n > 1 else 0
            ang = (i - (n - 1) / 2) * spread
            r = 5.0
            loc = [r * math.sin(math.radians(ang)), r * (1 - math.cos(math.radians(ang))), 0]
            rot = [0, 0, -ang]
        else:
            gx, gz = i % cols, i // cols
            rows = (n + cols - 1) // cols
            cell_w = H * 1.6 + 0.4 if cols > 1 else 0
            # Center a short last row.
            in_row = min(cols, n - gz * cols)
            x = (gx - (in_row - 1) / 2) * min(cell_w, max(w, H) + 0.45)
            z = ((rows - 1) / 2 - gz) * (H + cap_space + 0.35)
            loc, rot = [x, 0, z], [0, 0, 0]
        img = b.add("image", f"image_{i}", path=it["path"], width=w, height=h, loc=loc, rot=rot,
                    radius=0.12, border=0.05, frame_color=b.style["surface"], brightness=1.0)
        b.anim(img, "rise", starts[i], b.timing.seconds(0.6), distance=0.6)
        b.anim(img, "float", 1, b.timing.total, amp=0.04, period=4 + i * 0.5, phase=i)
        if it["caption"]:
            cap_loc = [loc[0], loc[1] - 0.12, loc[2] - h / 2 - 0.3]
            text = wrap(it["caption"], 20, 2)
            cap = b.text(f"caption_{i}", text, cap_loc, size=fit_size(text, max(w, 1.6), 0.26, 0.16),
                         color=b.style["text"], valign="top", rot=[90, 0, rot[2]])
            b.anim(cap, "fade_in", starts[i] + b.timing.seconds(0.3), b.timing.seconds(0.4))
        cards.append((img, loc))
    for frame, ref in _focus_targets(b, c):
        i = int(ref) if isinstance(ref, (int, float)) else next((k for k, it in enumerate(items) if it["caption"].lower() == str(ref).lower()), None)
        if i is None or not 0 <= i < n:
            continue
        img, loc = cards[i]
        b.anim(img, "slide", frame, b.timing.seconds(0.5), offset=[0, -0.8, 0.1], persist=True)
        b.anim(img, "pulse", frame, b.timing.seconds(0.5), amp=0.06)
    b.ambient_dust([0, 0, 0], 4)
    b.set_camera(azimuth=-6, elevation=6, orbit=10, dof=False)
    b.style["floor_gap"] = 0.5


# ----------------------------------------------------------------- surface
_SAFE = {k: getattr(math, k) for k in ("sin", "cos", "tan", "exp", "log", "sqrt", "pi", "e", "atan2", "atan",
                                        "sinh", "cosh", "tanh", "floor", "ceil", "fabs", "hypot")}
_SAFE["abs"] = abs
_SAFE["min"] = min
_SAFE["max"] = max


def safe_eval(expr: str):
    import ast
    expr = str(expr).replace("^", "**").strip()
    if "=" in expr:
        expr = expr.split("=", 1)[1]
    tree = ast.parse(expr, mode="eval")
    allowed = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Call, ast.Name, ast.Load, ast.Constant,
               ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.Mod, ast.USub, ast.UAdd, ast.FloorDiv)
    for node in ast.walk(tree):
        if not isinstance(node, allowed):
            raise ValueError(f"unsupported expression element: {type(node).__name__}")
        if isinstance(node, ast.Name) and node.id not in _SAFE and node.id not in {"x", "y"}:
            raise ValueError(f"unknown name {node.id!r}")
    code = compile(tree, "<surface>", "eval")

    def fn(x, y):
        return eval(code, {"__builtins__": {}}, {**_SAFE, "x": x, "y": y})
    return fn


def build_surface(b: Builder, c: Dict[str, Any]) -> None:
    expr = str(c.get("expr") or c.get("function") or "sin(x) * cos(y)")
    try:
        f = safe_eval(expr)
    except (ValueError, SyntaxError):
        b.notes.append(f"surface expr {expr!r} invalid; using sin(x)*cos(y)")
        f = safe_eval("sin(x) * cos(y)")
    xr = c.get("x_range") or [-3, 3]
    yr = c.get("y_range") or xr
    N = 44
    grid = []
    zs = []
    for j in range(N):
        row = []
        for i in range(N):
            x = xr[0] + (xr[1] - xr[0]) * i / (N - 1)
            y = yr[0] + (yr[1] - yr[0]) * j / (N - 1)
            try:
                z = float(f(x, y))
                if not math.isfinite(z):
                    z = 0.0
            except (ValueError, ZeroDivisionError, OverflowError):
                z = 0.0
            row.append(z)
            zs.append(z)
        grid.append(row)
    lo, hi = min(zs), max(zs)
    span = (hi - lo) or 1.0
    size = 4.6
    zscale = min(2.2 / span, 1.0 * size / span)
    world = [[(z - lo) * zscale for z in row] for row in grid]
    stops = [b.style["palette"][0], b.style["palette"][2 % len(b.style["palette"])], b.style["highlight"]]
    colors = []
    for row in grid:
        for z in row:
            t = (z - lo) / span
            colors.append(mix(stops[0], stops[1], t * 2) if t < 0.5 else mix(stops[1], stops[2], (t - 0.5) * 2))
    sid = b.add("surface", "surface", z=world, x_range=[-size / 2, size / 2], y_range=[-size / 2, size / 2],
                colors=colors, color=b.style["primary"], material="glossy", emission=0.25)
    b.anim(sid, "grow", b.timing.reveal_start, b.timing.seconds(1.4))
    # Axes with labels.
    A = size / 2 + 0.4
    axes = [("x", [[-A, -A, 0], [A, -A, 0]]), ("y", [[-A, -A, 0], [-A, A, 0]]), ("z", [[-A, -A, 0], [-A, -A, 2.6]])]
    for name, pts in axes:
        b.arrow(f"axis_{name}", pts, radius=0.02, color=b.style["text_secondary"], head=0.08, material="soft",
                start=b.timing.reveal_start, dur=b.timing.seconds(0.6))
        end = pts[-1]
        lab = b.text(f"axis_label_{name}", name, [end[0] + 0.15 * (name == "x"), end[1] - 0.1, end[2] + 0.25], size=0.32,
                     color=b.style["text"], font="mono", billboard=True)
        b.anim(lab, "fade_in", b.timing.reveal_start + b.timing.seconds(0.5), b.timing.seconds(0.4))
    eq = str(c.get("label") or f"z = {expr}")
    et = b.text("equation", eq, [0, 0, (hi - lo) * zscale + 1.1], size=fit_size(eq, 5.0, 0.36, 0.2), color=b.style["accent"],
                font="mono", billboard=True)
    b.anim(et, "fade_in", b.timing.reveal_start + b.timing.seconds(0.8), b.timing.seconds(0.5))
    b.set_camera(azimuth=-35, elevation=28, orbit=40, move="orbit")
    b.style["floor_gap"] = 0.1


__all__ = ["build_flow", "build_icon_hero", "build_compare", "build_timeline", "build_image_gallery",
           "build_surface", "safe_eval"]
