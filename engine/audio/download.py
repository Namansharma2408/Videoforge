from __future__ import annotations
from pathlib import Path
from urllib.request import urlretrieve
from huggingface_hub import snapshot_download
from engine.audio.models import refresh_models_lock

KOKORO_RELEASE="https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"

def _download(url: str, destination: Path):
    destination.parent.mkdir(parents=True,exist_ok=True)
    if destination.exists() and destination.stat().st_size>1024: return destination
    temp=destination.with_suffix(destination.suffix+".part")
    try:
        urlretrieve(url,temp)
        if temp.stat().st_size<=1024: raise RuntimeError(f"downloaded file is unexpectedly small: {url}")
        temp.replace(destination)
    finally:
        temp.unlink(missing_ok=True)
    return destination

def download_models(data_dir: str|Path="data") -> dict:
    root=Path(data_dir)/"models"; kokoro=root/"kokoro"; whisper=root/"whisper"
    model=_download(f"{KOKORO_RELEASE}/kokoro-v1.0.onnx",kokoro/"kokoro-v1.0.onnx")
    voices=_download(f"{KOKORO_RELEASE}/voices-v1.0.bin",kokoro/"voices-v1.0.bin")
    snapshot_download(repo_id="Systran/faster-whisper-small.en",local_dir=str(whisper),
                      allow_patterns=["config.json","model.bin","tokenizer.json","vocabulary.txt"])
    lock=refresh_models_lock(data_dir)
    return {"kokoro_model":str(model),"kokoro_voices":str(voices),"whisper_model":str(whisper),"lock":str(lock)}
