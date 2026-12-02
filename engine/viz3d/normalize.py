"""Forgiving input parsing for viz3d templates.

A prompt-written spec rarely uses one exact shape. These helpers accept the
common variants (numbers as strings with units, dicts instead of lists,
``"A -> B"`` edge strings, level-order arrays for binary trees, ...) and
return one canonical form, so templates can focus on layout and look.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

LABEL_KEYS = ("label", "text", "name", "title", "id", "value_label", "key")
VALUE_KEYS = ("value", "y", "count", "amount", "score", "v", "size")


def as_number(value: Any) -> Optional[float]:
    """Parse 12, "12", "12%", "1,200", "$3.5k", "2.1M", "-4" -> float."""
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)):
        return float(value)
    if not isinstance(value, str):
        return None
    text = value.strip().lower().replace(",", "").replace("_", "")
    match = re.search(r"-?\d+(?:\.\d+)?", text)
    if not match:
        return None
    number = float(match.group(0))
    suffix = text[match.end():match.end() + 1]
    number *= {"k": 1e3, "m": 1e6, "b": 1e9}.get(suffix, 1.0)
    return number


def label_of(item: Any, fallback: str = "") -> str:
    if isinstance(item, dict):
        for key in LABEL_KEYS:
            if item.get(key) not in (None, ""):
                return str(item[key])
        return fallback
    if item is None:
        return fallback
    return str(item)


def format_number(value: float, unit: str = "") -> str:
    """Compact, readable value labels: 1200 -> 1.2k, 0.25 -> 0.25, 42 -> 42."""
    a = abs(value)
    if a >= 1e9:
        text = f"{value / 1e9:.1f}B"
    elif a >= 1e6:
        text = f"{value / 1e6:.1f}M"
    elif a >= 1e4:
        text = f"{value / 1e3:.0f}k"
    elif a >= 1e3:
        text = f"{value / 1e3:.1f}k"
    elif a == int(a):
        text = str(int(value))
    elif a >= 10:
        text = f"{value:.1f}"
    else:
        text = f"{value:.2f}".rstrip("0").rstrip(".")
    text = text.replace(".0k", "k").replace(".0M", "M").replace(".0B", "B")
    unit = (unit or "").strip()
    if not unit:
        return text
    if unit in {"%", "x", "ms", "s", "k", "MB", "GB", "°"} or len(unit) <= 2:
        return f"{text}{unit}" if unit in {"%", "x", "°"} else f"{text} {unit}"
    if unit in {"$", "€", "£", "₹"}:
        return f"{unit}{text}"
    return f"{text} {unit}"


def as_series(data: Any) -> List[Dict[str, Any]]:
    """Return ``[{"label", "value", ...extras}]`` from many input shapes."""
    out: List[Dict[str, Any]] = []
    if isinstance(data, dict):
        # {"labels": [...], "values": [...]} or {label: value}
        if isinstance(data.get("values"), list):
            labels = data.get("labels") or data.get("x") or []
            for i, v in enumerate(data["values"]):
                num = as_number(v if not isinstance(v, dict) else next((v.get(k) for k in VALUE_KEYS if k in v), None))
                if num is None:
                    continue
                out.append({"label": str(labels[i]) if i < len(labels) else str(i + 1), "value": num})
            return out
        for key, v in data.items():
            num = as_number(v)
            if num is not None:
                out.append({"label": str(key), "value": num})
        return out
    if not isinstance(data, list):
        return out
    for i, item in enumerate(data):
        if isinstance(item, dict):
            value = None
            for key in VALUE_KEYS:
                if key in item:
                    value = as_number(item[key])
                    break
            if value is None:
                continue
            entry = dict(item)
            entry["label"] = label_of(item, str(i + 1))
            entry["value"] = value
            out.append(entry)
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            num = as_number(item[1])
            if num is not None:
                out.append({"label": str(item[0]), "value": num})
        elif isinstance(item, str) and ":" in item:
            label, _, rest = item.partition(":")
            num = as_number(rest)
            if num is not None:
                out.append({"label": label.strip(), "value": num})
        else:
            num = as_number(item)
            if num is not None:
                out.append({"label": str(i + 1), "value": num})
    return out


def as_items(items: Any, max_items: int = 8) -> List[Dict[str, Any]]:
    """Generic list of labeled items: strings or dicts with label/icon/detail."""
    if isinstance(items, dict):
        items = [{"label": k, "detail": v if isinstance(v, str) else ""} for k, v in items.items()]
    if isinstance(items, str):
        items = [s.strip() for s in re.split(r"\s*(?:->|→|,|\n|\|)\s*", items) if s.strip()]
    out = []
    for i, item in enumerate(items or []):
        if isinstance(item, dict):
            entry = dict(item)
            entry["label"] = label_of(item, f"Item {i + 1}")
            entry["detail"] = str(item.get("detail") or item.get("description") or item.get("subtitle") or "")
            out.append(entry)
        elif item is not None:
            out.append({"label": str(item), "detail": ""})
    return out[:max_items]


_EDGE_RE = re.compile(r"^\s*(.+?)\s*(<->|<-|->|→|—|--|-|=>|,|:)\s*(.+?)\s*$")


def as_nodes_edges(nodes: Any, edges: Any) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Canonical ``nodes=[{id,label,...}]`` and ``edges=[{from,to,label,weight}]``.

    Nodes may be strings or dicts; edges may be dicts, pairs, or strings like
    ``"A -> B"``. Endpoints that match a node label (case-insensitive) are
    mapped to that node's id; unknown endpoints become new nodes.
    """
    canon: List[Dict[str, Any]] = []
    by_key: Dict[str, str] = {}

    def register(raw: Any) -> str:
        if isinstance(raw, dict):
            nid = str(raw.get("id") or label_of(raw, f"n{len(canon)}"))
            label = label_of({k: v for k, v in raw.items() if k != "id"}, nid) if any(k in raw for k in ("label", "text", "name", "title")) else nid
            if raw.get("label") == "":
                label = ""  # explicit blank: an unlabeled node (e.g. a hidden-layer neuron)
            entry = dict(raw)
        else:
            nid = str(raw)
            label = nid
            entry = {}
        key = nid.lower()
        if key in by_key:
            return by_key[key]
        entry["id"] = nid
        entry["label"] = label
        canon.append(entry)
        by_key[key] = nid
        by_key.setdefault(label.lower(), nid)
        return nid

    for raw in (nodes or []):
        register(raw)

    def ref(raw: Any) -> str:
        text = str(raw).strip()
        return by_key.get(text.lower()) or register(text)

    out_edges: List[Dict[str, Any]] = []
    if isinstance(edges, dict):  # adjacency {a: [b, c]}
        edges = [{"from": a, "to": b} for a, bs in edges.items() for b in (bs if isinstance(bs, list) else [bs])]
    for raw in (edges or []):
        if isinstance(raw, dict):
            a = raw.get("from", raw.get("source", raw.get("a")))
            b = raw.get("to", raw.get("target", raw.get("b")))
            if a is None or b is None:
                continue
            entry = {"from": ref(a), "to": ref(b), "label": str(raw.get("label") or ""),
                     "weight": as_number(raw.get("weight"))}
        elif isinstance(raw, (list, tuple)) and len(raw) >= 2:
            entry = {"from": ref(raw[0]), "to": ref(raw[1]),
                     "label": str(raw[2]) if len(raw) > 2 and not isinstance(raw[2], (int, float)) else "",
                     "weight": as_number(raw[2]) if len(raw) > 2 else None}
        elif isinstance(raw, str):
            match = _EDGE_RE.match(raw)
            if not match:
                continue
            entry = {"from": ref(match.group(1)), "to": ref(match.group(3)), "label": "", "weight": None}
        else:
            continue
        if entry["from"] != entry["to"]:
            out_edges.append(entry)
    return canon, out_edges


