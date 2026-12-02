"""Local, content-addressed asset intake with explicit rights provenance.

This module never fetches remote files. The caller must obtain a file and verify
its rights before importing it; every import records those claims alongside the
bytes so later packaging can audit them.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import typer

from engine.documentary.artifacts import atomic_json
from rich.console import Console

assets_app = typer.Typer(help="Import and audit local media assets", no_args_is_help=True)
console = Console()
_SCHEMA = 1


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _dimensions(path: Path) -> dict[str, int] | None:
    """Read dimensions for common raster formats and SVG without imaging deps."""
    try:
        with path.open("rb") as f:
            head = f.read(32)
        if head.startswith(b"\x89PNG\r\n\x1a\n"):
            return {"width": int.from_bytes(head[16:20], "big"), "height": int.from_bytes(head[20:24], "big")}
        if head[:6] in (b"GIF87a", b"GIF89a"):
            return {"width": int.from_bytes(head[6:8], "little"), "height": int.from_bytes(head[8:10], "little")}
        if head[:2] == b"\xff\xd8":
            # JPEG dimensions live in a Start Of Frame segment.
            with path.open("rb") as f:
                f.seek(2)
                while True:
                    marker = f.read(2)
                    if len(marker) < 2 or marker[0] != 0xFF:
                        break
                    while marker[1] == 0xFF:
                        marker = bytes((0xFF, f.read(1)[0]))
                    if marker[1] in (0xD8, 0xD9, 0x01) or 0xD0 <= marker[1] <= 0xD7:
                        continue
                    size_bytes = f.read(2)
                    if len(size_bytes) != 2:
                        break
                    size = int.from_bytes(size_bytes, "big")
                    if marker[1] in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                        data = f.read(5)
                        return {"width": int.from_bytes(data[3:5], "big"), "height": int.from_bytes(data[1:3], "big")}
                    f.seek(size - 2, 1)
        if path.suffix.lower() == ".svg":
            from xml.etree import ElementTree as ET
            root = ET.parse(path).getroot()
            w, h = root.attrib.get("width"), root.attrib.get("height")
            if w and h:
                def n(value: str) -> int:
                    return int(float(value.removesuffix("px")))
                return {"width": n(w), "height": n(h)}
            viewbox = root.attrib.get("viewBox", "").replace(",", " ").split()
            if len(viewbox) == 4:
                return {"width": int(float(viewbox[2])), "height": int(float(viewbox[3]))}
    except Exception:
        # Malformed/unrecognized media still imports; dimensions are unknown.
        pass
    return None


def _catalog(root: Path) -> Path:
    return root / "catalog.json"


def _read_catalog(root: Path) -> dict[str, Any]:
    path = _catalog(root)
    if not path.exists():
        return {"schema_version": _SCHEMA, "assets": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema_version") != _SCHEMA or not isinstance(data.get("assets"), list):
        raise ValueError(f"Unsupported or malformed asset catalog: {path}")
    return data


def import_asset(source_path: str | Path, metadata: dict[str, Any], assets_root: str | Path = "assets/local") -> dict[str, Any]:
    """Copy one reviewed local file into a SHA-256 store and register provenance."""
    source = Path(source_path).expanduser().resolve()
    if not source.is_file():
        raise ValueError(f"Asset file does not exist: {source}")
    required = ("source", "license", "commercial_use", "redistribution", "attribution", "dependencies", "variant")
    missing = [key for key in required if key not in metadata or metadata[key] is None]
    if missing:
        raise ValueError("Missing required rights metadata: " + ", ".join(missing))
    if metadata["commercial_use"] not in ("yes", "no", "unknown") or metadata["redistribution"] not in ("yes", "no", "unknown"):
        raise ValueError("commercial_use and redistribution must be yes, no, or unknown")
    if metadata["variant"] not in ("source", "optimized", "derivative"):
        raise ValueError("variant must be source, optimized, or derivative")
    if not isinstance(metadata["dependencies"], list):
        raise ValueError("dependencies must be a list")
    if not isinstance(metadata["license"], str) or not metadata["license"].strip():
        raise ValueError("license must name the applicable terms")
    parent = metadata.get("parent_sha256")
    if metadata["variant"] != "source" and (not isinstance(parent, str) or not re.fullmatch(r"[0-9a-f]{64}", parent)):
        raise ValueError("a derivative or optimized file requires the SHA-256 of its registered parent")
    digest = _sha256(source)
    root = Path(assets_root)
    root.mkdir(parents=True, exist_ok=True)
    with (root / ".import.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = _read_catalog(root)
        same_content = [item for item in data["assets"] if item["sha256"] == digest]
        existing = next((item for item in same_content if item["variant"] == metadata["variant"]), None)
        if parent and not any(item["sha256"] == parent for item in data["assets"]):
            raise ValueError("parent asset must be registered before its derivative")
        blob = root / same_content[0]["file"] if same_content else root / "objects" / digest[:2] / f"{digest}{source.suffix.lower()}"
        if not blob.resolve().is_relative_to(root.resolve()):
            raise ValueError("content store points outside its root")
        blob.parent.mkdir(parents=True, exist_ok=True)
        if not blob.exists():
            fd, name = tempfile.mkstemp(dir=blob.parent)
            staged = Path(name)
            os.close(fd)
            try:
                shutil.copyfile(source, staged)
                if _sha256(staged) != digest:
                    raise ValueError("asset changed during import")
                os.replace(staged, blob)
            finally:
                staged.unlink(missing_ok=True)
        elif _sha256(blob) != digest:
            raise ValueError(f"Content store corruption at {blob}")
        if existing:
            return existing
        record = {"id": f"sha256:{digest}", "sha256": digest, "file": str(blob.relative_to(root)),
            "filename": source.name, "size_bytes": blob.stat().st_size, "dimensions": _dimensions(blob),
            "source": metadata["source"], "source_url": metadata.get("source_url"),
            "source_version": metadata.get("source_version"), "license": metadata["license"],
            "commercial_use": metadata["commercial_use"], "redistribution": metadata["redistribution"],
            "attribution": metadata["attribution"], "dependencies": metadata["dependencies"],
            "variant": metadata["variant"], "parent_sha256": parent,
            "imported_at": datetime.now(timezone.utc).isoformat()}
        data["assets"].append(record)
        atomic_json(_catalog(root), data)
        return record



def verify_assets(assets_root: str | Path = "assets/local") -> dict[str, Any]:
    """Verify catalog structure and stored bytes; return all audit findings."""
    root = Path(assets_root)
    data = _read_catalog(root)
    errors: list[str] = []
    seen: set[tuple[str, str]] = set()
    for index, item in enumerate(data["assets"]):
        prefix = f"assets[{index}]"
        key = (str(item.get("sha256")), str(item.get("variant")))
        if key in seen:
            errors.append(f"{prefix}: duplicate hash and variant")
        seen.add(key)
        file_path = (root / str(item.get("file", ""))).resolve()
        if root.resolve() not in file_path.parents:
            errors.append(f"{prefix}: unsafe file path")
            continue
        if not file_path.is_file():
            errors.append(f"{prefix}: missing file {item.get('file')}")
        elif _sha256(file_path) != item.get("sha256"):
            errors.append(f"{prefix}: SHA-256 mismatch")
        for field in ("source", "license", "commercial_use", "redistribution", "attribution", "dependencies", "variant", "dimensions"):
            if field not in item:
                errors.append(f"{prefix}: missing {field}")
    return {"valid": not errors, "asset_count": len(data["assets"]), "errors": errors}


@assets_app.command("add")
def add_command(file: Path, source: str = typer.Option(...), license: str = typer.Option(..., "--license"),
                commercial_use: str = typer.Option(..., help="yes, no, or unknown"),
                redistribution: str = typer.Option(..., help="yes, no, or unknown"),
                attribution: str = typer.Option(...), source_url: str | None = typer.Option(None),
                source_version: str | None = typer.Option(None), variant: str = typer.Option("source"),
                parent_sha256: str | None = typer.Option(None),
                dependencies: list[str] = typer.Option([], "--dependency", help="Asset dependency; repeat for multiple"),
                assets_root: Path = typer.Option(Path("assets/local"), "--assets-root")):
    """Import a file already present on this machine, with a recorded rights decision."""
    try:
        record = import_asset(file, {"source": source, "license": license, "commercial_use": commercial_use,
            "redistribution": redistribution, "attribution": attribution, "dependencies": dependencies,
            "source_url": source_url, "source_version": source_version, "variant": variant,
            "parent_sha256": parent_sha256}, assets_root)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        console.print(f"[red]Asset import failed:[/red] {exc}")
        raise typer.Exit(10)
    console.print_json(json.dumps(record, indent=2))


@assets_app.command("verify")
def verify_command(assets_root: Path = typer.Option(Path("assets/local"), "--assets-root")):
    """Check stored bytes against recorded hashes and provenance fields."""
    try:
        report = verify_assets(assets_root)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        console.print(f"[red]Asset verification failed:[/red] {exc}")
        raise typer.Exit(10)
    console.print_json(json.dumps(report, indent=2))
    if not report["valid"]:
        raise typer.Exit(10)


__all__ = ["assets_app", "import_asset", "verify_assets"]
