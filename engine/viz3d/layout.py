"""Deterministic layouts for trees and graphs (pure Python, no Blender).

All layouts return positions in "board" coordinates: x to the right, z up,
y depth (0 for flat boards). They are deterministic so a re-render of the
same spec produces the same picture.
"""

from __future__ import annotations

import math
import random
from typing import Dict, List, Optional, Sequence, Tuple


# ----------------------------------------------------------------- trees
def layout_tree(root: Dict, sibling_gap: float = 1.0, level_gap: float = 1.25) -> List[Dict]:
    """Tidy top-down tree layout.

    Leaves are placed left to right, parents centered over their children.
    Binary nodes (``slots``) keep an empty slot for a missing child so a lone
    right child is drawn to the right. Returns a flat list of nodes in
    breadth-first order with ``x``, ``z``, ``depth``, ``parent`` (index) and
    ``path`` (labels from the root).
    """
    flat: List[Dict] = []
    cursor = [0.0]

    def visit(node: Dict, depth: int, parent: Optional[int], path: Tuple[str, ...]) -> float:
        index = len(flat)
        entry = {"uid": index, "node": node, "label": str(node.get("label", "")), "depth": depth, "parent": parent,
                 "path": path + (str(node.get("label", "")),), "x": 0.0, "z": -depth * level_gap,
                 "side": node.get("_side")}
        flat.append(entry)
        slots = node.get("slots")
        if slots is not None:
            xs = []
            for side, child in zip(("L", "R"), slots):
                if child is None:
                    xs.append(cursor[0])
                    cursor[0] += sibling_gap * 0.6
                else:
                    child["_side"] = side
                    xs.append(visit(child, depth + 1, index, entry["path"]))
            x = sum(xs) / len(xs) if xs else cursor[0]
            if not any(slots):
                x = cursor[0]
                cursor[0] += sibling_gap
        else:
            kids = node.get("children") or []
            if kids:
                xs = [visit(child, depth + 1, index, entry["path"]) for child in kids]
                x = (xs[0] + xs[-1]) / 2
            else:
                x = cursor[0]
                cursor[0] += sibling_gap
        entry["x"] = x
        return x

    visit(root, 0, None, ())
    if flat:
        xs = [e["x"] for e in flat]
        mid = (min(xs) + max(xs)) / 2
        for e in flat:
            e["x"] -= mid
    flat.sort(key=lambda e: (e["depth"], e["x"]))
    new_index = {e["uid"]: i for i, e in enumerate(flat)}
    for e in flat:
        e["parent"] = new_index[e["parent"]] if e["parent"] is not None else None
    return flat


# ---------------------------------------------------------------- graphs
def _adjacency(n: int, edges: Sequence[Tuple[int, int]]) -> List[List[int]]:
    adj: List[List[int]] = [[] for _ in range(n)]
    for a, b in edges:
        adj[a].append(b)
        adj[b].append(a)
    return adj


def layout_circle(n: int, radius: float = 2.0) -> List[Tuple[float, float, float]]:
    return [(radius * math.cos(math.pi / 2 - 2 * math.pi * i / n), 0.0,
             radius * math.sin(math.pi / 2 - 2 * math.pi * i / n)) for i in range(n)]


def layout_sphere(n: int, radius: float = 2.0) -> List[Tuple[float, float, float]]:
    """Fibonacci sphere — even 3D spread for orbit shots."""
    out = []
    golden = math.pi * (3 - math.sqrt(5))
    for i in range(n):
        y = 1 - 2 * (i + 0.5) / n
        r = math.sqrt(max(0.0, 1 - y * y))
        a = golden * i
        out.append((radius * r * math.cos(a), radius * r * math.sin(a), radius * y))
    return out


def is_dag(n: int, edges: Sequence[Tuple[int, int]]) -> bool:
    indeg = [0] * n
    out: List[List[int]] = [[] for _ in range(n)]
    for a, b in edges:
        out[a].append(b)
        indeg[b] += 1
    queue = [i for i in range(n) if indeg[i] == 0]
    seen = 0
    while queue:
        v = queue.pop()
        seen += 1
        for w in out[v]:
            indeg[w] -= 1
            if indeg[w] == 0:
                queue.append(w)
    return seen == n


