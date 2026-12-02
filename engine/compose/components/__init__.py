"""Registry of segment components (no Manim import here, so validation stays fast).

Each component lives in engine/compose/components/<kind>.py and exposes `play(scene, seg)`.
`requires`  data keys a segment of this kind must carry.
`min_line`  minimum seconds a narration line occupies (components with several quick
            animations per line need room even when the line is short).
`sfx`       default sound events: (moment, sound, gain, offset seconds).
`formats`   frame formats the component lays out for (default: long_16x9 only).
`hold`      (moment, seconds): keep the segment running this long after that moment,
            e.g. an end card that stays up for YouTube end-screen elements.

Moments are named points inside a component. A moment resolves to the start of the narration
line with the same id, unless the segment's `cues` maps it elsewhere ("line_id" or "line_id+1.5").
"""
from __future__ import annotations

REGISTRY: dict[str, dict] = {
    "dsa_board": {
        "requires": ["frames"],
        "formats": ("long_16x9", "reel_9x16"),
        "moments": "one board per frame's line id",
        "sfx": [],
    },
    "title_hero": {
        "requires": ["kicker", "title", "subtitle"],
        "moments": "start; reveal (teaser answer); cards",
        "sfx": [],
    },
    "problem_statement": {
        "requires": ["statement", "example"],
        "moments": "statement.N; example; highlight; output; rule.N",
        "sfx": [],
    },
    "pair_scan": {
        "requires": ["array", "target", "code"],
        "moments": "show; start; found; count; complexity; notes; end",
        "sfx": [("found", "ding", 0.22, 0.25)],
    },
    "key_idea": {
        "requires": ["kicker", "old", "new"],
        "moments": "header; formula; example; question; table; rows; steps",
        "sfx": [],
    },
    "hashmap_walk": {
        "requires": ["array", "target", "steps", "result"],
        "moments": "start; sN.move; sN.need; sN.check; sN.store; found; compare",
        "min_line": 1.15,
        "sfx": [("s*.store", "pop", 0.22, 0.25), ("found", "ding", 0.3, 0.1)],
    },
    "code_walkthrough": {
        "requires": [],
        "formats": ("long_16x9", "reel_9x16"),
        "moments": "one per line id (each line carries hl + note)",
        "sfx": [],
    },
    "terminal_run": {
        "requires": ["tests"],
        "moments": "run; <test id>; pass",
        "sfx": [("pass", "ding", 0.25, 0.05)],
    },
    "reel_hook": {
        "requires": ["title", "array", "target"],
        "moments": "start; question; reveal; chips",
        "formats": ("reel_9x16",),
        "sfx": [("reveal", "ding", 0.25, 0.05), ("chips", "whoosh_s", 0.2, 0.0)],
    },
    "reel_idea": {
        "requires": ["formula"],
        "moments": "start; formula; example; question; table",
        "formats": ("reel_9x16",),
        "sfx": [("table", "pop", 0.2, 0.0)],
    },
    "reel_walk": {
        "requires": ["array", "target", "steps", "result"],
        "moments": "start; sN (one line per step, split into move/need/check/store); found",
        "formats": ("reel_9x16",),
        "sfx": [("s*", "tick", 0.18, 0.0), ("found", "ding", 0.3, 0.1)],
    },
    "reel_outro": {
        "requires": ["cta"],
        "moments": "start (complexity); pass; cta",
        "formats": ("reel_9x16",),
        "hold": ("cta", 3.2),
        "sfx": [("pass", "ding", 0.22, 0.05), ("cta", "whoosh_s", 0.2, 0.0)],
    },
    "code_show": {
        "requires": ["codes"],
        "moments": "code.N (default: the Nth narration line)",
        "sfx": [("code.*", "whoosh_s", 0.18, 0.0)],
    },
    "complexity_compare": {
        "requires": ["cards"],
        "moments": "time; space; other; pattern; tip",
        "sfx": [],
    },
    "recap_outro": {
        "requires": ["title", "steps", "end"],
        "moments": "recap; step.N; next; end",
        "hold": ("end", 14.0),
        "sfx": [("end", "ding", 0.2, 0.0)],
    },
}
