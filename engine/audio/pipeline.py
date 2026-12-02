from __future__ import annotations
import hashlib, re, shutil, subprocess
from pathlib import Path
import numpy as np
import soundfile as sf

SR = 48000

# Bump when the word alignment or the narration text handling changes so
# cached clips are not reused with stale word timings.
ALIGNMENT_VERSION = "2"

def json_bytes(value):
    import json
    return json.dumps(value,sort_keys=True,separators=(",",":")).encode()

def clean_narration(text: str) -> str:
    text = re.sub(r"\[pause=(?:0\.[1-9]\d*|1(?:\.\d+)?|2(?:\.0)?)\]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\betc\.", "and so on", text, flags=re.I)
    text = re.sub(r"\be\.g\.", "for example", text, flags=re.I)
    return text

def split_pause_markers(raw_text: str):
    pattern=re.compile(r"\[pause=(0\.[1-9]\d*|1(?:\.\d+)?|2(?:\.0)?)\]")
    chunks=[]; pauses=[]; cursor=0
    for match in pattern.finditer(raw_text):
        chunks.append(raw_text[cursor:match.start()])
        pauses.append(float(match.group(1))); cursor=match.end()
    chunks.append(raw_text[cursor:])
    return chunks,pauses

def split_narration_units(raw_text: str, sentence_gap_seconds: float=.25, paragraph_gap_seconds: float=.5):
    chunks,explicit_pauses=split_pause_markers(raw_text); units=[]
    for ci,chunk in enumerate(chunks):
        paragraphs=[p for p in re.split(r"\n\s*\n",chunk) if p.strip()]
        for pi,paragraph in enumerate(paragraphs):
            sentences=[clean_narration(x) for x in re.split(r"(?<=[.!?])\s+",paragraph.strip()) if clean_narration(x)]
            for si,sentence in enumerate(sentences):
                last_sentence=si==len(sentences)-1; last_paragraph=pi==len(paragraphs)-1; last_chunk=ci==len(chunks)-1
                if not last_sentence: gap=sentence_gap_seconds
                elif not last_paragraph: gap=paragraph_gap_seconds
                elif ci<len(explicit_pauses): gap=explicit_pauses[ci]
                else: gap=0.0
                units.append((sentence,max(0.0,float(gap))))
    return units

def load_pronunciations(path: str|Path="data/pronunciations.toml") -> dict[str,str]:
    path=Path(path)
    if not path.exists(): return {}
    import tomllib
    with path.open("rb") as f: data=tomllib.load(f)
    overrides=data.get("pronunciations",data)
    result={}
    for word,respelling in overrides.items():
        if not isinstance(respelling,str) or len(respelling.split())!=1: raise ValueError(f"Pronunciation override for {word!r} must be exactly one token")
        result[str(word).lower()]=respelling
    return result

def apply_pronunciations(text: str, overrides: dict[str,str]) -> str:
    for word,respelling in overrides.items(): text=re.sub(rf"\b{re.escape(word)}\b",respelling,text,flags=re.I)
    return text

