"""Refresh published videos and view counts directly from the connected accounts."""

import fcntl
import logging
import os
from datetime import timedelta
from itertools import batched
from threading import Thread
from urllib.parse import quote, urlsplit

import requests
from django.conf import settings
from django.db import close_old_connections, transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from videoforge.models import MediaSync, PublishedVideo, UploadJob
from videoforge.publishing import (
    PublishingError,
    _instagram_access_token,
    _required_env,
    _youtube_credentials,
)

Platform = UploadJob.Platform
INTERVAL = timedelta(days=1)
CHECK_INTERVAL = 60
logger = logging.getLogger(__name__)


def _get(session, url, params):
    try:
        response = session.get(url, params=params, timeout=25)
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise PublishingError("The platform API did not return a readable response.") from exc
    if not isinstance(payload, dict):
        raise PublishingError("The platform API returned an unexpected response.")
    if not response.ok or "error" in payload:
        error = payload.get("error", {})
        code = error.get("code", response.status_code) if isinstance(error, dict) else response.status_code
        if code in (190, 401):
            raise PublishingError("The platform rejected the saved credentials. Check account authorization.")
        if code in (10, 100, 200, 403):
            raise PublishingError(f"The platform denied the stats request (API code {code}). Check account access and permissions.")
        raise PublishingError(f"The platform stats request failed (HTTP {response.status_code}).")
    return payload


def _count(value):
    if isinstance(value, str) and value.isascii() and value.isdecimal():
        value = int(value)
    if type(value) is int and 0 <= value < 2**63:
        return value
    return None


def fetch_youtube(*, authorize=False):
    from google.auth.transport.requests import AuthorizedSession

    base = "https://www.googleapis.com/youtube/v3"
    videos = []
    with AuthorizedSession(_youtube_credentials(interactive=authorize)) as session:
        channels = _get(session, f"{base}/channels", {
            "mine": "true", "part": "contentDetails",
            "fields": "items(contentDetails(relatedPlaylists(uploads)))",
        })["items"]
        if not channels:
            raise PublishingError("YouTube could not find a channel for the connected account.")
        ids = {}
        for channel in channels:
            params = {
                "playlistId": channel["contentDetails"]["relatedPlaylists"]["uploads"],
                "part": "contentDetails", "maxResults": 50,
                "fields": "nextPageToken,items(contentDetails(videoId))",
            }
            while True:
                page = _get(session, f"{base}/playlistItems", params)
                for item in page["items"]:
                    ids[item["contentDetails"]["videoId"]] = None
                if not (token := page.get("nextPageToken")):
                    break
                params["pageToken"] = token

        for batch in batched(ids, 50):
            result = _get(session, f"{base}/videos", {
                "id": ",".join(batch), "part": "snippet,statistics",
                "fields": "items(id,snippet(title,publishedAt),statistics(viewCount,likeCount,commentCount))",
            })
            for item in result["items"]:
                snippet = item["snippet"]
                stats = item.get("statistics", {})
                videos.append(_with_metrics(PublishedVideo(
                    platform=Platform.YOUTUBE, remote_id=item["id"],
                    title=snippet["title"],
                    published_at=parse_datetime(snippet["publishedAt"]),
                    permalink=f"https://youtu.be/{quote(item['id'], safe='')}",
                    views=_count(stats.get("viewCount")),
                ), likes=_count(stats.get("likeCount")), comments=_count(stats.get("commentCount"))))
    return videos


def _instagram_views(item):
    for metric in item.get("insights", {}).get("data", []):
        if metric.get("name") != "views":
            continue
        for entry in metric.get("values", []):
            if (count := _count(entry.get("value"))) is not None:
                return count
        return _count(metric.get("total_value", {}).get("value"))
    return None


def _instagram_permalink(url):
    parsed = urlsplit(url)
    if parsed.scheme == "https" and parsed.netloc in {"instagram.com", "www.instagram.com"}:
        return url
    return ""


