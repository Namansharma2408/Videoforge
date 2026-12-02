from __future__ import annotations
from typing import Annotated, Literal, Any
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from engine.spec.analytics import AnalyticsTags
Id = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{1,47}$")]
AssetId = Annotated[str, StringConstraints(pattern=r"^(icon|illus|img|emoji|mascot|music|sfx):[a-z0-9_.-]+(/[a-z0-9_.-]+)?$")]
HexColor = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]
class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")
class Meta(Strict):
    title: str = Field(min_length=1, max_length=100)
    slug: Id
    language: Literal["en"] = "en"
    subject: Literal["english", "maths", "coding", "general"]
    level: Literal["beginner", "elementary", "intermediate"] = "beginner"
    description: str = Field(default="", max_length=5000)
    tags: list[str] = Field(default_factory=list, max_length=15)
    target_minutes: float | None = Field(default=None, gt=0, le=30)
    video_type: Literal["short_form", "long_form_tutorial"] = "short_form"
class Output(Strict):
    resolution: Literal["854x480", "1280x720", "1920x1080", "2560x1440", "3840x2160", "1080x1920", "1440x2560", "2160x3840"] = "1920x1080"
    fps: Literal[15,24,30,60] = 60
    formats: list[Literal["mp4","srt","vtt","thumbnail","chapters"]] = Field(default_factory=lambda: ["mp4","srt","thumbnail","chapters"])
    burn_captions: bool = False
class Theme(Strict):
    preset: Literal["bright_classroom","dark_code","chalkboard","paper_notes","neon_tech","midnight_technology","warm_classroom","modern_science","minimal_editorial","vibrant_explainer","premium_dark","crimson_noir","crimson_neon"] = "bright_classroom"
    overrides: dict[str, HexColor] = Field(default_factory=dict)
class Voice(Strict):
    provider: Literal["kokoro"] = "kokoro"
    voice_id: str = "af_heart"
    speed: float = Field(default=0.95, ge=0.8, le=1.15)
class VoiceOverride(Strict):
    """Per-scene voice override (multi-voice narration)."""
    provider: Literal["kokoro"] = "kokoro"
    voice_id: str = "af_heart"
    speed: float = Field(default=0.95, ge=0.8, le=1.15)
class MusicCfg(Strict):
    id: AssetId
    volume_db: float = Field(default=-24, ge=-40, le=-12)
    duck: bool = True
class AudioCfg(Strict):
    music: MusicCfg | None = None
    sfx: bool = True
    sfx_volume_db: float = Field(default=-18, ge=-30, le=-6)
class Mascot(Strict):
    id: AssetId
    enabled: bool = True
    position: Literal["bottom_right","bottom_left"] = "bottom_right"
class ThumbnailCfg(Strict):
    template: Literal["big_text_icon","split_compare","code_snippet"] = "big_text_icon"
    text: str = Field(max_length=40)
    icon: AssetId | None = None
    background_token: str = "bg_1"
    # Optional cover-specific copy used by external thumbnail generators.
    # These fields are deliberately part of the strict spec so a generated
    # cover can be driven by the same source JSON as the video.
    badge: str | None = Field(default=None, max_length=24)
    snippet: list[str] = Field(default_factory=list, max_length=5)
    # Path to a prepared cover image. When it exists it is used for the
    # poster card and the platform thumbnail instead of a generated one.
    image: str | None = None
class GlossaryItem(Strict):
    term: str
    defined_in: Id
class Transition(Strict):
    type: Literal["cut","crossfade","slide_push","wipe","zoom_through"] = "cut"
    duration: float = Field(default=0.4, ge=0.2, le=0.4)
class Background(Strict):
    style: Literal["plain","soft_grid","dots","gradient"] = "plain"
    color_token: str = "bg_1"
class Beat(Strict):
    id: Id
    at: dict[str, Any] | Literal["scene_start", "scene_end"]
    cue: str
    args: dict[str, Any] = Field(default_factory=dict)
    animation: str | None = None
    duration: float | None = Field(default=None, ge=0.15, le=4.0)
    lead: float | None = Field(default=None, ge=-0.5, le=0.5)
    sfx: AssetId | None = None
    @model_validator(mode="after")
    def one_anchor(self):
        if isinstance(self.at,str):
            if self.at not in {"scene_start","scene_end"}: raise ValueError("unsupported edge anchor")
            return self
        if len(self.at) != 1 and set(self.at) != {"after", "offset"}:
            raise ValueError("anchor must use exactly one supported shape")
        return self
class Scene(Strict):
    id: Id
    template: str
    chapter: str | None = Field(default=None, max_length=60)
    footer: str | None = Field(default=None, max_length=48)
    narration: str = Field(min_length=1, max_length=4000)
    voice: VoiceOverride | None = None
    content: dict[str, Any]
    beats: list[Beat] = Field(default_factory=list, max_length=40)
    transition_out: Transition = Field(default_factory=Transition)
    background: Background = Field(default_factory=Background)
    captions: bool = True
    lead_in: float | None = Field(default=None, ge=0.2, le=2.0)
    tail: float | None = Field(default=None, ge=0.4, le=3.0)
class PublishIndex(Strict):
    path: str = "data/output/uploading/index.csv"
    category: str
    slug: str
class PublishText(Strict):
    title: str = Field(default="", max_length=100)
    description: str = Field(default="", max_length=5000)
    tags: list[str] = Field(default_factory=list)
    caption: str = Field(default="", max_length=2200)
class PublishCover(BaseModel):
    """Cover made from a real video frame: blurred backdrop, the frame's visual band, pill + headline (`accent` words
    in the accent colour), kicker, footer and handle. `style` colours are [r, g, b]."""
    model_config = ConfigDict(extra="forbid")
    layout: Literal["frame_headline"] = "frame_headline"
    style: dict[str, Any]
    frame_t: float
    hero_band: tuple[float, float]
    badge: str
    headline: list[str]
    accent: list[str] = Field(default_factory=list)
    kicker: str = ""
    footer: str
    handle: str
class Publish(Strict):
    """Upload package built by `python main.py pack SPEC` from a finished render (engine/compose/pack.py)."""
    folder: str
    source: str = ""                # render output folder holding the mp4 (default: folder itself)
    file_title: str
    index: PublishIndex | None = None
    youtube: PublishText
    instagram: PublishText
    cover: PublishCover
class VideoSpec(Strict):
    spec_version: Literal["1.0"]
    meta: Meta
    output: Output = Field(default_factory=Output)
    theme: Theme = Field(default_factory=Theme)
    voice: Voice = Field(default_factory=Voice)
    audio: AudioCfg = Field(default_factory=AudioCfg)
    mascot: Mascot | None = None
    thumbnail: ThumbnailCfg
    glossary: list[GlossaryItem] = Field(default_factory=list)
    scenes: list[Scene] = Field(min_length=1, max_length=60)
    publish: Publish | None = None
    analytics: AnalyticsTags                     # required: tags for view analytics (engine/spec/analytics.py)

    @model_validator(mode="after")
    def short_form_narration_budget(self):
        """Short-form reels keep the tight per-scene narration budget.

        Long-form tutorials need several minutes of narration per scene, so
        the reel-sized limit only applies to the default short-form spec.
        """
        if self.meta.video_type == "short_form":
            for scene in self.scenes:
                if len(scene.narration) > 900:
                    raise ValueError(
                        "short-form scenes are limited to 900 characters of narration; "
                        "set meta.video_type to 'long_form_tutorial' for long-form scripts"
                    )
        return self
