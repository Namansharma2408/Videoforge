"""Minimal example content per viz3d template.

Used by ``scripts/viz3d_preview.py``, the tests and the docs. Examples are
deliberately short — the templates are expected to look good from very
little input.
"""

EXAMPLES = {
    "bar_chart_3d": {
        "chapter": "BY THE NUMBERS",
        "content": {
            "title": "Most used languages",
            "data": {"Python": 49, "JavaScript": 62, "Java": 30, "Go": 14, "Rust": 13},
            "unit": "%", "highlight": "max",
        },
    },
    "line_chart_3d": {
        "chapter": "TREND",
        "content": {
            "title": "Model accuracy per epoch",
            "series": [0.42, 0.58, 0.67, 0.74, 0.78, 0.81, 0.83, 0.84],
            "x_labels": ["E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8"],
            "highlight": 3,
        },
    },
    "donut_chart_3d": {
        "chapter": "BREAKDOWN",
        "content": {
            "title": "Where the time goes",
            "data": ["Coding: 35", "Meetings: 25", "Debugging: 30", "Docs: 10"],
            "highlight": "Debugging",
        },
    },
    "graph_3d": {
        "chapter": "GRAPHS",
        "content": {
            "title": "Breadth-first search",
            "nodes": ["A", "B", "C", "D", "E", "F"],
            "edges": ["A-B", "A-C", "B-D", "C-D", "C-E", "D-F", "E-F"],
            "traverse": "bfs",
        },
    },
    "tree_3d": {
        "chapter": "DATA STRUCTURES",
        "content": {
            "title": "Searching a BST for 7",
            "tree": [8, 3, 10, 1, 6, None, 14, None, None, 4, 7, 13],
            "search": 7,
        },
    },
    "array_3d": {
        "chapter": "MEMORY",
        "content": {
            "title": "Two pointers",
            "values": [2, 7, 11, 15, 19, 24],
            "pointers": {"left": 0, "right": 5},
            "highlight": [1, 4],
        },
    },
    "stack_3d": {
        "chapter": "NETWORKING",
        "content": {
            "title": "The TCP/IP stack",
            "layers": [
                {"label": "Application", "detail": "HTTP, DNS"},
                {"label": "Transport", "detail": "TCP, UDP"},
                {"label": "Internet", "detail": "IP"},
                {"label": "Link", "detail": "Ethernet, Wi-Fi"},
            ],
            "highlight": "Transport",
        },
    },
    "flow_3d": {
        "chapter": "HOW IT WORKS",
        "content": {
            "title": "What happens on a request",
            "steps": [
                {"label": "Browser", "detail": "sends GET /users"},
                {"label": "API Server", "detail": "checks the token"},
                {"label": "Database", "detail": "runs the query"},
            ],
        },
    },
    "icon_hero_3d": {
        "chapter": "CONCEPT",
        "content": {
            "label": "Caching",
            "icon": "zap",
            "caption": "Keep a copy close so you never fetch twice",
            "related": ["Memory", "Speed", "Database", "Server"],
        },
    },
    "compare_3d": {
        "chapter": "SHOWDOWN",
        "content": {
            "title": "SQL vs NoSQL",
            "left": {"label": "SQL", "icon": "table", "points": ["Fixed schema", "Joins", "ACID"]},
            "right": {"label": "NoSQL", "icon": "braces", "points": ["Flexible", "Scales out", "Fast writes"]},
            "winner": "right",
        },
    },
    "timeline_3d": {
        "chapter": "HISTORY",
        "content": {
            "title": "A short history of Python",
            "events": ["1991: Python 0.9", "2000: Python 2.0", "2008: Python 3.0", "2023: Python 3.12"],
        },
    },
    "image_gallery_3d": {
        "chapter": "GALLERY",
        "content": {
            "title": "Three building blocks",
            "images": [
                {"src": "img:local/placeholder", "caption": "A box"},
                {"src": "database", "caption": "Storage"},
                {"src": "cloud", "caption": "Cloud"},
            ],
        },
    },
    "surface_3d": {
        "chapter": "MATH",
        "content": {"title": "A saddle and its ripples", "expr": "sin(x) * cos(y)"},
    },
}
