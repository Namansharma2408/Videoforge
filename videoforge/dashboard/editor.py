"""Spreadsheet editor: read and write each video's package files, and push edits to YouTube.

Everything lives next to the MP4, so the dashboard and the upload scripts see the same data:
  youtube_metadata.json   title, description, tags, privacy
  instagram_caption.txt   Instagram caption
  youtube_thumbnail_16x9.jpg / youtube_thumbnail_9x16.png   thumbnail
The first edit of each file keeps the original beside it (.bak, or *.original.* for images).
"""

import json
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageOps

from videoforge.dashboard.library import data_root, published_id, video_path
from videoforge.models import UploadJob
from videoforge.publishing import (
    PublishingError,
    replace_youtube_thumbnail,
    update_youtube_video,
)

PRIVACY = ("public", "unlisted", "private")
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg"}
LANDSCAPE = ("youtube_thumbnail_16x9.jpg", (1280, 720))
PORTRAIT = ("youtube_thumbnail_9x16.png", (1080, 1920))
FIELDS = ("title", "description", "tags", "privacy", "caption")


def _read_json(path):
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def _backup(path, backup):
    if path.is_file() and not backup.exists():
        shutil.copy2(path, backup)


def _write_text(path, text):
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)


@lru_cache(maxsize=2048)
def _portrait(path_str, stamp):
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
             "-of", "csv=s=x:p=0", path_str], check=True, capture_output=True, text=True, timeout=20,
        ).stdout.strip()
        width, height = (int(v) for v in out.split("x", 1))
        return height > width
    except Exception:
        return False


def is_portrait(path):
    if path.with_name(PORTRAIT[0]).is_file():
        return True
    if path.with_name(LANDSCAPE[0]).is_file() or path.with_name("youtube_thumbnail_16x9.png").is_file():
        return False
    return _portrait(str(path), path.stat().st_mtime_ns)


def current_thumbnail(path):
    names = [PORTRAIT[0]] if is_portrait(path) else [LANDSCAPE[0], "youtube_thumbnail_16x9.png"]
    for name in names:
        if path.with_name(name).is_file():
            return path.with_name(name)
    return None


def thumbnail_options(path):
    return sorted(p.name for p in path.parent.iterdir()
                  if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES)


def remote_ids(key, path):
    ids = {}
    for platform in UploadJob.Platform.values:
        remote = published_id(path, platform)
        if not remote:
            job = UploadJob.objects.filter(video=key, platform=platform, status=UploadJob.Status.UPLOADED).first()
            remote = job.remote_id if job else ""
        ids[platform] = remote
    return ids


def local_fields(path, default_privacy):
    meta = _read_json(path.with_name("youtube_metadata.json"))
    caption_file = path.with_name("instagram_caption.txt")
    tags = meta.get("tags") or []
    return {
        "title": str(meta.get("title") or path.stem),
        "description": str(meta.get("description") or ""),
        "tags": ", ".join(str(t) for t in tags) if isinstance(tags, list) else str(tags),
        "privacy": meta.get("privacy") if meta.get("privacy") in PRIVACY else default_privacy,
        "caption": caption_file.read_text(encoding="utf-8").strip() if caption_file.is_file() else "",
    }


def _parse_tags(text):
    return [t.strip() for t in str(text).split(",") if t.strip()]


def validate(field, value):
    value = str(value).replace("\r\n", "\n")
    if field not in FIELDS:
        raise ValueError("Unknown column.")
    if field == "privacy" and value not in PRIVACY:
        raise ValueError("Visibility must be public, unlisted or private.")
    if field == "title":
        value = value.strip()
        if not value or len(value) > 100:
            raise ValueError(f"YouTube titles need 1-100 characters (this has {len(value)}).")
    if field in {"title", "description"} and any(c in value for c in "<>"):
        raise ValueError("YouTube does not allow < or > in titles and descriptions.")
    if field == "description" and len(value) > 5000:
        raise ValueError(f"YouTube descriptions max out at 5000 characters (this has {len(value)}).")
    if field == "tags" and len(",".join(_parse_tags(value))) > 500:
        raise ValueError("YouTube tags must total 500 characters or fewer.")
    if field == "caption" and len(value) > 2200:
        raise ValueError(f"Instagram captions max out at 2200 characters (this has {len(value)}).")
    return value


