from __future__ import annotations
from pathlib import Path
import numpy as np

def synthesize_kokoro(text: str, model_path: str | Path, voices_path: str | Path, voice: str="af_heart", speed: float=.95, out_path: str | Path="speech.wav") -> Path:
    try:
        from kokoro_onnx import Kokoro
        import soundfile as sf
        import soxr
    except ImportError as exc:
        raise RuntimeError("Kokoro audio dependencies missing. Install the project environment with ./setup_venv.sh.") from exc
    model_path, voices_path = Path(model_path), Path(voices_path)
    if not model_path.exists() or not voices_path.exists():
        raise FileNotFoundError("Kokoro model files are missing; run `python main.py init --download-models` on a connected machine.")
    engine = Kokoro(str(model_path), str(voices_path))
    samples, sample_rate = engine.create(text, voice=voice, speed=speed, lang="en-us")
    samples = np.asarray(samples, dtype=np.float32)
    if samples.size == 0: raise RuntimeError("Kokoro returned empty audio (A03)")
    samples = soxr.resample(samples, sample_rate, 48000, quality="VHQ")
    peak = float(np.max(np.abs(samples)))
    if peak > .891: samples *= .891 / peak
    out=Path(out_path); out.parent.mkdir(parents=True,exist_ok=True); sf.write(out,samples,48000,subtype="PCM_24"); return out
