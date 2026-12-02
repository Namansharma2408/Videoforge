"""Asset fetching for compose specs (run on demand: `python main.py fetch SPEC`).

Sources (all free to reuse; licences are checked and credits stored next to the files):
  di:<name>[:variant]  devicon (MIT)          si:<slug>  simple-icons (CC0)
  lh:<name>            lobehub icons (MIT)    flag:<cc>  flag-icons (MIT)
  lucide:<name>        bundled Lucide line icon (ISC)
  photo search / exact file titles: Wikimedia Commons, only PD / CC0 / CC BY / CC BY-SA

top5_reel specs:   item "logo" specs -> assets/images/top5/logos, item "photo" queries -> assets/images/top5/photos
documentary specs: "images": {key: {"file": "File:..."}} -> <photos_dir>/<key>.jpg (+ credits.json)
Already downloaded files are skipped.
"""
from __future__ import annotations

import io
import json
import re
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
TOP5_DIR = ROOT / "assets/images/top5"
TOP5_LOGOS, TOP5_PHOTOS = TOP5_DIR / "logos", TOP5_DIR / "photos"
UA = {"User-Agent": "videoforge-asset-fetch/1.0 (educational video renderer)"}
SI_HEX = {}
ALLOWED = re.compile(r"^(public domain|pd|cc0|cc by(-sa)? ?[1-4]\.0|cc by(-sa)?)", re.I)


def get_simple(url: str) -> bytes:
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            if attempt == 3:
                raise
            print("  retry", url, e)
            time.sleep(2 + attempt * 3)
    raise RuntimeError(url)


def safe_name(spec: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", spec.lower()).strip("_")


def logo_path(spec: str) -> Path:
    directory = ROOT / "data/cache/compose_top5_icons" if spec.startswith("lucide:") else TOP5_LOGOS
    return directory / f"{safe_name(spec)}.png"


def si_hex(slug: str) -> str:
    if not SI_HEX:
        data = json.loads(get_simple("https://cdn.jsdelivr.net/npm/simple-icons@13.21.0/_data/simple-icons.json"))
        for icon in data.get("icons", data):
            s = icon.get("slug") or re.sub(r"[^a-z0-9]", "", icon["title"].lower().replace("+", "plus").replace(".", "dot"))
            SI_HEX[s] = icon["hex"]
    return "#" + SI_HEX.get(slug, "FFFFFF")


def svg_for(spec: str) -> bytes:
    kind, _, rest = spec.partition(":")
    if kind == "lucide" and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", rest):
        source = ROOT / "assets/icons/lucide_full" / f"{rest}.svg"
        return source.read_bytes().replace(b'stroke="currentColor"', b'stroke="#F5F5F7"')
    if kind == "di":
        name, _, variant = rest.partition(":")
        return get_simple(f"https://cdn.jsdelivr.net/gh/devicons/devicon@v2.16.0/icons/{name}/{name}-{variant or 'original'}.svg")
    if kind == "si":
        svg = get_simple(f"https://cdn.jsdelivr.net/npm/simple-icons@13.21.0/icons/{rest}.svg").decode()
        return svg.replace("<svg ", f'<svg fill="{si_hex(rest)}" ', 1).encode()
    if kind == "lh":
        return get_simple(f"https://cdn.jsdelivr.net/npm/@lobehub/icons-static-svg@1.40.0/icons/{rest}.svg")
    if kind == "flag":
        return get_simple(f"https://cdn.jsdelivr.net/npm/flag-icons@7.2.3/flags/4x3/{rest}.svg")
    raise ValueError(spec)


def fix_dark(img: Image.Image) -> Image.Image:
    """Logos that are black/near-black vanish on our dark backgrounds: recolor them to white."""
    a = np.asarray(img.convert("RGBA")).astype(np.float32)
    alpha = a[..., 3] > 40
    if not alpha.any():
        return img
    lum = (0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2])[alpha]
    if np.mean(lum < 70) > 0.6 and np.mean(lum > 200) < 0.08:  # dark ink with no light detail (Next.js keeps its white N)
        out = a.copy()
        dark = (a[..., 0] + a[..., 1] + a[..., 2]) / 3 < 110
        out[..., :3][dark] = 245
        return Image.fromarray(out.astype(np.uint8), "RGBA")
    return img


def logo(spec: str) -> Path:
    import cairosvg
    path = logo_path(spec)
    if path.exists():
        return path
    svg = svg_for(spec)
    if spec.startswith("flag:"):
        png = cairosvg.svg2png(bytestring=svg, output_width=960, output_height=720)
        img = Image.open(io.BytesIO(png)).convert("RGBA")
    else:
        png = cairosvg.svg2png(bytestring=svg, output_width=720)
        img = fix_dark(Image.open(io.BytesIO(png)).convert("RGBA"))
        bbox = img.getbbox()
        if bbox:
            img = img.crop(bbox)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        pending = Path(temp) / path.name
        img.save(pending)
        pending.replace(path)
    print("logo ", spec, "->", path.name, img.size)
    return path


