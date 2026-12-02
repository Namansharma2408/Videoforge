from __future__ import annotations
import hashlib, json
from pathlib import Path

def file_sha256(path: Path) -> str:
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()

def refresh_models_lock(data_dir: str|Path='data') -> Path:
    root=Path(data_dir); model_root=root/'models'; model_root.mkdir(parents=True,exist_ok=True)
    records={}
    for rel in ('kokoro/kokoro-v1.0.onnx','kokoro/voices-v1.0.bin'):
        path=model_root/rel
        if path.is_file(): records[rel]={"sha256":file_sha256(path),"size_bytes":path.stat().st_size}
    whisper=model_root/'whisper'
    if whisper.is_dir():
        for path in sorted(whisper.rglob('*')):
            if path.is_file():
                rel=str(path.relative_to(model_root)); records[rel]={"sha256":file_sha256(path),"size_bytes":path.stat().st_size}
    lock=model_root/'MODELS.lock'; lock.write_text(json.dumps({"version":1,"files":records},indent=2),encoding='utf-8')
    return lock

def verify_models_lock(data_dir: str|Path='data') -> dict:
    root=Path(data_dir)/'models'; lock=root/'MODELS.lock'
    if not lock.exists(): return {"ok":False,"reason":"MODELS.lock missing","files":0}
    data=json.loads(lock.read_text(encoding='utf-8')); errors=[]
    for rel,record in data.get('files',{}).items():
        path=root/rel
        if not path.is_file(): errors.append(f"missing: {rel}")
        elif file_sha256(path)!=record.get('sha256'): errors.append(f"checksum mismatch: {rel}")
    return {"ok":not errors,"files":len(data.get('files',{})),"errors":errors}
