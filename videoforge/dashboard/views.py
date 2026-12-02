import json
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from django.core.paginator import Paginator
from django.db.models import Count, Max, Q
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from videoforge.dashboard.collections import playlist_groups, playlist_name
from videoforge.dashboard.editor import (
    PRIVACY, current_thumbnail, image_file, save_field, set_thumbnail, sheet_rows, thumbnail_options,
)
from videoforge.dashboard.library import add_video, data_root, library, published_id, published_ids, video_path
from videoforge.dashboard.media_stats import INTERVAL
from videoforge.dashboard.queue import Platform, Status, cancel, enqueue, youtube_privacy
from videoforge.models import MediaSync, PublishedVideo, UploadJob
from videoforge.publishing import PublishingError, youtube_live_details

PLATFORMS = [
    {
        "key": value,
        "name": label,
        "action": reverse_lazy("queue-upload-video", args=[value]),
        "cancel": reverse_lazy("cancel-upload-video", args=[value]),
    }
    for value, label in Platform.choices
]
DISPLAY_ZONE = ZoneInfo("Asia/Kolkata")


def _query(params, page=None, error=""):
    values = {}
    if search := params.get("q", "").strip()[:150]:
        values["q"] = search
    if params.get("platform") in Platform.values:
        values["platform"] = params["platform"]
    if playlist := params.get("playlist", "")[:150]:
        values["playlist"] = playlist
    page = params.get("page") if page is None else page
    if page:
        values["page"] = page
    if error:
        values["error"] = error
    return f"?{urlencode(values)}" if values else ""


def _back(request):
    return reverse("video-sheet") if request.POST.get("next") == "sheet" else reverse("upload-dashboard")


def _sync_state():
    records = {record.platform: record for record in MediaSync.objects.all()}
    now = timezone.now()
    summaries = {}
    for key, label in Platform.choices:
        record = records.get(key)
        verified = record.verified_at if record else None
        summaries[key] = {
            "label": label,
            "record": record,
            "verified": timezone.localtime(verified, DISPLAY_ZONE) if verified else None,
            "stale": bool(verified and (record.error or now - verified >= INTERVAL)),
        }
    version = "|".join(
        summary["record"].updated_at.isoformat() if summary["record"] else "pending"
        for summary in summaries.values()
    )
    return summaries, version


def _paging(params, page):
    return {
        "previous": _query(params, page.previous_page_number()) if page.has_previous() else "",
        "next": _query(params, page.next_page_number()) if page.has_next() else "",
    }


def _queue_summary():
    summaries = []
    for platform in PLATFORMS:
        jobs = UploadJob.objects.filter(platform=platform["key"]).exclude(status=Status.UPLOADED)
        counts = {
            row["status"]: row["total"]
            for row in jobs.values("status").annotate(total=Count("pk"))
        }
        head = list(jobs.order_by("pk")[:4])
        summaries.append({
            **platform,
            "jobs": head,
            "waiting": counts.get(Status.QUEUED, 0),
            "paused": bool(head and head[0].status == Status.FAILED),
            "remaining": sum(counts.values()) - len(head),
        })
    return summaries


@require_GET
@never_cache
def dashboard(request):
    updated = UploadJob.objects.aggregate(latest=Max("updated_at"))["latest"]
    summaries, sync_version = _sync_state()
    version = f"{updated.isoformat() if updated else 'empty'}|{sync_version}"
    if request.GET.get("since") == version:
        return HttpResponse(status=204)

    search = request.GET.get("q", "").strip()[:150]
    search_term = search.casefold()
    files = library()
    groups = playlist_groups(files)
    membership = {key: playlist for playlist, keys in groups.items() for key in keys}
    selection = request.GET.get("playlist", "")
    if selection not in groups:
        selection = ""
    visible = groups[selection] if selection else [key for key in files if key in membership]
    matches = [key for key in visible if search_term in key.casefold()]
    root = data_root()
    page = Paginator(matches, 15).get_page(request.GET.get("page"))
    jobs = {
        (job.video, job.platform): job
        for job in UploadJob.objects.filter(video__in=page.object_list)
    }
    videos = []
    for key in page.object_list:
        path = Path(key)
        actions = []
        for platform in PLATFORMS:
            job = jobs.get((key, platform["key"]))
            if job:
                state = job.status
                remote_id = job.remote_id
            else:
                remote_id = published_id(root / path, platform["key"])
                state = Status.UPLOADED if remote_id else ""
            actions.append({
                **platform,
                "state": state,
                "job": job,
                "remote_id": remote_id,
            })
        videos.append({
            "key": key,
            "title": path.stem,
            "collection": playlist_name(membership[key]),
            "actions": actions,
        })

    remote_ids = {action["remote_id"] for video in videos for action in video["actions"]
                  if action["state"] == Status.UPLOADED}
    verified_videos = {
        (item.platform, item.remote_id): item
        for item in PublishedVideo.objects.filter(remote_id__in=remote_ids)
    }
    for video in videos:
        for action in video["actions"]:
            verified = verified_videos.get((action["key"], action["remote_id"]))
            action["views"] = verified.views if verified else None
            action["permalink"] = verified.permalink if verified else ""
            action["stale"] = summaries[action["key"]]["stale"]

    try:
        privacy = youtube_privacy()
    except PublishingError:
        privacy = "visibility misconfigured"
    return render(request, "dashboard/index.html", {
        "version": version,
        "videos": videos,
        "queues": _queue_summary(),
        "search": search,
        "page": page,
        "playlist": selection,
        "playlist_title": playlist_name(selection) if selection else "Video library",
        "published_playlist_url": (
            reverse("published-videos") + _query({"playlist": selection}) if selection else ""
        ),
        "playlists": [
            ("", "All videos", len(membership), _query({"q": search}) or "?"),
            *((key, playlist_name(key), len(items), _query({"q": search, "playlist": key}))
              for key, items in groups.items()),
        ],
        "privacy": privacy,
        "error": request.GET.get("error", ""),
        "url": reverse("upload-dashboard"),
        "add_url": reverse("add-upload-video"),
        **_paging(request.GET, page),
    })


