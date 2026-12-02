"""One durable, stop-on-failure FIFO per platform."""

import fcntl
import logging
import os
from pathlib import Path
from threading import Thread

from django.conf import settings
from django.db import close_old_connections, transaction
from django.utils import timezone

from videoforge.dashboard.library import data_root, metadata, published_id, video_path
from videoforge.models import UploadJob
from videoforge.publishing import (
    InstagramVerificationError,
    PublishingError,
    upload_instagram_reel,
    set_youtube_thumbnail,
    upload_youtube,
    verify_instagram_publication,
)

FULL_URL = "{full_video_url}"

Status = UploadJob.Status
Platform = UploadJob.Platform
logger = logging.getLogger(__name__)


def youtube_privacy():
    privacy = os.getenv("VF_YOUTUBE_PRIVACY", "public").strip().lower()
    if privacy not in {"private", "unlisted", "public"}:
        raise PublishingError("VF_YOUTUBE_PRIVACY must be private, unlisted, or public.")
    return privacy


@transaction.atomic
def enqueue(key, platform, retry_attempt=None):
    if retry_attempt is None:
        if published_id(video_path(key), platform):
            return
        UploadJob.objects.get_or_create(video=key, platform=platform)
    else:
        UploadJob.objects.filter(
            video=key, platform=platform, status=Status.FAILED, attempts=retry_attempt,
        ).update(status=Status.QUEUED, error="", updated_at=timezone.now())


@transaction.atomic
def cancel(key, platform, attempt):
    """Drop a failed job so the rest of its platform's queue can continue."""
    UploadJob.objects.filter(
        video=key, platform=platform, status=Status.FAILED, attempts=attempt,
    ).delete()


@transaction.atomic
def claim_head(platform):
    job = UploadJob.objects.filter(platform=platform).exclude(status=Status.UPLOADED).first()
    if job is None or job.status != Status.QUEUED:
        return None
    job.status = Status.UPLOADING
    job.attempts += 1
    job.save(update_fields=["status", "attempts", "updated_at"])
    return job


def full_lesson(path):
    """The full lesson a reel links to: <episode>_reel/ sits next to <episode>_full/."""
    folder = path.parent
    if not folder.name.endswith("_reel"):
        return None
    videos = sorted((folder.parent / (folder.name[: -len("_reel")] + "_full")).glob("*.mp4"))
    return videos[0] if len(videos) == 1 else None


def full_lesson_url(path):
    full = full_lesson(path)
    if full is None:
        return ""
    video_id = published_id(full, Platform.YOUTUBE)
    if not video_id:
        key = full.relative_to(data_root()).as_posix()
        job = UploadJob.objects.filter(
            video=key, platform=Platform.YOUTUBE, status=Status.UPLOADED,
        ).exclude(remote_id="").first()
        video_id = job.remote_id if job else ""
    return f"https://youtu.be/{video_id}" if video_id else ""


def fill_full_url(text, path):
    if FULL_URL not in text:
        return text
    if not (url := full_lesson_url(path)):
        raise PublishingError(
            f"{path.name} links to its full lesson, but the full lesson is not on YouTube yet. "
            "Upload the full lesson first, then retry."
        )
    return text.replace(FULL_URL, url)


def thumbnail(path):
    """The approved thumbnail next to the video: 16:9 for full videos, 9:16 for reels/Shorts."""
    for name in ("youtube_thumbnail_16x9.jpg", "youtube_thumbnail_16x9.png", "youtube_thumbnail_9x16.png"):
        candidate = path.with_name(name)
        if candidate.is_file() and candidate.stat().st_size < 2_000_000:
            return candidate
    return None


