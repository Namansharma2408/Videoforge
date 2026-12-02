"""Configuration models and validation for the thumbnail engine."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

DEFAULT_WIDTH = 1280
DEFAULT_HEIGHT = 720


@dataclass
class OutputConfig:
    width: int = DEFAULT_WIDTH
    height: int = DEFAULT_HEIGHT
    format: str = "png"
    quality: int = 95
    dpi: int = 300


@dataclass
class ThumbnailConfig:
    version: int = 1
    template: str = "guess_output"
    theme: str = "coding_cinema"
    output: OutputConfig = field(default_factory=OutputConfig)
    content: Dict[str, Any] = field(default_factory=dict)
    visual: Dict[str, Any] = field(default_factory=dict)
    style: Dict[str, Any] = field(default_factory=dict)
    export: Dict[str, Any] = field(default_factory=dict)
    variations: List[Dict[str, Any]] = field(default_factory=list)
    raw: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ThumbnailConfig":
        output = data.get("output", {})
        cfg = cls(
            version=data.get("version", 1),
            template=data.get("template", "guess_output"),
            theme=data.get("theme", "coding_cinema"),
            output=OutputConfig(
                width=output.get("width", DEFAULT_WIDTH),
                height=output.get("height", DEFAULT_HEIGHT),
                format=output.get("format", "png"),
                quality=output.get("quality", data.get("export", {}).get("quality", 95)),
                dpi=output.get("dpi", 300),
            ),
            content=data.get("content", {}),
            visual=data.get("visual", {}),
            style=data.get("style", {}),
            export=data.get("export", {}),
            variations=data.get("variations", []),
            raw=data,
        )
        return cfg

    def validate(self):
        if self.output.width <= 0 or self.output.height <= 0:
            raise ValueError("Invalid output dimensions")
        if self.output.format.lower() not in ("png", "jpg", "jpeg"):
            raise ValueError(f"Unsupported format: {self.output.format}")
        if not self.template:
            raise ValueError("Template id is required")
        if not (1 <= self.output.quality <= 100):
            raise ValueError("Quality must be 1-100")
