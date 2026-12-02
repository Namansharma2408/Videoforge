from __future__ import annotations
import difflib, re

def normalize_word(word: str) -> str: return re.sub(r"[^a-z0-9]", "", word.lower())
def align_script(script_words: list[str], asr_words: list[dict], duration: float) -> dict:
    left=[normalize_word(x) for x in script_words]; right=[normalize_word(x.get("word", "")) for x in asr_words]
    matcher=difflib.SequenceMatcher(a=left,b=right,autojunk=False); mapped={}
    for a,b,n in matcher.get_matching_blocks():
        for j in range(n):
            item=asr_words[b+j]; mapped[a+j]=(max(0.0,float(item.get("start",0))),max(0.0,float(item.get("end",item.get("start",0)))))
    score=len(mapped)/max(1,len(script_words)); result=[]; i=0; previous_end=0.0
    while i<len(script_words):
        if i in mapped:
            start,end=mapped[i]; start=max(previous_end,start); end=max(start,end)
            result.append({"i":i,"text":script_words[i],"norm":left[i],"start_s":round(start,3),"end_s":round(end,3),"source":"asr"})
            previous_end=end; i+=1; continue
        run_start=i
        while i<len(script_words) and i not in mapped: i+=1
        run_end=i
        right_start=mapped[i][0] if i<len(script_words) else duration
        gap=max(0.0,right_start-previous_end)
        weights=[max(1,len(script_words[j])) for j in range(run_start,run_end)]; total=sum(weights) or 1
        cursor=previous_end
        for j,weight in zip(range(run_start,run_end),weights):
            span=gap*weight/total; end=cursor+span
            result.append({"i":j,"text":script_words[j],"norm":left[j],"start_s":round(cursor,3),"end_s":round(end,3),"source":"interp"})
            cursor=end
        previous_end=cursor
    # Clamp monotonic boundaries and keep every timestamp inside the clip.
    for j,item in enumerate(result):
        item["start_s"]=round(min(duration,max(0.0,item["start_s"])),3)
        item["end_s"]=round(min(duration,max(item["start_s"],item["end_s"])),3)
        if j and item["start_s"]<result[j-1]["start_s"]: item["start_s"]=result[j-1]["start_s"]
    return {"words":result,"score":score,"duration_samples":round(duration*48000),"sample_rate":48000}


def align_wav(script: str, wav_path: str, model_path: str = "data/models/whisper") -> dict | None:
    """Run local faster-whisper word timestamps, then align them to the supplied script.

    Returns None when the optional local model/runtime is not installed.
    """
    from pathlib import Path
    import soundfile as sf
    model_dir=Path(model_path)
    if not model_dir.exists() or not (model_dir/"model.bin").exists(): return None
    try:
        from faster_whisper import WhisperModel
    except ImportError: return None
    global _WHISPER_MODEL
    try:
        model=_WHISPER_MODEL
    except NameError:
        model=None
    if model is None:
        model=WhisperModel(str(model_dir),device="cpu",compute_type="int8")
        _WHISPER_MODEL=model
    segments,_=model.transcribe(str(wav_path),language="en",beam_size=1,temperature=0,
                                word_timestamps=True,condition_on_previous_text=False,vad_filter=False)
    asr=[]
    for segment in segments:
        for word in (segment.words or []):
            asr.append({"word":word.word.strip(),"start":float(word.start),"end":float(word.end)})
    samples,rate=sf.read(wav_path)
    duration=len(samples)/rate
    words=script.split()
    result=align_script(words,asr,duration)
    result["backend"]="faster-whisper"
    result["unmatched"]=[w["text"] for w in result["words"] if w["source"]=="interp"]
    return result