def synthesize(text: str, out_path: str | Path, voice: str="af_heart", speed: float=.95, provider: str="auto", sentence_gap_seconds: float=.25, paragraph_gap_seconds: float=.5) -> dict:
    """Synthesize locally. Kokoro is preferred; eSpeak is a deterministic offline dev fallback."""
    out = Path(out_path); out.parent.mkdir(parents=True, exist_ok=True)
    raw_text=text
    units=split_narration_units(raw_text,sentence_gap_seconds,paragraph_gap_seconds)
    text=" ".join(x for x,_ in units if x).strip()
    if not text: raise ValueError("A03: narration is empty")
    pronunciations=load_pronunciations()
    tts_units=[(apply_pronunciations(unit,pronunciations),gap) for unit,gap in units]
    pronunciation_sha=hashlib.sha256(Path("data/pronunciations.toml").read_bytes()).hexdigest() if Path("data/pronunciations.toml").exists() else ""
    model = Path("data/models/kokoro/kokoro-v1.0.onnx")
    voices = Path("data/models/kokoro/voices-v1.0.bin")
    model_digest=""
    if provider in {"auto","kokoro"} and model.exists() and voices.exists():
        h=hashlib.sha256()
        for candidate in (model,voices):
            with candidate.open("rb") as f:
                for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
        model_digest=h.hexdigest()
    else:
        version_cmd=shutil.which("espeak-ng") or shutil.which("espeak")
        if version_cmd:
            version=subprocess.run([version_cmd,"--version"],capture_output=True,text=True).stdout.splitlines()[:1]
            model_digest=version[0] if version else "espeak"
    # Include unit gaps as well as spoken text. Explicit pause markers change
    # timing without changing the cleaned text, so omitting them could reuse a
    # cached clip with stale pacing.
    cache_key = hashlib.sha256(json_bytes({"text":text,"units":tts_units,"voice":voice,"speed":speed,"provider":provider,"model_sha256":model_digest,"sentence_gap":sentence_gap_seconds,"paragraph_gap":paragraph_gap_seconds,"pronunciations_sha256":pronunciation_sha,"alignment_version":ALIGNMENT_VERSION})).hexdigest()
    meta_path = out.with_suffix(out.suffix + ".json")
    if out.exists() and meta_path.exists():
        meta = __import__("json").loads(meta_path.read_text(encoding="utf-8"))
        if meta.get("cache_key") == cache_key:
            samples, _ = sf.read(out, dtype="float32")
            return {**meta, "path":str(out), "duration":len(samples)/SR, "cached":True}
    use_kokoro = provider in {"auto", "kokoro"} and model.exists() and voices.exists()
    if provider == "kokoro" and not use_kokoro: raise FileNotFoundError("Kokoro models missing under data/models/kokoro")
    if use_kokoro and Path("data/models/MODELS.lock").exists():
        from engine.audio.models import verify_models_lock
        model_status=verify_models_lock("data")
        if not model_status["ok"]: raise RuntimeError(f"A02: model checksum verification failed: {model_status['errors']}")
    engine=None
    if use_kokoro:
        from kokoro_onnx import Kokoro
        import soxr
        engine=Kokoro(str(model),str(voices)); backend="kokoro-onnx"
    else:
        exe=shutil.which("espeak-ng") or shutil.which("espeak")
        if not exe: raise RuntimeError("No local TTS available. Install Kokoro models or eSpeak.")
        backend="espeak-fallback"
    audio_segments=[]
    for i,(chunk,gap_after) in enumerate(tts_units):
        if chunk:
            if use_kokoro:
                part,rate=engine.create(chunk,voice=voice,speed=speed,lang="en-us")
                part=soxr.resample(np.asarray(part,dtype=np.float32),rate,SR,quality="VHQ")
            else:
                rate=max(110,min(250,round(175*speed)))
                proc=subprocess.run([exe,"-s",str(rate),"--stdout",chunk],check=True,capture_output=True)
                import io
                part,source_rate=sf.read(io.BytesIO(proc.stdout),dtype="float32")
                if part.ndim==2: part=part.mean(axis=1)
                if source_rate!=SR:
                    import soxr
                    part=soxr.resample(part,source_rate,SR,quality="VHQ")
            audio_segments.append(np.asarray(part,dtype=np.float32))
        if gap_after>0: audio_segments.append(np.zeros(round(gap_after*SR),dtype=np.float32))
    samples=np.concatenate(audio_segments) if audio_segments else np.zeros(0,dtype=np.float32)
    if not len(samples): raise RuntimeError("A03: synthesis returned empty audio")
    peak = float(np.max(np.abs(samples)))
    if peak > .891: samples = samples * (.891 / peak)
    sf.write(out, samples, SR, subtype="PCM_24")
    duration = len(samples) / SR
    words = re.findall(r"\S+", text)
    # Every word owns its own characters plus the space that follows it. The
    # earlier estimate only counted letters, so punctuation and word spacing
    # were never paid for in the timeline. That made word spans too short and
    # inflated the caption characters-per-second reading speed.
    weights=[max(1,len(w)+1) for w in words]; total_chars=sum(weights) or 1
    cursor = 0.0; aligned = []
    for i, word in enumerate(words):
        span = duration * weights[i] / total_chars
        aligned.append({"i": i, "text": word, "norm": re.sub(r"[^a-z0-9]", "", word.lower()),
                        "sentence": 0, "start_s": round(cursor, 3), "end_s": round(cursor+span, 3), "source": "interp"})
        cursor += span
    alignment_backend="proportional-estimate"; alignment_score=1.0 if aligned else 0.0
    try:
        from engine.audio.align import align_wav
        aligned_result=align_wav(text,str(out))
        if aligned_result is not None:
            aligned=aligned_result["words"]; alignment_score=aligned_result["score"]; alignment_backend=aligned_result["backend"]
            if alignment_score<0.90:
                raise RuntimeError(f"A01: faster-whisper alignment score {alignment_score:.3f} is below 0.90; unmatched: {aligned_result.get('unmatched',[])}")
    except ImportError:
        pass
    digest = cache_key
    result = {"path": str(out), "duration": duration, "sample_rate": SR, "words": aligned,
              "alignment_score": alignment_score, "alignment_backend": alignment_backend,
              "backend": backend, "model_sha256": model_digest, "pronunciations_sha256":pronunciation_sha, "cache_key": digest, "cached":False}
    meta_path.write_text(__import__("json").dumps(result,indent=2),encoding="utf-8")
    return result
