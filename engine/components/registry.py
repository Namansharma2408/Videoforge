"""Local semantic catalog with validated, allowlisted implementation resolution."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from pydantic import BaseModel, ConfigDict, Field, model_validator

ROOT = Path(__file__).resolve().parent
FORMAT_CHECKER = FormatChecker()


@FORMAT_CHECKER.checks("color")
def _hex_color(value: object) -> bool:
    return not isinstance(value, str) or bool(re.fullmatch(r"#[0-9a-fA-F]{6}", value))


class Implementation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    template: str
    defaults: dict = Field(default_factory=dict)


class Component(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-z][a-z0-9_]*(\.[a-z0-9_][a-z0-9_]*)+$")
    name: str
    description: str
    category: str
    subcategory: str
    tags: list[str] = Field(default_factory=list)
    version: str = Field(default="1.0.0", pattern=r"^\d+\.\d+\.\d+$")
    implementations: dict[str, Implementation] = Field(min_length=1)
    parameters: dict
    defaults: dict = Field(default_factory=dict)
    events: list[str] = Field(default_factory=list)
    attachments: list[str] = Field(default_factory=list)
    assets: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    performance: str
    license: str
    limitations: list[str] = Field(default_factory=list)
    coordinates: str = "Normalized screen origin at top left. Native assets use their renderer's world coordinates."
    resolutions: list[str] = Field(default_factory=lambda: ["720p", "1080p", "2160p"])
    preview: str | None = None
    quality: list[str] = Field(default_factory=lambda: ["Keep labels inside the safe area."])
    attribution: str = "VideoForge original implementation"

    @model_validator(mode="after")
    def valid_descriptor(self):
        if self.parameters.get("type") != "object" or self.parameters.get("additionalProperties") is not False:
            raise ValueError("component parameters must declare a closed JSON Schema object")
        Draft202012Validator.check_schema(self.parameters)
        self.configure(self.defaults)
        return self

    def configure(self, overrides: dict) -> dict:
        values = {**self.defaults, **overrides}
        try:
            json.dumps(values, allow_nan=False)
        except (ValueError, TypeError) as exc:
            raise ValueError(f"{self.id} parameters must be finite JSON values") from exc
        errors = list(Draft202012Validator(self.parameters, format_checker=FORMAT_CHECKER).iter_errors(values))
        if errors:
            error = errors[0]
            raise ValueError(f"{self.id} parameters at {error.json_path}: {error.message}")
        return values


@lru_cache(maxsize=1)
def _index() -> dict[str, Component]:
    results = {}
    for file in (ROOT / "native.json", ROOT / "browser" / "catalog.json", ROOT / "recipe_catalog.json"):
        if not file.exists() and file.parent.name == "browser":
            continue
        for record in json.loads(file.read_text(encoding="utf-8")):
            component = Component.model_validate(record)
            if component.id in results:
                raise ValueError(f"duplicate component: {component.id}")
            results[component.id] = component
    if (ROOT / "blender_catalog.json").is_file():
        native_ids = {
            "fiber_link": "infrastructure.fiber.cross_section",
            "phone_device": "hardware.device.phone",
            "laptop_workstation": "hardware.device.laptop",
            "operator_console": "character.operator.console",
            "server_rack": "infrastructure.server.rack",
        }
        for item in json.loads((ROOT / "blender_catalog.json").read_text(encoding="utf-8")):
            if item["id"] not in native_ids:
                continue
            cid = native_ids[item["id"]]
            rules = item["parameters"]
            results[cid] = Component(
                id=cid, name=item["name"], description=item["description"], category=item["category"],
                subcategory=cid.split(".")[1], tags=["cinematic", "reconstruction"],
                implementations={"blender_assets": Implementation(template=item["id"])},
                parameters={"type": "object", "additionalProperties": False, "properties": {
                    key: ({"type": "string", "enum": rule["enum"]} if "enum" in rule else
                          {"type": rule["type"], "minimum": rule["min"], "maximum": rule["max"]})
                    for key, rule in rules.items()}},
                defaults={key: rule["default"] for key, rule in rules.items()},
                events=["compute.chip_reveal"], performance="heavy",
                license="Original procedural VideoForge visual", limitations=item["limitations"])
    return results


def _with_preview(entry: Component) -> Component:
    copy = entry.model_copy(deep=True)
    output = ROOT.parents[1] / "data/output"
    for folder in ("components", "component-benchmarks"):
        preview = output / folder / entry.id / "preview.mp4"
        if preview.is_file():
            copy.preview = str(preview)
            break
    return copy


def catalog() -> list[Component]:
    return [_with_preview(entry) for entry in _index().values()]


def get(component_id: str) -> Component:
    try:
        return _with_preview(_index()[component_id])
    except KeyError as exc:
        raise ValueError(f"unknown component: {component_id}") from exc


def search(query: str = "", category: str | None = None, engine: str | None = None) -> list[Component]:
    words = re.findall(r"[a-z0-9]+", query.casefold())
    matches = []
    for component in _index().values():
        if (category and category != component.category) or (engine and engine not in component.implementations):
            continue
        title = " ".join([component.id, component.name, component.category, *component.tags]).casefold()
        body = " ".join([component.description, component.subcategory, *component.parameters.get("properties", {})]).casefold()
        weights = [4 if word in title else 1 if word in body else 0 for word in words]
        if all(weights):
            phrase = " ".join(words)
            name = " ".join(re.findall(r"[a-z0-9]+", component.name.casefold()))
            matches.append((sum(weights) + (8 if phrase and phrase in name else 0), component))
    return [_with_preview(entry) for _, entry in sorted(matches, key=lambda match: (-match[0], match[1].id))]


def resolve(component_id: str, engine: str | None, params: dict) -> tuple[str, str, dict]:
    component = get(component_id)
    selected = engine or next(iter(component.implementations))
    if selected not in component.implementations:
        raise ValueError(f"{component_id} does not support engine {selected}")
    implementation = component.implementations[selected]
    return selected, implementation.template, {**implementation.defaults, **component.configure(params)}