def layout_layered(n: int, edges: Sequence[Tuple[int, int]], gap_x: float = 1.6,
                   gap_z: float = 1.4, horizontal: bool = False) -> List[Tuple[float, float, float]]:
    """Longest-path layering for DAGs with barycentric ordering inside layers."""
    preds: List[List[int]] = [[] for _ in range(n)]
    for a, b in edges:
        preds[b].append(a)
    layer = [0] * n
    for _ in range(n):
        changed = False
        for a, b in edges:
            if layer[b] < layer[a] + 1:
                layer[b] = layer[a] + 1
                changed = True
        if not changed:
            break
    layers: Dict[int, List[int]] = {}
    for v in range(n):
        layers.setdefault(layer[v], []).append(v)
    pos_in_layer = {v: i for vs in layers.values() for i, v in enumerate(vs)}
    for depth in sorted(layers)[1:]:
        vs = layers[depth]
        vs.sort(key=lambda v: (sum(pos_in_layer[p] for p in preds[v]) / len(preds[v])) if preds[v] else pos_in_layer[v])
        for i, v in enumerate(vs):
            pos_in_layer[v] = i
    out = [(0.0, 0.0, 0.0)] * n
    for depth, vs in layers.items():
        k = len(vs)
        for i, v in enumerate(vs):
            offset = (i - (k - 1) / 2) * gap_x
            if horizontal:
                out[v] = (depth * gap_x * 1.3, 0.0, -offset * gap_z / gap_x)
            else:
                out[v] = (offset, 0.0, -depth * gap_z)
    xs = [p[0] for p in out]
    zs = [p[2] for p in out]
    cx, cz = (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2
    return [(x - cx, y, z - cz) for x, y, z in out]


def layout_force(n: int, edges: Sequence[Tuple[int, int]], aspect: float = 1.0, depth: float = 0.0,
                 seed: int = 3, iterations: int = 400) -> List[Tuple[float, float, float]]:
    """Fruchterman-Reingold in the X-Z plane (optional small Y depth).

    ``aspect`` is width/height of the target area. Output is centered and
    scaled so the average edge is ~1.6 units long.
    """
    if n == 0:
        return []
    if n == 1:
        return [(0.0, 0.0, 0.0)]
    rnd = random.Random(seed)
    # Start from a circle (stable, avoids tangles) with slight jitter.
    pos = [[math.cos(2 * math.pi * i / n) * aspect + rnd.uniform(-.05, .05), 0.0,
            math.sin(2 * math.pi * i / n) + rnd.uniform(-.05, .05)] for i in range(n)]
    area = 4.0 * aspect
    k = math.sqrt(area / n)
    temp = 0.3
    for it in range(iterations):
        disp = [[0.0, 0.0] for _ in range(n)]
        for i in range(n):
            for j in range(i + 1, n):
                dx = pos[i][0] - pos[j][0]
                dz = pos[i][2] - pos[j][2]
                d = math.hypot(dx, dz) or 1e-4
                f = k * k / d
                disp[i][0] += dx / d * f; disp[i][1] += dz / d * f
                disp[j][0] -= dx / d * f; disp[j][1] -= dz / d * f
        for a, b in edges:
            dx = pos[a][0] - pos[b][0]
            dz = pos[a][2] - pos[b][2]
            d = math.hypot(dx, dz) or 1e-4
            f = d * d / k
            disp[a][0] -= dx / d * f; disp[a][1] -= dz / d * f
            disp[b][0] += dx / d * f; disp[b][1] += dz / d * f
        for i in range(n):
            # Gentle gravity + aspect squash keep the layout inside the frame.
            disp[i][0] -= pos[i][0] * 0.05 / aspect
            disp[i][1] -= pos[i][2] * 0.05 * aspect
            d = math.hypot(*disp[i]) or 1e-4
            step = min(d, temp)
            pos[i][0] += disp[i][0] / d * step
            pos[i][2] += disp[i][1] / d * step
        temp = max(0.01, temp * 0.985)
    xs = [p[0] for p in pos]
    zs = [p[2] for p in pos]
    cx, cz = (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2
    lengths = [math.hypot(pos[a][0] - pos[b][0], pos[a][2] - pos[b][2]) for a, b in edges] or [1.0]
    scale = 1.7 / (sum(lengths) / len(lengths) or 1.0)
    min_gap = min((math.hypot(pos[i][0] - pos[j][0], pos[i][2] - pos[j][2])
                   for i in range(n) for j in range(i + 1, n)), default=1.0)
    scale = max(scale, 1.25 / (min_gap or 1.0)) if min_gap * scale < 1.25 else scale
    return [((p[0] - cx) * scale, (rnd.uniform(-depth, depth) if depth else 0.0), (p[2] - cz) * scale) for p in pos]


def bfs_order(n: int, edges: Sequence[Tuple[int, int]], start: int = 0, directed: bool = False) -> List[int]:
    adj: List[List[int]] = [[] for _ in range(n)]
    for a, b in edges:
        adj[a].append(b)
        if not directed:
            adj[b].append(a)
    seen, order, queue = {start}, [], [start]
    while queue:
        v = queue.pop(0)
        order.append(v)
        for w in adj[v]:
            if w not in seen:
                seen.add(w)
                queue.append(w)
    order.extend(i for i in range(n) if i not in seen)
    return order


__all__ = ["layout_tree", "layout_circle", "layout_sphere", "layout_layered", "layout_force",
           "is_dag", "bfs_order"]
