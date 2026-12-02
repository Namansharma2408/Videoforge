"""Strict schema for compose specs (spec_version "2.0").

Top-level blocks are fixed models (extra keys are rejected). A segment's own data is free-form,
but every `kind` declares the keys it needs in components.REGISTRY, so a typo or a missing field
fails validation before anything renders.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from engine.compose.components import REGISTRY
from engine.spec.analytics import AnalyticsTags


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


DEFAULT_COLORS = {
    "bg": "#070708", "panel": "#121215", "panel2": "#17171B", "edge": "#2E2E36", "panel_edge": "#2A1A1D",
    "accent": "#FF2D46", "accent_deep": "#B3001B", "text": "#F5F5F7", "muted": "#9A9AA3", "dim": "#3A3A42",
    "good": "#2BD576", "good_deep": "#0E3B24", "warm": "#FFC9A3", "orange": "#FF8A3D", "warn": "#FFB020",
    "bar_track": "#24242A", "ink": "#06140C",
}
DEFAULT_SYNTAX = {
    "keyword": "#FF4D63", "builtin": "#FF8A3D", "number": "#FF8A3D", "string": "#9BE3B0", "comment": "#8A8A94",
    "self": "#F7A3B0", "def_name": "#FFC9A3", "operator": "#F7A3B0", "punct": "#8A8A94", "plain": "#F5F5F7",
    "tag": "#FF2D46", "attr": "#F7A3B0", "value": "#FFC9A3", "entity": "#FF8A3D",
}
FONT_DIR = "/usr/share/fonts"
DEFAULT_FONT_FILES = {
    "black": f"{FONT_DIR}/Fira_Sans/FiraSans-Black.ttf", "xbold": f"{FONT_DIR}/Fira_Sans/FiraSans-ExtraBold.ttf",
    "bold": f"{FONT_DIR}/Fira_Sans/FiraSans-Bold.ttf", "semi": f"{FONT_DIR}/Fira_Sans/FiraSans-SemiBold.ttf",
    "med": f"{FONT_DIR}/Fira_Sans/FiraSans-Medium.ttf", "mono": f"{FONT_DIR}/TTF/JetBrainsMonoNerdFontMono-Regular.ttf",
    "mono_bold": f"{FONT_DIR}/TTF/JetBrainsMonoNerdFont-Bold.ttf",
    "reg": f"{FONT_DIR}/Fira_Sans/FiraSans-Regular.ttf", "light": f"{FONT_DIR}/Fira_Sans/FiraSans-Light.ttf",
    "serif_i": f"{FONT_DIR}/gnu-free/FreeSerifItalic.otf", "serif_bi": f"{FONT_DIR}/gnu-free/FreeSerifBoldItalic.otf",
    "serif_b": f"{FONT_DIR}/gnu-free/FreeSerifBold.otf",
}


class Badge(Strict):
    text: str
    color: str = "good"          # colour token or #hex


class Header(Strict):
    pill: str                    # e.g. "LEETCODE"
    title: str = ""              # e.g. "#1  Two Sum"
    badge: Badge | None = None
    right: str = ""              # optional text at the far right of the header


class Fonts(Strict):
    sans: str = "Fira Sans"
    mono: str = "JetBrainsMono Nerd Font Mono"
    files: dict[str, str] = Field(default_factory=dict)  # PIL font files (thumbnail, story)


class Background(Strict):
    grid: bool = True
    glow: bool = True
    edge: bool = True


class Brand(Strict):
    colors: dict[str, str] = Field(default_factory=dict)
    syntax: dict[str, str] = Field(default_factory=dict)
    fonts: Fonts = Field(default_factory=Fonts)
    handle: str = "@coding_cinema.py"
    header: Header | None = None
    background: Background = Field(default_factory=Background)

    def palette(self) -> dict[str, str]:
        return {**DEFAULT_COLORS, **self.colors}

    def syntax_palette(self) -> dict[str, str]:
        return {**DEFAULT_SYNTAX, **self.syntax}

    def font_files(self) -> dict[str, str]:
        return {**DEFAULT_FONT_FILES, **self.fonts.files}


class Pack(Strict):
    """Row appended to an upload index (data/output/uploading/index.csv) after a final build."""
    index: str = "data/output/uploading/index.csv"
    category: str
    slug: str


class Output(Strict):
    folder: str                  # e.g. data/output/long_form_youtube/007_leetcode_01_two_sum
    file_title: str = ""         # MP4 name; required when the spec renders a video
    fps: Literal[24, 30, 60] = 30
    captions_name: str = "captions_en"   # <name>.srt / <name>.vtt
    chapters_style: Literal["m:ss", "mm:ss"] = "m:ss"
    pack: Pack | None = None


class Voice(Strict):
    id: str = "af_heart"
    speed: float = Field(default=1.0, ge=0.7, le=1.3)
    pronounce: list[tuple[str, str]] = Field(default_factory=list)   # caption spelling -> spoken text


class Music(Strict):
    """style "pulse" is a soft sub-bass thump on every beat at a fixed `gain` (no ducking); "pad" is a
    soft Am-F-C-G synth pad ducked under the voice; "none" disables the bed. The other styles come from engine/audio/music_gen.py."""
    style: Literal["house", "trap", "synthwave", "cinematic", "pulse", "pad", "none"] = "synthwave"
    seed: int = 0
    level_db: float = Field(default=-24.0, ge=-40, le=-12)
    duck_db: float = Field(default=8.0, ge=0, le=20)
    gain: float = Field(default=0.10, ge=0, le=1)      # pulse only
    intro: float | None = None                         # music_gen intro length (s)


class Timing(Strict):
    lead: float = 0.6            # silence before a segment's first line
    gap: float = 0.32            # between narration lines
    tail: float = 1.0            # after a segment's last line


class Solution(Strict):
    language: Literal["python"] = "python"
    code: list[str]
    entry: str                   # method on class Solution
    harness: list[str] = Field(default_factory=list)   # test adapter for stateful examples
    tests: list[dict[str, Any]] = Field(default_factory=list)   # [{"args": [...], "out": "[0, 1]"}] checked by verify


class Line(Strict):
    id: str
    say: str = Field(min_length=1, max_length=600)
    hl: list[int] = Field(default_factory=list)       # code_walkthrough: 1-based lines to highlight
    note: list[str] = Field(default_factory=list)     # code_walkthrough: side note
    hold: float = Field(default=0.0, ge=0, le=60)     # the line occupies at least this many seconds (e.g. code on screen)


class Segment(BaseModel):
    model_config = ConfigDict(extra="allow")          # component data; checked against REGISTRY
    kind: str
    label: str
    chapter: str
    lines: list[Line] = Field(min_length=1)
    cues: dict[str, str] = Field(default_factory=dict)  # moment -> "line_id" or "line_id+1.5"

    @model_validator(mode="after")
    def known_kind(self):
        if self.kind not in REGISTRY:
            raise ValueError(f"unknown segment kind {self.kind!r}; available: {', '.join(sorted(REGISTRY))}")
        data = self.model_extra or {}
        missing = [k for k in REGISTRY[self.kind]["requires"] if k not in data]
        if missing:
            raise ValueError(f"segment {self.kind!r} needs {missing}")
        ids = [ln.id for ln in self.lines]
        if len(set(ids)) != len(ids):
            raise ValueError(f"segment {self.kind!r} has duplicate line ids")
        for moment, ref in self.cues.items():
            if ref.split("+")[0] not in ids:
                raise ValueError(f"segment {self.kind!r} cue {moment!r} points at unknown line {ref!r}")
        return self


THUMB_LAYOUTS = {
    # layout: required keys (see engine/compose/artwork.py and the renderers)
    "headline_code": ["pill", "line1"],          # 16:9 headline + rotated code card + badge
    "lesson_portrait": ["line1", "portrait"],    # 16:9 headline + array strip + cut-out portrait panel
    "headline_code_9x16": ["pill", "line1"],     # reel cover: headline, code window, badge, stamp
    "quiz_cover_9x16": ["pill", "lines"],        # quiz reel cover: headline, code window, 2x2 options
    "quiz_score_16x9": ["pill", "line1", "line2", "stamp", "chips"],   # long quiz: headline + code card + score badge
    "top5_cover_9x16": [],                       # top 5 reel cover (built from the top5 block)
    "documentary_people": ["kicker", "big", "line", "tag"],   # cut-out people + big number
}


class ThumbnailPortrait(Strict):
    photo: str
    name: str
    role: str


class Thumbnail(BaseModel):
    model_config = ConfigDict(extra="allow")
    layout: str = "headline_code"
    pill: str = ""
    line1: str = ""
    line2: str = ""
    stamp: str = ""
    badge: dict[str, str] = Field(default_factory=dict)     # {"big": "#1", "small": "LEETCODE"}
    code: list[str] = Field(default_factory=list)
    code_file: str = ""
    language: Literal["python", "cpp", "java", "html", "css", "auto"] = "python"
    portrait: ThumbnailPortrait | None = None

    @model_validator(mode="after")
    def layout_known(self):
        if self.layout not in THUMB_LAYOUTS:
            raise ValueError(f"unknown thumbnail layout {self.layout!r}; available: {', '.join(THUMB_LAYOUTS)}")
        data = {**self.model_dump(), **(self.model_extra or {})}
        missing = [k for k in THUMB_LAYOUTS[self.layout] if not data.get(k)]
        if missing:
            raise ValueError(f"thumbnail layout {self.layout!r} needs {missing}")
        return self

    def get(self, key, default=None):
        return (self.model_extra or {}).get(key, getattr(self, key, default))


class StoryBeat(Strict):
    num: str = ""
    lines: list[str]
    code: list[str] = Field(default_factory=list)
    file: str = ""
    photo: str = ""
    focus: tuple[float, float] = (0.5, 0.45)


class Story(Strict):
    badge: str = "NEW ON YOUTUBE"
    date: str
    hook_lines: list[str]
    hook_code: list[str] = Field(default_factory=list)
    hook_file: str = ""
    hook_photo: str = ""
    hook_focus: tuple[float, float] = (0.5, 0.45)
    big: str
    stamp: str
    beats_label: str
    beats: list[StoryBeat] = Field(min_length=3, max_length=3)
    cta_kicker: str
    cta_head: str
    video_title: str
    video_sub: str
    cta_pill: str = "WATCH NOW • LINK IN BIO"
    accent: str = "#F5B83D"
    language: Literal["python", "cpp", "java", "html", "css", "auto"] = "auto"
    photos_dir: str = "assets/images/history"
    music: Literal["house", "trap", "synthwave", "cinematic"] = "synthwave"
    seed: int = 0
    ask: str = "Which part surprised you most? Tell me in the comments 👇"   # YouTube community post question

    @model_validator(mode="after")
    def hook_source(self):
        if not self.hook_code and not self.hook_photo:
            raise ValueError("story needs hook_code or hook_photo")
        for b in self.beats:
            if not b.code and not b.photo:
                raise ValueError("every story beat needs code or photo")
        return self


class YouTube(Strict):
    title: str = Field(max_length=100)
    description: str = Field(max_length=4900)   # placeholders: {chapters} {youtube} {instagram} + renderer extras
    tags: list[str] = Field(default_factory=list)
    category_id: str = "27"

    @model_validator(mode="after")
    def no_angle_brackets(self):
        if "<" in self.title or ">" in self.title:
            raise ValueError("YouTube rejects < and > in titles")
        if sum(len(t) + 1 for t in self.tags) > 500:
            raise ValueError("YouTube tags exceed 500 characters")
        return self


class Instagram(Strict):
    caption: str                 # placeholders: {youtube} {instagram} + renderer extras


RENDERERS = {
    # renderer: (content block it reads, formats it supports)
    "segments": ("segments", {"long_16x9", "reel_9x16"}),
    "quiz_reel": ("quiz", {"reel_9x16"}),
    "quiz_long": ("quiz", {"long_16x9"}),
    "top5_reel": ("top5", {"reel_9x16"}),
    "documentary": ("documentary", {"long_16x9"}),
}


class ComposeSpec(Strict):
    spec_version: Literal["2.0"]
    renderer: Literal["segments", "quiz_reel", "quiz_long", "top5_reel", "documentary"] = "segments"
    format: Literal["long_16x9", "reel_9x16"] = "long_16x9"
    output: Output
    brand: Brand = Field(default_factory=Brand)
    voice: Voice = Field(default_factory=Voice)
    music: Music = Field(default_factory=Music)
    timing: Timing = Field(default_factory=Timing)
    solution: Solution | None = None
    segments: list[Segment] = Field(default_factory=list)
    quiz: dict[str, Any] | None = None           # quiz_reel / quiz_long content
    top5: dict[str, Any] | None = None           # top5_reel content
    documentary: dict[str, Any] | None = None    # documentary content (chapters -> scenes)
    thumbnail: Thumbnail | None = None
    story: Story | None = None
    youtube: YouTube | None = None
    instagram: Instagram | None = None
    analytics: AnalyticsTags                     # required: tags for view analytics (engine/spec/analytics.py)

    @property
    def has_video(self) -> bool:
        block = RENDERERS[self.renderer][0]
        return bool(getattr(self, block))

    @model_validator(mode="after")
    def video_needs(self):
        block, formats = RENDERERS[self.renderer]
        expected = "short" if self.format == "reel_9x16" else "long"
        if self.has_video and self.analytics.format != expected:
            raise ValueError(f"analytics.format must be {expected!r} for format {self.format!r}")
        if self.has_video:
            if self.format not in formats:
                raise ValueError(f"renderer {self.renderer!r} supports formats {sorted(formats)}, not {self.format!r}")
            if not self.output.file_title:
                raise ValueError("output.file_title is required when the spec renders a video")
            if self.renderer == "segments" and self.brand.header is None:
                raise ValueError("brand.header is required for the segments renderer")
            if self.renderer == "segments":
                for seg in self.segments:
                    fmts = REGISTRY[seg.kind].get("formats", ("long_16x9",))
                    if self.format not in fmts:
                        raise ValueError(f"segment kind {seg.kind!r} is for {', '.join(fmts)}, not {self.format}")
            from engine.compose.renderers import REQUIRES
            data = getattr(self, block)
            if isinstance(data, dict):
                missing = [k for k in REQUIRES.get(self.renderer, []) if k not in data]
                if missing:
                    raise ValueError(f"{block} block for renderer {self.renderer!r} needs {missing}")
        for other, (blk, _) in RENDERERS.items():
            if blk != block and blk != "segments" and getattr(self, blk) is not None:
                raise ValueError(f"{blk!r} block is only read by renderer {other!r}")
        if self.renderer != "segments" and self.segments:
            raise ValueError("segments are only read by the segments renderer")
        if not self.has_video and self.story is None:
            raise ValueError("spec has nothing to build: add video content and/or a story")
        return self


def is_compose_spec(path: str | Path) -> bool:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8")).get("spec_version") == "2.0"
    except (OSError, ValueError, AttributeError):
        return False


def load_spec(path: str | Path) -> ComposeSpec:
    return ComposeSpec.model_validate_json(Path(path).read_text(encoding="utf-8"))
