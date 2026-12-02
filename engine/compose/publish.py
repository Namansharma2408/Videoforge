"""Shared outputs for every compose renderer: captions, chapters, YouTube/Instagram text, upload
index rows, caption chunking and the final audio/video mux.

Text templates come from the spec. Placeholders: {youtube} {instagram} (channel links),
{chapters}, plus whatever extras a renderer passes (e.g. {credits}, {intro}).
"""
from __future__ import annotations

import csv
import json
import os
import subprocess
from pathlib import Path

from engine.compose.schema import ComposeSpec

ROOT = Path(__file__).resolve().parents[2]
LINKS_FILE = ROOT / "data/output/uploading/channel_links.json"


def links() -> dict:
    return json.loads(LINKS_FILE.read_text(encoding="utf-8")) if LINKS_FILE.exists() else {}


def ts(t: float, sep: str = ",") -> str:
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}{sep}{ms % 1000:03d}"


def stamp(t: float, style: str = "m:ss") -> str:
    t = int(t)
    return f"{t // 60}:{t % 60:02d}" if style == "m:ss" else f"{t // 60:02d}:{t % 60:02d}"


def chunk_caption(text: str, start: float, end: float, max_words: int = 5) -> list[dict]:
    """Split a sentence into short burned-in caption chunks, timed by character share."""
    words, groups = text.split(), []
    while words:
        take = min(max_words, len(words))
        if len(words) - take in (1, 2) and take > 3:
            take = len(words) - 3 if len(words) > 6 else take
        groups.append(" ".join(words[:take]))
        words = words[take:]
    weights = [len(g) + 1 for g in groups]
    out, cur = [], start
    for g, w in zip(groups, weights):
        span = (end - start) * w / sum(weights)
        out.append({"text": g, "start": round(cur, 3), "end": round(cur + span, 3)})
        cur += span
    return out


def write_captions(spec: ComposeSpec, folder: Path, cues: list[tuple[float, float, str]]) -> None:
    base = folder / spec.output.captions_name
    base.with_suffix(".srt").write_text(
        "\n".join(f"{i}\n{ts(a)} --> {ts(b)}\n{t}\n" for i, (a, b, t) in enumerate(cues, 1)), encoding="utf-8")
    base.with_suffix(".vtt").write_text(
        "WEBVTT\n\n" + "\n".join(f"{ts(a, '.')} --> {ts(b, '.')}\n{t}\n" for a, b, t in cues), encoding="utf-8")


def write_chapters(spec: ComposeSpec, folder: Path, chapters: list[tuple[float, str]]) -> str:
    txt = "\n".join(f"{stamp(t, spec.output.chapters_style)} {n}" for t, n in chapters)
    (folder / "chapters.txt").write_text(txt + "\n", encoding="utf-8")
    return txt


def _fill(template: str, extras: dict) -> str:
    lk = links()
    return template.format_map({"youtube": lk.get("youtube", ""), "instagram": lk.get("instagram", ""), **extras})


def write_youtube(spec: ComposeSpec, folder: Path, extras: dict) -> None:
    yt = spec.youtube
    if yt is None:
        return
    desc = _fill(yt.description, extras).replace("<", "‹").replace(">", "›")
    if len(desc) > 5000:
        raise ValueError("YouTube description is over 5000 characters")
    meta = {"title": yt.title, "description": desc, "tags": yt.tags, "categoryId": yt.category_id,
            "defaultLanguage": "en", "madeForKids": False}
    (folder / "youtube_metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_instagram(spec: ComposeSpec, folder: Path, extras: dict) -> None:
    if spec.instagram is not None:
        (folder / "instagram_caption.txt").write_text(_fill(spec.instagram.caption, extras) + "\n", encoding="utf-8")


def write_texts(spec: ComposeSpec, folder: Path, cues, chapters, extras: dict | None = None) -> None:
    """Captions, chapters, YouTube metadata and Instagram caption in one call."""
    write_captions(spec, folder, cues)
    chap = write_chapters(spec, folder, chapters)
    extras = {"chapters": chap, **(extras or {})}
    write_youtube(spec, folder, extras)
    write_instagram(spec, folder, extras)


def append_index(spec: ComposeSpec, folder: Path, mp4: Path) -> None:
    pk = spec.output.pack
    if pk is None:
        return
    path = ROOT / pk.index
    rows = list(csv.reader(path.open(encoding="utf-8"))) if path.exists() else []
    if folder.name in {r[0] for r in rows if r}:
        return
    with path.open("a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([folder.name, str(mp4.relative_to(ROOT)), pk.category, pk.slug])


def use_nvenc(preview: bool = False) -> bool:
    return not preview and os.environ.get("VF_COMPOSE_VIDEO_ENCODER") == "h264_nvenc"


def nvenc_args(fps: int, *, packed_rgb: bool = False) -> list[str]:
    pixel_mode = ["-rgb_mode", "yuv420"] if packed_rgb else ["-pix_fmt", "yuv420p"]
    return ["-c:v", "h264_nvenc", "-gpu", "0", "-preset", "p5", "-tune", "hq",
            "-rc", "vbr", "-cq", "18", "-b:v", "0", *pixel_mode, "-profile:v", "high",
            "-r", str(fps), "-g", str(fps * 2)]


def mux(video_args: list[str], wav: Path, out: Path, fps: int, preview: bool, copy_video: bool = False) -> Path:
    """Encode/copy the picture, loudness-normalise the mix to -14 LUFS and write `out` atomically."""
    tmp = out.with_suffix(".part.mp4")
    vcodec = ["-c:v", "copy"] if copy_video else [
        "-c:v", "libx264", "-preset", "veryfast" if preview else "slow", "-crf", "23" if preview else "18",
        "-pix_fmt", "yuv420p", "-profile:v", "high", "-r", str(fps), "-g", str(fps * 2)]
    if not copy_video and use_nvenc(preview):
        vcodec = nvenc_args(fps)
    subprocess.run(["ffmpeg", "-v", "error", "-y", *video_args, "-i", str(wav), "-map", "0:v", "-map", "1:a", *vcodec,
                    "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", "-shortest", str(tmp)], check=True)
    tmp.replace(out)
    return out
