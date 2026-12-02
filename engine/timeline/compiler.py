from __future__ import annotations
import hashlib, json, math, re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

@dataclass
class Action:
    id: str; beat_id: str | None; cue: str; target: str | None; animation: str
    start_frame: int; duration_frames: int; min_frames: int; args: dict; layer: int = 0; anchor_text: str = ""; shortened: bool = False
@dataclass
class SceneIR:
    scene_id: str; template: str; fps: int; width: int; height: int; lead_in_frames: int
    narration_frames: int; tail_frames: int; total_frames: int; content: dict; actions: list[dict]
    captions: list[dict]
@dataclass
class TimelineIR:
    fps: int; width: int; height: int; scenes: list[dict]; start_frames: list[int]
    overlap_frames: list[int]; total_frames: int; ir_sha256: str

ANIMATION_TIMING={
 "fade_in":(.5,.2,1.5),"slide_in_left":(.6,.3,1.5),"slide_in_right":(.6,.3,1.5),"slide_in_up":(.6,.3,1.5),"slide_in_down":(.6,.3,1.5),
 "pop":(.5,.25,1.0),"write":(.6,.6,4.0),"type_on":(.6,.4,4.0),"draw":(.8,.4,3.0),"grow_from_center":(.6,.3,1.5),
 "fade_out":(.4,.2,1.0),"slide_out_left":(.4,.2,1.0),"slide_out_right":(.4,.2,1.0),"shrink":(.4,.2,1.0),"unwrite":(.4,.2,1.0),
 "highlight":(.5,.25,1.5),"pulse":(.6,.3,1.2),"underline":(.6,.3,1.2),"circle":(.6,.3,1.2),"shake":(.5,.3,1.0),"glow":(.5,.25,1.0),"flash":(.5,.25,1.0),
 "morph":(.8,.4,2.5),"replace_text":(.8,.4,2.5),"transform_matching":(.8,.4,2.5),"swap":(.8,.4,2.5),"move_to":(.8,.4,2.5),
 "zoom_in":(1.0,.5,2.5),"zoom_out":(1.0,.5,2.5),"pan_to":(1.0,.5,2.5)
}

def frames_ceil(seconds: float, fps: int) -> int: return math.ceil(seconds * fps - 1e-9)
def frames_round(seconds: float, fps: int) -> int: return round(seconds * fps)
def _tokens(text: str): return [(m.group(0),m.start(),m.end()) for m in re.finditer(r"[\w]+(?:['’-][\w]+)*",text)]
def _word_times(text: str, duration: float):
    words=_tokens(text); total=sum(max(1,len(w[0])) for w in words) or 1; t=0.0
    for i,(word,_,_) in enumerate(words):
        span=duration*max(1,len(word))/total
        yield i,word,t,t+span; t+=span

def _anchor_time(anchor: dict|str, text: str, duration: float, prior: dict[str,float], beat_id: str):
    if anchor=="scene_start": return 0.0
    if anchor=="scene_end": return duration
    tokens=list(_word_times(text,duration)); words=[x[1].lower() for x in tokens]
    if "word" in anchor:
        target=str(anchor["word"]).lower(); hits=[x for x in tokens if x[1].lower()==target]
        occ=int(anchor.get("occurrence",1))-1
        return hits[occ][2] if 0<=occ<len(hits) else None
    if "phrase" in anchor:
        target=[x.lower() for x,_,_ in _tokens(str(anchor["phrase"]))]
        hits=[i for i in range(len(words)-len(target)+1) if words[i:i+len(target)]==target]
        occurrence=int(anchor.get("occurrence",1))-1
        return tokens[hits[occurrence]][2] if 0<=occurrence<len(hits) else None
    if "time" in anchor: return float(anchor["time"])
    if "scene_start" in anchor: return 0.0
    if "scene_end" in anchor: return duration
    if "after" in anchor:
        ref=str(anchor["after"])
        if ref not in prior: return None
        return prior[ref]+float(anchor.get("offset",0))
    return None