def fetch_instagram():
    account = os.getenv("ACCOUNT_ID") or os.getenv("INSTAGRAM_USER_ID") or _required_env("INSTAGRAMUSERID")
    if not account.isascii() or not account.isdecimal():
        raise PublishingError("Set the numeric Instagram Professional account ID.")
    version = os.getenv("INSTAGRAM_GRAPH_API_VERSION", "v23.0")
    url = f"https://graph.facebook.com/{quote(version, safe='')}/{account}/media"
    params = {
        "fields": "id,caption,media_type,media_product_type,permalink,timestamp,"
                  "like_count,comments_count,children{media_type},insights.metric(views)",
        "limit": 25,
    }
    videos = {}
    with requests.Session() as session:
        session.headers["Authorization"] = f"Bearer {_instagram_access_token()}"
        while True:
            page = _get(session, url, params)
            for item in page["data"]:
                kind = item["media_type"]
                children = item.get("children", {}).get("data", [])
                if kind != "VIDEO" and not (
                    kind == "CAROUSEL_ALBUM" and any(child["media_type"] == "VIDEO" for child in children)
                ):
                    continue
                caption = item.get("caption", "").strip().splitlines()
                if caption:
                    title = caption[0][:200]
                else:
                    title = "Instagram Reel" if item.get("media_product_type") == "REELS" else "Instagram video"
                videos[item["id"]] = _with_metrics(PublishedVideo(
                    platform=Platform.INSTAGRAM, remote_id=item["id"], title=title,
                    published_at=parse_datetime(item["timestamp"]),
                    permalink=_instagram_permalink(item.get("permalink", "")),
                    views=_instagram_views(item),
                ), likes=_count(item.get("like_count")), comments=_count(item.get("comments_count")))
            paging = page.get("paging", {})
            if not paging.get("next"):
                break
            params["after"] = paging["cursors"]["after"]
    return list(videos.values())


def _with_metrics(video, **extra):
    """Attach likes / comments for the analytics snapshot (the dashboard table only keeps views)."""
    video.metrics = {"views": video.views, **{k: v for k, v in extra.items() if v is not None}}
    return video


def _snapshot(platform, videos):
    from videoforge.analytics.catalog import append_snapshot
    try:
        append_snapshot(platform, {v.remote_id: getattr(v, "metrics", {"views": v.views}) for v in videos},
                        path=settings.DATA_DIR / "analytics" / "snapshots.jsonl")
    except OSError as exc:
        logger.warning("could not write the %s analytics snapshot (%s)", platform, exc)


def _due(sync):
    return sync.running or not sync.attempted_at or timezone.now() - sync.attempted_at >= INTERVAL


def sync_platform(platform, *, force=False, authorize=False):
    lockfile = settings.DATA_DIR / f".{platform}-stats.lock"
    with lockfile.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return None
        sync, _ = MediaSync.objects.get_or_create(platform=platform)
        if not force and not _due(sync):
            return None
        sync.attempted_at = timezone.now()
        sync.running = True
        sync.save(update_fields=["attempted_at", "running", "updated_at"])
        try:
            videos = fetch_youtube(authorize=authorize) if platform == Platform.YOUTUBE else fetch_instagram()
            with transaction.atomic():
                PublishedVideo.objects.filter(platform=platform).delete()
                PublishedVideo.objects.bulk_create(videos)
                sync.verified_at = timezone.now()
                sync.running = False
                sync.error = ""
                sync.save(update_fields=["verified_at", "running", "error", "updated_at"])
            _snapshot(platform, videos)
        except Exception as exc:
            sync.error = str(exc) if isinstance(exc, PublishingError) else (
                f"The platform stats could not be verified ({type(exc).__name__})."
            )
            sync.running = False
            sync.save(update_fields=["running", "error", "updated_at"])
        return sync


def run_worker(platform, stop):
    while not stop.is_set():
        try:
            sync_platform(platform)
        except Exception as exc:
            logger.warning("%s stats worker could not finish (%s)", platform, type(exc).__name__)
        finally:
            close_old_connections()
        stop.wait(CHECK_INTERVAL)


def start_stats_workers(stop):
    for platform in Platform:
        Thread(target=run_worker, args=(platform, stop), name=f"stats-{platform}", daemon=True).start()
