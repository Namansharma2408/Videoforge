"""Convert the Coding Cinema challenge specs into renderable VideoForge specs.

The package ships the words for the screen. This script turns them into a
voice-over that a person can listen to, and into reveal cards that fit on a
phone screen:

  * code spans are replaced with the way they should be read out loud;
  * the literal output is replaced with a spoken form, while the exact text
    stays on the reveal card;
  * the repeated fix line in the bug videos is written out properly;
  * digits are spelled out, so the speech rules pass;
  * a three second thinking scene is added, as the edit plan asks for;
  * the metadata that the schema does not allow is repaired.

Run:  python work/build_challenge_specs.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from challenge_content import (  # noqa: E402
    NARRATION_FIXES,
    POINTS,
    REVEAL_OVERRIDES,
    RESULTS,
    SENTENCE_FIXES,
    SPOKEN_CODE,
)

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "coding_cinema_python_numpy_challenge_series"
OUT_DIR = ROOT / "work" / "specs" / "challenge"

UNITS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
         "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
         "seventeen", "eighteen", "nineteen"]
TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def int_to_words(value: int) -> str:
    """Say a whole number the way a person would."""
    if value < 0:
        return "minus " + int_to_words(-value)
    if value < 20:
        return UNITS[value]
    if value < 100:
        rest = value % 10
        return TENS[value // 10] + ("-" + UNITS[rest] if rest else "")
    if value < 1000:
        rest = value % 100
        return UNITS[value // 100] + " hundred" + (" and " + int_to_words(rest) if rest else "")
    for limit, name in ((1_000_000_000, "billion"), (1_000_000, "million"), (1_000, "thousand")):
        if value >= limit:
            rest = value % limit
            head = int_to_words(value // limit) + " " + name
            return head + (" " + int_to_words(rest) if rest else "")
    return str(value)


def number_to_words(token: str) -> str:
    """Say a number written in the script."""
    if "." in token:
        whole, _, fraction = token.partition(".")
        words = int_to_words(int(whole))
        digits = " ".join(UNITS[int(digit)] for digit in fraction if digit.isdigit())
        return f"{words} point {digits}"
    return int_to_words(int(token))


def speak_code_spans(text: str) -> str:
    """Replace every backticked code span with its spoken form."""
    def replace(match: re.Match[str]) -> str:
        span = match.group(1)
        spoken = SPOKEN_CODE.get(span)
        if spoken is None:
            spoken = SPOKEN_CODE.get(span.strip())
        if spoken is None:
            # Unknown span: read the symbols out instead of leaving them.
            spoken = span.replace("`", "")
        return spoken

    return re.sub(r"`([^`]+)`", replace, text)


def speak_numbers(text: str) -> str:
    """Spell out the numbers that are left in the prose."""
    text = re.sub(r"\b2D\b", "two dimensional", text)
    text = re.sub(r"\b3D\b", "three dimensional", text)

    def replace(match: re.Match[str]) -> str:
        return number_to_words(match.group(0))

    return re.sub(r"\b\d+(?:\.\d+)?\b", replace, text)


def split_long_sentences(text: str, limit: int = 22) -> str:
    """Break sentences that run past the caption limit into shorter ones.

    A clause that is joined to the next one with a semicolon becomes its own
    sentence, which keeps the caption readable and the speech natural.
    """
    sentences = re.split(r"(?<=[.!?])\s+", text)
    out: list[str] = []
    for sentence in sentences:
        words = re.findall(r"\b[\w'-]+\b", sentence)
        if len(words) > limit and "; " in sentence:
            parts = [part.strip() for part in sentence.split("; ") if part.strip()]
            for index, part in enumerate(parts):
                if not part.endswith((".", "!", "?")):
                    part += "."
                out.append(part)
        else:
            out.append(sentence)

    # A sentence that starts with a lower case word reads better with a
    # capital first letter, and NumPy keeps its own spelling.
    cleaned = []
    for sentence in out:
        sentence = sentence.strip()
        if sentence and sentence[0].islower():
            if sentence.split(" ", 1)[0] == "numpy":
                sentence = "NumPy" + sentence[len("numpy"):]
            else:
                sentence = sentence[0].upper() + sentence[1:]
        cleaned.append(sentence)
    return " ".join(cleaned)


def clean(text: str) -> str:
    """Turn one script paragraph into speakable text."""
    text = speak_code_spans(text)
    text = speak_numbers(text)
    # Drop the quotation marks around a quoted phrase, but keep the
    # apostrophe in words like "loop's".
    text = re.sub(r"(?<=\s)'([^']+)'", r"\1", text)
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\s+([,.;:!?])", r"\1", text)
    return split_long_sentences(text.strip())


def reveal_narration(video_id: str, original: str) -> str:
    """Build the spoken reveal for one video."""
    if video_id in REVEAL_OVERRIDES:
        text = clean(REVEAL_OVERRIDES[video_id])
    else:
        result = RESULTS[video_id]
        body = original.strip()
        marker = "The correct result is:"
        if marker in body:
            body = body.split(marker, 1)[1]
        # Drop the literal output block: it is replaced by the spoken result.
        blocks = [block for block in body.split("\n\n")]
        if blocks:
            blocks = blocks[1:]
        explanation = clean(" ".join(blocks))
        text = clean(f"The correct result is: {result['speech']} {explanation}")

    for old, new in SENTENCE_FIXES.get(video_id, []):
        text = text.replace(old, new)
    return text


def apply_fixes(video_id: str, text: str) -> str:
    """Apply the small line edits for one video."""
    for old, new in NARRATION_FIXES.get(video_id, []):
        text = text.replace(old, new)
    return text.strip()


def fix_meta(spec: dict, video_id: str) -> None:
    """Repair the metadata the schema does not accept."""
    meta = spec["meta"]
    slug = re.sub(r"[^a-z0-9_]", "_", meta["slug"].lower())
    meta["slug"] = slug[:48].rstrip("_") or "challenge"

    level = str(meta.get("level", "beginner")).lower()
    if level not in {"beginner", "elementary", "intermediate"}:
        # "advanced" is a real difficulty, but the schema keeps three levels.
        meta["level"] = "intermediate" if level in {"advanced", "expert"} else "beginner"

    thumbnail = spec.get("thumbnail") or {}
    thumbnail.pop("style", None)
    text = str(thumbnail.get("text", ""))
    if len(text) > 40:
        # The generated poster has to fit the card, so keep the short label.
        thumbnail["text"] = f"{video_id} Coding Challenge"
    # The package ships the finished artwork. The engine uses it for the
    # poster card and for the platform thumbnail.
    artwork = PACKAGE / "videos" / "thumbnails" / f"{video_id}.png"
    if artwork.is_file():
        thumbnail["image"] = str(artwork)
    spec["thumbnail"] = thumbnail


def build(video_id: str, spec: dict) -> dict:
    spec = json.loads(json.dumps(spec))  # deep copy
    fix_meta(spec, video_id)

    scenes = spec["scenes"]
    hook = scenes[0]
    code = scenes[1]
    reveal = scenes[2]

    # The challenge headline, without the "P01 - " prefix of the package title.
    headline = re.sub(r"^[A-Z]\d{2}\s*[—–-]\s*", "", spec["meta"]["title"]).strip()

    hook["narration"] = apply_fixes(video_id, clean(hook["narration"]))
    hook["content"] = {
        "question": headline,
        "icon": "icon:lucide/circle-help",
    }

    code_narration = clean(code["narration"])
    code_narration = re.sub(r"\s*Then take three seconds to decide\.?\s*$", "", code_narration)
    code["narration"] = code_narration
    code["content"]["title"] = "Predict the output"

    reveal["narration"] = apply_fixes(video_id, reveal_narration(video_id, reveal["narration"]))
    reveal["content"] = {
        "title": "Answer revealed",
        "points": [{"text": point} for point in POINTS[video_id]],
    }

    think = {
        "id": "s2b_think",
        "template": "hook_question",
        "chapter": "Take your time",
        "narration": "Take three seconds. Lock in your answer before the reveal.",
        "content": {
            "question": "Take three seconds. What does it print?",
            "icon": "icon:lucide/brain",
        },
        "beats": [],
        "transition_out": {"type": "cut"},
        "lead_in": 0.3,
        "tail": 0.4,
    }

    spec["scenes"] = [hook, code, think, reveal]
    for scene in spec["scenes"]:
        scene["footer"] = "Coding Cinema"
    spec["voice"] = {"provider": "kokoro", "voice_id": "af_heart", "speed": 0.9}
    return spec


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    count = 0
    for spec_path in sorted(PACKAGE.glob("videos/*/videoforge.json")):
        video_id = spec_path.parent.name
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        built = build(video_id, spec)
        target = OUT_DIR / f"{video_id}.json"
        target.write_text(json.dumps(built, indent=2) + "\n", encoding="utf-8")
        count += 1
    print(f"wrote {count} specs to {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
