"""Progressive loading of VideoForge documentary production skills."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parent
STAGE_SKILLS = {
    "research": ("research",),
    "screenplay": ("research", "screenwriting"),
    "storyboard": ("direction", "asset_presentation", "simulation"),
    "narration": ("screenwriting", "narration"),
    "timeline": ("editing", "narration"),
    "render": ("direction", "asset_presentation", "simulation", "editing"),
    "sound": ("sound", "narration"),
    "qc": ("quality", "research", "asset_presentation", "simulation", "narration", "sound", "editing"),
}


def load_skills(stage: str, extra: Iterable[str] = ()) -> list[dict[str, str]]:
    """Load only the native skill notes required by a stage; raise for unknown IDs."""
    registry = json.loads((ROOT / "registry.json").read_text(encoding="utf-8"))["skills"]
    contracts = json.loads((ROOT / "contracts.json").read_text(encoding="utf-8"))["contracts"]
    if stage not in STAGE_SKILLS:
        raise ValueError(f"unknown documentary stage: {stage}")
    requested = list(dict.fromkeys((*STAGE_SKILLS.get(stage, ()), *extra)))
    unknown = sorted(set(requested) - registry.keys())
    if unknown:
        raise ValueError(f"unknown documentary skill(s): {', '.join(unknown)}")
    return [{"id": key, "contract": registry[key]["output_contract"], "schema": contracts[key],
             "instructions": (ROOT / registry[key]["file"]).read_text(encoding="utf-8")}
            for key in requested]


def skill_manifest(stage: str) -> list[str]:
    return [item["id"] for item in load_skills(stage)]
