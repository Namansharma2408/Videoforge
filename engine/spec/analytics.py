"""The `analytics` block every spec carries, so view data can be grouped and compared.

Every published video is tagged on the same fixed axes. The vocabulary below is the only
place the allowed values live: to start a new series or topic, add it here (one line) and
use it in the spec. `python main.py analytics report` groups views by each of these fields.

    "analytics": {
      "series": "css_quiz",          # which run of videos this belongs to
      "format": "short",             # short (9:16 reel/Short) or long (16:9)
      "style": "quiz",               # how the video teaches / entertains
      "topic": "css",                # what it is about
      "subtopic": "box_model",       # free slug, narrower than topic (optional)
      "level": "intermediate",       # who it is for
      "visual": "cards",             # what the screen mostly looks like
      "extra": ["interview"]         # free extra tags, e.g. themes (optional)
    }
"""
from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field, field_validator

SERIES = {
    "python_basics": "Python lessons 001-075",
    "python_intermediate": "Python lessons 076-110",
    "python_challenge": "Python predict-the-output / find-the-bug challenges (P01-P25)",
    "numpy": "NumPy lessons",
    "numpy_challenge": "NumPy challenges (N01-N05)",
    "numpy_crash_course": "NumPy long-form crash course",
    "pandas": "Pandas lessons",
    "html": "HTML lessons",
    "css": "CSS lessons",
    "api": "API lessons",
    "html_quiz": "HTML quiz reels",
    "css_quiz": "CSS quiz reels",
    "quiz_long": "Long-form 20-question quizzes",
    "gpt_system_design": "How GPT works, 2D system-design reels",
    "gta6_system_design": "GTA 6 engineering, 2D system-design reels",
    "top5": "Top 5 countdowns",
    "leetcode": "LeetCode walkthroughs",
    "striver_150": "Striver 150 DSA sheet",
    "explainer_3d": "3D tech explainers",
    "cs_history": "Coding Cinema history documentaries",
    "demo": "Template / showcase specs that are not published",
}
FORMATS = {"short", "long"}
STYLES = {
    "lesson": "teaches one concept",
    "quiz": "multiple choice, answer revealed",
    "challenge": "predict the output / find the bug",
    "ranking": "top N countdown",
    "explainer": "how something works",
    "system_design": "engineering behind a real product",
    "walkthrough": "solves one problem step by step",
    "documentary": "a true story",
    "crash_course": "a whole subject in one long video",
}
TOPICS = {
    "python", "numpy", "pandas", "html", "css", "web_api", "dsa", "ai", "dev_tools",
    "programming_languages", "tech_industry", "tech_history", "gaming", "internet",
    "security", "hardware", "crypto", "general",
}
LEVELS = {"beginner", "intermediate", "advanced", "general"}
VISUALS = {
    "code": "code panel lessons",
    "motion_2d": "flat 2D motion graphics",
    "3d": "Blender 3D",
    "cards": "quiz / ranking cards with logos and photos",
    "documentary": "photos, stat cards and narration",
}
_SLUG = re.compile(r"[a-z0-9]+(?:_[a-z0-9]+)*")


def _one_of(name: str, allowed) -> callable:
    def check(value: str) -> str:
        if value not in allowed:
            raise ValueError(f"{name} must be one of {', '.join(sorted(allowed))} (add new values in engine/spec/analytics.py)")
        return value
    return check


class AnalyticsTags(BaseModel):
    model_config = ConfigDict(extra="forbid")

    series: str
    format: str
    style: str
    topic: str
    subtopic: str = ""
    level: str
    visual: str
    extra: list[str] = Field(default_factory=list)

    _series = field_validator("series")(_one_of("series", SERIES))
    _format = field_validator("format")(_one_of("format", FORMATS))
    _style = field_validator("style")(_one_of("style", STYLES))
    _topic = field_validator("topic")(_one_of("topic", TOPICS))
    _level = field_validator("level")(_one_of("level", LEVELS))
    _visual = field_validator("visual")(_one_of("visual", VISUALS))

    @field_validator("subtopic")
    @classmethod
    def _subtopic(cls, value: str) -> str:
        if value and not _SLUG.fullmatch(value):
            raise ValueError("subtopic must be a lowercase_slug")
        return value

    @field_validator("extra")
    @classmethod
    def _extra(cls, value: list[str]) -> list[str]:
        for tag in value:
            if not _SLUG.fullmatch(tag):
                raise ValueError(f"extra tag {tag!r} must be a lowercase_slug")
        return value
