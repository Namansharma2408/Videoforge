"""Find the compose spec that owns an output folder.

specs/ is the source of truth: the spec whose output.folder has the same final path component
wins. The source_spec.json copy written into a built folder is only a fallback."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def find_spec(folder: str | Path) -> Path | None:
    folder = Path(folder)
    own = folder / "source_spec.json"
    for p in sorted((ROOT / "specs").rglob("*.json")):
        try:
            out = json.loads(p.read_text(encoding="utf-8")).get("output", {}).get("folder", "")
        except (OSError, ValueError):
            continue
        if out and Path(out).name == folder.name:
            return p
    return own if own.exists() else None
