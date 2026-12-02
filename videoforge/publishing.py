"""Publishing helpers for YouTube and Instagram Reels."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


class PublishingError(RuntimeError):
    """Raised when publishing configuration or a remote API request fails.

    ``retriable`` marks failures that may succeed on a fresh attempt (network trouble,
    Meta 5xx, transient ingest errors). Everything else fails fast.
    """

    def __init__(self, message: str, *, retriable: bool = False) -> None:
        super().__init__(message)
        self.retriable = retriable


class InstagramVerificationError(PublishingError):
    def __init__(self, media_id: str, detail: str) -> None:
        self.media_id = media_id
        super().__init__(f"Instagram returned media ID {media_id}, but verification failed: {detail}")


def _instagram_access_token() -> str:
    return (
        os.getenv("INSTAGRAM_TOKEN")
        or os.getenv("INSTAGRAM_ACCESS_TOKEN")
        or _required_env("INSTAGRAMACCESSTOKEN")
    )


def _required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise PublishingError(f"Missing required environment variable: {name}")
    return value


def _youtube_credentials(
    client_secrets: Path | None = None, token_file: Path | None = None, *, interactive: bool = True,
):
    """Build authorised YouTube Data API credentials."""
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError as exc:
        raise PublishingError(
            "YouTube support is optional. Install with `pip install -e '.[publishing]'`."
        ) from exc

    secrets = client_secrets or Path(os.getenv("YOUTUBE_CLIENT_SECRETS", "client_secrets.json"))
    if not secrets.is_file() and client_secrets is None and not os.getenv("YOUTUBE_CLIENT_SECRETS"):
        discovered = sorted(Path.cwd().glob("client_secret_*.json"))
        if len(discovered) == 1:
            secrets = discovered[0]
    token = token_file or Path(os.getenv("YOUTUBE_TOKEN_FILE", "data/youtube_token.json"))
    # videos.list(processingDetails) is required to know when Shorts are ready
    # for thumbnails.set. YouTube may silently ignore an early Shorts request.
    scopes = [
        "https://www.googleapis.com/auth/youtube.upload",
        "https://www.googleapis.com/auth/youtube.readonly",
    ]
    if not interactive:
        scopes = [scope for scope in scopes if scope.endswith("/youtube.readonly")]
    credentials = Credentials.from_authorized_user_file(str(token)) if token.is_file() else None
    granted = set(credentials.scopes or []) if credentials else set()
    if credentials and not set(scopes).issubset(granted):
        # OAuth tokens cannot gain scopes through refresh; send the user through
        # consent once so upload and processing-status reads are both authorized.
        credentials = None
    if credentials and credentials.expired and credentials.refresh_token:
        from google.auth.exceptions import RefreshError

        try:
            credentials.refresh(Request())
        except RefreshError:
            # Refresh tokens die after 7 days while the OAuth app is in
            # "Testing" mode (or when revoked); fall through to fresh consent.
            credentials = None
    if not credentials or not credentials.valid:
        if not interactive:
            raise PublishingError(
                "YouTube authorization is missing or expired. "
                "Run python manage.py sync_video_stats youtube --authorize-youtube."
            )
        if secrets.is_file():
            flow = InstalledAppFlow.from_client_secrets_file(str(secrets), scopes)
        else:
            client_id = os.getenv("YOUTUBE_CLIENT_ID") or os.getenv("YOUTUBEAPIID")
            client_secret = os.getenv("YOUTUBEAPISECRET") or os.getenv("YOUTUBE_CLIENT_SECRET")
            # A Google OAuth client ID ends in this suffix; catch the common
            # mistake of putting it in the secret variable.
            if client_secret and client_secret.endswith(".apps.googleusercontent.com"):
                client_secret = ""
            if not client_id and os.getenv("YOUTUBE_CLIENT_SECRET", "").endswith(
                ".apps.googleusercontent.com"
            ):
                client_id = os.environ["YOUTUBE_CLIENT_SECRET"]
            if client_id and client_secret:
            # Google OAuth client credentials are distinct from an API key; the
            # client ID alone cannot authorize uploads.
                flow = InstalledAppFlow.from_client_config(
                    {
                        "installed": {
                            "client_id": client_id,
                            "client_secret": client_secret,
                            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                            "token_uri": "https://oauth2.googleapis.com/token",
                            "redirect_uris": ["http://localhost"],
                        }
                    },
                    scopes,
                )
            elif not client_id and not client_secret:
                raise PublishingError(
                    "YouTube OAuth is missing. Set YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET, "
                    "or point YOUTUBE_CLIENT_SECRETS to the Desktop OAuth JSON."
                )
            elif not client_secret:
                raise PublishingError(
                    "YOUTUBE_CLIENT_ID is present, but YOUTUBE_CLIENT_SECRET is missing or contains "
                    "another client ID. Supply the secret from the same Google OAuth Desktop client."
                )
            else:
                raise PublishingError(
                    "YOUTUBE_CLIENT_SECRET is present, but YOUTUBE_CLIENT_ID is missing. "
                    "Supply both values from the same Google OAuth Desktop client."
                )
        credentials = flow.run_local_server(port=0)
        token.parent.mkdir(parents=True, exist_ok=True)
        token.write_text(credentials.to_json(), encoding="utf-8")
        token.chmod(0o600)
    return credentials


def _youtube_service(credentials):
    from googleapiclient.discovery import build

    return build("youtube", "v3", credentials=credentials, cache_discovery=False)


def set_youtube_thumbnail(
    video_id: str,
    thumbnail_path: Path,
    *,
    client_secrets: Path | None = None,
    token_file: Path | None = None,
) -> dict[str, Any]:
    """Upload a custom thumbnail for an uploaded YouTube video.

    YouTube accepts JPEG, GIF, BMP or PNG files under two megabytes. A
    channel without a verified badge can still be refused, so the caller
    treats a failure here as a warning rather than a failed upload.
    """
    path = Path(thumbnail_path)
    if not path.is_file():
        raise PublishingError(f"Thumbnail file not found: {path}")
    if path.stat().st_size >= 2_000_000:
        raise PublishingError(
            f"Thumbnail {path.name} is larger than the two megabyte YouTube limit."
        )
    try:
        from PIL import Image

        with Image.open(path) as image:
            width, height = image.size
            image.verify()
    except Exception as exc:
        raise PublishingError(f"Thumbnail {path.name} is not a valid image: {exc}") from exc
    is_landscape = width >= 640 and height >= 360 and width * 9 == height * 16
    is_portrait = width >= 360 and height >= 640 and width * 16 == height * 9
    if not (is_landscape or is_portrait):
        raise PublishingError(
            f"Thumbnail {path.name} is {width}x{height}; use at least 640x360 at 16:9 "
            "for standard videos or 360x640 at 9:16 for Shorts."
        )
    from googleapiclient.http import MediaFileUpload

    mimetypes = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                 ".gif": "image/gif", ".bmp": "image/bmp"}
    mime = mimetypes.get(path.suffix.lower(), "image/png")
    youtube = _youtube_service(_youtube_credentials(client_secrets, token_file))
    deadline = time.monotonic() + 20 * 60
    try:
        while True:
            status_response = youtube.videos().list(
                part="processingDetails", id=video_id
            ).execute()
            items = status_response.get("items", [])
            if not items:
                raise PublishingError(f"YouTube video {video_id} was not found while checking processing status.")
            processing = items[0].get("processingDetails", {}).get("processingStatus", "")
            if processing == "succeeded":
                break
            if processing in {"failed", "terminated"}:
                raise PublishingError(f"YouTube processing finished with status '{processing}'; thumbnail was not set.")
            if time.monotonic() >= deadline:
                raise PublishingError(
                    f"YouTube processing is still '{processing or 'unknown'}' after 20 minutes; "
                    "retry setting the thumbnail after processing completes."
                )
            time.sleep(10)
        response = youtube.thumbnails().set(
            videoId=video_id,
            media_body=MediaFileUpload(str(path), mimetype=mime, resumable=True),
        ).execute()
    except PublishingError:
        raise
    except Exception as exc:
        raise PublishingError(f"YouTube thumbnail API failed: {exc}") from exc
    return response


def post_youtube_comment(
    video_id: str,
    text: str,
    *,
    client_secrets: Path | None = None,
    token_file: Path | None = None,
) -> str:
    """Post a comment on an uploaded YouTube video and return its id.

    Posting needs the ``youtube.force-ssl`` scope. A token that only holds
    the upload scope cannot do it, so the error explains what is missing.
    """
    youtube = _youtube_service(_youtube_credentials(client_secrets, token_file))
    try:
        response = youtube.commentThreads().insert(
            part="snippet",
            body={"snippet": {"text": text, "videoId": video_id}},
        ).execute()
    except Exception as exc:  # googleapiclient raises HttpError
        message = str(exc)
        if "insufficientPermissions" in message or "insufficient authentication scopes" in message:
            raise PublishingError(
                "Posting a comment needs the youtube.force-ssl scope. Re-authorise the "
                "channel with that scope to publish comments."
            ) from exc
        raise PublishingError(f"YouTube comment failed: {message}") from exc
    return str(response.get("id", ""))


def upload_youtube(
    video_path: Path,
    *,
    title: str,
    description: str,
    tags: list[str] | None = None,
    privacy: str = "private",
    category_id: str = "27",
    client_secrets: Path | None = None,
    token_file: Path | None = None,
) -> str:
    """Upload a video using YouTube Data API v3 and return its video ID."""
    from googleapiclient.http import MediaFileUpload

    credentials = _youtube_credentials(client_secrets, token_file)
    youtube = _youtube_service(credentials)
    body = {
        "snippet": {
            "title": title[:100],
            "description": description,
            "tags": tags or [],
            "categoryId": category_id,
        },
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False},
    }
    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=MediaFileUpload(str(video_path), chunksize=8 * 1024 * 1024, resumable=True),
    )
    response: dict[str, Any] | None = None
    retries = 0
    while response is None:
        try:
            _, response = request.next_chunk()
            retries = 0
        except Exception as exc:
            status = getattr(getattr(exc, "resp", None), "status", None)
            if status not in (500, 502, 503, 504) and not isinstance(exc, OSError):
                raise PublishingError(f"YouTube upload failed: {exc}") from exc
            retries += 1
            if retries > 5:
                raise PublishingError(f"YouTube upload stopped after repeated network errors: {exc}") from exc
            time.sleep(min(2**retries, 32))
    video_id = response.get("id")
    if not video_id:
        raise PublishingError("YouTube API returned no video ID.")
    return str(video_id)


def _instagram_request(url: str, fields: dict[str, str]) -> dict[str, Any]:
    encoded = urllib.parse.urlencode(fields).encode("utf-8")
    request = urllib.request.Request(url, data=encoded, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        for secret_name in ("INSTAGRAM_TOKEN", "INSTAGRAM_ACCESS_TOKEN", "INSTAGRAMACCESSTOKEN"):
            secret = os.getenv(secret_name)
            if secret:
                detail = detail.replace(secret, "[redacted]")
        raise PublishingError(
            f"Instagram API HTTP {exc.code}: {detail}", retriable=exc.code >= 500 or exc.code == 429
        ) from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise PublishingError(f"Instagram API request failed: {exc}", retriable=True) from exc
    if "error" in payload:
        raise PublishingError(f"Instagram API error: {payload['error']}")
    return payload


def _upload_media(upload_uri: str, source: Path, access_token: str) -> dict[str, Any]:
    """Send a media file to Meta's resumable upload endpoint in one request.

    Reels are a few MB, so the whole file goes in a single POST (offset 0, full
    file_size) rather than many sequential 1 MB pieces. A ProcessingFailedError
    from ingest is marked retriable: the same bytes often succeed on a new container.
    """
    data = source.read_bytes()
    request = urllib.request.Request(
        upload_uri,
        data=data,
        headers={
            "Authorization": f"OAuth {access_token}",
            "offset": "0",
            "file_size": str(len(data)),
            "Content-Type": "application/octet-stream",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            payload = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace").replace(access_token, "[redacted]")
        raise PublishingError(
            f"Instagram video transfer HTTP {exc.code}: {detail}",
            retriable=exc.code >= 500 or exc.code == 429 or "ProcessingFailedError" in detail,
        ) from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise PublishingError(f"Instagram video transfer failed: {exc}", retriable=True) from exc
    result = json.loads(payload) if payload.strip() else {}
    if result.get("error") or result.get("success") is False:
        raise PublishingError(f"Instagram video transfer error: {result}", retriable=True)
    return result


def _with_instagram_retries(publish) -> str:
    """Run ``publish`` with a few quick retries, only for failures marked retriable."""
    attempts = max(1, int(os.getenv("INSTAGRAM_UPLOAD_ATTEMPTS", "12")))
    for attempt in range(1, attempts + 1):
        try:
            return publish()
        except PublishingError as exc:
            if not exc.retriable or attempt >= attempts:
                raise
            print(f"[instagram] attempt {attempt}/{attempts} failed, retrying: {exc}", flush=True)
            # Meta's ingest refuses uploads in bursts; spacing retries out rides through them.
            time.sleep(min(20 * attempt, 120))
    raise AssertionError("unreachable")


def upload_instagram_reel(
    *, caption: str, video_path: Path | None = None, video_url: str = "", cover_url: str = "",
    cover_path: Path | None = None,
) -> str:
    """Publish an Instagram Reel from a local file or publicly reachable MP4 URL.

    A local file is re-encoded once (size, encoder settings and optional cover frame
    in a single ffmpeg pass), then sent in one request. Transient failures get a few
    quick retries; permanent ones fail immediately.
    """
    if cover_path is not None and cover_url:
        raise PublishingError("Choose either an Instagram cover image file or cover URL, not both.")
    if cover_path is not None and video_path is None:
        raise PublishingError("A local video file is required to use a local Instagram cover image.")
    prepared: Path | None = None
    if video_path is not None:
        prepared = _prepare_instagram_video(Path(video_path), Path(cover_path) if cover_path else None)
        if prepared is not None:
            video_path = prepared
    try:
        return _with_instagram_retries(lambda: _publish_instagram_reel(
            caption=caption, video_path=video_path, video_url=video_url,
            cover_url=cover_url, thumb_offset=0 if cover_path is not None else None,
        ))
    finally:
        if prepared is not None:
            prepared.unlink(missing_ok=True)


def upload_instagram_story(*, video_path: Path | None = None, video_url: str = "") -> str:
    """Publish a video Story (<= 60 s, 9:16) from a local file or public MP4 URL.

    Stories have no caption, cover or link sticker through the API, so any call to
    action has to be part of the video itself. Retries like upload_instagram_reel.
    """
    prepared: Path | None = None
    if video_path is not None:
        prepared = _prepare_instagram_video(Path(video_path))
        if prepared is not None:
            video_path = prepared
    try:
        return _with_instagram_retries(lambda: _publish_instagram_reel(
            caption="", video_path=video_path, video_url=video_url, media_type="STORIES",
        ))
    finally:
        if prepared is not None:
            prepared.unlink(missing_ok=True)


# Encoder settings Meta's ingest accepts reliably: H.264 High@4.1, a keyframe every 2 s, capped
# bitrate, BT.709 tags and 48 kHz stereo AAC. Renders straight out of Manim/ffmpeg defaults
# (level 5.0, keyframes 8 s apart, multi-Mbps peaks) are sometimes refused at transfer with an
# opaque, non-retriable "ProcessingFailedError" even though they play fine everywhere else.
# "veryfast" keeps the upload-time encode to seconds; at these bitrates the quality cost is nil.
INSTAGRAM_ENCODE_ARGS = [
    "-c:v", "libx264", "-profile:v", "high", "-level", "4.1", "-preset", "veryfast", "-crf", "19",
    "-maxrate", "8M", "-bufsize", "16M", "-g", "60", "-keyint_min", "30", "-pix_fmt", "yuv420p",
    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
    "-movflags", "+faststart", "-use_editlist", "0", "-map_metadata", "-1",
]
INSTAGRAM_AUDIO_ARGS = ["-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2"]


def _probe_size(video_path: Path) -> tuple[int, int]:
    try:
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=width,height", "-of", "csv=s=x:p=0", str(video_path)],
            check=True, capture_output=True, text=True,
        )
        width, height = (int(value) for value in probe.stdout.strip().split("x", 1))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        raise PublishingError(f"Could not inspect Instagram video size: {exc}") from exc
    return width, height


def _prepare_instagram_video(video_path: Path, cover_path: Path | None = None) -> Path | None:
    """Return a temp copy ready for Instagram, made in ONE ffmpeg pass.

    Downscales to fit 1080x1920 (Meta rejects 4K Reels), applies INSTAGRAM_ENCODE_ARGS
    (long keyframe gaps / bitrate peaks trigger ProcessingFailedError), and, with a
    cover image, prepends one cover frame so Instagram can select it at thumb_offset 0.
    Returns None only when ffprobe reports no usable video size (caller sends the original).
    """
    if not video_path.is_file() or (cover_path is not None and not cover_path.is_file()):
        raise PublishingError("Instagram video or cover image file was not found.")
    width, height = _probe_size(video_path)
    if width <= 0 or height <= 0:
        return None
    scale = min(1.0, 1080 / width, 1920 / height)
    out_w = max(2, int(width * scale) // 2 * 2)
    out_h = max(2, int(height * scale) // 2 * 2)
    video_filter = f"scale={out_w}:{out_h}:flags=lanczos,setsar=1,fps=30,format=yuv420p"

    handle = tempfile.NamedTemporaryFile(prefix="vf-instagram-", suffix=".mp4", delete=False)
    output = Path(handle.name)
    handle.close()
    if cover_path is None:
        cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(video_path), "-vf", video_filter,
               "-map", "0:v:0", "-map", "0:a?"]
    else:
        cover_filter = (
            f"scale={out_w}:{out_h}:force_original_aspect_ratio=increase,crop={out_w}:{out_h},"
            "setsar=1,fps=30,format=yuv420p,trim=end_frame=1,setpts=PTS-STARTPTS"
        )
        cmd = ["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", "30", "-i", str(cover_path),
               "-i", str(video_path), "-filter_complex",
               f"[0:v]{cover_filter}[cover];[1:v]{video_filter},setpts=PTS-STARTPTS[video];"
               "[cover][video]concat=n=2:v=1:a=0[outv]", "-map", "[outv]", "-map", "1:a?"]
    try:
        subprocess.run([*cmd, *INSTAGRAM_ENCODE_ARGS, *INSTAGRAM_AUDIO_ARGS, str(output)],
                       check=True, capture_output=True, text=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        output.unlink(missing_ok=True)
        detail = getattr(exc, "stderr", "")
        raise PublishingError(f"Could not prepare video for Instagram: {detail or exc}") from exc
    return output


# Kept for scripts/ig_upload_matrix.py.
def _instagram_sized_video(video_path: Path) -> Path | None:
    return _prepare_instagram_video(video_path)


def _video_with_cover_frame(video_path: Path, cover_path: Path) -> Path:
    prepared = _prepare_instagram_video(video_path, cover_path)
    if prepared is None:
        raise PublishingError("Could not inspect Instagram video for its cover frame.")
    return prepared


def _publish_instagram_reel(
    *, caption: str, video_path: Path | None = None, video_url: str = "", cover_url: str = "",
    thumb_offset: int | None = None, media_type: str = "REELS",
) -> str:
    """Send one reel (or, with media_type="STORIES", one video Story) to Instagram and publish it."""
    user_id = os.getenv("ACCOUNT_ID") or os.getenv("INSTAGRAM_USER_ID") or _required_env("INSTAGRAMUSERID")
    access_token = _instagram_access_token()
    if not user_id.isdecimal():
        raise PublishingError(
            "INSTAGRAM_USER_ID must be the numeric Instagram Professional account ID, not its username."
        )
    version = os.getenv("INSTAGRAM_GRAPH_API_VERSION", "v23.0")
    base = f"https://graph.facebook.com/{version}/{user_id}"
    fields = {"media_type": media_type, "access_token": access_token}
    if media_type == "REELS":
        fields.update({"caption": caption, "share_to_feed": "true"})
    if cover_url:
        parsed_cover = urllib.parse.urlparse(cover_url)
        if parsed_cover.scheme != "https" or not parsed_cover.netloc:
            raise PublishingError("Instagram cover URL must be a publicly reachable HTTPS URL.")
        fields["cover_url"] = cover_url
    if thumb_offset is not None:
        fields["thumb_offset"] = str(thumb_offset)
    if video_path:
        fields["upload_type"] = "resumable"
    elif video_url:
        fields["video_url"] = video_url
    else:
        raise PublishingError("Provide either a local video file or a public video URL for Instagram.")
    created = _instagram_request(f"{base}/media", fields)
    container = created.get("id")
    if not container:
        raise PublishingError("Instagram API returned no media container ID.")

    if video_path:
        upload_uri = created.get("uri") or (
            f"https://rupload.facebook.com/ig-api-upload/{version}/{container}"
        )
        _upload_media(upload_uri, Path(video_path), access_token)

    # Meta processes the remote video asynchronously before it can be published.
    deadline = time.monotonic() + 300
    while True:
        query = urllib.parse.urlencode({"fields": "status_code,status"})
        request = urllib.request.Request(
            f"https://graph.facebook.com/{version}/{container}?{query}",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                status = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace").replace(access_token, "[redacted]")
            raise PublishingError(
                f"Instagram container status HTTP {exc.code}: {detail}", retriable=exc.code >= 500
            ) from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise PublishingError(f"Instagram container status check failed: {exc}", retriable=True) from exc
        code = status.get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise PublishingError(f"Instagram Reel processing failed: {status}", retriable=True)
        if time.monotonic() >= deadline:
            raise PublishingError("Instagram Reel processing did not finish within five minutes.")
        time.sleep(3)

    try:
        media_id = _instagram_request(
            f"{base}/media_publish", {"creation_id": str(container), "access_token": access_token}
        ).get("id")
    except PublishingError as exc:
        # Never retry publishing: a timed-out request may still have posted the Reel.
        exc.retriable = False
        raise
    if not media_id:
        raise PublishingError("Instagram API returned no published media ID.")
    return verify_instagram_publication(str(media_id))


def verify_instagram_publication(media_id: str) -> str:
    """Read back an accepted media ID without issuing another publish request."""
    access_token = _instagram_access_token()
    version = os.getenv("INSTAGRAM_GRAPH_API_VERSION", "v23.0")
    query = urllib.parse.urlencode({"fields": "id,media_type,permalink,timestamp"})
    request = urllib.request.Request(
        f"https://graph.facebook.com/{version}/{media_id}?{query}",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            published = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace").replace(access_token, "[redacted]")
        raise InstagramVerificationError(media_id, detail) from exc
    except (OSError, ValueError) as exc:
        raise InstagramVerificationError(media_id, str(exc)) from exc
    if not isinstance(published, dict) or str(published.get("id")) != media_id:
        raise InstagramVerificationError(media_id, "readback did not confirm the publication.")
    return media_id


def publish_instagram_photo(image_url: str, *, caption: str) -> dict[str, str]:
    """Publish one Instagram photo from a publicly reachable image URL."""
    user_id = os.getenv("ACCOUNT_ID") or os.getenv("INSTAGRAM_USER_ID") or _required_env("INSTAGRAMUSERID")
    access_token = (
        os.getenv("INSTAGRAM_TOKEN")
        or os.getenv("INSTAGRAM_ACCESS_TOKEN")
        or _required_env("INSTAGRAMACCESSTOKEN")
    )
    if not user_id.isdecimal():
        raise PublishingError("Instagram account ID must be numeric, not a username.")
    version = os.getenv("INSTAGRAM_GRAPH_API_VERSION", "v23.0")
    base = f"https://graph.facebook.com/{version}/{user_id}"
    container = _instagram_request(
        f"{base}/media",
        {"image_url": image_url, "caption": caption, "access_token": access_token},
    ).get("id")
    if not container:
        raise PublishingError("Instagram API returned no photo container ID.")
    media_id = _instagram_request(
        f"{base}/media_publish", {"creation_id": str(container), "access_token": access_token}
    ).get("id")
    if not media_id:
        raise PublishingError("Instagram API returned no published photo ID.")

    fields = urllib.parse.urlencode({"fields": "id,media_type,permalink,timestamp"})
    request = urllib.request.Request(
        f"https://graph.facebook.com/{version}/{media_id}?{fields}",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            published = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace").replace(access_token, "[redacted]")
        raise PublishingError(
            f"Instagram photo was published (media ID {media_id}), but readback failed: {detail}"
        ) from exc
    if str(published.get("id")) != str(media_id):
        raise PublishingError("Instagram photo publish succeeded, but the API readback did not confirm it.")
    return {key: str(published.get(key, "")) for key in ("id", "media_type", "permalink", "timestamp")}


EDIT_SCOPES = ("https://www.googleapis.com/auth/youtube.force-ssl", "https://www.googleapis.com/auth/youtube")


def _youtube_edit_service(token_file: Path | None = None):
    """A YouTube client allowed to edit existing videos (needs youtube.force-ssl)."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    token = token_file or Path(os.getenv("YOUTUBE_TOKEN_FILE", "data/youtube_token.json"))
    credentials = Credentials.from_authorized_user_file(str(token)) if token.is_file() else None
    if not credentials or not set(credentials.scopes or []) & set(EDIT_SCOPES):
        raise PublishingError(
            "Saved locally, but YouTube editing permission is missing. Run "
            "`.venv/bin/python scripts/fix_dashboard_uploads.py` once and approve access."
        )
    if credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())
    return _youtube_service(credentials)


