"""Compose engine: one JSON spec (spec_version "2.0") -> finished video package.

The spec selects everything: format, brand colours and fonts, header chrome, voice, music,
segments (each picks a registered component by `kind`), thumbnail layout, Instagram Story,
YouTube metadata, output folder, and optional solution code that the engine executes to verify
every output shown on screen. No per-series Python: new series are new JSON files, and a
missing visual becomes a new component in engine/compose/components.

    python main.py render specs/leetcode/001_two_sum.json --quality preview   # 854px/15fps review copy
    python main.py render specs/leetcode/001_two_sum.json --quality final     # 1080p package + story
    python main.py story  specs/leetcode/001_two_sum.json                     # Instagram Story only
"""
from engine.compose.schema import is_compose_spec, load_spec  # noqa: F401