def strip_html(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s or "")).strip()


def search_photo(query: str, credits: dict) -> Path:
    path = TOP5_PHOTOS / f"{safe_name(query)}.jpg"
    if path.exists() and query in credits:
        return path
    api = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
        "gsrsearch": f"{query} filetype:bitmap", "gsrlimit": 25, "prop": "imageinfo",
        "iiprop": "url|size|extmetadata|mime", "iiurlwidth": 1600})
    pages = sorted(json.loads(get_simple(api))["query"]["pages"].values(), key=lambda p: p.get("index", 99))
    for p in pages:
        ii = p["imageinfo"][0]
        meta = ii.get("extmetadata", {})
        lic = strip_html(meta.get("LicenseShortName", {}).get("value", ""))
        if ii.get("mime") != "image/jpeg" or ii["width"] < 1600 or ii["height"] < 1000 or not ALLOWED.match(lic):
            continue
        if ii["width"] / ii["height"] > 2.2:  # panoramas crop badly to 9:16
            continue
        data = get_simple(ii["thumburl"])
        Image.open(io.BytesIO(data)).convert("RGB").save(path, quality=92)
        credits[query] = {"file": p["title"], "license": lic, "author": strip_html(meta.get("Artist", {}).get("value", ""))[:120],
                          "url": ii["descriptionurl"]}
        print("photo", query, "->", p["title"], lic)
        return path
    raise RuntimeError(f"no usable photo for {query!r}")


def get(url: str) -> bytes:
    for attempt in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if attempt == 5 or e.code not in (429, 500, 502, 503):
                raise
            wait = int(e.headers.get("Retry-After") or 0) or 15 * (attempt + 1)
            print(f"  {e.code}, waiting {wait}s")
            time.sleep(wait)
    raise RuntimeError(url)


def commons_file(out: Path, key: str, title: str, credits: dict) -> None:
    path = out / f"{key}.jpg"
    if path.exists() and credits.get(key, {}).get("file") == title:
        return
    api = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
        "action": "query", "format": "json", "titles": title, "prop": "imageinfo",
        "iiprop": "url|size|extmetadata|mime", "iiurlwidth": 2600})
    pages = json.loads(get(api))["query"]["pages"]
    page = next(iter(pages.values()))
    if "imageinfo" not in page:
        raise RuntimeError(f"not found on Commons: {title}")
    ii = page["imageinfo"][0]
    meta = ii.get("extmetadata", {})
    lic = strip_html(meta.get("LicenseShortName", {}).get("value", ""))
    if not ALLOWED.match(lic):
        raise RuntimeError(f"licence {lic!r} not allowed for {title}")
    url = ii.get("thumburl") if ii["width"] > 2600 else ii["url"]
    img = Image.open(io.BytesIO(get(url)))
    img = img.convert("RGB")
    img.save(path, quality=93)
    author = strip_html(meta.get("Artist", {}).get("value", ""))[:100] or "unknown"
    credits[key] = {"file": title, "license": lic, "author": author, "url": ii["descriptionurl"]}
    print(f"{key:14} {img.size} {lic:14} {author[:40]}  <- {title}")
    time.sleep(4)


def fetch_for_spec(spec) -> list[str]:
    """Download everything a spec references; returns the names that failed."""
    failed = []
    if spec.top5:
        TOP5_LOGOS.mkdir(parents=True, exist_ok=True)
        TOP5_PHOTOS.mkdir(parents=True, exist_ok=True)
        cred_path = TOP5_DIR / "credits.json"
        credits = json.loads(cred_path.read_text()) if cred_path.exists() else {}
        for it in spec.top5["items"]:
            try:
                logo(it["logo"])
                if it.get("photo"):
                    search_photo(it["photo"], credits)
            except Exception as e:  # noqa: BLE001
                failed.append(it["name"])
                print("FAILED", it["name"], e)
        cred_path.write_text(json.dumps(credits, indent=2, ensure_ascii=False))
    if spec.documentary:
        out = ROOT / spec.documentary.get("photos_dir", "assets/images/history")
        out.mkdir(parents=True, exist_ok=True)
        cred_path = out / "credits.json"
        credits = json.loads(cred_path.read_text()) if cred_path.exists() else {}
        for key, img in spec.documentary["images"].items():
            try:
                commons_file(out, key, img["file"], credits)
            except Exception as e:  # noqa: BLE001
                failed.append(key)
                print("FAILED", key, e)
            cred_path.write_text(json.dumps(credits, indent=2, ensure_ascii=False))
    return failed