@require_GET
@never_cache
def published(request):
    summaries, version = _sync_state()
    if request.GET.get("since") == version:
        return HttpResponse(status=204)

    search = request.GET.get("q", "").strip()[:150]
    platform = request.GET.get("platform", "")
    groups = playlist_groups(library())
    playlist = request.GET.get("playlist", "")
    if playlist not in groups:
        playlist = ""
    videos = PublishedVideo.objects.order_by("-published_at", "platform", "remote_id")
    if playlist:
        keys = groups[playlist]
        root = data_root()
        ids = {key: set() for key in Platform.values}
        for key in keys:
            for source in ids:
                ids[source].update(published_ids(root / key, source))
        for source, remote_id in UploadJob.objects.filter(
            video__in=keys, status=Status.UPLOADED,
        ).values_list("platform", "remote_id"):
            ids[source].add(remote_id)
        videos = videos.filter(
            Q(platform=Platform.YOUTUBE, remote_id__in=ids[Platform.YOUTUBE])
            | Q(platform=Platform.INSTAGRAM, remote_id__in=ids[Platform.INSTAGRAM])
        )
    if platform in Platform.values:
        videos = videos.filter(platform=platform)
    if search:
        videos = videos.filter(title__icontains=search)
    page = Paginator(videos, 30).get_page(request.GET.get("page"))
    return render(request, "dashboard/published.html", {
        "summaries": summaries,
        "version": version,
        "page": page,
        "platform": platform,
        "playlist": playlist,
        "playlists": [(key, playlist_name(key)) for key in groups],
        "search": search,
        "display_zone": DISPLAY_ZONE,
        "filters": [
            (key, label, _query({"q": search, "platform": key, "playlist": playlist}) or "?")
            for key, label in [("", "All videos"), *Platform.choices]
        ],
        **_paging(request.GET, page),
    })


@require_POST
def add(request):
    try:
        add_video(request.FILES.get("video"))
    except (OSError, ValueError) as exc:
        detail = str(exc) if isinstance(exc, ValueError) else "Could not save the MP4."
        return redirect(reverse("upload-dashboard") + _query(request.POST, error=detail))
    return redirect("upload-dashboard")


@require_POST
def queue_video(request, platform):
    if platform not in Platform.values:
        raise Http404
    error = ""
    key = request.POST.get("video", "")
    try:
        attempt = request.POST.get("retry_attempt")
        enqueue(key, platform, retry_attempt=int(attempt) if attempt is not None else None)
    except (OSError, ValueError) as exc:
        error = str(exc) if isinstance(exc, ValueError) else "Could not access that MP4."
    return redirect(_back(request) + _query(request.POST, error=error))


@require_POST
def cancel_video(request, platform):
    if platform not in Platform.values:
        raise Http404
    error = ""
    try:
        cancel(request.POST.get("video", ""), platform, int(request.POST.get("attempt", "")))
    except ValueError:
        error = "Could not cancel that upload."
    return redirect(_back(request) + _query(request.POST, error=error))


SHEET_PAGE = 25


