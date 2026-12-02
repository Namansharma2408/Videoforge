"""Synthesized UI sound effects (48 kHz mono float32): nothing to license or download.

    from engine.audio.sfx import SOUNDS
    clip = SOUNDS["ding"]()
"""
from __future__ import annotations

import math

import numpy as np

SR = 48000


def _decay(n, tau):
    return np.exp(-(np.arange(n) / SR) / tau)


def tick():
    n = int(0.07 * SR)
    t = np.arange(n) / SR
    s = 0.6 * np.sin(2 * np.pi * 1800 * t) + 0.3 * np.sin(2 * np.pi * 3600 * t)
    return (s * _decay(n, 0.012)).astype(np.float32)


def ding():
    n = int(1.2 * SR)
    t = np.arange(n) / SR
    s = sum(a * np.sin(2 * np.pi * f * t) for f, a in ((880, 0.5), (1318.5, 0.35), (1760, 0.15)))
    s2 = np.zeros(n)
    d = int(0.09 * SR)
    s2[d:] = sum(a * np.sin(2 * np.pi * f * t[: n - d]) for f, a in ((1174.7, 0.45), (1760, 0.3)))
    out = s * _decay(n, 0.35) + s2 * _decay(n, 0.45)
    return (0.7 * out * np.minimum(1, np.arange(n) / (0.004 * SR))).astype(np.float32)


def whoosh(dur=0.45):
    rng = np.random.default_rng(7)
    n = int(dur * SR)
    noise = rng.standard_normal(n)
    out = np.zeros(n)
    y = 0.0
    for i in range(n):
        fc = 300 + 5000 * math.sin(math.pi * i / n)
        y += (1 - math.exp(-2 * math.pi * fc / SR)) * (noise[i] - y)
        out[i] = y
    return (0.5 * out * np.sin(np.pi * np.linspace(0, 1, n)) ** 2).astype(np.float32)


def pop():
    n = int(0.12 * SR)
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * np.cumsum(600 + 900 * np.exp(-t / 0.02)) / SR)
    return (0.45 * s * _decay(n, 0.03)).astype(np.float32)


def pulse(total: float, bpm: float = 100.0) -> np.ndarray:
    """Very soft sub-bass thump on every beat: keeps a reel from feeling empty without real music."""
    n = int(total * SR)
    out = np.zeros(n, dtype=np.float32)
    k = int(0.25 * SR)
    t = np.arange(k) / SR
    thump = (np.sin(2 * np.pi * (55 + 40 * np.exp(-t / 0.03)) * t) * _decay(k, 0.09)).astype(np.float32)
    pos = 0.0
    while pos < total - 0.3:
        i = int(pos * SR)
        out[i:i + k] += thump[: n - i]
        pos += 60 / bpm
    fade = int(0.8 * SR)
    out[:fade] *= np.linspace(0, 1, fade)
    out[-fade:] *= np.linspace(1, 0, fade)
    return out


def impact():
    from engine.audio.music_gen import impact as _impact
    return _impact().astype(np.float32)


def server_ventilation():
    """Short, steady synthetic fan bed with a low motor fundamental."""
    from scipy.signal import butter, sosfilt

    t = np.arange(4 * SR) / SR
    noise = np.random.default_rng(41).standard_normal(len(t))
    fan = sosfilt(butter(2, [75, 780], fs=SR, btype="bandpass", output="sos"), noise)
    tone = .08 * np.sin(2 * np.pi * 59 * t) * (1 + .12 * np.sin(2 * np.pi * .6 * t))
    edge = np.minimum(1, np.minimum(t, t[-1] - t) / .2)
    return ((tone + .12 * fan) * edge).astype(np.float32)


def electrical_room():
    """Illustrative electrical ambience for a control room insert."""
    t = np.arange(4 * SR) / SR
    tones = sum(weight * np.sin(2 * np.pi * hz * t) for hz, weight in ((50, .08), (100, .04), (150, .015)))
    edge = np.minimum(1, np.minimum(t, t[-1] - t) / .24)
    return (tones * edge * (.88 + .12 * np.sin(2 * np.pi * .9 * t))).astype(np.float32)


def keyboard_taps():
    """Five staggered, seeded mechanical key transients."""
    from scipy.signal import butter, sosfilt

    n = round(.56 * SR)
    output = np.zeros(n)
    rng = np.random.default_rng(42)
    for start in (0, .072, .153, .245, .36):
        count = round(.064 * SR)
        t = np.arange(count) / SR
        hit = sosfilt(butter(2, [450, 3900], fs=SR, btype="bandpass", output="sos"), rng.standard_normal(count))
        pos = round(start * SR)
        output[pos:pos + count] += .13 * hit * np.exp(-t / .009)
    return output.astype(np.float32)


SOUNDS = {"tick": tick, "ding": ding, "whoosh": whoosh, "whoosh_s": lambda: whoosh(0.4), "pop": pop, "impact": impact, "whoosh_l": lambda: whoosh(0.5),
          "server_ventilation": server_ventilation, "electrical_room": electrical_room, "keyboard_taps": keyboard_taps}


def place(buf: np.ndarray, clip: np.ndarray, t: float, gain: float = 1.0) -> None:
    i = int(t * SR)
    j = min(len(buf), i + len(clip))
    if j > i >= 0:
        buf[i:j] += clip[: j - i] * gain
