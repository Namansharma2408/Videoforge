"""Music bed + final mix for compose renderers (styles and levels come from the spec's music block)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf

from engine.audio import sfx as SFX
from engine.audio.music_gen import centered_mean, duck_under, generate
from engine.compose.schema import ComposeSpec

SR = SFX.SR


def pad(total: float) -> np.ndarray:
    """Soft synthesized pad (Am - F - C - G, one chord per 4 s bar), quiet enough to sit under a voice."""
    n = int(total * SR)
    out = np.zeros(n, dtype=np.float32)
    chords = [(57, 60, 64, 69), (53, 57, 60, 65), (48, 55, 60, 64), (55, 59, 62, 67)]
    bar, k = 4.0, int(4.0 * SR)
    t = np.arange(int((bar + 1.5) * SR)) / SR
    env = np.minimum(1, t / 1.2) * np.clip((bar + 1.5 - t) / 1.5, 0, 1)
    voices = []
    for ch in chords:
        s = np.zeros_like(t)
        for i, m in enumerate(ch):
            f = 440 * 2 ** ((m - 69) / 12)
            for det in (-0.6, 0.6):
                s += (0.5 if i else 0.8) * np.sin(2 * np.pi * (f + det) * t + i)
            s += 0.08 * np.sin(2 * np.pi * 2 * f * t)
        voices.append((s * env / 8).astype(np.float32))
    i = pos = 0
    while pos < n:
        v = voices[i % 4]
        j = min(n, pos + len(v))
        out[pos:j] += v[: j - pos]
        pos += k
        i += 1
    fade = int(2 * SR)
    out[:fade] *= np.linspace(0, 1, fade)
    out[-fade:] *= np.linspace(1, 0, fade)
    return out


def bed(spec: ComposeSpec, voice: np.ndarray, drop_at: float | None = None) -> np.ndarray:
    mu, total = spec.music, len(voice) / SR
    if mu.style == "none":
        return np.zeros_like(voice)
    if mu.style == "pulse":
        return (SFX.pulse(total) * mu.gain)[: len(voice)]
    if mu.style == "pad":
        hop, sm = int(0.05 * SR), int(0.3 * SR)
        rms = np.sqrt(centered_mean(voice ** 2, hop))
        duck = centered_mean(1 - 0.55 * np.clip(rms / 0.04, 0, 1), sm)
        return (pad(total)[: len(voice)] * duck * 0.55).astype(np.float32)
    kw = {"intro": mu.intro} if mu.intro is not None else {}
    music = generate(mu.style, total + 1, drop_at=drop_at, seed=mu.seed, **kw)
    return duck_under(voice, music, level_db=mu.level_db, duck_db=mu.duck_db)


def mix(spec: ComposeSpec, total: float, lines, events, path: Path, drop_at: float | None = None) -> None:
    """lines: [(start, samples)], events: [(sound, time, gain)] -> stereo 24-bit WAV, peak-limited."""
    vo = np.zeros(int(total * SR) + SR, dtype=np.float32)
    fx = np.zeros_like(vo)
    for start, a in lines:
        SFX.place(vo, a, start)
    cache = {}
    for name, t, g in events:
        cache.setdefault(name, SFX.SOUNDS[name]())
        SFX.place(fx, cache[name], max(0.0, t), g)
    out = (vo + fx + bed(spec, vo, drop_at))[: int(total * SR)]
    peak = float(np.max(np.abs(out)))
    if peak > 0.89:
        out *= 0.89 / peak
    sf.write(path, np.column_stack([out, out]), SR, subtype="PCM_24")
