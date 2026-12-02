"""Compose renderers. A spec's `renderer` field picks one; each reads its own content block.

    segments     long_16x9  `segments`     Manim components (engine/compose/components), lessons/explainers
    quiz_reel    reel_9x16  `quiz`         one multiple-choice question with countdown + reveal
    quiz_long    long_16x9  `quiz`         intro + N questions + results, Manim
    top5_reel    reel_9x16  `top5`         ranked countdown with logos/photos, Manim + Pillow backdrops
    documentary  long_16x9  `documentary`  photo documentary (Ken Burns, cards, timelines), Pillow compositor

A renderer module exposes run(spec, ctx) -> Path, and may expose thumbnail(spec, folder, ctx).
REQUIRES lists the keys each content block must carry (checked by the schema).
"""
from __future__ import annotations

import importlib
from dataclasses import dataclass, field
from pathlib import Path

REQUIRES = {
    "quiz_reel": ["question", "code", "filename", "options", "answer", "rule", "fix", "next", "hook", "reveal", "outro",
                  "pill", "footer"],
    "quiz_long": ["questions", "topic", "intro", "outro"],
    "top5_reel": ["topic", "theme", "accent", "hook", "items", "outro"],
    "documentary": ["chapters", "images"],
}


@dataclass
class Ctx:
    root: Path
    folder: Path
    work: Path
    preview: bool
    what: set = field(default_factory=set)
    jobs: int = 4
    kinds: set | None = None
    smoke: bool = False
    stills: bool = False


def load(name: str):
    return importlib.import_module(f"engine.compose.renderers.{name}")
