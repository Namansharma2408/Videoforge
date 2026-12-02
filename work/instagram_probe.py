"""Diagnose an Instagram Reel upload without publishing it.

The script creates the media container, sends the video and waits for Meta to
process it. It never calls media_publish, so nothing appears on the account.
It reports the exact reason a file is rejected.

Usage:  python work/instagram_probe.py <video file>
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(str(Path(__file__).resolve().parent.parent / ".env"))


def request(url: str, fields: dict[str, str]) -> dict:
    data = urllib.parse.urlencode(fields).encode()
    req = urllib.request.Request(url, data=data)
    with urllib.request.urlopen(req, timeout=120) as response:
        return json.loads(response.read().decode("utf-8"))


def main() -> int:
    video = Path(sys.argv[1])
    user_id = os.environ["ACCOUNT_ID"]
    token = os.environ["INSTAGRAM_TOKEN"]
    version = os.getenv("INSTAGRAM_GRAPH_API_VERSION", "v23.0")
    base = f"https://graph.facebook.com/{version}/{user_id}"

    created = request(
        f"{base}/media",
        {
            "media_type": "REELS",
            "caption": "probe",
            "share_to_feed": "true",
            "upload_type": "resumable",
            "access_token": token,
        },
    )
    container = created.get("id")
    upload_uri = created.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{version}/{container}"
    print("container:", container)

    payload = video.read_bytes()
    total = len(payload)
    offset = 0
    chunk_size = int(os.environ.get("IG_CHUNK", 1024 * 1024))
    body_out = {}
    while offset < total:
        chunk = payload[offset:offset + chunk_size]
        req = urllib.request.Request(
            upload_uri,
            data=chunk,
            headers={
                "Authorization": f"OAuth {token}",
                "offset": str(offset),
                "file_size": str(total),
                "Content-Type": "application/octet-stream",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=300) as response:
                raw = response.read().decode("utf-8")
                rng = response.headers.get("Range", "")
                print("  range header:", repr(rng), "body:", raw[:300])
        except urllib.error.HTTPError as exc:
            print(f"transfer failed at {offset}:", exc.code,
                  exc.read().decode("utf-8", errors="replace")[:400])
            return 1
        body_out = json.loads(raw) if raw.strip() else {}
        if rng:
            start = int(rng.split("=")[-1].split("-")[0])
            offset = start
        else:
            offset += len(chunk)
        print(f"  transferred {offset}/{total}")
    print("transfer:", json.dumps(body_out)[:400])

    for _ in range(24):
        query = urllib.parse.urlencode({"fields": "status_code,status"})
        req = urllib.request.Request(
            f"https://graph.facebook.com/{version}/{container}?{query}",
            headers={"Authorization": f"Bearer {token}"},
        )
        with urllib.request.urlopen(req, timeout=30) as response:
            status = json.loads(response.read().decode("utf-8"))
        if status.get("status_code") in ("FINISHED", "ERROR", "EXPIRED"):
            print("final status:", status)
            return 0 if status.get("status_code") == "FINISHED" else 2
        time.sleep(5)
    print("status never settled")
    return 3


if __name__ == "__main__":
    raise SystemExit(main())
