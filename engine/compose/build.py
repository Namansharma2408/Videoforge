"""Build a compose spec (spec_version "2.0") into a finished upload folder.

    build(spec_path, quality="final")    # video + captions + chapters + metadata + thumbnail + story
    build(spec_path, quality="preview")  # reduced-size review copy in data/work/compose/<folder>_preview
    build(spec_path, what={"thumbnail", "metadata"})   # just those parts

The spec's `renderer` picks the engine feature that draws the picture (see renderers/__init__.py);
everything around it (thumbnail, captions, chapters, YouTube/Instagram text, upload index, Story)
is shared. A copy of the spec is written to <folder>/source_spec.json.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from engine.compose import renderers
from engine.compose.schema import ComposeSpec, load_spec

ROOT = Path(__file__).resolve().parents[2]
PARTS = {"video", "thumbnail", "metadata", "story"}


def log(msg):
    print(msg, flush=True)


def build(spec_path: str | Path, quality: str = "final", what: set[str] | None = None, jobs: int = 4,
          kinds: set[str] | None = None, smoke: bool = False, stills: bool = False) -> Path:
    spec_path = Path(spec_path)
    spec = load_spec(spec_path)
    what = set(what or PARTS)
    preview = quality in ("preview", "draft")
    folder = ROOT / spec.output.folder
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copy2(spec_path, folder / "source_spec.json")
    if not spec.has_video:      # story-only spec
        return _story(spec, preview) if "story" in what and spec.story else folder

    work = ROOT / "data/work/compose" / (folder.name + ("_preview" if preview else ""))
    work.mkdir(parents=True, exist_ok=True)
    ctx = renderers.Ctx(root=ROOT, folder=folder, work=work, preview=preview, what=what, jobs=jobs, kinds=kinds,
                        smoke=smoke, stills=stills)
    mod = renderers.load(spec.renderer)
    out = mod.run(spec, ctx)
    if not preview and not kinds and not smoke and not stills and "video" in what and spec.story and "story" in what:
        _story(spec, False)
    log(f"DONE {out}")
    return out


def _story(spec: ComposeSpec, preview: bool) -> Path:
    from engine.compose.story import build_story
    out = build_story(spec, ROOT, preview=preview)
    log(f"story written {out}")
    return out
