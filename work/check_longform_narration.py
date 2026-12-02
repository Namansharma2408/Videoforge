"""Pre-flight checks for the long-form spec narration.

Runs the same rules the spec validator applies to narration, plus the two
runtime gates that only appear during a render: words per minute and caption
characters per second. Usage:

    python work/check_longform_narration.py [spec.json] [speed]
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine.audio.pipeline import clean_narration  # noqa: E402

DEFAULT_SPEC = Path(__file__).resolve().parent / "specs" / "numpy_longform_13min.json"


def sentence_lengths(text: str) -> list[int]:
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]
    return [len(re.findall(r"\b[\w'-]+\b", s)) for s in sentences]


def main() -> int:
    spec_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_SPEC
    speed = float(sys.argv[2]) if len(sys.argv) > 2 else 0.9
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    speed = spec.get("voice", {}).get("speed", speed)

    import textstat
    from probe_tts import metrics  # local helper

    problems = 0
    total_words = 0
    total_seconds = 0.0
    for scene in spec["scenes"]:
        narration = scene["narration"]
        words = len(clean_narration(narration).split())
        total_words += words
        lengths = sentence_lengths(narration)
        long_sentences = [n for n in lengths if n > 22]
        digits = re.findall(r"\d", narration)
        grade = float(textstat.flesch_kincaid_grade(narration))
        stats = metrics(narration, speed)
        total_seconds += stats["dur"]
        issues = []
        if long_sentences:
            issues.append(f"sentences>22w {long_sentences}")
        if digits:
            issues.append(f"digits {digits}")
        if grade > 8.0:
            issues.append(f"grade {grade:.1f}")
        if stats["cps"] > 16.5:
            issues.append(f"cps {stats['cps']}")
        if not 110 <= stats["wpm"] <= 280:
            issues.append(f"wpm {stats['wpm']}")
        if issues:
            problems += 1
            print(f"FAIL {scene['id']}: {'; '.join(issues)}")
            print(f"     {narration[:120]}")
        else:
            print(f"ok   {scene['id']:32s} words={words:4d} dur={stats['dur']:6.2f}s "
                  f"wpm={stats['wpm']:6.1f} cps={stats['cps']:5.1f} grade={grade:4.1f}")

    print()
    print(f"scenes={len(spec['scenes'])} words={total_words} "
          f"narration_seconds={total_seconds:.1f} ({total_seconds/60:.2f} min)")
    print(f"with lead-in and tail per scene: ~{(total_seconds + len(spec['scenes'])*1.0)/60:.2f} min")
    print(f"problem scenes: {problems}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
