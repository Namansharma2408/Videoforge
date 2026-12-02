"""Kokoro narration for compose specs, cached on disk by (text, voice, speed).

Captions keep the spelling from the spec; `pronounce` pairs rewrite it for the voice only,
e.g. ["nth-child", "N T H child"].
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[2]
SR = 48000
CACHE = ROOT / "data/cache/compose_tts"
_kokoro = None


def speakable(text: str, pronounce) -> str:
    for a, b in pronounce:
        text = text.replace(a, b)
    return text


def tts(text: str, voice: str, speed: float, pronounce=()) -> np.ndarray:
    global _kokoro
    spoken = speakable(text, pronounce)
    key = hashlib.sha1(f"{voice}|{speed}|{spoken}".encode()).hexdigest()
    path = CACHE / f"{key}.wav"
    if path.exists():
        return sf.read(path, dtype="float32")[0]
    if _kokoro is None:
        from kokoro_onnx import Kokoro
        _kokoro = Kokoro(str(ROOT / "data/models/kokoro/kokoro-v1.0.onnx"), str(ROOT / "data/models/kokoro/voices-v1.0.bin"))
    import soxr
    samples, rate = _kokoro.create(spoken, voice=voice, speed=speed, lang="en-us")
    samples = soxr.resample(np.asarray(samples, dtype=np.float32), rate, SR, quality="VHQ")
    idx = np.where(np.abs(samples) > 0.01)[0]   # trim silence so timings are tight
    if len(idx):
        samples = samples[max(0, idx[0] - int(0.03 * SR)): min(len(samples), idx[-1] + int(0.08 * SR))]
    CACHE.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=CACHE, suffix=".wav", delete_on_close=False) as temporary:
        sf.write(temporary.name, samples, SR, subtype="FLOAT")
        Path(temporary.name).replace(path)
    return samples
