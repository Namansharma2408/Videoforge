"""Validated lookup for the local Blender template library.

The catalog is deliberately data-driven: planners can select only template IDs
that are present on disk and satisfy renderer, duration, aspect-ratio, and
style constraints.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any, Iterable


DEFAULT_CATALOG = Path("assets/blender_templates/catalog.json")


class TemplateResolutionError(ValueError):
    """A requested template cannot safely satisfy a scene request."""


@dataclass(frozen=True)
class TemplateRecord:
    template_id: str
    version: str
    renderer: str
    blend_file: Path
    collection: str
    tags: tuple[str, ...]
    duration_range: tuple[float, float]
    aspect_ratios: tuple[str, ...]
    style_profiles: tuple[str, ...]
    parameters: dict[str, Any]
    license: dict[str, Any]
    preview: Path | None = None

    @property
    def exists(self) -> bool:
        return self.blend_file.is_file()


class TemplateCatalog:
    """Loads and resolves the approved local template catalog."""

    def __init__(self, catalog_path: Path | str = DEFAULT_CATALOG):
        self.catalog_path = Path(catalog_path)
        self.root = self.catalog_path.parent
        self._records: dict[str, TemplateRecord] = {}
        self._load()

    def _load(self) -> None:
        data = json.loads(self.catalog_path.read_text(encoding="utf-8"))
        if data.get("catalog_version") != "1.0.0":
            raise TemplateResolutionError("Unsupported Blender template catalog version")
        for raw in data.get("templates", []):
            template_id = str(raw["id"])
            if template_id in self._records:
                raise TemplateResolutionError(f"Duplicate template ID: {template_id}")
            duration = tuple(raw.get("duration_range", []))
            if len(duration) != 2 or duration[0] <= 0 or duration[0] > duration[1]:
                raise TemplateResolutionError(f"Invalid duration range for {template_id}")
            blend_file = self.root / raw["blend_file"]
            preview_name = raw.get("preview")
            self._records[template_id] = TemplateRecord(
                template_id=template_id,
                version=str(raw["version"]),
                renderer=str(raw["renderer"]),
                blend_file=blend_file,
                collection=str(raw["collection"]),
                tags=tuple(str(tag).lower() for tag in raw.get("tags", [])),
                duration_range=(float(duration[0]), float(duration[1])),
                aspect_ratios=tuple(raw.get("aspect_ratios", [])),
                style_profiles=tuple(raw.get("style_profiles", [])),
                parameters=dict(raw.get("parameters", {})),
                license=dict(raw.get("license", {})),
                preview=self.root / preview_name if preview_name else None,
            )

    def list(self) -> list[TemplateRecord]:
        return [self._records[key] for key in sorted(self._records)]

    def get(self, template_id: str) -> TemplateRecord:
        try:
            return self._records[template_id]
        except KeyError as exc:
            raise TemplateResolutionError(f"Unknown approved template: {template_id}") from exc

    def validate(
        self,
        template_id: str,
        *,
        duration: float,
        aspect_ratio: str,
        style_profile: str,
        renderer: str = "blender",
        require_file: bool = True,
        parameters: dict[str, Any] | None = None,
    ) -> TemplateRecord:
        record = self.get(template_id)
        errors: list[str] = []
        if record.renderer != renderer:
            errors.append(f"renderer is {record.renderer}, requested {renderer}")
        if not record.duration_range[0] <= duration <= record.duration_range[1]:
            errors.append(
                f"duration {duration:g}s is outside "
                f"{record.duration_range[0]:g}-{record.duration_range[1]:g}s"
            )
        if aspect_ratio not in record.aspect_ratios:
            errors.append(f"aspect ratio {aspect_ratio} is unsupported")
        if style_profile not in record.style_profiles:
            errors.append(f"style profile {style_profile} is unsupported")
        if require_file and not record.exists:
            errors.append(f"template file is missing: {record.blend_file}")
        self._validate_parameters(record, parameters or {}, errors)
        if errors:
            raise TemplateResolutionError(f"{template_id}: " + "; ".join(errors))
        return record

    @staticmethod
    def _validate_parameters(
        record: TemplateRecord, parameters: dict[str, Any], errors: list[str]
    ) -> None:
        for name, value in parameters.items():
            spec = record.parameters.get(name)
            if spec is None:
                errors.append(f"parameter {name!r} is not declared")
                continue
            kind = spec.get("type")
            if kind == "integer" and (not isinstance(value, int) or isinstance(value, bool)):
                errors.append(f"parameter {name!r} must be an integer")
            if kind == "number" and (not isinstance(value, (int, float)) or isinstance(value, bool)):
                errors.append(f"parameter {name!r} must be a number")
            if kind == "boolean" and not isinstance(value, bool):
                errors.append(f"parameter {name!r} must be a boolean")
            if kind == "string" and not isinstance(value, str):
                errors.append(f"parameter {name!r} must be a string")
            if kind == "array" and not isinstance(value, list):
                errors.append(f"parameter {name!r} must be an array")
            if "min" in spec and value < spec["min"]:
                errors.append(f"parameter {name!r} is below {spec['min']}")
            if "max" in spec and value > spec["max"]:
                errors.append(f"parameter {name!r} is above {spec['max']}")
            if "max_items" in spec and isinstance(value, list) and len(value) > spec["max_items"]:
                errors.append(f"parameter {name!r} has too many values")
            if "enum" in spec and value not in spec["enum"]:
                errors.append(f"parameter {name!r} must be one of {spec['enum']}")

    def resolve(
        self,
        tags: Iterable[str],
        *,
        duration: float,
        aspect_ratio: str,
        style_profile: str = "cinematic_black_red_v1",
        renderer: str = "blender",
    ) -> TemplateRecord:
        """Return a deterministic best match from approved local templates."""
        desired = {tag.lower() for tag in tags}
        candidates: list[tuple[int, str, TemplateRecord]] = []
        for record in self.list():
            try:
                self.validate(
                    record.template_id,
                    duration=duration,
                    aspect_ratio=aspect_ratio,
                    style_profile=style_profile,
                    renderer=renderer,
                )
            except TemplateResolutionError:
                continue
            candidates.append((len(desired.intersection(record.tags)), record.template_id, record))
        if not candidates:
            raise TemplateResolutionError("No approved local template satisfies the scene constraints")
        return max(candidates, key=lambda item: (item[0], item[1]))[2]

