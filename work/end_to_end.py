"""End-to-end VideoForge pipeline: render -> QA -> YouTube + Instagram upload.

Usage as a script:
    python work/end_to_end.py \\
        --spec path/to/spec.json \\
        --thumbnail path/to/thumbnail.png \\
        --yt-meta path/to/youtube.txt \\
        --ig-caption path/to/instagram.txt \\
        [--out data/output/uploading/myvideo] \\
        [--quality final] \\
        [--privacy private]

Usage as a library:
    from work.end_to_end import publish_one
    result = publish_one(
        spec_path="...", thumbnail_path="...",
        yt_meta_path="...", ig_caption_path="...",
    )
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def _run(cmd, label, cwd=ROOT):
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    out = (proc.stdout or "") + (proc.stderr or "")
    if proc.returncode != 0:
        print(f"    {label} FAILED (exit {proc.returncode})")
        for line in out.strip().splitlines()[-8:]:
            print("    " + line)
    return proc.returncode, out


def _read_sections(path: Path) -> dict[str, str]:
    """Read a text file with UPPERCASE section headings (TITLE/DESCRIPTION/CAPTION)."""
    sections = {}
    current = None
    lines = []
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s.isupper() and s and not s.startswith("#"):
            if current:
                sections[current] = "\n".join(lines).strip()
            current = s
            lines = []
        elif current is not None:
            lines.append(line)
    if current:
        sections[current] = "\n".join(lines).strip()
    return sections


def _read_youtube_metadata(path: Path, default_title: str, default_tags: list[str]):
    """Read YouTube metadata from either JSON or TITLE/DESCRIPTION sections."""
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"YouTube metadata must be a JSON object: {path}")
        title = data.get("title", default_title)
        description = data.get("description", "")
        tags = data.get("tags", default_tags)
        if not isinstance(title, str) or not title.strip():
            raise ValueError(f"YouTube metadata title must be a non-empty string: {path}")
        if not isinstance(description, str):
            raise ValueError(f"YouTube metadata description must be a string: {path}")
        if not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags):
            raise ValueError(f"YouTube metadata tags must be a list of strings: {path}")
        return title.strip(), description.strip(), tags

    sections = _read_sections(path)
    return (
        sections.get("TITLE", default_title),
        sections.get("DESCRIPTION", ""),
        default_tags,
    )


def _pad_thumbnail(source: Path, target: Path, width=1080, height=1920) -> Path:
    from PIL import Image
    from collections import Counter
    img = Image.open(source).convert("RGB")
    small = img.resize((180, 225))
    edge = Counter(small.getdata()).most_common(1)[0][0]
    canvas = Image.new("RGB", (width, height), edge)
    canvas.paste(img, (0, (height - img.height) // 2))
    canvas.save(target)
    return target


def publish_one(
    spec_path,
    thumbnail_path,
    yt_meta_path=None,
    ig_caption_path=None,
    out_dir=None,
    quality="final",
    privacy="private",
    tts_provider="auto",
    workers=4,
    upload=True,
    render_video=True,
):
    """Render and prepare a single video, optionally publishing it."""
    spec_path = Path(spec_path).resolve()
    thumbnail_path = Path(thumbnail_path).resolve()
    yt_meta_path = Path(yt_meta_path).resolve() if yt_meta_path else None
    ig_caption_path = Path(ig_caption_path).resolve() if ig_caption_path else None

    # ---- Validate inputs ----
    errors = []
    if not spec_path.is_file():
        errors.append(f"spec not found: {spec_path}")
    if not thumbnail_path.is_file():
        errors.append(f"thumbnail not found: {thumbnail_path}")
    if yt_meta_path and not yt_meta_path.is_file():
        errors.append(f"youtube meta not found: {yt_meta_path}")
    if ig_caption_path and not ig_caption_path.is_file():
        errors.append(f"instagram caption not found: {ig_caption_path}")
    if errors:
        raise ValueError("\n".join(errors))

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    title = spec.get("meta", {}).get("title", spec_path.stem)
    if out_dir is None:
        out_dir = ROOT / "data" / "output" / "uploading" / spec_path.stem
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    # ---- Read metadata files ----
    yt_title = title
    yt_description = ""
    yt_tags = spec.get("meta", {}).get("youtube_tags") or spec.get("meta", {}).get("tags", [])
    if yt_meta_path:
        yt_title, yt_description, yt_tags = _read_youtube_metadata(
            yt_meta_path, yt_title, yt_tags
        )
    if ig_caption_path:
        sections = _read_sections(ig_caption_path)
        ig_caption = sections.get("CAPTION", "")
        if not ig_caption:
            ig_caption = ig_caption_path.read_text(encoding="utf-8").strip()
    else:
        ig_caption = ""

    print(f"=== {title}")
    print(f"    spec: {spec_path}")
    print(f"    thumbnail: {thumbnail_path}")

    # ---- Render or reuse existing video ----
    if render_video:
        print("  [1/4] Rendering video...")
        cmd = [
            sys.executable, str(ROOT / "main.py"), "render", str(spec_path),
            "--quality", quality,
            "--tts-provider", tts_provider,
            "--workers", str(workers),
            "--out", str(out_dir),
        ]
        code, out = _run(cmd, "render")
        if code != 0:
            raise RuntimeError(f"Render failed for {title}")
    else:
        print("  [1/4] Reusing rendered video...")

    # Find the mp4
    mp4s = list(out_dir.glob("*.mp4"))
    if not mp4s:
        raise RuntimeError(f"No MP4 produced in {out_dir}")
    video = mp4s[0]

    # ---- QA check ----
    print("  [2/4] Checking QA...")
    report_path = out_dir / "report.json"
    if not report_path.is_file():
        raise RuntimeError("No report.json after render")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    failures = [
        k for k, v in report.get("qa", {}).items()
        if isinstance(v, dict) and v.get("passed") is not True and v.get("status") != "skipped"
    ]
    if failures:
        raise RuntimeError(f"QA failed: {failures}")
    if report.get("status") not in ("done", None):
        raise RuntimeError(f"Render status: {report.get('status')}")
    print(f"    duration: {report.get('duration_seconds', 0):.1f}s  QA: all passed")

    # ---- Prepare sidecars ----
    print("  [3/4] Preparing metadata sidecars...")
    cover = _pad_thumbnail(thumbnail_path, out_dir / f"{video.stem}_cover_9x16.png")
    (out_dir / "youtube_metadata.json").write_text(
        json.dumps({"title": yt_title, "description": yt_description, "tags": yt_tags}, indent=2) + "\n",
        encoding="utf-8",
    )
    (out_dir / "instagram_caption.txt").write_text(ig_caption + "\n", encoding="utf-8")

    if not upload:
        return {
            "video": str(video),
            "cover": str(cover),
            "report": str(report_path),
            "youtube": {},
            "instagram": {},
            "all_ok": True,
            "uploaded": False,
        }

    # ---- Upload ----
    print("  [4/4] Uploading to YouTube + Instagram...")
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass

    from videoforge.publishing import upload_youtube, upload_instagram_reel, set_youtube_thumbnail

    merged = {}
    results_file = out_dir / f"{video.stem}_upload_results.json"

    # YouTube
    try:
        yt_id = upload_youtube(video, title=yt_title, description=yt_description, tags=yt_tags, privacy=privacy)
        merged["youtube"] = {"video_id": yt_id, "url": f"https://youtu.be/{yt_id}"}
        print(f"    YouTube: https://youtu.be/{yt_id}")
        # thumbnail
        try:
            set_youtube_thumbnail(yt_id, thumbnail_path)
            merged["youtube"]["thumbnail"] = str(thumbnail_path)
        except Exception as e:
            print(f"    (thumbnail not applied: {e})")
    except Exception as e:
        print(f"    YouTube FAILED: {e}")
        merged["youtube"] = {"error": str(e)}

    # Instagram
    try:
        ig_id = upload_instagram_reel(video_path=video, caption=ig_caption)
        merged["instagram"] = {"media_id": ig_id}
        print(f"    Instagram: {ig_id}")
    except Exception as e:
        print(f"    Instagram FAILED: {e}")
        merged["instagram"] = {"error": str(e)}

    results_file.write_text(json.dumps(merged, indent=2) + "\n", encoding="utf-8")

    # ---- Verification ----
    print("  [verify] Checking results...")
    yt_ok = "video_id" in (merged.get("youtube") or {})
    ig_ok = "media_id" in (merged.get("instagram") or {})
    print(f"    YouTube: {'OK' if yt_ok else 'FAILED'}")
    print(f"    Instagram: {'OK' if ig_ok else 'FAILED'}")

    return {
        "video": str(video),
        "cover": str(cover),
        "report": str(report_path),
        "youtube": merged.get("youtube", {}),
        "instagram": merged.get("instagram", {}),
        "all_ok": yt_ok and ig_ok,
    }


def main():
    parser = argparse.ArgumentParser(description="End-to-end render + upload")
    parser.add_argument("--spec", required=True, help="Path to spec JSON")
    parser.add_argument("--thumbnail", required=True, help="Path to thumbnail PNG")
    parser.add_argument("--yt-meta", default=None, help="Path to YouTube metadata JSON or TITLE/DESCRIPTION text file")
    parser.add_argument("--ig-caption", default=None, help="Path to Instagram caption file (CAPTION section)")
    parser.add_argument("--out", default=None, help="Output directory")
    parser.add_argument("--quality", default="final", help="preview/draft/final/ultra")
    parser.add_argument("--privacy", default="private", help="YouTube privacy")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--render-only", action="store_true", help="Render and prepare sidecars without uploading")
    parser.add_argument("--publish-existing", action="store_true", help="Upload the existing rendered MP4 without rerendering")
    parser.add_argument("--reuse-rendered", action="store_true", help="Prepare covers and sidecars from an existing render without uploading")
    args = parser.parse_args()
    if sum((args.render_only, args.publish_existing, args.reuse_rendered)) > 1:
        parser.error("--render-only, --publish-existing, and --reuse-rendered are mutually exclusive")

    result = publish_one(
        spec_path=args.spec,
        thumbnail_path=args.thumbnail,
        yt_meta_path=args.yt_meta,
        ig_caption_path=args.ig_caption,
        out_dir=args.out,
        quality=args.quality,
        privacy=args.privacy,
        workers=args.workers,
        upload=not (args.render_only or args.reuse_rendered),
        render_video=not (args.publish_existing or args.reuse_rendered),
    )
    print("\n=== RESULT ===")
    print(json.dumps(result, indent=2))
    if not result["all_ok"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
