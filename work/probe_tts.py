"""Fast TTS timing probe used while editing narration.

Loads the Kokoro model once and reports duration, words per minute and the
caption characters per second for each text passed on the command line.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np  # noqa: E402
import soxr  # noqa: E402

from engine.audio.pipeline import SR, clean_narration, split_narration_units  # noqa: E402

MODEL = Path("data/models/kokoro/kokoro-v1.0.onnx")
VOICES = Path("data/models/kokoro/voices-v1.0.bin")

_engine = None


def get_engine():
    global _engine
    if _engine is None:
        from kokoro_onnx import Kokoro

        _engine = Kokoro(str(MODEL), str(VOICES))
    return _engine


def duration_of(text: str, speed: float = 0.9, voice: str = "af_heart") -> float:
    engine = get_engine()
    units = split_narration_units(text, 0.25, 0.5)
    total = 0.0
    for chunk, gap in units:
        if chunk:
            part, rate = engine.create(chunk, voice=voice, speed=speed, lang="en-us")
            part = soxr.resample(np.asarray(part, dtype=np.float32), rate, SR, quality="VHQ")
            total += len(part) / SR
        total += gap
    return total


def metrics(text: str, speed: float = 0.9, voice: str = "af_heart") -> dict:
    duration = duration_of(text, speed, voice)
    words = len(clean_narration(text).split())
    return {
        "dur": round(duration, 2),
        "words": words,
        "wpm": round(words / max(0.001, duration) * 60, 1),
        "cps": round(len(text) / max(0.001, duration), 1),
    }


if __name__ == "__main__":
    speed = float(sys.argv[1])
    for text in sys.argv[2:]:
        stats = metrics(text, speed)
        flag = "ok " if (110 <= stats["wpm"] <= 280 and stats["cps"] <= 16.5) else "BAD"
        print(flag, stats, "|", text[:70])
