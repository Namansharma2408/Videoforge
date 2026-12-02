from __future__ import annotations
from pathlib import Path
import numpy as np
import soundfile as sf
from engine.audio.pipeline import SR
from engine.assets.manifest import resolve_asset_file

def _stereo_48k(path: Path) -> np.ndarray:
    samples,rate=sf.read(path,dtype='float32')
    if samples.ndim==1: samples=np.column_stack([samples,samples])
    elif samples.shape[1]==1: samples=np.repeat(samples,2,axis=1)
    elif samples.shape[1]>2: samples=samples[:,:2]
    if rate!=SR:
        import soxr
        samples=soxr.resample(samples,rate,SR,quality='VHQ')
    return np.asarray(samples,dtype=np.float32)

def mix_optional_stems(narration: np.ndarray, spec: dict, sfx_events: list[tuple[int,str]], fps: int) -> tuple[np.ndarray,dict]:
    """Mix curated local music/SFX into stereo narration without network access."""
    mix=narration.copy(); info={"music":None,"sfx_count":0}; cfg=spec.get('audio',{})
    music=cfg.get('music')
    if music:
        path=resolve_asset_file(music['id'])
        if path is None: raise FileNotFoundError(f"Music asset missing: {music['id']}")
        track=_stereo_48k(path)
        if not len(track): raise ValueError(f"Music asset is empty: {music['id']}")
        reps=(len(mix)+len(track)-1)//len(track); bed=np.tile(track,(reps,1))[:len(mix)]
        gain=10**(float(music.get('volume_db',-24))/20)
        if music.get('duck',True) and len(mix):
            block=max(1,SR//10); count=(len(mix)+block-1)//block
            rms=np.array([np.sqrt(np.mean(mix[i*block:min((i+1)*block,len(mix))]**2)) for i in range(count)])
            gains=np.where(rms>.012,0.22,1.0).astype(np.float32)
            envelope=np.repeat(gains,block)[:len(mix)]
            bed*=envelope[:,None]
        fade_in=min(SR,len(bed)); fade_out=min(3*SR,len(bed))
        if fade_in: bed[:fade_in]*=np.linspace(0,1,fade_in,dtype=np.float32)[:,None]
        if fade_out: bed[-fade_out:]*=np.linspace(1,0,fade_out,dtype=np.float32)[:,None]
        mix+=bed*gain; info['music']={"asset_id":music['id'],"path":str(path.relative_to(Path.cwd())) if Path.cwd() in path.parents else path.name,"duck":bool(music.get('duck',True))}
    if cfg.get('sfx',True):
        gain=10**(float(cfg.get('sfx_volume_db',-18))/20); spf=SR//fps
        for frame,asset_id in sfx_events:
            path=resolve_asset_file(asset_id)
            if path is None: raise FileNotFoundError(f"SFX asset missing: {asset_id}")
            fx=_stereo_48k(path); start=max(0,int(frame)*spf); end=min(len(mix),start+len(fx))
            if end>start: mix[start:end]+=fx[:end-start]*gain; info['sfx_count']+=1
    peak=float(np.max(np.abs(mix))) if mix.size else 0
    if peak>.891: mix*=.891/peak
    return mix,info