def publish(job):
    if job.platform == Platform.INSTAGRAM and job.remote_id:
        return verify_instagram_publication(job.remote_id)

    try:
        path = video_path(job.video)
    except ValueError as exc:
        raise PublishingError(str(exc)) from exc
    if prior_id := published_id(path, job.platform):
        return prior_id

    if job.platform == Platform.YOUTUBE:
        meta = metadata(path)
        video_id = upload_youtube(
            path,
            title=fill_full_url(str(meta.get("title") or path.stem), path),
            description=fill_full_url(str(meta.get("description") or ""), path),
            tags=meta.get("tags", []),
            privacy=meta.get("privacy") if meta.get("privacy") in {"public", "unlisted", "private"} else youtube_privacy(),
        )
        if image := thumbnail(path):
            try:
                set_youtube_thumbnail(video_id, image)
            except Exception:
                # The video is live; a missing thumbnail must not trigger a duplicate re-upload.
                logger.exception("Uploaded %s but could not set its thumbnail", video_id)
        return video_id

    caption_file = path.with_name("instagram_caption.txt")
    caption = (
        caption_file.read_text(encoding="utf-8").strip()
        if caption_file.is_file()
        else str(metadata(path).get("description") or "")
    )
    return upload_instagram_reel(
        video_path=path, caption=fill_full_url(caption, path), cover_path=instagram_cover(path),
    )


def instagram_cover(path):
    """The reel's cover image, same choice as upload_reel.sh: the approved 9:16 thumbnail, else *_cover_9x16.png."""
    approved = path.with_name("youtube_thumbnail_9x16.png")
    if approved.is_file():
        return approved
    covers = sorted(path.parent.glob("*_cover_9x16.png"))
    return covers[0] if len(covers) == 1 else None


def waiting_on_full_lesson(platform):
    """True while the queue head is a reel whose full lesson is still queued for YouTube."""
    head = UploadJob.objects.filter(platform=platform).exclude(status=Status.UPLOADED).first()
    if head is None or head.status != Status.QUEUED:
        return False
    path = data_root() / head.video
    full = full_lesson(path)
    if full is None or full_lesson_url(path):
        return False
    return UploadJob.objects.filter(
        video=full.relative_to(data_root()).as_posix(), platform=Platform.YOUTUBE,
        status__in=[Status.QUEUED, Status.UPLOADING],
    ).exists()


def process_next(platform):
    if waiting_on_full_lesson(platform):
        return False
    job = claim_head(platform)
    if job is None:
        return False

    try:
        job.remote_id = publish(job)
    except Exception as exc:
        job.status = Status.FAILED
        if isinstance(exc, InstagramVerificationError):
            job.remote_id = exc.media_id
        if isinstance(exc, (PublishingError, OSError, ValueError)):
            error = str(exc)
        else:
            error = f"{type(exc).__name__} while uploading {Path(job.video).name}."
        for name in (
            "INSTAGRAM_TOKEN", "INSTAGRAM_ACCESS_TOKEN", "INSTAGRAMACCESSTOKEN",
            "YOUTUBE_CLIENT_SECRET", "YOUTUBEAPISECRET",
        ):
            if secret := os.getenv(name):
                error = error.replace(secret, "[redacted]")
        job.error = error[:1000]
    else:
        job.status = Status.UPLOADED
        job.error = ""
    job.save(update_fields=["status", "remote_id", "error", "updated_at"])
    return True


def run_worker(platform, stop):
    # The lock is held across remote calls and released by the OS if the server exits.
    lockfile = settings.DATA_DIR / f".{platform}-upload.lock"
    try:
        with lockfile.open("a") as handle:
            while not stop.is_set():
                try:
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    stop.wait(1)
            if stop.is_set():
                return
            UploadJob.objects.filter(platform=platform, status=Status.UPLOADING).update(
                status=Status.FAILED,
                error="The server stopped during upload. Check the platform before retrying.",
                updated_at=timezone.now(),
            )
            while not stop.is_set():
                close_old_connections()
                if not process_next(platform):
                    stop.wait(1)
    except Exception:
        logger.exception("%s queue worker stopped", platform)
    finally:
        close_old_connections()


def start_workers(stop):
    for platform in Platform:
        Thread(target=run_worker, args=(platform, stop), name=f"upload-{platform}", daemon=True).start()
