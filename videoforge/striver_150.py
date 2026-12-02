"""Render and publish a Striver 150 episode from its single JSON spec."""
from __future__ import annotations

import argparse
import json
import re
import sys
from contextlib import contextmanager
from fcntl import LOCK_EX, flock
from pathlib import Path
from tempfile import TemporaryDirectory

from engine.compose.build import ROOT, build
from engine.compose.schema import ComposeSpec

SERIES = "STRIVER 150"
LINK = "{full_video_url}"
STRIVER_PORTRAIT = {
    "photo": "assets/images/striver_150/raj_vikramaditya.png",
    "name": "RAJ VIKRAMADITYA",
    "role": "STRIVER · SHEET CREATOR",
}
PORTRAIT_CREDIT = "Thumbnail portrait: takeUforward, https://takeuforward.org/"


def compose(episode: dict, version: str) -> ComposeSpec:
    reel = version == "reel"
    number = episode["episode"]
    slug = episode["slug"]
    if type(number) is not int or not 1 <= number <= 150:
        raise ValueError("episode must be an integer from 1 to 150")
    if not re.fullmatch(r"[a-z0-9]+(?:_[a-z0-9]+)*", slug):
        raise ValueError("slug must contain lowercase words separated by underscores")
    short_id = f"{number:03d}/150"
    title = episode["title"]
    file_title = re.sub(r'[/\\<>:"|?*]', "-", title)
    content = episode[version]
    source_notes = "\n".join(f"{source['label']}: {source['url']}" for source in episode["sources"])
    description = content["description"].replace("{", "{{").replace("}", "}}")
    caption = None
    if reel:
        # Compose fills its own templates during render. Preserve the episode URL token for upload.
        full_video = f"Full lesson: {{{LINK}}}"
        caption = {"caption": f"{description}\n\n{full_video}\n\n#Striver150 #DSA"}
        description = f"{description}\n\n{full_video}\n\n#Shorts #Striver150 #DSA"
    else:
        description = (
            f"{description}\n\n{{chapters}}\n\n{source_notes}\n"
            f"{PORTRAIT_CREDIT}\n\n#Striver150 #DSA #Python"
        )
    thumb = episode["thumbnail"]
    # Locked full-video thumbnail design (lesson_portrait, approved on 001): every episode supplies these.
    missing = [key for key in ("title1", "title2", "array", "takeaway") if not thumb.get(key)]
    if missing or not all(thumb.get("array", {}).get(k) for k in ("before", "after")):
        raise ValueError(f"thumbnail needs title1, title2, array.before/after and takeaway (missing {missing})")
    return ComposeSpec.model_validate({
        "spec_version": "2.0",
        "format": "reel_9x16" if reel else "long_16x9",
        "output": {
            "folder": f"data/output/striver_150_series/{number:03d}_{slug}/{number:03d}_{slug}_{version}",
            "file_title": f"{number:03d} {file_title}" + (" - Reel" if reel else ""),
            "fps": 30,
        },
        "brand": {
            "header": {
                "pill": SERIES, "title": f"{number:03d}  {title}",
                "badge": {"text": episode["difficulty"].upper(), "color": "good"},
                "right": episode["module"].upper() if not reel else "",
            },
        },
        "voice": {
            "id": "af_heart", "speed": 1.05,
            "pronounce": [["C++", "C plus plus"], ["O(n)", "O of n"], ["O(1)", "O of one"]],
        },
        "music": {"style": "synthwave", "seed": 11, "level_db": -26, "duck_db": 8},
        "solution": episode["solution"] if not reel else None,
        "segments": content["segments"],
        "thumbnail": {
            "layout": "headline_code_9x16" if reel else "lesson_portrait",
            "pill": SERIES,
            "line1": thumb["line1"],
            "line2": thumb["line2"],
            "stamp": episode["pattern"].upper(),
            "badge": {"big": f"{number:03d}", "small": "OF 150"},
            "code": thumb["code"],
            "code_file": "solution.py",
            "portrait": None if reel else STRIVER_PORTRAIT,
            # Full-video thumbnail: kicker, difficulty tag, example array and the takeaway line.
            **({} if reel else {
                "kicker": f"{SERIES}  ·  #{number:03d}",
                "tag": {"text": episode["difficulty"].upper(), "color": "good"},
                "array": thumb["array"],
                "takeaway": thumb["takeaway"],
                "line1": thumb["title1"],
                "line2": thumb["title2"],
            }),
        },
        "youtube": {
            "title": content.get("title", f"{title} | Striver 150 {short_id}"),
            "description": description,
            "tags": ["Striver 150", "DSA", "Python", title, episode["pattern"]],
        },
        "instagram": caption,
        # Every episode JSON carries its analytics tags; the format follows the version being built.
        "analytics": {**episode["analytics"], "format": "short" if reel else "long"},
    })


def render_episode(specs, versions, quality, workers):
    with TemporaryDirectory(prefix="vf-striver-") as temporary:
        for version in versions:
            spec = specs[version]
            spec_path = Path(temporary) / f"{Path(spec.output.folder).name}.json"
            spec_path.write_text(spec.model_dump_json(exclude_none=True), encoding="utf-8")
            # The compose renderer keys its work directory by the output folder basename.
            # Keep that basename unique across episodes as well as formats.
            build(spec_path, quality=quality, what={"video", "thumbnail", "metadata"}, jobs=workers)


def episode_files(spec):
    folder = ROOT / spec.output.folder
    video = folder / f"{spec.output.file_title}.mp4"
    return folder, video


@contextmanager
def episode_lock(folder: Path):
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / ".upload.lock").open("a") as lock:
        flock(lock, LOCK_EX)
        yield