def compile_timeline(spec: dict, fps: int | None = None, resolution: str | None = None, audio_durations: list[float] | None = None) -> dict:
    output=spec.get("output",{}); fps=fps or output.get("fps",30); resolution=resolution or output.get("resolution","1280x720")
    width,height=map(int,resolution.split("x")); scene_irs=[]; starts=[]; overlaps=[]; cursor=0; errors=[]; warnings=[]
    # A long-form tutorial scene may run for minutes; the reel budget is 45s.
    max_scene_seconds=180 if spec.get("meta",{}).get("video_type")=="long_form_tutorial" else 45
    for si,scene in enumerate(spec["scenes"]):
        words=list(_word_times(scene["narration"],1.0)); duration=(audio_durations[si] if audio_durations and si<len(audio_durations) else max(1.0,len(words)/140*60))
        lead_f=frames_round(scene.get("lead_in",.4),fps); tail_f=frames_round(scene.get("tail",.6),fps); narration_f=frames_ceil(duration,fps); total=lead_f+narration_f+tail_f
        actions=[]; prior={}; target_end={}; action_anchors=[]
        for bi,beat in enumerate(scene.get("beats",[])):
            anchor=beat.get("at",{})
            anchor_s=_anchor_time(anchor,scene["narration"],duration,prior,beat["id"])
            if anchor_s is None:
                errors.append({"code":"E204","path":f"scenes[{si}].beats[{bi}].at","message":"anchor could not be resolved in narration"}); anchor_s=0.0
            if anchor_s>duration:
                errors.append({"code":"E802","path":f"scenes[{si}].beats[{bi}].at","message":"beat anchor occurs after scene narration ends"})
            if isinstance(anchor,dict) and anchor_s>=max(0,duration-.5):
                warnings.append({"code":"W803","path":f"scenes[{si}].beats[{bi}].at","message":"anchor is in the final half-second of narration"})
            default_duration,min_duration,max_duration=ANIMATION_TIMING.get(beat.get("animation") or "fade_in",(.5,.2,1.5))
            animation=beat.get("animation") or "fade_in"
            if animation in {"write","type_on"} and beat.get("duration") is None:
                default_duration=max(min_duration,min(max_duration,len(str(beat.get("args",{}).get("target","")))*.04))
            lead=float(beat.get("lead",.15)); start_frame=max(0,lead_f+frames_round(anchor_s-lead,fps))
            duration_s=float(beat.get("duration",default_duration)); duration_frames=max(1,frames_ceil(duration_s,fps))
            min_frames=max(1,frames_ceil(min_duration,fps)); max_frames=max(min_frames,frames_ceil(max_duration,fps))
            duration_frames=min(max_frames,max(min_frames,duration_frames))
            args=dict(beat.get("args",{})); target=args.get("target")
            if target and target in target_end:
                previous=actions[target_end[target]]
                previous_end=previous["start_frame"]+previous["duration_frames"]
                if start_frame<previous_end:
                    shortened=start_frame-previous["start_frame"]
                    if shortened<previous["min_frames"]:
                        errors.append({"code":"E801","path":f"scenes[{si}].beats[{bi}]","message":f"actions {previous['beat_id']} and {beat['id']} overlap on target {target}"})
                    else:
                        previous["duration_frames"]=shortened; previous["shortened"]=True
                        prior[previous["beat_id"]]=(previous["start_frame"]+shortened-lead_f)/fps
            anchor_text=anchor if isinstance(anchor,str) else next(iter(anchor),"") + ":" + str(next(iter(anchor.values()),""))
            action=asdict(Action(f"a_{scene['id']}_{bi}",beat["id"],beat["cue"],target,animation,start_frame,duration_frames,min_frames,args,anchor_text=anchor_text))
            if start_frame+duration_frames>total-tail_f//2:
                errors.append({"code":"E802","path":f"scenes[{si}].beats[{bi}]","message":"action extends beyond the scene's safe end"})
            actions.append(action); prior[beat["id"]]=(start_frame+duration_frames-lead_f)/fps
            if target: target_end[target]=len(actions)-1
            action_anchors.append(anchor_s)
        distinct_starts=sorted(set(a["start_frame"] for a in actions))
        for left,right in zip(distinct_starts,distinct_starts[1:]):
            gap=(right-left)/fps
            if gap<.6: errors.append({"code":"E502","path":f"scenes[{si}].beats","message":f"visual events are only {gap:.2f}s apart; minimum is 0.6s"})
            if gap>4.0: errors.append({"code":"E503","path":f"scenes[{si}].beats","message":f"visual event gap is {gap:.2f}s; maximum is 4.0s"})
        if duration>max_scene_seconds: errors.append({"code":"E504","path":f"scenes[{si}].narration","message":f"scene audio duration exceeds {max_scene_seconds} seconds"})
        captions=[]
        for idx,word,start_s,end_s in _word_times(scene["narration"],duration):
            captions.append({"start_frame":lead_f+frames_round(start_s,fps),"end_frame":lead_f+max(1,frames_ceil(end_s,fps)),"text":word})
        from engine.timeline.tracer import expand_content
        expanded_content=expand_content(scene["template"],scene["content"])
        scene_ir=asdict(SceneIR(scene["id"],scene["template"],fps,width,height,lead_f,narration_f,tail_f,total,expanded_content,actions,captions))
        scene_irs.append(scene_ir); starts.append(cursor)
        transition=scene.get("transition_out",{}); overlap=0
        if si<len(spec["scenes"])-1 and transition.get("type","cut")!="cut":
            next_lead=frames_round(spec["scenes"][si+1].get("lead_in",.4),fps)
            overlap=min(frames_round(float(transition.get("duration",.4)),fps),tail_f,next_lead)
        overlaps.append(overlap); cursor+=total-overlap
    if spec.get("meta",{}).get("target_minutes"):
        target=float(spec["meta"]["target_minutes"])*60; actual=cursor/fps
        if abs(actual-target)>target*.1: warnings.append({"code":"W505","path":"meta.target_minutes","message":f"estimated length {actual:.1f}s is outside target ±10%"})
    payload={"fps":fps,"width":width,"height":height,"scenes":scene_irs,"start_frames":starts,"overlap_frames":overlaps,"total_frames":cursor,"errors":errors,"warnings":warnings}
    payload["ir_sha256"]=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(",",":" )).encode()).hexdigest()
    return payload

def write_timeline(spec: dict, out: str|Path, fps: int|None=None, resolution: str|None=None):
    result=compile_timeline(spec,fps,resolution); Path(out).write_text(json.dumps(result,indent=2),encoding="utf-8"); return result
