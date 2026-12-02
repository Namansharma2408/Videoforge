import json
import os
from functools import lru_cache
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4

from django.conf import settings

from videoforge.publishing import PublishingError

ROOTS = ("output", "upload_library")


def data_root():
    return settings.DATA_DIR.resolve()


def video_path(key):
    relative = Path(key)
    if relative.is_absolute() or not relative.parts or relative.parts[0] not in ROOTS:
        raise ValueError("Choose a video from the dashboard library.")
    if ".." in relative.parts or relative.as_posix() != key:
        raise ValueError("Invalid video path.")
    root = data_root()
    path = root / relative
    if (
        path.resolve() != path
        or path.suffix.lower() != ".mp4"
        or (relative.parts[0] == "output" and path.name.lower() == "instagram_story.mp4")
        or not path.is_file()
    ):
        raise ValueError("The MP4 is no longer available in the dashboard library.")
    return path


def library():
    root = data_root()
    videos = []
    for folder in ROOTS:
        for path in (root / folder).rglob("*.[mM][pP]4"):
            key = path.relative_to(root).as_posix()
            try:
                stat = video_path(key).stat()
            except (OSError, ValueError):
                continue
            videos.append((key, stat.st_mtime_ns))
    return [key for key, _ in sorted(videos, key=lambda item: (-item[1], item[0]))]


def add_video(upload):
    if not upload or not upload.size or Path(upload.name).suffix.lower() != ".mp4":
        raise ValueError("Choose a nonempty MP4 file.")
    root = data_root() / "upload_library"
    root.mkdir(parents=True, exist_ok=True)
    directory = root / uuid4().hex
    directory.mkdir()
    try:
        with NamedTemporaryFile(dir=root, delete=False) as temporary:
            try:
                for chunk in upload.chunks():
                    temporary.write(chunk)
                temporary.close()
                os.replace(temporary.name, directory / upload.name)
            finally:
                Path(temporary.name).unlink(missing_ok=True)
    except OSError:
        directory.rmdir()
        raise


def _object_file(path):
    if not path.is_file():
        return {}
    contents = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(contents, dict):
        raise ValueError(f"{path.name} must contain a JSON object.")
    return contents


@lru_cache(maxsize=4)
def _read_verified_links(path, stamp):
    return _object_file(path)


def verified_links():
    path = data_root() / "verified_video_links.json"
    try:
        return _read_verified_links(path, path.stat().st_mtime_ns)
    except (OSError, ValueError):
        return {}


def _verified_video(path):
    try:
        key = path.relative_to(data_root()).as_posix()
    except ValueError:
        key = ""
    verified = verified_links().get(key, {})
    return verified if isinstance(verified, dict) else {}


def published_id(path, platform):
    if isinstance(remote_id := _verified_video(path).get(platform), str) and remote_id:
        return remote_id

    field = "video_id" if platform == "youtube" else "media_id"
    try:
        report = _object_file(path.with_name(f"{path.stem}_upload_results.json"))
    except (OSError, ValueError):
        return ""
    result = report.get(platform)
    if isinstance(result, dict):
        remote_id = result.get(field)
        if isinstance(remote_id, (str, int)) and not isinstance(remote_id, bool):
            return str(remote_id)
    return ""


def published_ids(path, platform):
    aliases = _verified_video(path).get(f"{platform}_aliases", [])
    ids = {value for value in aliases if isinstance(value, str) and value} if isinstance(aliases, list) else set()
    if primary := published_id(path, platform):
        ids.add(primary)
    return ids


def metadata(path):
    try:
        return _object_file(path.with_name("youtube_metadata.json"))
    except (OSError, ValueError) as exc:
        raise PublishingError(f"Could not read youtube_metadata.json: {exc}") from exc