def upload_episode(specs, privacy, destination, long_id=None):
    from dotenv import load_dotenv
    from videoforge import publishing

    load_dotenv(ROOT / ".env")
    full_folder, full_video = episode_files(specs["full"])
    reel_folder, reel_video = episode_files(specs["reel"])
    results = full_folder.parent / "publish_results.json"
    youtube = destination in {"youtube", "both"}
    instagram = destination in {"instagram", "both"}
    if instagram and privacy != "public":
        raise ValueError("Instagram publishing requires a public full YouTube video")
    if long_id and not re.fullmatch(r"[A-Za-z0-9_-]{11}", long_id):
        raise ValueError("--long-id must be the 11-character YouTube video ID")

    def metadata(folder):
        return json.loads((folder / "youtube_metadata.json").read_text(encoding="utf-8"))

    def upload_youtube(video, meta):
        return publishing.upload_youtube(
            video, title=meta["title"], description=meta["description"],
            tags=meta["tags"], category_id=meta["categoryId"], privacy=privacy,
        )

    with episode_lock(results.parent):
        state = json.loads(results.read_text(encoding="utf-8")) if results.exists() else {}

        def save():
            pending = results.with_suffix(".tmp")
            pending.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
            pending.replace(results)

        recorded_id = state.get("full_youtube")
        if recorded_id and long_id and recorded_id != long_id:
            raise ValueError("This episode already has a different full YouTube video ID")
        if state and state["privacy"] != privacy:
            raise ValueError(f"This episode was registered with {state['privacy']} YouTube visibility")

        upload_short = youtube and not state.get("reel_youtube")
        upload_reel = instagram and not state.get("reel_instagram")
        apply_thumbnail = (not (recorded_id or long_id) or (
            state.get("full_uploaded_here") and not state.get("full_thumbnail_applied")
        ))
        # Check pending local files before making any changes on either platform.
        reel_meta = metadata(reel_folder) if upload_short else None
        reel_caption = (reel_folder / "instagram_caption.txt").read_text(encoding="utf-8") if upload_reel else None
        for template in (reel_meta["description"] if reel_meta else None, reel_caption):
            if template is None:
                continue
            if template.count(LINK) != 1:
                raise ValueError(f"Reel metadata must contain exactly one {LINK} token")
        cover = reel_folder / f"{reel_video.stem}_cover_9x16.png"
        thumbnail = full_folder / "youtube_thumbnail_16x9.jpg"
        required = [reel_video] if upload_short or upload_reel else []
        if not (recorded_id or long_id):
            required.append(full_video)
        if apply_thumbnail:
            required.append(thumbnail)
        if upload_reel:
            required.append(cover)
        for path in required:
            if not path.is_file():
                raise FileNotFoundError(f"Missing {path}. Render this episode first.")

        video_id = recorded_id or long_id
        if not video_id:
            video_id = upload_youtube(full_video, metadata(full_folder))
        if not recorded_id:
            state.update(full_youtube=video_id, privacy=privacy, full_uploaded_here=not bool(long_id))
            save()
        url = f"https://www.youtube.com/watch?v={video_id}"
        print(f"Full video {url}", flush=True)
        if upload_short:
            reel_meta["description"] = reel_meta["description"].replace(LINK, url)
            state["reel_youtube"] = upload_youtube(reel_video, reel_meta)
            save()
        if upload_reel:
            state["reel_instagram"] = publishing.upload_instagram_reel(
                video_path=reel_video, caption=reel_caption.replace(LINK, url).strip(), cover_path=cover,
            )
            save()
        if apply_thumbnail:
            publishing.set_youtube_thumbnail(video_id, thumbnail)
            state["full_thumbnail_applied"] = True
            save()
        print(f"Upload results saved to {results}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    render = commands.add_parser("render", help="Build the full video and/or reel")
    render.add_argument("spec", type=Path)
    render.add_argument("--only", choices=("full", "reel", "both"), default="both")
    render.add_argument("--quality", choices=("preview", "final"), default="final")
    render.add_argument("--workers", type=int, default=3)
    verify = commands.add_parser("verify", help="Validate both formats and test the displayed code")
    verify.add_argument("spec", type=Path, help="An episode JSON or a directory containing episodes")
    upload = commands.add_parser("upload", help="Upload the full video, then its matching reel")
    upload.add_argument("spec", type=Path)
    upload.add_argument("--privacy", choices=("private", "unlisted", "public"), default="private")
    upload.add_argument("--destination", choices=("youtube", "instagram", "both"), default="youtube")
    upload.add_argument("--long-id", help="Use the ID of a full video already uploaded in YouTube Studio")
    args = parser.parse_args()
    if args.command == "verify":
        from engine.compose.verify import all_code

        paths = sorted(args.spec.glob("[0-9][0-9][0-9]_*.json")) if args.spec.is_dir() else [args.spec]
        if not paths:
            parser.error(f"No episode JSON files found in {args.spec}")
        for path in paths:
            episode = json.loads(path.read_text(encoding="utf-8"))
            print(path.name, flush=True)
            compose(episode, "reel")
            all_code(compose(episode, "full"))
        return
    episode = json.loads(args.spec.read_text(encoding="utf-8"))
    specs = {version: compose(episode, version) for version in ("full", "reel")}
    if args.command == "render":
        versions = tuple(specs) if args.only == "both" else (args.only,)
        render_episode(specs, versions, args.quality, args.workers)
    else:
        from videoforge.publishing import PublishingError
        try:
            upload_episode(specs, args.privacy, args.destination, args.long_id)
        except (OSError, ValueError, PublishingError) as exc:
            sys.exit(str(exc))


if __name__ == "__main__":
    main()
