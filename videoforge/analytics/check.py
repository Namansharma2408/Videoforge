"""`python main.py analytics check`: every spec carries valid analytics tags and every published video resolves to tags."""
from __future__ import annotations

import glob
import json
from pathlib import Path

from pydantic import ValidationError

from engine.spec.analytics import AnalyticsTags
from videoforge.analytics.catalog import ROOT, build_catalog


def check_specs() -> list[str]:
    problems = []
    for path in sorted(glob.glob(str(ROOT / "specs/**/*.json"), recursive=True)):
        rel = Path(path).relative_to(ROOT)
        try:
            spec = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            problems.append(f"{rel}: unreadable JSON ({exc})")
            continue
        if not isinstance(spec, dict):
            continue
        if "analytics" not in spec:
            problems.append(f"{rel}: missing the analytics block")
            continue
        try:
            tags = AnalyticsTags.model_validate(spec["analytics"])
        except ValidationError as exc:
            problems.append(f"{rel}: {exc.errors()[0]['loc']} {exc.errors()[0]['msg']}")
            continue
        if spec.get("spec_version") == "2.0":
            expected = "short" if spec.get("format") == "reel_9x16" else "long"
            if tags.format != expected:
                problems.append(f"{rel}: analytics.format is {tags.format!r} but format {spec.get('format')!r} needs {expected!r}")
    return problems


def check_published() -> list[str]:
    return [f"{p['platform']} {p['remote_id']} {p['title'][:60]!r}: {p['reason']}" for p in build_catalog()["untagged"]]


def check_all() -> list[str]:
    return check_specs() + check_published()