def youtube_live_details(video_ids: list[str]) -> dict[str, dict[str, Any]]:
    """Current title/description/tags/privacy of uploaded videos (read-only scope is enough)."""
    if not video_ids:
        return {}
    youtube = _youtube_service(_youtube_credentials(interactive=False))
    details = {}
    for start in range(0, len(video_ids), 50):
        response = youtube.videos().list(
            part="snippet,status", id=",".join(video_ids[start:start + 50])
        ).execute()
        for item in response.get("items", []):
            snippet, status = item["snippet"], item["status"]
            details[item["id"]] = {
                "title": snippet.get("title", ""),
                "description": snippet.get("description", ""),
                "tags": snippet.get("tags", []),
                "privacy": status.get("privacyStatus", ""),
            }
    return details


def update_youtube_video(
    video_id: str, *, title: str | None = None, description: str | None = None,
    tags: list[str] | None = None, privacy: str | None = None,
) -> None:
    """Change an uploaded video's metadata and/or visibility, keeping every other field."""
    youtube = _youtube_edit_service()
    try:
        items = youtube.videos().list(part="snippet,status", id=video_id).execute().get("items", [])
        if not items:
            raise PublishingError(f"YouTube video {video_id} was not found.")
        snippet, status = items[0]["snippet"], items[0]["status"]
        if title is not None or description is not None or tags is not None:
            body = {k: snippet[k] for k in ("title", "description", "categoryId", "tags", "defaultLanguage")
                    if k in snippet}
            if title is not None:
                body["title"] = title[:100]
            if description is not None:
                body["description"] = description
            if tags is not None:
                body["tags"] = tags
            youtube.videos().update(part="snippet", body={"id": video_id, "snippet": body}).execute()
        if privacy is not None and privacy != status.get("privacyStatus"):
            body = {k: status[k] for k in ("embeddable", "license", "publicStatsViewable",
                                           "selfDeclaredMadeForKids", "containsSyntheticMedia") if k in status}
            body["privacyStatus"] = privacy
            youtube.videos().update(part="status", body={"id": video_id, "status": body}).execute()
    except PublishingError:
        raise
    except Exception as exc:
        raise PublishingError(f"Saved locally, but YouTube rejected the change: {exc}") from exc


def replace_youtube_thumbnail(video_id: str, image: Path) -> None:
    """Set a new thumbnail on an already-processed video (no processing wait)."""
    from googleapiclient.http import MediaFileUpload

    youtube = _youtube_edit_service()
    mime = "image/jpeg" if image.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
    try:
        youtube.thumbnails().set(videoId=video_id, media_body=MediaFileUpload(str(image), mimetype=mime)).execute()
    except Exception as exc:
        raise PublishingError(f"Saved locally, but YouTube rejected the thumbnail: {exc}") from exc
