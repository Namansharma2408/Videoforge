"""Procedural, royalty-free background music for reels.

    from engine.audio.music_gen import generate, duck_under
    bed = generate("house", total_seconds, drop_at=31.2, seed=3)   # float32 mono, 48 kHz, RMS-normalised
    mix = voice + duck_under(voice, bed, level_db=-24)

Styles: "house" (122 bpm, four on the floor, pumping plucks), "trap" (140 bpm half-time, 808 glides,
hat rolls, bell hook), "synthwave" (108 bpm, 16th-note arpeggio, gated snare). Each track has an intro,
the main groove with a repeating 2-bar melodic hook, an optional breakdown + riser right before `drop_at`
(use it for the big reveal) and a fade-out. Everything is synthesized here, so there is nothing to license.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, sosfilt

SR = 48000


def midi_hz(m):
    return 440.0 * 2 ** ((np.asarray(m, dtype=np.float64) - 69) / 12)


def _env(n, a=0.005, d=0.2, s=0.0, r=0.05, hold=None):
    """ADSR-ish envelope; `hold` = seconds before release (defaults to note length)."""
    t = np.arange(n) / SR
    hold = n / SR - r if hold is None else hold
    e = np.where(t < a, t / max(a, 1e-4), s + (1 - s) * np.exp(-(t - a) / max(d, 1e-4)))
    rel = np.clip(1 - (t - hold) / max(r, 1e-4), 0, 1)
    return (e * np.where(t > hold, rel, 1)).astype(np.float32)


def _saw(freq, n, phase=0.0):
    """Band-limited-ish saw (additive, up to 12 kHz)."""
    out = np.zeros(n)
    f = float(np.mean(freq)) if np.ndim(freq) else float(freq)
    phase_samples = np.cumsum(np.broadcast_to(freq, (n,)))
    for k in range(1, max(2, int(12000 / max(f, 30)))):
        if k > 40:
            break
        out += np.sin(2 * np.pi * k * phase_samples / SR + phase * k) / k
    return out * 0.55


def _lp(x, fc, order=2):
    sos = butter(order, min(fc, SR / 2 - 100) / (SR / 2), btype="low", output="sos")
    return sosfilt(sos, x)


def _hp(x, fc, order=2):
    sos = butter(order, fc / (SR / 2), btype="high", output="sos")
    return sosfilt(sos, x)


def _add(buf, clip, t, gain=1.0):
    i = int(round(t * SR))
    if i >= len(buf) or i + len(clip) <= 0:
        return
    a = max(0, -i)
    j = min(len(buf), i + len(clip))
    buf[max(i, 0):j] += clip[a:a + j - max(i, 0)] * gain


# ------------------------------------------------------------------ drums
def kick(punch=1.0, length=0.32):
    n = int(length * SR)
    t = np.arange(n) / SR
    f = 48 + 110 * np.exp(-t / 0.035) * punch
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.16)
    click = np.random.default_rng(1).standard_normal(n) * np.exp(-t / 0.002) * 0.25
    return np.tanh(1.6 * (s + click)).astype(np.float32)


def snare(length=0.25, tone=190):
    n = int(length * SR)
    t = np.arange(n) / SR
    noise = _hp(np.random.default_rng(2).standard_normal(n), 1200) * np.exp(-t / 0.07)
    body = np.sin(2 * np.pi * tone * t) * np.exp(-t / 0.04)
    return (0.55 * noise + 0.6 * body).astype(np.float32)


def clap(length=0.3):
    n = int(length * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(3)
    nz = _hp(rng.standard_normal(n), 900)
    nz = _lp(nz, 6000)
    env = np.zeros(n)
    for off in (0.0, 0.011, 0.022):
        k = int(off * SR)
        env[k:] += np.exp(-(t[: n - k]) / (0.012 if off < 0.02 else 0.09))
    return (0.6 * nz * env).astype(np.float32)


def hat(open_=False):
    length = 0.22 if open_ else 0.05
    n = int(length * SR)
    t = np.arange(n) / SR
    nz = _hp(np.random.default_rng(4 + open_).standard_normal(n), 7500, order=4)
    return (0.35 * nz * np.exp(-t / (0.07 if open_ else 0.012))).astype(np.float32)


def crash(length=2.2):
    n = int(length * SR)
    t = np.arange(n) / SR
    nz = _hp(np.random.default_rng(9).standard_normal(n), 4000, order=2)
    return (0.3 * nz * np.exp(-t / 0.7)).astype(np.float32)


def riser(length):
    n = int(length * SR)
    p = np.linspace(0, 1, n)
    nz = np.random.default_rng(11).standard_normal(n)
    # sweep a band upward by mixing progressively brighter noise
    lo = _lp(nz, 1200)
    hi = _hp(nz, 3000)
    s = (1 - p) * lo + p * hi
    tone = np.sin(2 * np.pi * np.cumsum(200 + 1400 * p ** 2) / SR) * 0.3
    return ((s * 0.35 + tone) * p ** 2).astype(np.float32)


def impact():
    n = int(1.6 * SR)
    t = np.arange(n) / SR
    boom = np.sin(2 * np.pi * np.cumsum(38 + 70 * np.exp(-t / 0.08)) / SR) * np.exp(-t / 0.5)
    return (np.tanh(2 * boom) * 0.9).astype(np.float32)


# ------------------------------------------------------------------ tonal voices
def pluck(m, dur, bright=4500.0):
    n = int((dur + 0.25) * SR)
    f = float(midi_hz(m))
    s = _saw(f, n) + 0.5 * _saw(f * 1.006, n, 0.7)
    s = _lp(s, bright)
    return (s * _env(n, 0.003, 0.18, 0.0, 0.08, dur)).astype(np.float32)


def bell(m, dur):
    n = int((dur + 0.6) * SR)
    t = np.arange(n) / SR
    f = float(midi_hz(m))
    mod = np.sin(2 * np.pi * f * 3.5 * t) * 2.2 * np.exp(-t / 0.25)
    s = np.sin(2 * np.pi * f * t + mod) * np.exp(-t / 0.45)
    return (0.8 * s).astype(np.float32)


def pad(notes, dur):
    n = int((dur + 0.4) * SR)
    s = np.zeros(n)
    for m in notes:
        f = float(midi_hz(m))
        for det in (0.996, 1.0, 1.004):
            s += _saw(f * det, n, det * 9)
    s = _lp(s, 1800) / (3 * len(notes))
    return (s * _env(n, 0.35, 10, 1.0, 0.4, dur)).astype(np.float32)


def bass(m, dur, glide_from=None, sub=False):
    n = int((dur + 0.05) * SR)
    t = np.arange(n) / SR
    f1 = float(midi_hz(m))
    f = np.full(n, f1)
    if glide_from is not None:
        f0 = float(midi_hz(glide_from))
        f = f1 + (f0 - f1) * np.exp(-t / 0.06)
    ph = 2 * np.pi * np.cumsum(f) / SR
    if sub:  # 808
        s = np.tanh(2.2 * np.sin(ph)) * np.exp(-t / max(0.6, dur * 0.9))
    else:
        s = _lp(np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.15 * np.sin(3 * ph), 900)
        s = s * _env(n, 0.004, 0.25, 0.55, 0.04, dur)
    return s.astype(np.float32)


# ------------------------------------------------------------------ styles
STYLES = {
    # chords as MIDI notes (one bar each), hook = (step_in_16ths, length_16ths, midi) over 2 bars
    "house": dict(bpm=122, chords=[(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)], roots=[45, 41, 36, 43],
                  hook=[(0, 2, 76), (3, 2, 74), (6, 2, 72), (8, 3, 74), (12, 2, 69), (16, 2, 76), (19, 2, 79),
                        (22, 2, 76), (24, 4, 74), (28, 2, 72)]),
    "trap": dict(bpm=140, chords=[(60, 63, 67), (56, 60, 63), (63, 67, 70), (58, 62, 65)], roots=[36, 32, 39, 34],
                 hook=[(0, 2, 72), (2, 2, 75), (4, 2, 79), (6, 2, 75), (8, 4, 77), (14, 2, 75), (16, 2, 72),
                       (18, 2, 75), (20, 2, 79), (22, 2, 82), (24, 6, 80)]),
    "synthwave": dict(bpm=108, chords=[(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)], roots=[33, 29, 36, 31],
                      hook=[(0, 4, 76), (4, 2, 74), (6, 2, 72), (8, 6, 71), (16, 4, 72), (20, 2, 74), (22, 2, 76),
                            (24, 8, 79)]),
    # long-form documentary bed: slow minor arpeggios, soft kick, bell motif; thins out every 4th 8-bar section
    "cinematic": dict(bpm=92, chords=[(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)], roots=[33, 29, 36, 31],
                      hook=[(0, 4, 72), (4, 4, 76), (8, 6, 79), (16, 4, 77), (20, 4, 76), (24, 8, 72)]),
}


def _pump(n, beat, depth=0.55):
    """Sidechain-style volume pump locked to the kick."""
    t = (np.arange(n) / SR) % beat
    return (1 - depth * np.exp(-t / (beat * 0.28))).astype(np.float32)


def generate(style: str, total: float, drop_at: float | None = None, seed: int = 0, intro: float | None = None) -> np.ndarray:
    play_pluck = lru_cache(maxsize=64)(pluck)
    play_bell = lru_cache(maxsize=32)(bell)
    play_pad = lru_cache(maxsize=8)(pad)
    play_bass = lru_cache(maxsize=32)(bass)
    st = STYLES[style]
    bpm = st["bpm"]
    beat = 60 / bpm
    bar = 4 * beat
    s16 = beat / 4
    n = int((total + 1.0) * SR)
    drums = np.zeros(n, np.float32)
    music = np.zeros(n, np.float32)
    low = np.zeros(n, np.float32)
    fx = np.zeros(n, np.float32)
    rng = np.random.default_rng(seed)
    transpose = int(rng.choice([0, 2, -2, 3, -3]))
    intro = bar if intro is None else intro
    brk = (drop_at - bar, drop_at) if drop_at else (None, None)

    def in_break(t):
        return brk[0] is not None and brk[0] <= t < brk[1]

    K, S, C, H, HO = kick(), snare(), clap(), hat(), hat(True)
    bar_i = 0
    t0 = 0.0
    while t0 < total + bar:
        ci = bar_i % 4
        chord = tuple(m + transpose for m in st["chords"][ci])
        root = st["roots"][ci] + transpose
        full = t0 >= intro - 1e-6
        if style == "cinematic":  # breathing room: every 4th 8-bar section drops to pad + arpeggio
            full = full and (bar_i // 8) % 4 != 3
        for b in range(4):
            tb = t0 + b * beat
            brk_now = in_break(tb)
            if style == "house":
                if full and not brk_now:
                    _add(drums, K, tb, 0.95)
                    if b in (1, 3):
                        _add(drums, C, tb, 0.55)
                    _add(low, play_bass(root, beat * 0.45), tb + beat / 2, 0.55)
                _add(drums, HO, tb + beat / 2, 0.35 if full else 0.2)
                for k in (0, 1, 3):
                    _add(drums, H, tb + k * s16, 0.18)
                # off-beat chord stabs
                for m in chord:
                    _add(music, play_pluck(m + 12, beat * 0.35, 3800 if full else 1800), tb + beat / 2, 0.16)
            elif style == "trap":
                if full and not brk_now:
                    if b == 0:
                        _add(low, play_bass(root, bar * 0.9, glide_from=root + 12 if ci % 2 else None, sub=True), tb, 0.6)
                        _add(drums, K, tb, 0.9)
                    if b == 2:
                        _add(drums, C, tb, 0.7)
                        _add(drums, S, tb, 0.35)
                    if b == 3 and ci % 2:
                        _add(drums, K, tb + 2 * s16, 0.7)
                roll = full and b == 3 and ci == 3
                steps = 8 if roll else 2
                for k in range(steps):
                    _add(drums, H, tb + k * beat / steps, 0.22 if k % 2 == 0 else 0.15)
            elif style == "cinematic":
                if full and not brk_now:
                    if b in (0, 2):
                        _add(drums, K, tb, 0.5)
                    if b == 0:
                        _add(low, play_bass(root, bar * 0.95, sub=True), tb, 0.45)
                    _add(drums, H, tb + beat / 2, 0.08)
                for k in range(2):  # gentle 8th-note arpeggio
                    m = chord[(b * 2 + k) % 3] + 12 * ((b * 2 + k) // 3 % 2)
                    _add(music, play_pluck(m + 12, beat * 0.8, 2400 if full else 1600), tb + k * beat / 2, 0.11)
            else:  # synthwave
                if full and not brk_now:
                    _add(drums, K, tb, 0.85)
                    if b in (1, 3):
                        _add(drums, S, tb, 0.6)
                    for k in range(2):
                        _add(low, play_bass(root, beat * 0.45), tb + k * beat / 2, 0.5)
                for k in range(4):  # 16th arpeggio
                    m = chord[(b * 4 + k) % 3] + 12 * ((b * 4 + k) // 3 % 2)
                    _add(music, play_pluck(m + 12, s16 * 0.9, 3200 if full else 1500), tb + k * s16, 0.12)
                _add(drums, H, tb + beat / 2, 0.15)
        # pad under everything
        _add(music, play_pad(chord, bar), t0, {"house": 0.3, "cinematic": 0.65}.get(style, 0.5))
        # melodic hook on every other 2-bar phrase after the intro (sticks in the head, leaves room for voice)
        if full and bar_i % 4 in (0, 1) and (style != "cinematic" or bar_i % 16 < 8):
            half = 0 if bar_i % 2 == 0 else 16
            for step, ln, m in st["hook"]:
                if half <= step < half + 16:
                    ts = t0 + (step - half) * s16
                    if in_break(ts):
                        continue
                    voice = play_bell if style in ("trap", "cinematic") else play_pluck
                    _add(music, voice(m + transpose, ln * s16 * 0.9), ts, 0.34)
        bar_i += 1
        t0 += bar

    if drop_at:
        _add(fx, riser(bar), drop_at - bar, 0.22)
        _add(fx, crash(), drop_at, 0.22)
        _add(fx, impact(), drop_at, 0.55)
    pump = _pump(n, beat) if style in ("house", "synthwave") else np.ones(n, np.float32)
    out = 0.75 * drums + (music * pump) + low * pump + fx
    out = _lp(_hp(out, 35), 9000)  # warm, soft top end so it never fights the voice
    out = out[: int(total * SR)]
    # gentle glue: soft clip, normalise to RMS, fades
    out = np.tanh(out * 1.2) / 1.2
    rms = float(np.sqrt(np.mean(out ** 2))) or 1.0
    out = out * (0.12 / rms)
    fi, fo = int(0.25 * SR), int(min(1.6, total / 4) * SR)
    out[:fi] *= np.linspace(0, 1, fi)
    out[-fo:] *= np.linspace(1, 0, fo)
    return out.astype(np.float32)


def centered_mean(samples: np.ndarray, window: int) -> np.ndarray:
    """Zero-padded moving average with the same centering as a box convolution."""
    result = uniform_filter1d(samples, size=window, mode="constant")
    # Rolling sums can undershoot zero slightly after the last nonzero sample.
    return np.maximum(result, 0, out=result)


def duck_under(voice: np.ndarray, bed: np.ndarray, level_db: float = -24.0, duck_db: float = 8.0) -> np.ndarray:
    """Scale `bed` to sit `level_db` under the voice's speech level and dip it a further `duck_db` while speaking.

    Returns the processed bed (same length as `voice`), ready to add to the voice track.
    """
    n = len(voice)
    bed = np.pad(bed, (0, max(0, n - len(bed))))[:n]
    speech = voice[np.abs(voice) > 0.02]
    v_rms = float(np.sqrt(np.mean(speech ** 2))) if len(speech) else 0.1
    b_rms = float(np.sqrt(np.mean(bed ** 2))) or 1.0
    bed = bed * (v_rms / b_rms) * 10 ** (level_db / 20)
    hop = int(0.05 * SR)
    env = np.sqrt(centered_mean(voice ** 2, hop))
    active = np.clip(env / (v_rms * 0.5 + 1e-6), 0, 1)
    sm = int(0.25 * SR)
    active = centered_mean(active, sm)
    gain = 10 ** (-duck_db * active / 20)
    return (bed * gain).astype(np.float32)


if __name__ == "__main__":  # quick audition: writes three 20 s demos
    import soundfile as sf
    for s in STYLES:
        sf.write(f"music_demo_{s}.wav", generate(s, 20, drop_at=12), SR)
        print("wrote", s)
