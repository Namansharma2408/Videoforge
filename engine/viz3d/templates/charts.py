"""Chart templates: bar, line and donut charts in 3D."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

from ..builder import Builder, fit_size, wrap
from ..icons import resolve_icon
from ..normalize import as_bool, as_number, as_series, format_number, label_of
from ..style import is_hex, material_for, mix


def nice_ticks(lo: float, hi: float, count: int = 4) -> List[float]:
    """Round tick values covering [lo, hi] (1-2-5 steps)."""
    span = hi - lo
    if span <= 0:
        return [lo]
    raw = span / max(1, count)
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    start = math.floor(lo / step) * step
    ticks, v = [], start
    while v <= hi + step * 0.001:
        ticks.append(round(v, 10))
        v += step
    return ticks


def catmull_rom(points: List[List[float]], samples: int = 10) -> List[List[float]]:
    """Smooth a polyline through its points (centripetal-ish Catmull-Rom)."""
    if len(points) < 3:
        return [list(p) for p in points]
    out = []
    pts = [points[0]] + points + [points[-1]]
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        for k in range(samples):
            t = k / samples
            t2, t3 = t * t, t * t * t
            out.append([0.5 * ((2 * p1[d]) + (-p0[d] + p2[d]) * t + (2 * p0[d] - 5 * p1[d] + 4 * p2[d] - p3[d]) * t2
                               + (-p0[d] + 3 * p1[d] - 3 * p2[d] + p3[d]) * t3) for d in range(len(p1))])
    out.append(list(points[-1]))
    return out


def _match_index(items: List[Dict[str, Any]], target: Any) -> Optional[int]:
    if target is None or target == "":
        return None
    if isinstance(target, str) and target.lower() in {"max", "highest", "top", "largest"}:
        return max(range(len(items)), key=lambda i: items[i]["value"]) if items else None
    if isinstance(target, str) and target.lower() in {"min", "lowest", "smallest"}:
        return min(range(len(items)), key=lambda i: items[i]["value"]) if items else None
    if isinstance(target, (int, float)) and not isinstance(target, bool):
        i = int(target)
        return i if 0 <= i < len(items) else None
    text = str(target).strip().lower()
    for i, it in enumerate(items):
        if it["label"].strip().lower() == text:
            return i
    for i, it in enumerate(items):
        if text in it["label"].lower():
            return i
    return None


def _color(b: Builder, item: Dict[str, Any], i: int, mono: bool) -> str:
    c = item.get("color")
    if is_hex(c):
        return c
    pal = b.style["palette"]
    return pal[0] if mono else pal[i % len(pal)]


def _focus_frames(b: Builder, names, default_frame: int):
    """Frames for highlight cues (from beats) or a single default."""
    hits = b.cue_frames(names)
    return hits if hits else None


# ------------------------------------------------------------------ bars
def build_bar_chart(b: Builder, c: Dict[str, Any]) -> None:
    items = as_series(c.get("data") or c.get("bars") or c.get("values") or c.get("items") or [])
    if not items:
        items = [{"label": "A", "value": 3}, {"label": "B", "value": 5}, {"label": "C", "value": 4}]
    items = items[:12]
    sort = str(c.get("sort", "none")).lower()
    if sort in {"asc", "ascending"}:
        items.sort(key=lambda x: x["value"])
    elif sort in {"desc", "descending"}:
        items.sort(key=lambda x: -x["value"])
    unit = str(c.get("unit") or "")
    n = len(items)
    mono = as_bool(c.get("single_color"), n > 7)
    shape = str(c.get("shape", "bar")).lower()  # bar | cylinder

    hi = max(0.0, max(it["value"] for it in items))
    lo = min(0.0, min(it["value"] for it in items))
    H = 3.4 if b.portrait else 3.0
    scale = H / (hi - lo or 1.0)
    slot = 1.0
    bar_w = 0.64 if n > 2 else 0.8
    total_w = n * slot
    x0 = -total_w / 2 + slot / 2
    label_size = 0.26 if n <= 6 else 0.21
    wrap_w = 9 if n <= 5 else 7
    z_base = 0.0

    # Platform the bars stand on.
    plat = b.add("box", "platform", loc=[0, 0, -0.09], size=[total_w + 0.5, bar_w + 0.9, 0.16], radius=0.07,
                 color=b.style["surface"], material=material_for(b.style, "panel"))
    b.anim(plat, "pop", b.timing.reveal_start - b.timing.seconds(0.35) if b.timing.reveal_start > 10 else 1,
           b.timing.seconds(0.45))

    # Faint value gridlines on a back plane with tick labels.
    if as_bool(c.get("show_grid"), True):
        ticks = [t for t in nice_ticks(lo, hi, 4) if lo <= t <= hi * 1.0001]
        back_y = bar_w / 2 + 0.35
        for t in ticks:
            if abs(t) < 1e-9:
                continue
            z = z_base + (t - lo) * scale
            line = b.tube(f"grid_{t}", [[x0 - slot * 0.55, back_y, z], [x0 + total_w - slot * 0.45, back_y, z]],
                          radius=0.007, color=b.style["muted"], material="matte", frame=False)
            b.anim(line, "draw", b.timing.reveal_start, b.timing.seconds(0.6))
            lab = b.text(f"tick_{t}", format_number(t, unit), [x0 - slot * 0.62, back_y, z], size=0.17,
                         color=b.style["text_secondary"], font="regular", align="right")
            b.anim(lab, "fade_in", b.timing.reveal_start, b.timing.seconds(0.5))

    starts = b.stagger(n)
    override = b.reveal_override()
    if override:
        starts = [override + i * b.timing.seconds(0.12) for i in range(n)]
    grow = b.timing.seconds(0.75)
    bars = []
    for i, it in enumerate(items):
        x = x0 + i * slot
        h = max(0.06, abs(it["value"]) * scale)
        color = _color(b, it, i, mono)
        z_bottom = z_base + (min(it["value"], 0) - lo) * scale
        if shape == "cylinder":
            bid = b.add("cylinder", f"bar_{it['label']}", loc=[x, 0, z_bottom], radius=bar_w / 2, height=h,
                        anchor="bottom", color=color, material=material_for(b.style, "solid"), emission=0.08)
            b.anim(bid, "grow", starts[i], grow)
        else:
            bid = b.add("box", f"bar_{it['label']}", loc=[x, 0, z_bottom], size=[bar_w, bar_w, h], anchor="bottom",
                        radius=min(0.09, bar_w * 0.18), growable=True, color=color,
                        material=material_for(b.style, "solid"), emission=0.08)
            b.anim(bid, "grow", starts[i], grow)
        top = z_bottom + h
        val = b.text(f"value_{i}", format_number(it["value"], unit), [x, -bar_w * 0.1, top + 0.28],
                     size=0.3 if n <= 6 else 0.24, color=b.style["text"])
        b.anim(val, "rise", starts[i] + grow * 0.6, b.timing.seconds(0.4), distance=0.25)
        text = wrap(it["label"], max(wrap_w, 10), 2)
        lab = b.text(f"label_{i}", text, [x, -bar_w / 2 - 0.12, -0.45],
                     size=fit_size(text, slot * 1.15, label_size, 0.17), color=b.style["text_secondary"], font="regular", valign="top")
        b.anim(lab, "fade_in", starts[i], b.timing.seconds(0.4))
        icon = resolve_icon(it.get("icon")) if it.get("icon") else None
        if icon:
            ic = b.add("icon", f"icon_{i}", svg=str(icon), size=bar_w * 0.62,
                       loc=[x, -bar_w / 2 - 0.02, z_bottom + min(h, bar_w) * 0.5 + 0.02],
                       color="#ffffff", material="text", emission=0.6)
            b.anim(ic, "pop", starts[i] + grow * 0.7, b.timing.seconds(0.35))
        bars.append((bid, val))

    # Story beat: emphasise one bar (beats `focus_item`, or content.highlight).
    focus = b.cue_frames({"focus_item", "highlight_bar", "highlight"})
    targets = [(cue.frame, cue.args.get("item", cue.args.get("index", cue.args.get("label")))) for cue in focus]
    if not targets and c.get("highlight") not in (None, "", False):
        targets = [(b.timing.focus_start, c.get("highlight"))]
    for frame, target in targets:
        idx = _match_index(items, target)
        if idx is None:
            continue
        bid, val = bars[idx]
        b.anim(bid, "highlight", frame, b.timing.seconds(0.5), color=b.style["highlight"], emission=0.9)
        b.anim(bid, "pulse", frame, b.timing.seconds(0.6), amp=0.06)
        b.anim(val, "pulse", frame, b.timing.seconds(0.6), amp=0.25)
        for j, (other, _) in enumerate(bars):
            if j != idx:
                b.anim(other, "dim", frame, b.timing.seconds(0.5),
                       color=mix(_color(b, items[j], j, mono), b.style["background"], 0.45))

    b.ambient_dust([0, 0, H / 2], max(total_w, H))
    b.set_camera(azimuth=-16, elevation=13, orbit=12, frame_points=[[x0 - slot * 1.2, 0, 0]])


# ------------------------------------------------------------------ lines
def build_line_chart(b: Builder, c: Dict[str, Any]) -> None:
    raw = c.get("series")
    series: List[Dict[str, Any]] = []
    if isinstance(raw, list) and raw and isinstance(raw[0], dict) and any(k in raw[0] for k in ("values", "data", "points")):
        for s in raw[:4]:
            pts = as_series(s.get("values") or s.get("data") or s.get("points") or [])
            if pts:
                series.append({"label": label_of(s, ""), "points": pts, "color": s.get("color")})
    elif isinstance(raw, dict) and all(isinstance(v, (list, dict)) for v in raw.values()):
        for name, vals in list(raw.items())[:4]:
            pts = as_series(vals)
            if pts:
                series.append({"label": str(name), "points": pts, "color": None})
    else:
        pts = as_series(raw or c.get("data") or c.get("values") or c.get("points") or [])
        if pts:
            series.append({"label": str(c.get("series_label") or ""), "points": pts, "color": None})
    if not series:
        series = [{"label": "", "points": as_series([2, 3, 2.5, 4, 3.6, 5.2]), "color": None}]
    x_labels = c.get("x_labels") or c.get("labels")
    n = max(len(s["points"]) for s in series)
    if not isinstance(x_labels, list):
        x_labels = [p["label"] for p in max(series, key=lambda s: len(s["points"]))["points"]]
    unit = str(c.get("unit") or "")
    values = [p["value"] for s in series for p in s["points"]]
    lo, hi = min(values), max(values)
    if c.get("y_min") is not None:
        lo = as_number(c.get("y_min")) or lo
    else:
        lo = min(0.0, lo) if lo >= 0 and lo < (hi - lo) * 0.6 else lo - (hi - lo) * 0.1
    pad = (hi - lo) * 0.08 or 1.0
    hi += pad
    W = 5.6 if not b.portrait else 4.8
    H = 3.0 if not b.portrait else 3.5
    sx = W / max(1, n - 1)
    sz = H / (hi - lo or 1.0)
    x0 = -W / 2

    def P(i, v, depth=0.0):
        return [x0 + i * sx, depth, (v - lo) * sz]

    start = b.timing.reveal_start
    # Back panel + axes.
    panel = b.add("box", "panel", loc=[0, 0.42, H / 2], size=[W + 0.9, 0.08, H + 0.7], radius=0.12,
                  color=b.style["surface"], material=material_for(b.style, "panel"))
    b.anim(panel, "pop", max(1, start - b.timing.seconds(0.3)), b.timing.seconds(0.45), overshoot=0.6)
    for t in nice_ticks(lo, hi - pad, 4):
        if t < lo - 1e-9 or t > hi:
            continue
        z = (t - lo) * sz
        g = b.tube(f"grid_{t}", [[x0, 0.36, z], [x0 + W, 0.36, z]], radius=0.006, color=b.style["muted"],
                   material="matte", frame=False)
        b.anim(g, "draw", start, b.timing.seconds(0.5))
        tl = b.text(f"tick_{t}", format_number(t, unit), [x0 - 0.15, 0.3, z], size=0.2, align="right",
                    color=b.style["text_secondary"], font="regular")
        b.anim(tl, "fade_in", start, b.timing.seconds(0.4))
    step = max(1, math.ceil(n / (6 if b.portrait else 9)))
    for i in range(0, n, step):
        if i < len(x_labels):
            xl = b.text(f"x_{i}", wrap(str(x_labels[i]), 8, 2), [x0 + i * sx, 0.0, -0.32], size=0.22,
                        color=b.style["text_secondary"], font="regular", valign="top")
            b.anim(xl, "fade_in", start, b.timing.seconds(0.4))

    draw_start = start + b.timing.seconds(0.4)
    override = b.reveal_override()
    if override:
        draw_start = override
    draw_dur = max(b.timing.seconds(1.2), b.timing.reveal_end - draw_start)
    pal = b.style["palette"]
    area = as_bool(c.get("area"), len(series) == 1)
    for si, s in enumerate(series):
        color = s["color"] if is_hex(s.get("color")) else pal[si % len(pal)]
        depth = -0.05 - si * 0.18
        pts = [P(i, p["value"], depth) for i, p in enumerate(s["points"])]
        smooth = as_bool(c.get("smooth"), True)
        curve = catmull_rom(pts, 12) if smooth else pts
        line = b.tube(f"line_{si}", curve, radius=0.045, color=color, material="neon" if b.style["dark"] else "glossy",
                      emission=2.2 if b.style["dark"] else 0.3)
        b.anim(line, "draw", draw_start + si * b.timing.seconds(0.3), draw_dur)
        m = len(pts)
        for i, p in enumerate(pts):
            dot = b.add("sphere", f"dot_{si}_{i}", loc=p, radius=0.085, color=color, material="glossy", emission=0.4)
            b.anim(dot, "pop", draw_start + si * b.timing.seconds(0.3) + draw_dur * (i / max(1, m - 1)) * 0.95,
                   b.timing.seconds(0.3))
        if area and len(pts) > 1:
            fill = b.add("area", f"area_{si}", loc=[0, depth + 0.08, 0], points=[[p[0], p[2]] for p in curve],
                         base=0.0, depth=0.03, color=color, material="frosted", emission=0.35,
                         frame=False, no_shadow=True)
            b.anim(fill, "grow", draw_start + draw_dur * 0.5, b.timing.seconds(0.9))
        if s["label"] and len(series) > 1:
            end = pts[-1]
            lt = b.text(f"legend_{si}", s["label"], [end[0] + 0.2, end[1], end[2]], size=0.2, align="left", color=color)
            b.anim(lt, "fade_in", draw_start + draw_dur, b.timing.seconds(0.4))
        # Final value callout on the main series.
        if si == 0:
            last = s["points"][-1]["value"]
            tag_pill, tag_text = b.tag("last_value", format_number(last, unit),
                                       [pts[-1][0], depth - 0.1, pts[-1][2] + 0.42], size=0.22,
                                       fill=color, color=b.style["background"] if b.style["dark"] else "#ffffff")
            for oid in (tag_pill, tag_text):
                b.anim(oid, "pop", draw_start + draw_dur, b.timing.seconds(0.4))

    # Highlight a point: content.highlight = index/label, or focus_item beats.
    focus = b.cue_frames({"focus_item", "highlight"})
    targets = [(cue.frame, cue.args.get("item", cue.args.get("index"))) for cue in focus]
    if not targets and c.get("highlight") not in (None, "", False):
        targets = [(b.timing.focus_start, c["highlight"])]
    first = series[0]["points"]
    for frame, target in targets:
        idx = _match_index(first, target)
        if idx is None:
            continue
        p = P(idx, first[idx]["value"], -0.05)
        ring = b.add("torus", f"focus_ring_{idx}", loc=p, rot=[90, 0, 0], radius=0.2, thickness=0.022,
                     color=b.style["highlight"], material="neon", emission=3.0)
        b.anim(ring, "pop", frame, b.timing.seconds(0.4))
        b.anim(ring, "pulse", frame + b.timing.seconds(0.4), b.timing.seconds(0.8), amp=0.25)
        drop = b.tube(f"focus_drop_{idx}", [[p[0], p[1], p[2] - 0.2], [p[0], p[1], 0]], radius=0.012,
                      color=b.style["highlight"], material="neon", emission=1.5)
        b.anim(drop, "draw", frame, b.timing.seconds(0.4))
        val = b.text(f"focus_val_{idx}", format_number(first[idx]["value"], unit), [p[0], p[1] - 0.05, p[2] + 0.45],
                     size=0.26, color=b.style["highlight"])
        b.anim(val, "rise", frame, b.timing.seconds(0.4))

    b.ambient_dust([0, 0, H / 2], max(W, H))
    b.set_camera(azimuth=-18, elevation=10, orbit=14)


# ------------------------------------------------------------------ donut
def build_donut_chart(b: Builder, c: Dict[str, Any]) -> None:
    items = as_series(c.get("data") or c.get("slices") or c.get("values") or c.get("items") or [])
    items = [it for it in items if it["value"] > 0][:8]
    if not items:
        items = [{"label": "A", "value": 50}, {"label": "B", "value": 30}, {"label": "C", "value": 20}]
    total = sum(it["value"] for it in items)
    unit = str(c.get("unit") or "")
    as_percent = as_bool(c.get("percent"), unit in {"", "%"})
    R, r = 1.9, 1.05
    gap = 1.2  # degrees between slices
    angle = 90.0
    starts = b.stagger(len(items))
    override = b.reveal_override()
    if override:
        starts = [override + i * b.timing.seconds(0.15) for i in range(len(items))]
    pal = b.style["palette"]
    wedges = []
    legend_x = 2.6
    for i, it in enumerate(items):
        sweep = 360.0 * it["value"] / total
        a0, a1 = angle - sweep + gap / 2, angle - gap / 2
        angle -= sweep
        color = it.get("color") if is_hex(it.get("color")) else pal[i % len(pal)]
        h = 0.42 + 0.0 * i
        wid = b.add("wedge", f"slice_{it['label']}", loc=[0, 0, 0], inner=r, outer=R, start=a0, end=a1, height=h,
                    color=color, material=material_for(b.style, "solid"), emission=0.08)
        b.anim(wid, "grow", starts[i], b.timing.seconds(0.6))
        b.anim(wid, "pop", starts[i], b.timing.seconds(0.5), overshoot=0.8)
        mid = math.radians((a0 + a1) / 2)
        pct = 100.0 * it["value"] / total
        text = f"{pct:.0f}%" if as_percent else format_number(it["value"], unit)
        rr = (R + r) / 2
        if sweep > 24:
            lab = b.text(f"slice_label_{i}", text, [rr * math.cos(mid), rr * math.sin(mid), h + 0.28],
                         size=0.34 if sweep > 40 else 0.27, color="#ffffff", billboard=True)
            b.anim(lab, "pop", starts[i] + b.timing.seconds(0.4), b.timing.seconds(0.3))
        wedges.append((wid, mid, i))
    # Legend: pills to the right (landscape) or below (portrait).
    for i, it in enumerate(items):
        color = it.get("color") if is_hex(it.get("color")) else pal[i % len(pal)]
        if b.portrait:
            cols = 2
            lx = -2.2 + (i % cols) * 2.4
            lz = -0.35 - (i // cols) * 0.6
            ly = -R - 0.4
        else:
            lx, ly, lz = legend_x, 0, 1.6 - i * 0.5
        dot = b.add("sphere", f"legend_dot_{i}", loc=[lx, ly, lz], radius=0.12, color=color, material="glossy",
                    emission=0.3)
        pct = 100.0 * it["value"] / total
        suffix = f"  {pct:.0f}%" if as_percent else f"  {format_number(it['value'], unit)}"
        txt = b.text(f"legend_{i}", wrap(it["label"], 14, 1) + suffix, [lx + 0.24, ly, lz], size=0.28,
                     align="left", color=b.style["text"], font="regular", rot=[90 - 35, 0, 0])
        for oid in (dot, txt):
            b.anim(oid, "fade_in", starts[i], b.timing.seconds(0.4))
    center = str(c.get("center_text") or "")
    if not center and as_percent is False:
        center = format_number(total, unit)
    if center:
        ct = b.text("center", wrap(center, 8, 2), [0, 0, 0.05], size=0.42, color=b.style["text"], flat_on_floor=True)
        b.anim(ct, "pop", b.timing.reveal_end, b.timing.seconds(0.4))

    focus = b.cue_frames({"focus_item", "highlight"})
    targets = [(cue.frame, cue.args.get("item", cue.args.get("index"))) for cue in focus]
    if not targets and c.get("highlight") not in (None, "", False):
        targets = [(b.timing.focus_start, c["highlight"])]
    for frame, target in targets:
        idx = _match_index(items, target)
        if idx is None:
            continue
        wid, mid, _ = wedges[idx]
        b.anim(wid, "slide", frame, b.timing.seconds(0.5), offset=[0.35 * math.cos(mid), 0.35 * math.sin(mid), 0.12],
               persist=True)
        b.anim(wid, "highlight", frame, b.timing.seconds(0.5), color=b.get(wid)["color"], emission=0.7)
        label_obj = f"slice_label_{idx}"
        if any(o["id"] == label_obj for o in b.objects):
            b.anim(label_obj, "slide", frame, b.timing.seconds(0.5),
                   offset=[0.35 * math.cos(mid), 0.35 * math.sin(mid), 0.12], persist=True)
    b.ambient_dust([0, 0, 0], 3)
    b.set_camera(azimuth=-10, elevation=48, orbit=16, lens=45)


__all__ = ["build_bar_chart", "build_line_chart", "build_donut_chart", "nice_ticks"]