@require_GET
@never_cache
def sheet(request):
    search = request.GET.get("q", "").strip()[:150]
    files = library()
    groups = playlist_groups(files)
    membership = {key: playlist for playlist, keys in groups.items() for key in keys}
    selection = request.GET.get("playlist", "")
    if selection not in groups:
        selection = ""
    visible = groups[selection] if selection else [key for key in files if key in membership]
    status = request.GET.get("status", "")
    matches = [key for key in visible if search.casefold() in key.casefold()]
    try:
        default_privacy = youtube_privacy()
    except PublishingError:
        default_privacy = "private"
    if status in {"pending", "uploaded"}:
        root = data_root()
        uploaded = {job.video for job in UploadJob.objects.filter(
            video__in=matches, platform=Platform.YOUTUBE, status=Status.UPLOADED)}
        def done(key):
            return key in uploaded or bool(published_id(root / key, Platform.YOUTUBE))
        matches = [key for key in matches if done(key) == (status == "uploaded")]
    page = Paginator(matches, SHEET_PAGE).get_page(request.GET.get("page"))
    keys = list(page.object_list)

    rows = sheet_rows(keys, default_privacy, {})
    live_error = ""
    youtube_ids = [row["ids"]["youtube"] for row in rows if row["ids"]["youtube"]]
    if youtube_ids:
        try:
            details = youtube_live_details(youtube_ids)
            for row in rows:
                if live := details.get(row["ids"]["youtube"]):
                    row["live"] = True
                    row["fields"].update(title=live["title"], description=live["description"],
                                         tags=", ".join(live["tags"]), privacy=live["privacy"])
        except Exception as exc:
            live_error = f"Could not read live YouTube details, showing local files instead ({exc})."
    for row in rows:
        row["collection"] = playlist_name(membership.get(row["key"], ""))

    def link(**changes):
        values = {"q": search, "playlist": selection, "status": status, **changes}
        return "?" + urlencode({k: v for k, v in values.items() if v})

    return render(request, "dashboard/sheet.html", {
        "rows": rows,
        "page": page,
        "search": search,
        "playlist": selection,
        "status": status,
        "privacy_choices": PRIVACY,
        "default_privacy": default_privacy,
        "platforms": PLATFORMS,
        "playlists": [("", "All videos"), *((key, playlist_name(key)) for key in groups)],
        "status_filters": [("", "All"), ("pending", "Not on YouTube"), ("uploaded", "On YouTube")],
        "link": link,
        "previous": link(page=page.previous_page_number()) if page.has_previous() else "",
        "next": link(page=page.next_page_number()) if page.has_next() else "",
        "error": request.GET.get("error", "") or live_error,
        "notice": request.GET.get("notice", ""),
        "urls": {name: reverse(f"sheet-{name}") for name in ("save", "thumbnail", "image", "bulk")},
    })


def _json_error(message, status=400):
    return JsonResponse({"ok": False, "message": message}, status=status)


@require_POST
def sheet_save(request):
    try:
        payload = json.loads(request.body or b"{}")
        message = save_field(str(payload.get("video", "")), str(payload.get("field", "")),
                             payload.get("value", ""))
    except (ValueError, OSError) as exc:
        return _json_error(str(exc))
    except PublishingError as exc:
        return JsonResponse({"ok": True, "warning": True, "message": str(exc)})
    return JsonResponse({"ok": True, "message": message})


@require_POST
def sheet_thumbnail(request):
    key = request.POST.get("video", "")
    try:
        message = set_thumbnail(key, upload=request.FILES.get("image"), pick=request.POST.get("pick", ""))
        warning = False
    except (ValueError, OSError) as exc:
        return _json_error(str(exc))
    except PublishingError as exc:
        message, warning = str(exc), True
    path = video_path(key)
    thumb = current_thumbnail(path)
    return JsonResponse({
        "ok": True, "warning": warning, "message": message,
        "src": reverse("sheet-image") + "?" + urlencode(
            {"video": key, "name": thumb.name, "v": thumb.stat().st_mtime_ns}),
        "options": thumbnail_options(path),
    })


@require_GET
def sheet_image(request):
    try:
        image = image_file(request.GET.get("video", ""), request.GET.get("name", ""))
    except ValueError:
        raise Http404
    response = FileResponse(image.open("rb"))
    response["Cache-Control"] = "private, max-age=86400"
    return response


@require_POST
def sheet_bulk(request):
    keys = request.POST.getlist("video")
    action = request.POST.get("action", "")
    done, problems = 0, []
    for key in keys:
        try:
            if action in {"queue-youtube", "queue-instagram"}:
                enqueue(key, action.split("-", 1)[1])
            elif action.startswith("privacy-") and action[8:] in PRIVACY:
                save_field(key, "privacy", action[8:])
            else:
                raise ValueError("Choose a bulk action.")
            done += 1
        except (ValueError, OSError, PublishingError) as exc:
            problems.append(f"{Path(key).stem}: {exc}")
    values = {k: request.POST.get(k, "") for k in ("q", "playlist", "status", "page")}
    values["notice"] = f"{done} of {len(keys)} rows updated." if keys else "Select some rows first."
    if problems:
        values["error"] = " | ".join(problems)[:1500]
    return redirect(reverse("video-sheet") + "?" + urlencode({k: v for k, v in values.items() if v}))
