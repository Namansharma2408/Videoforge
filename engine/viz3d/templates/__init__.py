"""Registry of native 3D (viz3d) templates.

Each entry: ``build`` (layout function), ``required`` content keys (kept
minimal — every template renders something sensible from very little),
``fields`` (accepted content keys, used by spec validation) and ``cues``
(beat cues the template reacts to).
"""

from __future__ import annotations

from .charts import build_bar_chart, build_donut_chart, build_line_chart
from .structures import build_array, build_graph, build_stack, build_tree
from .concepts import (build_compare, build_flow, build_icon_hero, build_image_gallery, build_surface,
                       build_timeline)

COMMON_FIELDS = {"title", "subtitle", "camera", "look"}
COMMON_CUES = ["reveal_all", "focus_item"]

TEMPLATES_3D = {
    "bar_chart_3d": {
        "build": build_bar_chart, "required": ["data"],
        "fields": {"data", "unit", "highlight", "sort", "shape", "single_color", "show_grid"},
        "cues": COMMON_CUES,
        "summary": "Glossy 3D bars that grow in one by one, value labels, optional highlight of one bar.",
    },
    "line_chart_3d": {
        "build": build_line_chart, "required": ["series"],
        "fields": {"series", "x_labels", "unit", "highlight", "area", "smooth", "y_min"},
        "cues": COMMON_CUES,
        "summary": "Neon line(s) drawing across a 3D panel with points, area ribbon and end-value tag.",
    },
    "donut_chart_3d": {
        "build": build_donut_chart, "required": ["data"],
        "fields": {"data", "unit", "highlight", "percent", "center_text"},
        "cues": COMMON_CUES,
        "summary": "Extruded donut slices with percentages and a legend; the highlighted slice pops out.",
    },
    "graph_3d": {
        "build": build_graph, "required": ["nodes"],
        "fields": {"nodes", "edges", "links", "directed", "layout", "path", "traverse", "start", "highlight", "icons"},
        "cues": COMMON_CUES + ["trace_path"],
        "summary": "Node-link graph (auto, circle, force, layered or 3D sphere layout) with animated path tracing.",
    },
    "tree_3d": {
        "build": build_tree, "required": ["tree"],
        "fields": {"tree", "root", "values", "edges", "kind", "search", "path", "traverse", "icons"},
        "cues": COMMON_CUES + ["trace_path"],
        "summary": "Tidy tree (generic, binary/BST from a level-order list, file tree) with search paths and traversals.",
    },
    "array_3d": {
        "build": build_array, "required": ["values"],
        "fields": {"values", "items", "name", "label", "highlight", "pointers", "show_index"},
        "cues": COMMON_CUES,
        "summary": "Memory cells that drop into place, indices, labelled pointer arrows and highlighted cells.",
    },
    "stack_3d": {
        "build": build_stack, "required": ["layers"],
        "fields": {"layers", "items", "order", "highlight", "icons", "taper"},
        "cues": COMMON_CUES,
        "summary": "Stacked slabs (OSI model, tech stack, call stack) that drop in; a highlighted layer slides out.",
    },
    "flow_3d": {
        "build": build_flow, "required": ["steps"],
        "fields": {"steps", "items", "nodes", "direction", "packets", "numbered", "highlight", "icons"},
        "cues": COMMON_CUES,
        "summary": "Pipeline / request flow: icon cards joined by arrows with data packets streaming through.",
    },
    "icon_hero_3d": {
        "build": build_icon_hero, "required": ["label"],
        "fields": {"label", "term", "text", "icon", "color", "caption", "meaning", "related", "items"},
        "cues": COMMON_CUES,
        "summary": "Big glossy app-style icon tile with neon halo, floating related-concept satellites and a label.",
    },
    "compare_3d": {
        "build": build_compare, "required": ["left", "right"],
        "fields": {"left", "right", "winner", "vs_text"},
        "cues": COMMON_CUES,
        "summary": "Two pedestals with icon tiles (heights from values), VS badge, bullet points and a winner reveal.",
    },
    "timeline_3d": {
        "build": build_timeline, "required": ["events"],
        "fields": {"events", "items", "highlight", "icons"},
        "cues": COMMON_CUES,
        "summary": "Neon rail with glowing event markers and alternating cards (dates, labels, details).",
    },
    "image_gallery_3d": {
        "build": build_image_gallery, "required": ["images"],
        "fields": {"images", "items", "layout", "highlight"},
        "cues": COMMON_CUES,
        "summary": "Images as rounded floating cards (fan, stack or grid) with captions; one can step forward.",
    },
    "surface_3d": {
        "build": build_surface, "required": ["expr"],
        "fields": {"expr", "function", "x_range", "y_range", "label"},
        "cues": COMMON_CUES,
        "summary": "Math surface z=f(x,y) rising from flat, height-colored, with axes and an orbiting camera.",
    },
}

# Content keys that can carry a template's data (aliases accepted by the
# builders). Validation requires at least one of them.
ANY_OF = {
    "bar_chart_3d": ["data", "bars", "values", "items"],
    "line_chart_3d": ["series", "data", "values", "points"],
    "donut_chart_3d": ["data", "slices", "values", "items"],
    "graph_3d": ["nodes", "edges", "links"],
    "tree_3d": ["tree", "root", "values", "edges"],
    "array_3d": ["values", "items", "data"],
    "stack_3d": ["layers", "items", "steps"],
    "flow_3d": ["steps", "items", "nodes"],
    "icon_hero_3d": ["label", "term", "text", "icon"],
    "compare_3d": ["left", "right"],
    "timeline_3d": ["events", "items"],
    "image_gallery_3d": ["images", "items"],
    "surface_3d": ["expr", "function"],
}

for _name, _entry in TEMPLATES_3D.items():
    _entry["any_of"] = ANY_OF[_name]
    _entry["fields"] = set(_entry["fields"]) | COMMON_FIELDS | set(ANY_OF[_name])

__all__ = ["TEMPLATES_3D", "COMMON_FIELDS"]
