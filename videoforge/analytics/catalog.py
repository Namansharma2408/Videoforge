"""Join every published YouTube / Instagram video to its output folder and analytics tags.

    published video (platform, remote_id) --links--> output folder --tags--> analytics block

Links come from data/verified_video_links.json, every *_upload_results.json under data/output,
the upload-job ledger, and finally an exact title match against each folder's metadata.
Tags come from the spec that built the folder (its `analytics` block); folders published before
specs carried tags fall back to the fixed rules in legacy.py.
"""
from __future__ import annotations

import glob
import json
import re
import sqlite3
from datetime import datetime, timezone
from functools import cache
from pathlib import Path

from videoforge.analytics import legacy

ROOT = legacy.ROOT
DATA = ROOT / "data"
OUT = DATA / "output"
ANALYTICS = DATA / "analytics"
SNAPSHOTS = ANALYTICS / "snapshots.jsonl"
CATALOG = ANALYTICS / "catalog.json"
DB = DATA / "videoforge.sqlite3"
VIDEO_GROUPS = ("uploading", "3d_videos", "long_form_youtube", "striver_150_series")


def rel_folder(path: str) -> str | None:
    """'data/output/uploading/001_x/file.mp4' or 'output/uploading/001_x' -> 'uploading/001_x'."""
    parts = Path(path).parts
    for i, part in enumerate(parts):
        if part in VIDEO_GROUPS:
            depth = 3 if part == "striver_150_series" else 2
            tail = parts[i:i + depth]
            if part == "striver_150_series" and len(tail) == 3 and not re.search(r"_(full|reel)$", tail[2]):
                tail = tail[:2]
            if part != "striver_150_series" and len(tail) == 2 and not re.match(r"\d+_", tail[1]) and len(parts) > i + 2 \
                    and re.match(r"\d+_", parts[i + 2]):
                tail = parts[i:i + 3]          # a season sub-folder: long_form_youtube/history_season_01/01_x
            return "/".join(tail) if len(tail) >= 2 else None
    return None


# ---------------------------------------------------------------- tags from specs
@cache
def spec_tags() -> dict[str, dict]:
    """Output folder -> analytics block, read from every spec that has one."""
    found: dict[str, dict] = {}
    for path in glob.glob(str(ROOT / "specs/**/*.json"), recursive=True):
        try:
            spec = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(spec, dict) or not spec.get("analytics"):
            continue
        if "episode" in spec and "reel" in spec and "full" in spec:      # Striver episode
            base = f"striver_150_series/{spec['episode']:03d}_{spec['slug']}"
            for version in ("full", "reel"):
                tags = dict(spec["analytics"], format="short" if version == "reel" else "long")
                found[f"{base}/{spec['episode']:03d}_{spec['slug']}_{version}"] = tags
            continue
        folder = (spec.get("output") or {}).get("folder") or (spec.get("publish") or {}).get("folder")
        if folder and (rel := rel_folder(folder)):
            found[rel] = spec["analytics"]
    return found


def tags_for(folder: str) -> dict | None:
    return spec_tags().get(folder) or legacy.infer(folder)