def as_tree(data: Any) -> Dict[str, Any]:
    """Canonical tree ``{"label", "children": [...], ...extras}``.

    Accepts: nested ``{label, children}`` dicts; ``{"Root": {"A": {}, "B": ["x", "y"]}}``
    mappings; level-order binary arrays ``[8, 3, 10, None, 6]``; or a list of
    ``"parent -> child"`` edges.
    """
    def from_node(node: Any) -> Dict[str, Any]:
        if isinstance(node, dict) and ("children" in node or any(k in node for k in ("label", "text", "name", "value"))):
            entry = {k: v for k, v in node.items() if k != "children"}
            entry["label"] = label_of(node, str(node.get("value", "")))
            if not entry["label"] and "value" in node:
                entry["label"] = str(node["value"])
            kids = node.get("children") or []
            if isinstance(kids, dict):
                kids = [{"label": k, "children": v} if not isinstance(v, dict) or "label" not in v else v for k, v in kids.items()]
            entry["children"] = [from_node(k) for k in kids if k is not None]
            return entry
        if isinstance(node, dict) and len(node) == 1:
            (label, kids), = node.items()
            return from_node({"label": label, "children": _mapping_children(kids)})
        if isinstance(node, dict):
            return {"label": "root", "children": [from_node({"label": k, "children": _mapping_children(v)}) for k, v in node.items()]}
        return {"label": str(node), "children": []}

    def _mapping_children(kids: Any) -> List[Any]:
        if isinstance(kids, dict):
            return [{"label": k, "children": _mapping_children(v)} for k, v in kids.items()]
        if isinstance(kids, list):
            return [k if isinstance(k, dict) else {"label": str(k), "children": []} for k in kids if k is not None]
        if kids in (None, "", {}):
            return []
        return [{"label": str(kids), "children": []}]

    if isinstance(data, list) and data and all(not isinstance(x, (dict, list)) for x in data) \
            and not any(isinstance(x, str) and ("->" in x or "→" in x) for x in data):
        return _from_level_order(data)
    if isinstance(data, list) and data and all(isinstance(x, str) for x in data):
        nodes, edges = as_nodes_edges([], data)
        return _from_edges(nodes, edges)
    if isinstance(data, list) and data and all(isinstance(x, dict) and ("from" in x or "parent" in x) for x in data):
        pairs = [{"from": x.get("from", x.get("parent")), "to": x.get("to", x.get("child"))} for x in data]
        nodes, edges = as_nodes_edges([], pairs)
        return _from_edges(nodes, edges)
    if isinstance(data, list) and len(data) == 1:
        return from_node(data[0])
    if isinstance(data, list):
        return {"label": "root", "children": [from_node(x) for x in data]}
    return from_node(data if data is not None else {"label": "root"})


