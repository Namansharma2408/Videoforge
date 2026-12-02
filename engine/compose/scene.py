"""Manim entry point for one compose segment.

engine/compose/build.py writes a plan JSON per segment and runs
    manim render engine/compose/scene.py ComposeSegment   (COMPOSE_PLAN=<plan.json>)
The plan carries the resolved moments (seconds from segment start), palette, fonts, header
chrome and the segment's own data. The chrome (header, progress bar, footer) is identical at
segment edges, so cuts between segments are invisible.
"""
from __future__ import annotations

import importlib
import json
import os
import sys
from pathlib import Path

from manim import BOLD, DOWN, LEFT, RIGHT, Dot, FadeIn, FadeOut, ImageMobject, Line, RoundedRectangle, Scene, VGroup, config

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine.compose import kit as K  # noqa: E402

PLAN = json.loads(Path(os.environ["COMPOSE_PLAN"]).read_text(encoding="utf-8"))
REEL = PLAN.get("format") == "reel_9x16"
_W = int(os.environ.get("COMPOSE_W", "1080" if REEL else "1920"))
config.pixel_width = _W
config.pixel_height = int(os.environ.get("COMPOSE_H", str(_W * 16 // 9 if REEL else _W * 9 // 16)))
config.frame_width = 9 if REEL else 16
config.frame_height = 16 if REEL else 9
config.frame_rate = int(os.environ.get("COMPOSE_FPS", "30"))
K.setup(PLAN)
config.background_color = K.C["bg"]

HEADER_Y = 3.88
BAR_Y = -4.3
L, R = -7.55, 7.55
# 9:16 reel: header + section at the top, captions above the platform UI, content in y -3.9 .. 6.0
REEL_HEADER_Y, REEL_SECTION_Y, REEL_BAR_Y, REEL_CAPTION_Y = 7.15, 6.45, 7.92, -4.75
RL, RR = -4.1, 4.1


class ComposeSegment(Scene):
    # ------------------------------------------------------------ timing helpers for components
    def at(self, t: float):
        dt = t - self.renderer.time
        if dt > 1 / 60:
            self.wait(dt)

    def m(self, name: str, default: float | None = None) -> float:
        """Time of a moment (see components/__init__.py)."""
        if name in PLAN["moments"]:
            return PLAN["moments"][name]
        if default is not None:
            return default
        raise KeyError(f"{PLAN['kind']}: no narration line or cue for moment {name!r}")

    def has(self, name: str) -> bool:
        return name in PLAN["moments"]

    def end_of(self, line_id: str) -> float:
        return PLAN["line_ends"][line_id]

    def leave(self, *mobs):
        self.at(PLAN["total"] - 0.45)
        self.play(FadeOut(VGroup(*mobs), shift=LEFT * 0.3), run_time=0.4)

    # ------------------------------------------------------------ chrome
    def chrome(self, first: bool):
        P, hd = PLAN, PLAN["header"]
        static = VGroup()
        brand = K.pill(hd["pill"], size=22).move_to([0, HEADER_Y, 0]).align_to([L, 0, 0], LEFT)
        static.add(brand)
        last = brand
        if hd.get("title"):
            last = K.T(hd["title"], 26, "text", BOLD).next_to(brand, RIGHT, buff=0.3)
            static.add(last)
        if hd.get("badge"):
            bcol = K.col(hd["badge"]["color"])
            bt = K.T(hd["badge"]["text"], 18, bcol, "HEAVY")
            box = RoundedRectangle(corner_radius=0.18, width=bt.width + 0.36, height=0.36, fill_opacity=0,
                                   stroke_color=bcol, stroke_width=2)
            static.add(VGroup(box, bt.move_to(box)).next_to(last, RIGHT, buff=0.25))
        anchor_x = R
        if hd.get("right"):
            right = K.T(hd["right"], 22, "muted", BOLD).move_to([0, HEADER_Y, 0]).align_to([R, 0, 0], RIGHT)
            static.add(right)
            anchor_x = right.get_left()[0] - 0.45
        sec = K.T(P["label"], 22, "text", "HEAVY").move_to([0, HEADER_Y, 0]).align_to([anchor_x, 0, 0], RIGHT)
        tick = Dot(radius=0.06, color=K.C["accent"]).next_to(sec, LEFT, buff=0.18)

        track = Line([L, BAR_Y, 0], [R, BAR_Y, 0], stroke_color=K.C["bar_track"], stroke_width=5)
        bar = Line([L, BAR_Y, 0], [L + 0.01, BAR_Y, 0], stroke_color=K.C["accent"], stroke_width=5)
        off, grand = P["offset"], P["grand_total"]

        def upd(mob):
            frac = min(1.0, max(0.001, (off + self.renderer.time) / grand))
            mob.put_start_and_end_on([L, BAR_Y, 0], [L + (R - L) * frac, BAR_Y, 0])

        bar.add_updater(upd)
        ticks = VGroup(*[Line([L + (R - L) * f, BAR_Y - 0.09, 0], [L + (R - L) * f, BAR_Y + 0.09, 0],
                              stroke_color="#55555E", stroke_width=2) for f in P["chapter_fracs"][1:]])
        handle = K.M(P["handle"], 17, "muted").move_to([0, BAR_Y + 0.3, 0]).align_to([L, 0, 0], LEFT)
        chap = K.T(P["chapter"], 17, "muted", BOLD).move_to([0, BAR_Y + 0.3, 0]).align_to([R, 0, 0], RIGHT)
        static.add(track, ticks, handle)
        self.bar = bar
        self.add(track, bar)
        if first:
            self.play(FadeIn(static, shift=DOWN * 0.1), FadeIn(VGroup(sec, tick, chap)), run_time=0.5)
        else:
            self.add(static)
            self.play(FadeIn(VGroup(sec, tick), shift=LEFT * 0.15), FadeIn(chap), run_time=0.35)

    def reel_chrome(self, first: bool):
        P, hd = PLAN, PLAN["header"]
        static = VGroup()
        brand = K.pill(hd["pill"], size=24).move_to([0, REEL_HEADER_Y, 0]).align_to([RL, 0, 0], LEFT)
        static.add(brand)
        last = brand
        if hd.get("title"):
            last = K.T(hd["title"], 28, "text", BOLD).next_to(brand, RIGHT, buff=0.25)
            static.add(last)
        if hd.get("badge"):
            bcol = K.col(hd["badge"]["color"])
            bt = K.T(hd["badge"]["text"], 19, bcol, "HEAVY")
            box = RoundedRectangle(corner_radius=0.18, width=bt.width + 0.36, height=0.38, fill_opacity=0,
                                   stroke_color=bcol, stroke_width=2)
            static.add(VGroup(box, bt.move_to(box)).next_to(last, RIGHT, buff=0.22))
        if static.width > RR - RL:
            static.scale_to_fit_width(RR - RL).align_to([RL, 0, 0], LEFT)
        tick = Dot(radius=0.07, color=K.C["accent"])
        sec = VGroup(tick, K.T(P["label"], 24, "muted", "HEAVY")).arrange(RIGHT, buff=0.18)
        sec.move_to([0, REEL_SECTION_Y, 0]).align_to([RL, 0, 0], LEFT)
        handle = K.M(P["handle"], 20, "muted").move_to([0, -7.35, 0])
        static.add(handle)
        xl, xr = -4.5, 4.5
        track = Line([xl, REEL_BAR_Y, 0], [xr, REEL_BAR_Y, 0], stroke_color=K.C["bar_track"], stroke_width=7)
        bar = Line([xl, REEL_BAR_Y, 0], [xl + 0.01, REEL_BAR_Y, 0], stroke_color=K.C["accent"], stroke_width=7)
        off, grand = P["offset"], P["grand_total"]

        def upd(mob):
            frac = min(1.0, max(0.001, (off + self.renderer.time) / grand))
            mob.put_start_and_end_on([xl, REEL_BAR_Y, 0], [xl + (xr - xl) * frac, REEL_BAR_Y, 0])

        bar.add_updater(upd)
        self.bar = bar
        self.add(track, bar)
        self.captions()
        if first:
            self.play(FadeIn(static, shift=DOWN * 0.1), FadeIn(sec), run_time=0.45)
        else:
            self.add(static)
            self.play(FadeIn(sec, shift=RIGHT * 0.15), run_time=0.3)

    def captions(self):
        """Burned-in captions: one short chunk at a time, switched by an updater on scene time."""
        chunks = PLAN.get("captions") or []
        if not chunks:
            return
        mobs = VGroup()
        for c in chunks:
            t = K.T(c["text"], 44, "text", "HEAVY")
            if t.width > 8.0:
                t.scale_to_fit_width(8.0)
            box = RoundedRectangle(corner_radius=0.2, width=t.width + 0.6, height=t.height + 0.42, fill_color="#000000",
                                   fill_opacity=0.72, stroke_width=0)
            mobs.add(VGroup(box, t.move_to(box)).move_to([0, REEL_CAPTION_Y, 0]))

        # a chunk shows until the next one starts (or briefly past its end), never two at once
        until = [min(c["end"] + 0.12, nxt["start"]) for c, nxt in zip(chunks, chunks[1:])] + [chunks[-1]["end"] + 0.12]

        def upd(group):
            now = self.renderer.time
            for c, u, m in zip(chunks, until, group):
                on = c["start"] <= now < u
                m.set_opacity(1 if on else 0)
                m[0].set_fill(opacity=0.72 if on else 0)

        mobs.add_updater(upd)
        upd(mobs)
        self.add_foreground_mobject(mobs)

    def construct(self):
        if REEL:
            self.add(ImageMobject(PLAN["bg_path"]).scale_to_fit_height(16))
            self.reel_chrome(first=PLAN["index"] == 0)
        else:
            self.add(ImageMobject(PLAN["bg_path"]).scale_to_fit_height(9))
            self.chrome(first=PLAN["index"] == 0)
        importlib.import_module(f"engine.compose.components.{PLAN['kind']}").play(self, PLAN)
        self.at(PLAN["total"] - 0.02)
        self.bar.clear_updaters()
