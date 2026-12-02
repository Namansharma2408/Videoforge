"""Documentary speech provider adapters. No provider is selected implicitly."""
from __future__ import annotations

import io
import os
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

SR = 48000


def _resample(samples: np.ndarray, rate: int) -> np.ndarray:
    if samples.ndim == 2:
        samples = samples.mean(axis=1)
    if rate != SR:
        import soxr
        samples = soxr.resample(samples.astype(np.float32), rate, SR, quality="VHQ")
    return np.asarray(samples, dtype=np.float32)


def _save(samples: np.ndarray, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(out, samples, SR, subtype="PCM_24")


def generate(text: str, out_path: str | Path, *, provider: str, voice_id: str, direction: str,
             previous_text: str = "", next_text: str = "", speed: float = .96) -> dict[str, Any]:
    """Generate one narrative beat and return provider/cache provenance."""
    out = Path(out_path)
    if provider == "kokoro":
        from engine.audio.pipeline import synthesize
        result = synthesize(text, out, voice=voice_id, speed=speed, provider="kokoro")
        if result.get("backend") != "kokoro-onnx":
            raise RuntimeError(f"strict documentary voice expected Kokoro, got {result.get('backend')}")
        return {**result, "provider": "kokoro", "model": "kokoro-v1.0-onnx", "voice_id": voice_id,
                "direction": direction, "rights_review_required": False}
    if not os.environ.get("VF_TTS_COMMERCIAL_RIGHTS_CONFIRMED") == "1":
        raise RuntimeError("cloud TTS blocked until the selected plan, voice authorization and commercial-use terms are reviewed; set VF_TTS_COMMERCIAL_RIGHTS_CONFIRMED=1 after review")
    import requests
    if provider == "openai":
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise RuntimeError("OpenAI speech selected but OPENAI_API_KEY is not set")
        model = os.environ.get("VF_OPENAI_TTS_MODEL")
        if not model:
            raise RuntimeError("Set VF_OPENAI_TTS_MODEL to a currently supported speech model; the documented gpt-4o-mini-tts alias is marked deprecated")
        response = requests.post("https://api.openai.com/v1/audio/speech", headers={"Authorization": f"Bearer {key}"},
            json={"model": model, "voice": voice_id, "input": text, "instructions": direction, "response_format": "wav"}, timeout=180)
        response.raise_for_status()
        raw = out.with_suffix(".provider.wav")
        raw.write_bytes(response.content)
        samples, rate = sf.read(io.BytesIO(response.content), dtype="float32")
        samples = _resample(samples, rate)
        _save(samples, out)
        return {"path": str(out), "duration": len(samples) / SR, "sample_rate": SR, "provider": provider,
                "model": model, "voice_id": voice_id, "direction": direction, "raw_audio": str(raw),
                "output_format": "wav", "rights_review_required": False, "cost": "not measured"}
    if provider == "elevenlabs":
        key = os.environ.get("ELEVENLABS_API_KEY")
        if not key:
            raise RuntimeError("ElevenLabs selected but ELEVENLABS_API_KEY is not set")
        model = os.environ.get("VF_ELEVENLABS_TTS_MODEL", "eleven_multilingual_v2")
        low_direction = direction.lower()
        expressive = any(word in low_direction for word in ("mystery", "curious", "wonder", "tension", "discovery"))
        voice_settings = {"stability": .38 if expressive else .5, "similarity_boost": .78,
                          "style": .18 if expressive else .05, "use_speaker_boost": True, "speed": speed}
        body = {"text": text, "model_id": model, "voice_settings": voice_settings,
                "previous_text": previous_text or None, "next_text": next_text or None}
        response = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?output_format=mp3_44100_128",
            headers={"xi-api-key": key, "Content-Type": "application/json"}, json=body, timeout=180)
        response.raise_for_status()
        raw = out.with_suffix(".provider.mp3")
        raw.write_bytes(response.content)
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(raw), "-ar", str(SR),
                        "-ac", "1", "-c:a", "pcm_s24le", str(out)], check=True, timeout=120)
        samples, rate = sf.read(out, dtype="float32")
        return {"path": str(out), "duration": len(samples) / rate, "sample_rate": rate, "provider": provider,
                "model": model, "voice_id": voice_id, "direction": direction, "voice_settings": voice_settings,
                "raw_audio": str(raw), "output_format": "mp3_44100_128", "rights_review_required": False,
                "cost": "not measured"}
    raise ValueError(f"Unsupported narration provider: {provider}")
