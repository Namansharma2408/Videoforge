"""Turn the tagged catalog + snapshot history into numbers and a self-contained HTML report.

    python main.py analytics report     -> data/analytics/report.json and data/analytics/report.html

Comparisons between groups only use videos at least MATURE_DAYS old, because a Short / Reel
collects most of its views in its first two days and a fresh upload would drag every median down.
"""
from __future__ import annotations

import json
import re
import statistics as st
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from videoforge.analytics.catalog import ANALYTICS, build_catalog, snapshots

MATURE_DAYS = 2
PLATFORMS = ("youtube", "instagram")
FIELDS = ("series", "style", "topic", "visual", "format", "level")
HIT = 100        # a "hit" is a video at or above this many views
TEMPLATE = Path(__file__).with_name("report_template.html")


def _parse(ts: str) -> datetime:
    dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _stats(views: list[int]) -> dict:
    if not views:
        return {"n": 0, "median": 0, "mean": 0, "total": 0, "hits": 0}
    return {"n": len(views), "median": round(st.median(views), 1), "mean": round(st.mean(views), 1),
            "total": sum(views), "hits": sum(v >= HIT for v in views)}


def _bucket(n: int) -> str:
    return "1–15 uploads that day" if n <= 15 else "16–30 uploads that day" if n <= 30 else "31+ uploads that day"


def analyze(catalog: dict) -> dict:
    snaps = snapshots()
    as_of = max((_parse(s["at"]) for s in snaps), default=datetime.now(timezone.utc))
    videos = []
    for v in catalog["videos"]:
        if not v.get("tags") or not v.get("published_at"):
            continue
        age = (as_of - _parse(v["published_at"])).total_seconds() / 86400
        videos.append({**v, "views": v.get("views") or 0, "age": age, "day": v["published_at"][:10]})
    mature = [v for v in videos if v["age"] >= MATURE_DAYS]
    per_day = {p: Counter(v["day"] for v in videos if v["platform"] == p) for p in PLATFORMS}
    folder_uploads = Counter((v["platform"], v["folder"]) for v in videos)

    def split(rows, key):
        out = defaultdict(lambda: {p: [] for p in PLATFORMS})
        for v in rows:
            out[key(v)][v["platform"]].append(v["views"])
        return out

    def table(groups: dict) -> list[dict]:
        rows = [{"key": k, **{p: _stats(vals[p]) for p in PLATFORMS}} for k, vals in groups.items()]
        return sorted(rows, key=lambda r: -(r["youtube"]["median"] + r["instagram"]["median"]))

    kpis = {p: {**_stats([v["views"] for v in videos if v["platform"] == p]),
                "median_mature": _stats([v["views"] for v in mature if v["platform"] == p])["median"]}
            for p in PLATFORMS}

    daily = {}
    for p in PLATFORMS:
        days = defaultdict(list)
        for v in videos:
            if v["platform"] == p:
                days[v["day"]].append(v)
        daily[p] = [{"day": d, "uploads": len(vs), **{k: _stats([x["views"] for x in vs])[k] for k in ("median", "total")},
                     "series": Counter(x["tags"]["series"] for x in vs).most_common(1)[0][0], "fresh": vs[0]["age"] < MATURE_DAYS}
                    for d, vs in sorted(days.items())]

    shorts = [v for v in mature if v["tags"]["format"] == "short"]
    batch = table(split(shorts, lambda v: _bucket(per_day[v["platform"]][v["day"]])))
    batch.sort(key=lambda r: int(re.match(r"\d+", r["key"]).group()))
    titles = []
    for name, test in (("Title is a question (?)", lambda t: "?" in t), ("Title has a number", lambda t: bool(re.search(r"\d", t))),
                       ("Title longer than 40 chars", lambda t: len(t) > 40)):
        g = split(shorts, lambda v, test=test: "yes" if test(v["title"]) else "no")
        titles.append({"key": name, **{f"{ans}_{p}": _stats(g[ans][p]) for ans in ("yes", "no") for p in PLATFORMS}})
    dup = split([v for v in mature if v["platform"] == "youtube"],
                lambda v: "Uploaded twice or more" if folder_uploads[(v["platform"], v["folder"])] > 1 else "Uploaded once")

    growth = []
    for s in snaps:
        growth.append({"at": s["at"], "platform": s["platform"],
                       "views": sum((m.get("views") or 0) for m in s["videos"].values()), "videos": len(s["videos"])})
    gains = _gains(snaps, videos)

    top = {p: [{k: v[k] for k in ("title", "views", "permalink", "day")} | {"series": v["tags"]["series"]}
               for v in sorted((v for v in videos if v["platform"] == p), key=lambda v: -v["views"])[:10]]
           for p in PLATFORMS}

    result = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "as_of": as_of.isoformat(timespec="seconds"), "mature_days": MATURE_DAYS, "hit": HIT,
        "counts": {"videos": len(videos), "mature": len(mature), "untagged": len(catalog.get("untagged", [])),
                   "snapshots": len(snaps)},
        "kpis": kpis, "daily": daily, "batch": batch, "titles": titles,
        "duplicates": [{"key": k, **_stats(v["youtube"])} for k, v in sorted(dup.items())],
        "groups": {f: table(split(mature, lambda v, f=f: v["tags"][f])) for f in FIELDS},
        "top": top, "growth": growth, "gains": gains,
    }
    result["findings"] = findings(result)
    return result