def _from_level_order(values: List[Any]) -> Dict[str, Any]:
    """Binary tree from a level-order array (``None``/``"null"`` = missing)."""
    def missing(v):
        return v is None or (isinstance(v, str) and v.strip().lower() in {"null", "none", "", "-"})
    if not values or missing(values[0]):
        return {"label": "∅", "children": []}
    nodes = [None if missing(v) else {"label": str(v).rstrip("0").rstrip(".") if isinstance(v, float) else str(v),
                                      "children": [], "binary": True} for v in values]
    root = nodes[0]
    queue = [root]
    i = 1
    while queue and i < len(nodes):
        cur = queue.pop(0)
        left = nodes[i] if i < len(nodes) else None
        right = nodes[i + 1] if i + 1 < len(nodes) else None
        i += 2
        cur["slots"] = [left, right]
        cur["children"] = [c for c in (left, right) if c is not None]
        queue.extend(c for c in (left, right) if c is not None)
    return root


def _from_edges(nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]) -> Dict[str, Any]:
    children: Dict[str, List[str]] = {}
    has_parent = set()
    for e in edges:
        children.setdefault(e["from"], []).append(e["to"])
        has_parent.add(e["to"])
    labels = {n["id"]: n["label"] for n in nodes}
    roots = [n["id"] for n in nodes if n["id"] not in has_parent] or [nodes[0]["id"]] if nodes else []

    def build(nid: str, seen: set) -> Dict[str, Any]:
        seen = seen | {nid}
        return {"label": labels.get(nid, nid), "children": [build(c, seen) for c in children.get(nid, []) if c not in seen]}

    if len(roots) == 1:
        return build(roots[0], set())
    return {"label": "root", "children": [build(r, set()) for r in roots]}


def as_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on", "y"}
    if isinstance(value, (int, float)):
        return bool(value)
    return default


__all__ = ["as_number", "as_series", "as_items", "as_nodes_edges", "as_tree", "as_bool",
           "format_number", "label_of"]
