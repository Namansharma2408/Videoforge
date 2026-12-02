"""Structure templates: graph, tree, array and stack in 3D."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

from ..builder import Builder, fit_size, wrap
from ..layout import bfs_order, is_dag, layout_circle, layout_force, layout_layered, layout_sphere, layout_tree
from ..normalize import as_bool, as_items, as_nodes_edges, as_number, as_tree, label_of
from ..style import material_for, mix
from .common import (badge, card, edge_points, highlight_node, item_color, node, packet, pick_icon,
                     reveal_card, reveal_node, visit_node)


def _ids_from(value: Any) -> List[str]:
    if value is None:
        return []
    if isinstance(value, str):
        import re
        return [v.strip() for v in re.split(r"\s*(?:->|→|,|\s)\s*", value) if v.strip()]
    if isinstance(value, list):
        return [label_of(v) for v in value]
    return [str(value)]


def _resolve(ref: str, nodes: List[Dict[str, Any]]) -> Optional[int]:
    text = str(ref).strip().lower()
    for i, n in enumerate(nodes):
        if str(n["id"]).lower() == text:
            return i
    for i, n in enumerate(nodes):
        if str(n["label"]).lower() == text:
            return i
    return None


# ------------------------------------------------------------------ graph
def build_graph(b: Builder, c: Dict[str, Any]) -> None:
    nodes, edges = as_nodes_edges(c.get("nodes") or [], c.get("edges") or c.get("links") or [])
    if not nodes:
        nodes, edges = as_nodes_edges(["A", "B", "C", "D"], ["A-B", "B-C", "C-D", "D-A", "A-C"])
    nodes = nodes[:16]
    index = {n["id"]: i for i, n in enumerate(nodes)}
    pairs = [(index[e["from"]], index[e["to"]]) for e in edges if e["from"] in index and e["to"] in index]
    edge_meta = [e for e in edges if e["from"] in index and e["to"] in index]
    directed = as_bool(c.get("directed"), any(isinstance(e, str) and "->" in e for e in (c.get("edges") or [])))
    n = len(nodes)
    layout = str(c.get("layout", "auto")).lower()
    if layout == "auto":
        layout = "layered" if directed and is_dag(n, pairs) and n > 3 else ("circle" if n <= 6 else "force")
    aspect = 0.75 if b.portrait else 1.5
    auto_pre = as_bool(c.get("icons"), False) or any(nd.get("icon") for nd in nodes)
    if layout == "circle":
        pos = layout_circle(n, radius=max(1.6, n * 0.36))
    elif layout == "sphere":
        pos = layout_sphere(n, radius=max(1.8, n * 0.22))
    elif layout == "layered":
        labels_below = auto_pre or any(len(nd["label"]) > 4 for nd in nodes)
        pos = layout_layered(n, pairs, gap_x=1.8, gap_z=2.0 if labels_below else 1.55, horizontal=not b.portrait)
    else:
        pos = layout_force(n, pairs, aspect=aspect, depth=0.0)
    is3d = layout == "sphere"
    auto_icons = as_bool(c.get("icons"), False)
    R = 0.4 if n <= 8 else 0.33
    ids = []
    starts = b.stagger(n + 1)
    override = b.reveal_override()
    reveal = b.timing.reveal_start if override is None else override
    order = bfs_order(n, pairs, 0, directed)
    reveal_at = {}
    for k, v in enumerate(order):
        reveal_at[v] = starts[k] if override is None else override + k * b.timing.seconds(0.1)
    for i, nd in enumerate(nodes):
        color = item_color(b, nd, nd.get("group", 0) if isinstance(nd.get("group"), int) else 0, mono=True) \
            if not nd.get("color") else nd["color"]
        if isinstance(nd.get("group"), (int, str)) and not nd.get("color"):
            groups = sorted({str(x.get("group")) for x in nodes if x.get("group") is not None})
            color = b.style["palette"][groups.index(str(nd["group"])) % len(b.style["palette"])]
        icon = pick_icon(nd, auto_icons)
        nid = node(b, f"node_{nd['id']}", nd["label"], pos[i], color, radius=R, icon=icon, billboard=is3d)
        reveal_node(b, nid, reveal_at[i])
        ids.append(nid)

    edge_ids = []
    for k, ((a, c2), meta) in enumerate(zip(pairs, edge_meta)):
        pts = edge_points(pos[a], pos[c2], R * 1.05, R * 1.1 if directed else R * 1.05,
                          bend=0.12 if (c2, a) in pairs and directed else 0.0)
        frame = max(reveal_at[a], reveal_at[c2]) + b.timing.seconds(0.15)
        if directed:
            tid, hid = b.arrow(f"edge_{a}_{c2}", pts, radius=0.026, color=b.style["edge_color"], head=0.1,
                               material=material_for(b.style, "edge"), emission=1.0, start=frame)
        else:
            tid = b.tube(f"edge_{a}_{c2}", pts, radius=0.028, color=b.style["edge_color"],
                         material=material_for(b.style, "edge"), emission=1.0)
            b.anim(tid, "draw", frame, b.timing.seconds(0.5))
        if meta.get("label") or meta.get("weight") is not None:
            text = meta.get("label") or f"{meta['weight']:g}"
            mid = pts[len(pts) // 2] if len(pts) > 2 else [(pts[0][i] + pts[1][i]) / 2 for i in range(3)]
            p, t = b.tag(f"edge_label_{k}", text, [mid[0], mid[1] - 0.15, mid[2]], size=0.18)
            for oid in (p, t):
                b.anim(oid, "pop", frame + b.timing.seconds(0.4), b.timing.seconds(0.3))
        edge_ids.append(((a, c2), tid, pts))

    # Path / traversal: content.path (ids), or trace_path beats, or traverse=bfs|dfs.
    path = _ids_from(c.get("path"))
    traverse = str(c.get("traverse") or "").lower()
    cue_paths = b.cue_frames({"trace_path", "follow_path"})
    jobs = []
    for cue in cue_paths:
        jobs.append((cue.frame, _ids_from(cue.args.get("ids") or cue.args.get("path"))))
    if not jobs and path:
        jobs.append((b.timing.focus_start - b.timing.seconds(0.6), path))
    if not jobs and traverse in {"bfs", "dfs"}:
        start = _resolve(str(c.get("start", nodes[0]["id"])), nodes) or 0
        if traverse == "bfs":
            seq = bfs_order(n, pairs, start, directed)
        else:
            adj: Dict[int, List[int]] = {i: [] for i in range(n)}
            for a, c2 in pairs:
                adj[a].append(c2)
                if not directed:
                    adj[c2].append(a)
            seq, stack, seen = [], [start], set()
            while stack:
                v = stack.pop()
                if v in seen:
                    continue
                seen.add(v)
                seq.append(v)
                stack.extend(sorted(adj[v], reverse=True))
        jobs.append((b.timing.focus_start - b.timing.seconds(1.0), [nodes[v]["id"] for v in seq]))
    for frame, refs in jobs:
        seq = [i for i in (_resolve(r, nodes) for r in refs) if i is not None]
        if not seq:
            continue
        remaining = max(b.timing.seconds(1.2), b.timing.total - frame - b.timing.seconds(0.8))
        step = max(b.timing.seconds(0.35), min(b.timing.seconds(0.9), remaining // max(1, len(seq))))
        for k, v in enumerate(seq):
            f = frame + k * step
            highlight_node(b, ids[v], f, pos[v], radius=R, ring=k == len(seq) - 1)
            if k < len(seq) - 1:
                visit_node(b, ids[v], f + step)
            if traverse or len(seq) > 2:
                bx = [pos[v][0] + R * 0.85, pos[v][1] - 0.25, pos[v][2] + R * 0.85]
                for oid in badge(b, f"order_{v}_{frame}", str(k + 1), bx, b.style["highlight"]):
                    b.anim(oid, "pop", f, b.timing.seconds(0.3))
            if k + 1 < len(seq):
                w = seq[k + 1]
                match = next((e for e in edge_ids if e[0] in {(v, w), (w, v)}), None)
                if match:
                    (ea, eb), tid, pts = match
                    trail = pts if ea == v else list(reversed(pts))
                    b.anim(tid, "highlight", f + step // 3, b.timing.seconds(0.3), color=b.style["highlight"], emission=3.0)
                    packet(b, f"pkt_{v}_{w}_{frame}", trail, f + step // 4, max(4, step * 2 // 3))

    # Single focus (focus_item beats or content.highlight).
    for cue in b.cue_frames({"focus_item", "activate_node", "highlight"}):
        v = _resolve(str(cue.args.get("item", cue.args.get("id", ""))), nodes)
        if v is not None:
            highlight_node(b, ids[v], cue.frame, pos[v], radius=R)
    if c.get("highlight") and not jobs:
        for ref in _ids_from(c.get("highlight")):
            v = _resolve(ref, nodes)
            if v is not None:
                highlight_node(b, ids[v], b.timing.focus_start, pos[v], radius=R)

    xs = [p[0] for p in pos]
    zs = [p[2] for p in pos]
    b.ambient_dust([0, 0, (min(zs) + max(zs)) / 2], max(max(xs) - min(xs), max(zs) - min(zs), 3))
    if is3d:
        b.set_camera(move="orbit", orbit=70, azimuth=0, elevation=12)
    else:
        b.set_camera(azimuth=-12, elevation=8, orbit=12)
        b.style["floor_gap"] = 0.5


# ------------------------------------------------------------------- tree
def _bst_path(flat: List[Dict[str, Any]], target: Any) -> List[int]:
    """Indices visited by a BST search for ``target`` (numeric compare)."""
    t = as_number(target)
    if t is None or not flat:
        return []
    children: Dict[int, Dict[str, int]] = {}
    for i, e in enumerate(flat):
        if e["parent"] is not None:
            children.setdefault(e["parent"], {})[e.get("side") or ("L" if not children.get(e["parent"]) else "R")] = i
    path, cur = [], 0
    while cur is not None:
        path.append(cur)
        v = as_number(flat[cur]["label"])
        if v is None or v == t:
            break
        cur = children.get(cur, {}).get("L" if t < v else "R")
    return path


def _traversal(flat: List[Dict[str, Any]], kind: str) -> List[int]:
    kids: Dict[Optional[int], List[int]] = {}
    for i, e in enumerate(flat):
        kids.setdefault(e["parent"], []).append(i)
    for v in kids.values():
        v.sort(key=lambda i: flat[i]["x"])
    roots = kids.get(None, [0])
    out: List[int] = []

    def pre(v):
        out.append(v)
        for w in kids.get(v, []):
            pre(w)

    def post(v):
        for w in kids.get(v, []):
            post(w)
        out.append(v)

    def ino(v):
        ch = kids.get(v, [])
        left = [w for w in ch if flat[w].get("side") == "L"] or ch[:len(ch) // 2]
        right = [w for w in ch if w not in left]
        for w in left:
            ino(w)
        out.append(v)
        for w in right:
            ino(w)

    if kind in {"bfs", "level", "levelorder", "level_order"}:
        return sorted(range(len(flat)), key=lambda i: (flat[i]["depth"], flat[i]["x"]))
    fn = {"preorder": pre, "pre": pre, "dfs": pre, "postorder": post, "post": post, "inorder": ino, "in": ino}.get(kind)
    if fn is None:
        return []
    for r in roots:
        fn(r)
    return out


def build_tree(b: Builder, c: Dict[str, Any]) -> None:
    raw = c.get("tree") if c.get("tree") is not None else (c.get("root") if c.get("root") is not None else c.get("values"))
    if raw is None and c.get("edges"):
        raw = c["edges"]
    tree = as_tree(raw if raw is not None else [8, 3, 10, 1, 6, None, 14])
    flat = layout_tree(tree, sibling_gap=1.15, level_gap=1.45)[:31]
    keep = set(range(len(flat)))
    flat = [e for e in flat if e["parent"] is None or e["parent"] in keep]
    widest = max(1, max((sum(1 for e in flat if e["depth"] == d) for d in range(10)), default=1))
    R = 0.42 if widest <= 4 else (0.36 if widest <= 7 else 0.3)
    auto_icons = as_bool(c.get("icons"), False)
    kind = str(c.get("kind", "auto")).lower()
    if kind == "file_tree":
        auto_icons = True
    pos = [[e["x"], 0.0, e["z"]] for e in flat]
    depth_max = max(e["depth"] for e in flat)
    pal = b.style["palette"]
    ids = []
    starts = {}
    override = b.reveal_override()
    level_frames = b.stagger(depth_max + 1)
    for i, e in enumerate(flat):
        same = [j for j, o in enumerate(flat) if o["depth"] == e["depth"]]
        k = same.index(i)
        base = level_frames[e["depth"]] if override is None else override + e["depth"] * b.timing.seconds(0.25)
        starts[i] = base + k * b.timing.seconds(0.06)
        item = dict(e["node"])
        item["label"] = e["label"]
        if kind == "file_tree" and not item.get("icon"):
            item["icon"] = "folder" if e["node"].get("children") else "file"
        icon = pick_icon(item, auto_icons)
        color = item.get("color") if isinstance(item.get("color"), str) else pal[min(e["depth"], len(pal) - 1)]
        nid = node(b, f"tn_{i}", e["label"], pos[i], color, radius=R, icon=icon)
        reveal_node(b, nid, starts[i])
        ids.append(nid)
    edge_by_child = {}
    for i, e in enumerate(flat):
        p = e["parent"]
        if p is None:
            continue
        a, c2 = pos[p], pos[i]
        # Elbow-free soft curve from parent bottom to child top.
        start = [a[0], 0.02, a[2] - R]
        end = [c2[0], 0.02, c2[2] + R]
        mid1 = [a[0], 0.02, (a[2] + c2[2]) / 2]
        mid2 = [c2[0], 0.02, (a[2] + c2[2]) / 2]
        pts = []
        for k in range(13):
            t = k / 12
            pts.append([(1 - t) ** 3 * start[d] + 3 * (1 - t) ** 2 * t * mid1[d] + 3 * (1 - t) * t * t * mid2[d] + t ** 3 * end[d]
                        for d in range(3)])
        tid = b.tube(f"te_{i}", pts, radius=0.026, color=b.style["edge_color"], material=material_for(b.style, "edge"),
                     emission=0.8)
        b.anim(tid, "draw", starts[p] + b.timing.seconds(0.2), max(4, starts[i] - starts[p]))
        edge_by_child[i] = (tid, pts)

    # Story: search (BST path), path (labels), traverse order, or beats.
    jobs = []
    for cue in b.cue_frames({"trace_path", "follow_path"}):
        refs = _ids_from(cue.args.get("ids") or cue.args.get("path"))
        seq = [next((i for i, e in enumerate(flat) if e["label"].lower() == r.lower()), None) for r in refs]
        jobs.append((cue.frame, [s for s in seq if s is not None], False))
    if not jobs:
        frame = b.timing.focus_start - b.timing.seconds(0.8)
        if c.get("search") is not None:
            jobs.append((frame, _bst_path(flat, c["search"]), False))
        elif c.get("path"):
            refs = _ids_from(c["path"])
            seq, parent = [], None
            for r in refs:
                hit = next((i for i, e in enumerate(flat) if e["label"].lower() == r.lower()
                            and (parent is None or e["parent"] == parent)), None)
                if hit is None:
                    hit = next((i for i, e in enumerate(flat) if e["label"].lower() == r.lower()), None)
                if hit is not None:
                    seq.append(hit)
                    parent = hit
            jobs.append((frame, seq, False))
        elif c.get("traverse"):
            jobs.append((b.timing.reveal_end, _traversal(flat, str(c["traverse"]).lower()), True))
    for frame, seq, numbered in jobs:
        if not seq:
            continue
        remaining = max(b.timing.seconds(1.0), b.timing.total - frame - b.timing.seconds(0.6))
        step = max(b.timing.seconds(0.25), min(b.timing.seconds(0.8), remaining // max(1, len(seq))))
        for k, v in enumerate(seq):
            f = frame + k * step
            highlight_node(b, ids[v], f, pos[v], radius=R, ring=not numbered and k == len(seq) - 1)
            if k < len(seq) - 1:
                visit_node(b, ids[v], f + step)
            if numbered:
                bx = [pos[v][0] + R * 0.9, -0.25, pos[v][2] + R * 0.9]
                for oid in badge(b, f"visit_{v}", str(k + 1), bx, b.style["highlight"], size=0.16):
                    b.anim(oid, "pop", f, b.timing.seconds(0.3))
            elif k > 0 and v in edge_by_child and flat[v]["parent"] == seq[k - 1]:
                tid, pts = edge_by_child[v]
                b.anim(tid, "highlight", f - step // 2, b.timing.seconds(0.3), color=b.style["highlight"], emission=3)
                packet(b, f"tpk_{v}", pts, f - step // 2, max(4, step // 2))
        if c.get("search") is not None and seq:
            last = flat[seq[-1]]
            found = as_number(last["label"]) == as_number(c["search"])
            msg = "Found!" if found else "Not found"
            col = b.style["colors"]["success"] if found else b.style["colors"]["danger"]
            p, t = b.tag("search_result", msg, [pos[seq[-1]][0], -0.3, pos[seq[-1]][2] - R - 0.55], size=0.22,
                         fill=col, color="#ffffff")
            for oid in (p, t):
                b.anim(oid, "pop", frame + len(seq) * step, b.timing.seconds(0.35))
    for cue in b.cue_frames({"focus_item", "highlight"}):
        ref = str(cue.args.get("item", cue.args.get("id", "")))
        v = next((i for i, e in enumerate(flat) if e["label"].lower() == ref.lower()), None)
        if v is not None:
            highlight_node(b, ids[v], cue.frame, pos[v], radius=R)

    xs = [p[0] for p in pos]
    b.ambient_dust([0, 0, -depth_max * 0.7], max(max(xs) - min(xs), depth_max * 1.45, 3))
    b.style["floor_gap"] = 0.6
    b.set_camera(azimuth=-10, elevation=9, orbit=12)


# ------------------------------------------------------------------ array
def build_array(b: Builder, c: Dict[str, Any]) -> None:
    raw = c.get("values") if c.get("values") is not None else c.get("items", c.get("data"))
    if isinstance(raw, str):
        raw = [v.strip() for v in raw.replace("[", "").replace("]", "").split(",") if v.strip()]
    values = [label_of(v) if isinstance(v, dict) else str(v) for v in (raw or [3, 8, 1, 9, 4])][:12]
    n = len(values)
    size = 0.9
    gap = 0.12
    W = n * (size + gap) - gap
    x0 = -W / 2 + size / 2
    pal = b.style["palette"]
    starts = b.stagger(n)
    override = b.reveal_override()
    if override:
        starts = [override + i * b.timing.seconds(0.08) for i in range(n)]
    cells = []
    show_index = as_bool(c.get("show_index"), True)
    for i, v in enumerate(values):
        x = x0 + i * (size + gap)
        cell = b.add("box", f"cell_{i}", loc=[x, 0, size / 2], size=[size, size, size], radius=0.1,
                     color=pal[0], material=material_for(b.style, "solid"), emission=0.1)
        tsize = fit_size(v, size * 0.82, 0.42, 0.18)
        t = b.text(f"cell_text_{i}", v, [x, -size / 2 - 0.02, size / 2], size=tsize, color="#ffffff")
        b.anim(cell, "drop", starts[i], b.timing.seconds(0.55), distance=1.6)
        b.anim(t, "drop", starts[i], b.timing.seconds(0.55), distance=1.6)
        if show_index:
            it = b.text(f"index_{i}", str(i), [x, -size / 2, -0.3], size=0.28, color=b.style["text_secondary"],
                        font="mono")
            b.anim(it, "fade_in", starts[i] + b.timing.seconds(0.3), b.timing.seconds(0.3))
        cells.append((cell, t, x))
    label = str(c.get("name") or c.get("label") or "")
    if label:
        nt = b.text("array_name", label, [x0 - size / 2, -size / 2, size + 0.45], size=0.3, align="left",
                    color=b.style["accent"], font="mono")
        b.anim(nt, "fade_in", b.timing.reveal_start, b.timing.seconds(0.4))

    # Highlights: content.highlight (indices) or focus_item beats.
    hl = c.get("highlight")
    hl_list = hl if isinstance(hl, list) else ([hl] if hl is not None and hl != "" else [])
    targets = [(cue.frame, cue.args.get("item", cue.args.get("index"))) for cue in b.cue_frames({"focus_item", "highlight"})]
    if not targets:
        targets = [(b.timing.focus_start + k * b.timing.seconds(0.25), h) for k, h in enumerate(hl_list)]
    for frame, ref in targets:
        idx = int(ref) if isinstance(ref, (int, float)) or (isinstance(ref, str) and ref.lstrip("-").isdigit()) else \
            next((i for i, v in enumerate(values) if v == str(ref)), None)
        if idx is None or not 0 <= idx < n:
            continue
        cell, t, x = cells[idx]
        b.anim(cell, "highlight", frame, b.timing.seconds(0.35), color=b.style["highlight"], emission=0.8)
        b.anim(cell, "slide", frame, b.timing.seconds(0.4), offset=[0, 0, 0.35], persist=True)
        b.anim(t, "slide", frame, b.timing.seconds(0.4), offset=[0, 0, 0.35], persist=True)

    # Pointers: {"i": 0, "j": 4} -> labelled arrows above the cells.
    pointers = c.get("pointers") or {}
    if isinstance(pointers, list):
        pointers = {label_of(p): p.get("index", 0) for p in pointers if isinstance(p, dict)}
    pcols = [b.style["accent"], b.style["colors"]["success"], b.style["colors"]["warning"]]
    for k, (name, idx) in enumerate(list(pointers.items())[:3]):
        try:
            idx = int(idx)
        except (TypeError, ValueError):
            continue
        if not 0 <= idx < n:
            continue
        x = cells[idx][2]
        top = size + 1.25 + 0.0 * k
        col = pcols[k % len(pcols)]
        frame = b.timing.reveal_end + k * b.timing.seconds(0.3)
        b.arrow(f"ptr_{name}", [[x, -0.1, top], [x, -0.1, size + 0.15]], radius=0.03, color=col, head=0.11,
                material="neon", emission=2.5, start=frame)
        pt = b.text(f"ptr_label_{name}", str(name), [x, -0.1, top + 0.3], size=0.38, color=col, font="mono")
        b.anim(pt, "pop", frame, b.timing.seconds(0.3))
    b.ambient_dust([0, 0, 0.5], max(W, 3))
    b.set_camera(azimuth=-16, elevation=16, orbit=12)


# ------------------------------------------------------------------ stack
def build_stack(b: Builder, c: Dict[str, Any]) -> None:
    items = as_items(c.get("layers") or c.get("items") or c.get("steps") or [], max_items=8)
    if not items:
        items = as_items(["Application", "Transport", "Network", "Link"])
    order = str(c.get("order", "top_down")).lower()
    # Items are listed top -> bottom by default (OSI style); build from the bottom.
    seq = list(reversed(items)) if order in {"top_down", "top", "topdown"} else list(items)
    n = len(seq)
    W = 4.4 if b.portrait else 5.2
    D = 2.4
    h = 0.42
    gap = 0.2
    auto_icons = as_bool(c.get("icons"), True)
    pal = b.style["palette"]
    starts = b.stagger(n)
    override = b.reveal_override()
    if override:
        starts = [override + i * b.timing.seconds(0.15) for i in range(n)]
    layers = []
    for k, it in enumerate(seq):
        z = k * (h + gap)
        color = item_color(b, it, n - 1 - k)
        w = W * (1.0 - 0.035 * k) if as_bool(c.get("taper"), False) else W
        slab = b.add("box", f"layer_{k}", loc=[0, 0, z + h / 2], size=[w, D, h], radius=0.1, color=color,
                     material=material_for(b.style, "solid"), emission=0.12)
        icon = pick_icon(it, auto_icons)
        label = wrap(it["label"], 22, 1)
        tx = -w / 2 + (1.0 if icon else 0.35)
        t = b.text(f"layer_text_{k}", label, [tx, -D / 2 - 0.02, z + h / 2], size=fit_size(label, w - 1.4, 0.27, 0.16),
                   color="#ffffff", align="left")
        parts = [t]
        if icon:
            ic = b.add("icon", f"layer_icon_{k}", svg=icon, size=0.32, loc=[-w / 2 + 0.55, -D / 2 - 0.03, z + h / 2],
                       color="#ffffff", material="text", emission=0.8)
            parts.append(ic)
        if it.get("detail"):
            dt = b.text(f"layer_detail_{k}", wrap(it["detail"], 18, 1), [w / 2 - 0.3, -D / 2 - 0.02, z + h / 2],
                        size=0.17, color=mix("#ffffff", color, 0.25), align="right", font="regular")
            parts.append(dt)
        b.anim(slab, "drop", starts[k], b.timing.seconds(0.6), distance=2.2)
        for p in parts:
            b.anim(p, "drop", starts[k], b.timing.seconds(0.6), distance=2.2)
        layers.append((slab, parts, it))

    targets = [(cue.frame, cue.args.get("item", cue.args.get("index"))) for cue in b.cue_frames({"focus_item", "highlight"})]
    if not targets and c.get("highlight") not in (None, ""):
        targets = [(b.timing.focus_start, c["highlight"])]
    for frame, ref in targets:
        idx = None
        if isinstance(ref, (int, float)):
            idx = n - 1 - int(ref) if order in {"top_down", "top", "topdown"} else int(ref)
        else:
            idx = next((k for k, (_, _, it) in enumerate(layers) if it["label"].lower() == str(ref).lower()), None)
        if idx is None or not 0 <= idx < n:
            continue
        slab, parts, _ = layers[idx]
        # Portrait frames are narrow: a shorter slide keeps the slab on screen.
        out = [0.85 if b.portrait else 1.3, -0.35, 0]
        b.anim(slab, "slide", frame, b.timing.seconds(0.5), offset=out, persist=True)
        b.anim(slab, "highlight", frame, b.timing.seconds(0.5), color=b.style["highlight"], emission=0.2)
        for p in parts:
            b.anim(p, "slide", frame, b.timing.seconds(0.5), offset=out, persist=True)
        for j, (other, oparts, it) in enumerate(layers):
            if j != idx:
                b.anim(other, "dim", frame, b.timing.seconds(0.5), color=mix(b.get(other)["color"], b.style["background"], 0.45))
    b.ambient_dust([0, 0, n * (h + gap) / 2], max(W, n * 0.6))
    b.set_camera(azimuth=-24, elevation=24, orbit=14, frame_points=[[W / 2 + 1.4, -D / 2, 0]])


__all__ = ["build_graph", "build_tree", "build_array", "build_stack"]
