from __future__ import annotations
import json, shutil, subprocess
from pathlib import Path
from engine.timeline.compiler import compile_timeline

PALETTES={"bright_classroom":("#F7F8FC","#172033","#4263EB"),"dark_code":("#101522","#F3F5FA","#67E8F9"),"chalkboard":("#173B32","#F5F1E8","#F4D35E"),"paper_notes":("#FBF6E9","#252525","#D97706"),"neon_tech":("#090B1A","#F5F7FF","#A78BFA")}
def _escape(s: str) -> str: return s.replace("\\","\\\\").replace(":","\\:").replace("'","\\'").replace("%","\\%")
def render_video(spec_path: str|Path, out_dir: str|Path, quality: str="draft", no_voice: bool=True) -> Path:
    spec_path=Path(spec_path); spec=json.loads(spec_path.read_text(encoding="utf-8")); out_dir=Path(out_dir); out_dir.mkdir(parents=True,exist_ok=True)
    presets={"preview":("854x480",15,"veryfast",28),"draft":("1280x720",30,"medium",20),"final":(spec.get("output",{}).get("resolution","1920x1080"),spec.get("output",{}).get("fps",60),"slow",14),"ultra":("3840x2160",spec.get("output",{}).get("fps",60),"slow",15)}
    if quality not in presets: raise ValueError(f"unknown quality: {quality}")
    resolution,fps,preset,crf=presets[quality]; w,h=map(int,resolution.split("x")); timeline=compile_timeline(spec,fps,resolution)
    bg,fg,accent=PALETTES[spec.get("theme",{}).get("preset","bright_classroom")]
    segments=[]; subtitle_lines=[]; chapters=[]; elapsed=0
    for i,scene in enumerate(spec["scenes"]):
        frames=timeline["scenes"][i]["total_frames"]; seconds=frames/fps
        title=scene["content"].get("title") or scene["content"].get("term") or scene["content"].get("question") or scene["content"].get("headline") or scene["content"].get("rule") or scene["content"].get("word") or scene["template"].replace("_"," ").title()
        detail=scene["content"].get("meaning") or scene["content"].get("definition") or scene["content"].get("text") or scene["narration"]
        title=_escape(str(title)[:90]); detail=_escape(str(detail)[:240])
        vf=(f"drawtext=text='{title}':fontcolor={fg}:fontsize=h/16:x=(w-text_w)/2:y=h*0.28:box=1:boxcolor={bg}@0.2:boxborderw=18,"
            f"drawtext=text='{detail}':fontcolor={accent}:fontsize=h/ thirty:x=(w-text_w)/2:y=h*0.48:box=1:boxcolor={bg}@0.15:boxborderw=12")
        vf=vf.replace("h/ thirty","h/30")
        seg=out_dir/f"scene_{i:03d}.mp4"
        cmd=["ffmpeg","-hide_banner","-loglevel","error","-y","-f","lavfi","-i",f"color=c={bg}:s={w}x{h}:r={fps}:d={seconds:.4f}","-vf",vf,"-an","-c:v","libx264","-preset",preset,"-crf",str(crf),"-pix_fmt","yuv420p","-r",str(fps),str(seg)]
        subprocess.run(cmd,check=True); segments.append(seg)
        if scene.get("chapter"): chapters.append((elapsed,scene["chapter"]))
        for cap in timeline["scenes"][i]["captions"]:
            st=elapsed+cap["start_frame"]/fps; en=elapsed+cap["end_frame"]/fps
            subtitle_lines.append((st,en,cap["text"]))
        elapsed += seconds
    concat=out_dir/"concat.txt"; concat.write_text("".join(f"file '{p.resolve()}'\n" for p in segments),encoding="utf-8")
    slug=spec["meta"]["slug"]; mp4=out_dir/f"{slug}.mp4"
    subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y","-f","concat","-safe","0","-i",str(concat),"-f","lavfi","-i","anullsrc=channel_layout=stereo:sample_rate=48000","-shortest","-c:v","copy","-c:a","aac","-b:a","192k","-movflags","+faststart",str(mp4)],check=True)
    _write_subtitles(subtitle_lines,out_dir/f"{slug}.srt",out_dir/f"{slug}.vtt")
    thumb=out_dir/"thumbnail.png"; subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y","-i",str(mp4),"-frames:v","1","-vf", "scale=1280:720",str(thumb)],check=True)
    chapters_path=out_dir/"chapters.txt"; chapters_path.write_text("\n".join(f"{int(t//60):02d}:{int(t%60):02d} {name}" for t,name in chapters),encoding="utf-8")
    (out_dir/"timeline.json").write_text(json.dumps(timeline,indent=2),encoding="utf-8")
    (out_dir/"report.json").write_text(json.dumps({"status":"MVP_RENDERED","video":str(mp4),"frames":timeline["total_frames"],"fps":fps,"audio":"silent placeholder track; Kokoro synthesis is available via python main.py audio but not yet integrated into render orchestration","checks":{"video_exists":mp4.exists(),"subtitles_exist":(out_dir/f"{slug}.srt").exists()}},indent=2),encoding="utf-8")
    for p in segments: p.unlink(missing_ok=True)
    concat.unlink(missing_ok=True)
    return mp4

def _stamp(seconds: float) -> str:
    ms=round(seconds*1000); h,ms=divmod(ms,3600000); m,ms=divmod(ms,60000); s,ms=divmod(ms,1000); return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
def _write_subtitles(cues, srt: Path, vtt: Path):
    srt.write_text("\n\n".join(f"{i+1}\n{_stamp(a)} --> {_stamp(b)}\n{t}" for i,(a,b,t) in enumerate(cues)),encoding="utf-8")
    vtt.write_text("WEBVTT\n\n"+"\n\n".join(f"{_stamp(a).replace(',', '.')} --> {_stamp(b).replace(',', '.')}\n{t}" for a,b,t in cues),encoding="utf-8")