def save_field(key, field, value):
    """Save one cell. Returns a short message; raises ValueError/PublishingError on problems."""
    from videoforge.dashboard.queue import fill_full_url

    path = video_path(key)
    value = validate(field, value)
    ids = remote_ids(key, path)

    if field == "caption":
        if ids["instagram"]:
            raise ValueError("This reel is already on Instagram; Instagram does not allow editing captions by API.")
        caption_file = path.with_name("instagram_caption.txt")
        _backup(caption_file, caption_file.with_name("instagram_caption.txt.bak"))
        _write_text(caption_file, value.strip() + "\n")
        return "Saved"

    meta_file = path.with_name("youtube_metadata.json")
    meta = _read_json(meta_file)
    _backup(meta_file, meta_file.with_name("youtube_metadata.json.bak"))
    meta[field] = _parse_tags(value) if field == "tags" else value
    _write_text(meta_file, json.dumps(meta, indent=2, ensure_ascii=False) + "\n")

    if not ids["youtube"]:
        return "Saved"
    live = {
        "title": {"title": fill_full_url(value, path)},
        "description": {"description": fill_full_url(value, path)},
        "tags": {"tags": _parse_tags(value)},
        "privacy": {"privacy": value},
    }[field]
    update_youtube_video(ids["youtube"], **live)
    return "Saved · updated on YouTube"


def _fit(image, size):
    image = ImageOps.exif_transpose(image).convert("RGB")
    return ImageOps.fit(image, size, Image.LANCZOS, centering=(0.5, 0.5))


def set_thumbnail(key, *, upload=None, pick=""):
    """Replace the video's thumbnail with an uploaded image or another image in its folder."""
    path = video_path(key)
    name, size = PORTRAIT if is_portrait(path) else LANDSCAPE
    target = path.with_name(name)
    if upload is not None:
        if Path(upload.name).suffix.lower() not in IMAGE_SUFFIXES:
            raise ValueError("Choose a PNG or JPG image.")
        try:
            source_image = Image.open(upload)
            source_image.load()
        except Exception as exc:
            raise ValueError(f"That file is not a readable image: {exc}") from exc
    else:
        if pick not in thumbnail_options(path):
            raise ValueError("Pick an image from this video's folder.")
        with Image.open(path.with_name(pick)) as opened:
            source_image = opened.copy()

    image = _fit(source_image, size)
    if target.is_file():
        _backup(target, target.with_name(target.stem + ".original" + target.suffix))
    temporary = target.with_name(target.stem + ".tmp" + target.suffix)
    if target.suffix == ".jpg":
        image.save(temporary, "JPEG", quality=90, optimize=True)
    else:
        image.save(temporary, "PNG", optimize=True)
        if temporary.stat().st_size >= 2_000_000:
            image.resize((size[0] * 2 // 3, size[1] * 2 // 3), Image.LANCZOS).save(temporary, "PNG", optimize=True)
    temporary.replace(target)

    ids = remote_ids(key, path)
    if ids["youtube"]:
        replace_youtube_thumbnail(ids["youtube"], target)
        return "Thumbnail saved · updated on YouTube"
    return "Thumbnail saved"


def image_file(key, name):
    """An image inside a library video's folder, for previews."""
    path = video_path(key)
    if Path(name).name != name or Path(name).suffix.lower() not in IMAGE_SUFFIXES:
        raise ValueError("Not an image in this folder.")
    image = path.with_name(name)
    if not image.is_file() or image.resolve().parent != path.parent:
        raise ValueError("Image not found.")
    return image


def sheet_rows(keys, default_privacy, live_details):
    root = data_root()
    jobs = {(j.video, j.platform): j for j in UploadJob.objects.filter(video__in=keys)}
    rows = []
    for key in keys:
        path = root / key
        ids = remote_ids(key, path)
        fields = local_fields(path, default_privacy)
        live = live_details.get(ids["youtube"]) if ids["youtube"] else None
        if live:
            fields.update(title=live["title"], description=live["description"],
                          tags=", ".join(live["tags"]), privacy=live["privacy"])
        thumb = current_thumbnail(path)
        rows.append({
            "key": key,
            "name": path.stem,
            "fields": fields,
            "live": bool(live),
            "ids": ids,
            "jobs": {p: jobs.get((key, p)) for p in UploadJob.Platform.values},
            "portrait": is_portrait(path),
            "thumbnail": thumb.name if thumb else "",
            "thumbnail_stamp": thumb.stat().st_mtime_ns if thumb else 0,
            "options": thumbnail_options(path),
        })
    return rows