# ---------------------------------------------------------------- links
def _norm_title(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


@cache
def _title_index() -> dict[str, str]:
    index: dict[str, str] = {}
    for meta in OUT.glob("**/youtube_metadata.json"):
        folder = rel_folder(str(meta.parent))
        if not folder:
            continue
        try:
            title = json.loads(meta.read_text(encoding="utf-8")).get("title", "")
        except (OSError, ValueError):
            continue
        if title:
            index.setdefault(_norm_title(title), folder)
    for caption in OUT.glob("**/instagram_caption.txt"):
        folder = rel_folder(str(caption.parent))
        lines = caption.read_text(encoding="utf-8", errors="ignore").strip().splitlines()
        if folder and lines:
            index.setdefault(_norm_title(lines[0][:200]), folder)
    return index


def _collect_ids(obj, into: set[str]):
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key in ("video_id", "media_id", "id", "youtube", "instagram") and isinstance(value, str):
                into.add(value)
            _collect_ids(value, into)
    elif isinstance(obj, list):
        for value in obj:
            _collect_ids(value, into)


def link_index() -> dict[str, str]:
    """remote_id -> output folder for every upload we have a record of."""
    links: dict[str, str] = {}
    registry = DATA / "verified_video_links.json"
    if registry.exists():
        for path, entry in json.loads(registry.read_text(encoding="utf-8")).items():
            if folder := rel_folder(path):
                for rid in [entry.get("youtube"), entry.get("instagram"), *entry.get("youtube_aliases", [])]:
                    if rid:
                        links.setdefault(rid, folder)
    for path in OUT.glob("**/*upload_results.json"):
        if "story" in path.name:
            continue
        folder = rel_folder(str(path.parent))
        try:
            ids: set[str] = set()
            _collect_ids(json.loads(path.read_text(encoding="utf-8")), ids)
        except (OSError, ValueError):
            continue
        for rid in ids:
            if folder:
                links.setdefault(rid, folder)
    if DB.exists():
        with sqlite3.connect(DB) as db:
            for video, rid in db.execute("select video, remote_id from videoforge_uploadjob where remote_id != ''"):
                if folder := rel_folder(video):
                    links.setdefault(rid, folder)
    return links


def resolve(remote_id: str, title: str, links: dict[str, str]) -> tuple[str | None, str]:
    if remote_id in links:
        return links[remote_id], "upload_record"
    norm = _norm_title(title)
    if norm in _title_index():
        return _title_index()[norm], "title_match"
    # Striver full videos: "Move Zeros to End | Striver 150 #001 | ..."
    if m := re.search(r"Striver 150 #(\d{3})", title):
        for folder in OUT.glob(f"striver_150_series/{m.group(1)}_*/*_full"):
            return rel_folder(str(folder)), "title_match"
    return None, "unmatched"


# ---------------------------------------------------------------- published videos + snapshots
def published() -> list[dict]:
    with sqlite3.connect(DB) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("select platform, remote_id, title, published_at, permalink, views "
                          "from videoforge_publishedvideo").fetchall()
    return [dict(r) for r in rows]


def append_snapshot(platform: str, videos: dict[str, dict], at: datetime | None = None, path: Path = SNAPSHOTS) -> None:
    """One line per platform sync: {"at", "platform", "videos": {remote_id: {"views", "likes", ...}}}."""
    path.parent.mkdir(parents=True, exist_ok=True)
    at = at or datetime.now(timezone.utc)
    line = {"at": at.isoformat(timespec="seconds"), "platform": platform, "videos": videos}
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(line, separators=(",", ":")) + "\n")


def snapshots() -> list[dict]:
    if not SNAPSHOTS.exists():
        return []
    return [json.loads(line) for line in SNAPSHOTS.read_text(encoding="utf-8").splitlines() if line.strip()]


def seed_snapshot_from_db() -> bool:
    """Record the current dashboard counts as a snapshot if none exists for that sync yet."""
    taken = {(s["platform"], s["at"]) for s in snapshots()}
    added = False
    with sqlite3.connect(DB) as db:
        for platform, verified in db.execute("select platform, verified_at from videoforge_mediasync where verified_at is not null"):
            at = datetime.fromisoformat(verified).replace(tzinfo=timezone.utc).replace(microsecond=0)
            if (platform, at.isoformat(timespec="seconds")) in taken:
                continue
            rows = db.execute("select remote_id, views from videoforge_publishedvideo where platform=?", (platform,))
            append_snapshot(platform, {rid: {"views": v} for rid, v in rows if v is not None}, at)
            added = True
    return added


def build_catalog() -> dict:
    """Write data/analytics/catalog.json: every published video with its folder, tags and latest metrics."""
    links = link_index()
    latest: dict[tuple[str, str], dict] = {}
    for snap in snapshots():
        for rid, metrics in snap["videos"].items():
            latest[(snap["platform"], rid)] = metrics
    videos, problems = [], []
    for row in published():
        folder, how = resolve(row["remote_id"], row["title"], links)
        tags = tags_for(folder) if folder else None
        if not tags:
            problems.append({"platform": row["platform"], "remote_id": row["remote_id"], "title": row["title"],
                             "folder": folder, "reason": "no folder" if not folder else "no tags"})
        videos.append({**row, **latest.get((row["platform"], row["remote_id"]), {}), "views": row["views"],
                       "folder": folder, "linked_by": how, "tags": tags})
    catalog = {"built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "videos": videos, "untagged": problems}
    ANALYTICS.mkdir(parents=True, exist_ok=True)
    CATALOG.write_text(json.dumps(catalog, indent=1), encoding="utf-8")
    return catalog
