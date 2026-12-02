from pathlib import Path

def stamp(seconds: float, sep=',') -> str:
    ms=max(0,round(seconds*1000)); h,ms=divmod(ms,3600000); m,ms=divmod(ms,60000); s,ms=divmod(ms,1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"

def write_subtitles(cues, srt: Path, vtt: Path):
    srt.write_text("\n\n".join(f"{i+1}\n{stamp(a)} --> {stamp(b)}\n{t}" for i,(a,b,t) in enumerate(cues)),encoding="utf-8")
    vtt.write_text("WEBVTT\n\n"+"\n\n".join(f"{stamp(a,'.')} --> {stamp(b,'.')}\n{t}" for a,b,t in cues),encoding="utf-8")


def split_caption_lines(text: str, max_chars: int=42, max_lines: int=2) -> str:
    """Balance a caption over up to ``max_lines`` lines of ``max_chars``.

    The break is placed at the word boundary that keeps the longest line as
    short as possible, so the caption speed check never sees a needlessly
    long line.
    """
    text=" ".join(str(text).split())
    if len(text)<=max_chars or max_lines<2: return text
    best=None
    for index,char in enumerate(text):
        if char!=" ": continue
        left=text[:index]; right=text[index+1:]
        if len(left)>max_chars or len(right)>max_chars: continue
        score=max(len(left),len(right))
        if best is None or score<best[0]: best=(score,index)
    if best is None:
        # A single word does not fit the width; keep the text on one line.
        return text
    index=best[1]
    return text[:index]+"\\N"+text[index+1:]


def _cue_text(words: list[dict]) -> str:
    return " ".join(str(word.get("text","")).strip() for word in words).strip()


def _split_by_width(words: list[dict], max_total: int) -> list[list[dict]]:
    """Split a word run into pieces that fit the caption width."""
    chunks=[]; current=[]; length=0
    for word in words:
        token=str(word.get("text","")).strip()
        addition=len(token)+(1 if current else 0)
        if current and length+addition>max_total:
            chunks.append(current); current=[]; length=0
            addition=len(token)
        current.append(word); length+=addition
    if current: chunks.append(current)
    return chunks


def group_word_cues(words: list[dict], lead_in: float, scene_end: float, max_chars: int=42, max_cps: float=17.0, max_lines: int=2, max_seconds: float=3.5):
    """Group script-aligned words into readable caption cues.

    Captions follow the spoken sentences. A sentence that runs longer than
    ``max_seconds`` is split into evenly sized parts so the caption keeps
    changing while it is read, and a cue may use the two lines the caption
    quality gate allows. A cue that still reads too fast is merged with the
    next one so it gains time.
    """
    max_total=max_chars*max_lines

    # 1. Group the words into spoken sentences.
    sentences=[]; current=[]
    for word in words:
        current.append(word)
        token=str(word.get("text","")).rstrip('"\'"")]}'+"'")
        if token.endswith((".","?","!")):
            sentences.append(current); current=[]
    if current: sentences.append(current)

    # 2. Split long sentences into evenly sized parts.
    groups=[]; parts=[]
    for sentence in sentences:
        start=lead_in+float(sentence[0].get("start_s",0))
        end=lead_in+float(sentence[-1].get("end_s",0))
        duration=max(0.0,end-start)
        count=1
        if duration>max_seconds:
            count=int((duration+max_seconds-1)//max_seconds)
        if count<=1:
            parts.append(sentence); continue
        boundaries=[start+duration*index/count for index in range(1,count)]
        chunks=[[] for _ in range(count)]
        slot=0
        for word in sentence:
            word_end=lead_in+float(word.get("end_s",0))
            while slot<len(boundaries) and word_end>boundaries[slot]:
                slot+=1
            chunks[slot].append(word)
        for chunk in chunks:
            if chunk: parts.append(chunk)

    # 3. Respect the caption width, then build the cue list.
    for part in parts:
        for chunk in _split_by_width(part, max_total):
            groups.append({
                "start":lead_in+float(chunk[0].get("start_s",0)),
                "end":lead_in+float(chunk[-1].get("end_s",0)),
                "text":_cue_text(chunk),
            })

    # 4. Repair pass: a cue that reads too fast is merged with the next cue so
    # it gains time, and the combined text is re-balanced over two lines.
    index=0
    while index < len(groups):
        cue=groups[index]
        span=max(.001, cue["end"]-cue["start"])
        if len(cue["text"])/span > max_cps and index+1 < len(groups):
            following=groups[index+1]
            merged=(cue["text"]+" "+following["text"]).strip()
            if len(merged)<=max_total:
                groups[index]={"start":cue["start"],"end":following["end"],"text":merged}
                groups.pop(index+1)
                continue
        index+=1

    # The last cue has no following cue to grow into, so fold it back.
    if len(groups)>1:
        cue=groups[-1]; previous=groups[-2]
        span=max(.001, cue["end"]-cue["start"])
        if len(cue["text"])/span > max_cps:
            merged=(previous["text"]+" "+cue["text"]).strip()
            if len(merged)<=max_total:
                groups[-2]={"start":previous["start"],"end":cue["end"],"text":merged}
                groups.pop()

    for index,cue in enumerate(groups):
        next_start=groups[index+1]["start"] if index+1<len(groups) else scene_end
        desired=cue["start"]+len(cue["text"])/max_cps
        cue["end"]=min(max(cue["end"],desired),max(cue["start"]+.05,next_start-.02),scene_end)

    return [(x["start"],x["end"],split_caption_lines(x["text"],max_chars,max_lines)) for x in groups]
