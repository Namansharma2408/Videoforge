"""Tags for videos published before specs carried an `analytics` block.

The rules key on the output folder (data/output/<group>/<NNN_slug>), whose numbering ranges are fixed
history: 001-075 Python basics, 076-110 intermediate Python, and so on. Any spec that now carries its
own `analytics` block overrides these rules (see catalog.tags_for).
"""
from __future__ import annotations

import json
import re
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

TOP5_TOPICS = {
    "programming_languages": "programming_languages", "ai_languages": "programming_languages",
    "fastest_languages": "programming_languages", "shells": "dev_tools", "code_editors": "dev_tools",
    "linux_distros": "dev_tools", "devops_tools": "dev_tools", "browsers": "dev_tools",
    "frontend_frameworks": "dev_tools", "backend_frameworks": "dev_tools", "mobile_frameworks": "dev_tools",
    "databases": "dev_tools", "cloud_providers": "dev_tools", "game_engines": "gaming",
    "ai_models": "ai", "ai_countries": "ai", "open_source_ai_tools": "ai", "ai_chip_companies": "hardware",
    "chip_countries": "hardware", "developer_countries": "tech_industry",
}
EXPLAINER_3D_TOPICS = {
    "how_chatgpt_works": "ai", "how_the_internet_works": "internet", "how_ai_agents_work": "ai",
    "why_ai_runs_on_gpus": "hardware", "how_the_feed_algorithm_works": "ai", "how_ai_makes_images": "ai",
    "how_passwords_get_cracked": "security", "quantum_computers_explained": "hardware",
    "how_self_driving_cars_see": "ai", "how_bitcoin_works": "crypto",
}
STRIVER_LEVEL = {"Easy": "beginner", "Medium": "intermediate", "Hard": "advanced"}
# Lesson numbers inside the HTML / CSS runs that are hands-on projects rather than single concepts.
PROJECT = re.compile(r"_project_")


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def tags(series, fmt, style, topic, level, visual, subtopic="", extra=()) -> dict:
    return {"series": series, "format": fmt, "style": style, "topic": topic, "subtopic": subtopic,
            "level": level, "visual": visual, "extra": list(extra)}


@cache
def _queue_extra() -> dict[str, list[str]]:
    """Theme tags the ideas queue already holds for documentaries, keyed by output folder name."""
    path = ROOT / "ideas/queue.json"
    if not path.exists():
        return {}
    out = {}
    for idea in json.loads(path.read_text(encoding="utf-8")).get("ideas", []):
        if idea.get("output"):
            out[Path(idea["output"]).name] = [_slug(t) for t in idea.get("tags", [])]
    return out


@cache
def _striver(number: int) -> dict | None:
    for path in (ROOT / "specs/striver_150_series").glob(f"{number:03d}_*.json"):
        return json.loads(path.read_text(encoding="utf-8"))
    return None


def striver_tags(episode: dict, version: str) -> dict:
    return tags("striver_150", "short" if version == "reel" else "long", "walkthrough", "dsa",
                STRIVER_LEVEL[episode["difficulty"]], "code", _slug(episode["module"]),
                [_slug(episode["pattern"])])


def infer(folder: str) -> dict | None:
    """Tags for an output folder relative to data/output, e.g. 'uploading/389_css_quiz_09_nth_child'."""
    parts = folder.split("/")
    group, name = parts[0], parts[-1] if len(parts) > 1 else ""
    m = re.match(r"(\d+)_(.*)", name)
    if not m:
        return None
    n, rest = int(m.group(1)), m.group(2)

    if group == "3d_videos":
        return tags("explainer_3d", "short", "explainer", EXPLAINER_3D_TOPICS.get(rest, "general"), "general", "3d", rest)
    if group == "striver_150_series":
        version = "reel" if parts[-1].endswith("_reel") else "full"
        episode = _striver(n)
        return striver_tags(episode, version) if episode else None
    if group == "long_form_youtube":
        if "html_quiz" in rest:
            return tags("quiz_long", "long", "quiz", "html", "intermediate", "cards", "html")
        if "css_quiz" in rest:
            return tags("quiz_long", "long", "quiz", "css", "intermediate", "cards", "css")
        if rest.startswith("leetcode"):
            return tags("leetcode", "long", "walkthrough", "dsa", "beginner", "code", re.sub(r"^leetcode_\d+_", "", rest))
        return tags("cs_history", "long", "documentary", "tech_history", "general", "documentary", rest,
                    _queue_extra().get(name, []))
    if group != "uploading":
        return None

    if n <= 75:
        return tags("python_basics", "short", "lesson", "python", "beginner", "code", rest)
    if n <= 110:
        return tags("python_intermediate", "short", "lesson", "python", "intermediate", "code", rest)
    if n <= 148:
        return tags("numpy", "short", "lesson", "numpy", "beginner", "code", rest.removeprefix("numpy_"))
    if n == 149:
        return tags("numpy_crash_course", "long", "crash_course", "numpy", "beginner", "code", "numpy")
    if 150 <= n <= 174:
        return tags("python_challenge", "short", "challenge", "python", "intermediate", "code", rest)
    if 175 <= n <= 179:
        return tags("numpy_challenge", "short", "challenge", "numpy", "intermediate", "code", rest)
    if rest.startswith("pandas_"):
        return tags("pandas", "short", "lesson", "pandas", "beginner", "code", re.sub(r"^pandas_\d+_", "", rest))
    for kind in ("html_quiz", "css_quiz"):
        if rest.startswith(kind):
            sub = re.sub(rf"^{kind}_(r\d+_)?\d+_", "", rest)
            return tags(kind, "short", "quiz", kind[:-5], "intermediate", "cards", sub)
    for kind in ("html", "css"):
        if rest.startswith(kind + "_"):
            sub = re.sub(rf"^{kind}_\d+_", "", rest)
            project = bool(PROJECT.search(rest))
            return tags(kind, "short", "lesson", kind, "intermediate" if project else "beginner", "code",
                        sub, ["project"] if project else [])
    if rest.startswith("api_"):
        return tags("api", "short", "lesson", "web_api", "beginner", "code", re.sub(r"^api_\d+_", "", rest))
    if rest.startswith("gpt_"):
        return tags("gpt_system_design", "short", "system_design", "ai", "general", "motion_2d", re.sub(r"^gpt_\d+_", "", rest))
    if rest.startswith("gta6_"):
        return tags("gta6_system_design", "short", "system_design", "gaming", "general", "motion_2d", re.sub(r"^gta6_\d+_", "", rest))
    if rest.startswith("top5_"):
        sub = rest.removeprefix("top5_")
        return tags("top5", "short", "ranking", TOP5_TOPICS.get(sub, "general"), "general", "cards", sub)
    if rest.startswith("leetcode_"):
        return tags("leetcode", "short", "walkthrough", "dsa", "beginner", "code", re.sub(r"^leetcode_\d+_", "", rest))
    return None
