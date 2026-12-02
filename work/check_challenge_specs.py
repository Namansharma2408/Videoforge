"""Pre-flight check for the challenge specs.

Runs the same narration rules as the spec validator and adds the two runtime
gates that only show up during a render: words per minute and caption
characters per second. It also reports the finished running time, so the
forty to fifty-five second target can be checked before rendering.

Run:  python work/check_challenge_specs.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from probe_tts import metrics  # noqa: E402
from engine.assemble.subtitles import group_word_cues  # noqa: E402

SPEC_DIR = Path(__file__).resolve().parent / "specs" / "challenge"


def caption_speed(narration: str, duration: float, lead_in: float = 0.3) -> float:
    """Reproduce the caption speed the quality gate will measure.

    The gate compares the longest line of every cue with the time the cue is
    on screen, so the words have to be placed on the timeline the way the
    aligner places them before the speed can be predicted.
    """
    words = narration.split()
    if not words:
        return 0.0
    weights = [len(word) + 1 for word in words]
    total = sum(weights)
    cursor = 0.0
    placed = []
    for word, weight in zip(words, weights):
        span = duration * weight / total
        placed.append({"text": word, "start_s": cursor, "end_s": cursor + span})
        cursor += span
    cues = group_word_cues(placed, lead_in, lead_in + duration)
    worst = 0.0
    for start, end, text in cues:
        lines = text.split("\\N")
        elapsed = max(0.001, end - start)
        worst = max(worst, max(len(line) for line in lines) / elapsed)
    return worst


def main() -> int:
    speed = 0.9
    problems = 0
    for spec_path in sorted(SPEC_DIR.glob("*.json")):
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        voice = spec.get("voice", {})
        speed = voice.get("speed", speed)
        total = 0.0
        issues: list[str] = []
        for scene in spec["scenes"]:
            narration = scene["narration"]
            stats = metrics(narration, speed)
            total += stats["dur"]
            cps = caption_speed(narration, stats["dur"])
            if cps > 16.5:
                issues.append(f"{scene['id']} caption speed {cps:.1f}")
            if not 110 <= stats["wpm"] <= 280:
                issues.append(f"{scene['id']} wpm {stats['wpm']}")
            if re.search(r"\d", narration):
                issues.append(f"{scene['id']} has digits")
        # lead in, tail and the one second poster card
        overhead = sum(0.3 + 0.4 for _ in spec["scenes"]) + 1.0
        running = total + overhead
        flag = "ok " if not issues and 40 <= running <= 55 else "!! "
        if issues or not 40 <= running <= 55:
            problems += 1
        print(f"{flag}{spec_path.stem}: {running:5.1f}s narration={total:5.1f}s "
              f"{'; '.join(issues) if issues else ''}")
    print()
    print(f"problem videos: {problems}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
