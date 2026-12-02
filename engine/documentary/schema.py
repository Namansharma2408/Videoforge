from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class VideoFormat(StrictModel):
    width: int = Field(default=1920, ge=640, le=3840)
    height: int = Field(default=1080, ge=360, le=2160)
    fps: Literal[24, 30, 60] = 30
    sample_rate: Literal[48000] = 48000

    @model_validator(mode="after")
    def landscape(self):
        if self.width / self.height < 1.6:
            raise ValueError("documentary output must be landscape 16:9")
        return self


class Source(StrictModel):
    id: str
    url: str = Field(min_length=8)
    title: str
    accessed: str
    excerpt: str = Field(min_length=8)
    status: Literal["verified", "needs_review", "disputed"] = "needs_review"


class Claim(StrictModel):
    id: str
    text: str
    source_ids: list[str] = Field(min_length=1)
    uncertainty: str = ""


class Narration(StrictModel):
    text: str = Field(min_length=1)
    voice_profile: str = "documentary"
    voice_id: str = "af_heart"
    direction: str = "warm, curious, measured"
    pause_after_ms: int = Field(default=0, ge=0, le=5000)


class Shot(StrictModel):
    id: str
    engine: Literal["html", "manim", "blender", "footage"]
    template: str
    target_seconds: float = Field(gt=0, le=120)
    intent: str
    params: dict = Field(default_factory=dict)
    claim_ids: list[str] = Field(default_factory=list)
    schematic: bool = False
    reconstruction: bool = False

    @model_validator(mode="before")
    @classmethod
    def resolve_component(cls, shot):
        if not isinstance(shot, dict) or "component" not in shot:
            return shot
        from engine.components.registry import resolve

        expanded = dict(shot)
        component = expanded.pop("component")
        if "template" in expanded:
            raise ValueError("declare a component or a template for each shot")
        engine, template, params = resolve(component, expanded.get("engine"), expanded.get("params", {}))
        if engine not in {"blender", "manim", "html"}:
            raise ValueError(f"component {component} needs a component scene for engine {engine}")
        return expanded | {"engine": engine, "template": template, "params": params}



class PhraseAnchor(StrictModel):
    phrase: str = Field(min_length=1)
    action: str
    shot_id: str | None = None
    occurrence: int | None = Field(default=None, ge=1)


class Sequence(StrictModel):
    id: str
    narration: Narration
    shots: list[Shot] = Field(min_length=1)
    claim_ids: list[str] = Field(default_factory=list)
    anchors: list[PhraseAnchor] = Field(default_factory=list)


class Chapter(StrictModel):
    id: str
    title: str
    objective: str
    sequences: list[Sequence] = Field(min_length=1)


class DocumentarySpec(StrictModel):
    version: Literal["2.0"]
    id: str
    title: str
    central_question: str
    target_seconds: int = Field(gt=0, le=1080)
    format: VideoFormat = Field(default_factory=VideoFormat)
    seed: int = 42
    claims: list[Claim] = Field(default_factory=list)
    sources: list[Source] = Field(default_factory=list)
    chapters: list[Chapter] = Field(min_length=1)
    preview_approval_required: bool = True
    voice_provider: Literal["kokoro", "openai", "elevenlabs"] = "kokoro"
    palette: Literal["signature", "deep_technology", "science", "historical", "engineering"] = "deep_technology"
    score_style: Literal["cinematic", "synthwave", "house", "trap"] = "cinematic"

    @model_validator(mode="after")
    def references_and_claims(self):
        source_ids = {s.id for s in self.sources}
        claim_ids = {c.id for c in self.claims}
        if len(source_ids) != len(self.sources) or len(claim_ids) != len(self.claims):
            raise ValueError("source and claim IDs must be unique")
        for claim in self.claims:
            missing = set(claim.source_ids) - source_ids
            if missing:
                raise ValueError(f"claim {claim.id} references missing sources: {sorted(missing)}")
        for chapter in self.chapters:
            for sequence in chapter.sequences:
                unknown = (set(sequence.claim_ids) | {c for shot in sequence.shots for c in shot.claim_ids}) - claim_ids
                if unknown:
                    raise ValueError(f"sequence {sequence.id} references missing claims: {sorted(unknown)}")
        return self

    @property
    def shots(self) -> list[Shot]:
        return [shot for chapter in self.chapters for sequence in chapter.sequences for shot in sequence.shots]


def load_spec(path: str | Path) -> DocumentarySpec:
    return DocumentarySpec.model_validate_json(Path(path).read_text(encoding="utf-8"))


def write_spec(spec: DocumentarySpec, path: str | Path) -> None:
    Path(path).write_text(json.dumps(spec.model_dump(mode="json"), indent=2) + "\n", encoding="utf-8")