def _gains(snaps: list[dict], videos: list[dict]) -> dict:
    """Views gained per series between each platform's last two snapshots (needs two syncs)."""
    series_of = {(v["platform"], v["remote_id"]): v["tags"]["series"] for v in videos}
    out = {}
    for p in PLATFORMS:
        mine = [s for s in snaps if s["platform"] == p]
        if len(mine) < 2:
            continue
        new = mine[-1]
        # Compare with the newest snapshot at least ~a day older, so a re-sync minutes later is not "the trend".
        day_old = [s for s in mine[:-1] if (_parse(new["at"]) - _parse(s["at"])).total_seconds() >= 20 * 3600]
        old = day_old[-1] if day_old else mine[0]
        days = max((_parse(new["at"]) - _parse(old["at"])).total_seconds() / 86400, 1e-9)
        per = Counter()
        for rid, m in new["videos"].items():
            before = (old["videos"].get(rid) or {}).get("views") or 0
            per[series_of.get((p, rid), "untagged")] += max((m.get("views") or 0) - before, 0)
        out[p] = {"from": old["at"], "to": new["at"], "days": round(days, 2),
                  "series": [{"key": k, "gain": g} for k, g in per.most_common()]}
    return out


def findings(r: dict) -> list[str]:
    """Plain-language headlines computed from the numbers, so they stay true on every re-run."""
    out = []
    yt, ig = r["kpis"]["youtube"], r["kpis"]["instagram"]
    if yt["total"] and ig["total"]:
        out.append(f"Instagram brings {ig['total'] / yt['total']:.1f}× the views of YouTube "
                   f"({ig['total']:,} vs {yt['total']:,}); the median Reel gets {ig['median_mature']:g} views, the median Short {yt['median_mature']:g}.")
    b = {row["key"]: row for row in r["batch"]}
    lo, hi = b.get("1–15 uploads that day"), b.get("31+ uploads that day")
    if lo and hi and hi["youtube"]["median"]:
        out.append(f"Bulk days hurt: on YouTube a Short posted on a day with 15 or fewer uploads has a median of "
                   f"{lo['youtube']['median']:g} views, against {hi['youtube']['median']:g} on days with 31+ "
                   f"(Instagram {lo['instagram']['median']:g} vs {hi['instagram']['median']:g}).")
    d = {row["key"]: row for row in r["duplicates"]}
    if (twice := d.get("Uploaded twice or more")) and (once := d.get("Uploaded once")) and twice["n"]:
        out.append(f"{twice['n']} YouTube uploads are duplicates of a video already posted; they have a median of "
                   f"{twice['median']:g} views against {once['median']:g} for single uploads.")
    q = r["titles"][0]
    if q["yes_youtube"]["n"] and q["no_youtube"]["median"]:
        out.append(f"Question titles win: Shorts whose title asks a question (has a ?) have a median of {q['yes_youtube']['median']:g} views "
                   f"vs {q['no_youtube']['median']:g} (Instagram {q['yes_instagram']['median']:g} vs {q['no_instagram']['median']:g}).")
    styles = [s for s in r["groups"]["style"] if s["instagram"]["n"] >= 5]
    if styles:
        best = max(styles, key=lambda s: s["instagram"]["median"])
        out.append(f"Best style on Instagram: {best['key']} (median {best['instagram']['median']:g} views over {best['instagram']['n']} Reels).")
    longs = [g for g in r["groups"]["format"] if g["key"] == "long"]
    if longs and longs[0]["youtube"]["n"]:
        out.append(f"Long-form is not landing yet: {longs[0]['youtube']['n']} mature 16:9 videos, median "
                   f"{longs[0]['youtube']['median']:g} views on YouTube.")
    return out


def write_report(catalog: dict | None = None) -> tuple[Path, Path]:
    result = analyze(catalog or build_catalog())
    ANALYTICS.mkdir(parents=True, exist_ok=True)
    data_path = ANALYTICS / "report.json"
    data_path.write_text(json.dumps(result, indent=1), encoding="utf-8")
    payload = json.dumps(result).replace("</", "<\\/")
    html_path = ANALYTICS / "report.html"
    html_path.write_text(TEMPLATE.read_text(encoding="utf-8").replace("/*__DATA__*/null", payload), encoding="utf-8")
    return data_path, html_path
