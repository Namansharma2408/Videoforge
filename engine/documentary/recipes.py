"""Validated documentary shot recipe catalog and renderer execution plans."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

CATALOG = Path(__file__).with_name("recipes.json")
Engine = Literal["blender", "manim", "html", "threejs", "remotion"]


class ShotRecipe(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: str
    story_function: str
    action_end_state: str
    camera_movement: str
    composition: str
    lighting: str
    duration_seconds: str
    asset_requirements: str
    transition: str
    sound_cues: str
    engines: list[Engine] = Field(min_length=1)
    quality_constraints: str
    execution_templates: dict[str, str]


def all_recipes() -> list[ShotRecipe]:
    data = json.loads(CATALOG.read_text(encoding="utf-8"))
    return [ShotRecipe.model_validate(row) for row in data["recipes"]]


def get_recipe(recipe_id: str) -> ShotRecipe:
    for recipe in all_recipes():
        if recipe.id == recipe_id:
            return recipe
    raise KeyError(f"unknown documentary recipe: {recipe_id}")


def execution_plan(recipe_id: str, engine: Engine) -> dict:
    """Map recipe semantics to a renderer template without claiming unavailable render support."""
    recipe = get_recipe(recipe_id)
    if engine not in recipe.engines:
        raise ValueError(f"recipe {recipe_id} does not support {engine}")
    implemented = {"blender": {"gpu_macro_reveal"}, "html": {"parallel_workers", "gpu_memory_hierarchy", "attention_heatmap"},
                   "manim": {"matrix_multiplication"}}
    template = recipe.execution_templates[engine]
    ready = engine in implemented and template in implemented[engine]
    return {"recipe_id": recipe.id, "engine": engine, "template": template,
            "renderer_status": "implemented" if ready else "plan_only",
            "direction": {"camera": recipe.camera_movement, "composition": recipe.composition,
                          "lighting": recipe.lighting, "action": recipe.action_end_state,
                          "transition": recipe.transition, "sound": recipe.sound_cues,
                          "assets": recipe.asset_requirements, "quality": recipe.quality_constraints}}
