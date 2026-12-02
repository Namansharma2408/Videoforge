"""Manim scene for the quiz_reel renderer (9:16): question + code -> options -> countdown -> reveal ->
explanation -> up next, with burned-in captions and a progress bar.

engine/compose/renderers/quiz_reel.py writes the plan (COMPOSE_PLAN). All timings are seconds from
the start of the reel; colours, fonts and code language come from the spec.
"""
from __future__ import annotations

import json
import os
import re

import sys
from pathlib import Path

from manim import *  # noqa: F403

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine.compose import syntax  # noqa: E402

PLAN = json.loads(open(os.environ["COMPOSE_PLAN"], encoding="utf-8").read())
config.pixel_width = int(os.environ.get("COMPOSE_W", "1080"))
config.pixel_height = int(os.environ.get("COMPOSE_H", "1920"))
config.frame_width = 9
config.frame_height = 16
config.frame_rate = int(os.environ.get("COMPOSE_FPS", "30"))

_C, _SYN = PLAN["palette"], PLAN["syntax"]
config.background_color = _C["bg"]
RED = _C["accent"]
RED_DEEP = _C["accent_deep"]
WHITE_ = _C["text"]
MUTED = _C["muted"]
PANEL = _C["panel"]
PANEL_EDGE = _C["panel_edge"]
GREEN_OK = _C["good"]
SANS = PLAN["fonts"]["sans"]
MONO = PLAN["fonts"]["mono"]
LANG = PLAN.get("language", "auto")
LB = PLAN["labels"]
COUNT = int(PLAN.get("countdown_seconds", 3))


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def highlight(line: str) -> str:
    return "".join(f'<span foreground="{col}">{esc(tok).replace(" ", "\u00a0")}</span>' for tok, col in syntax.tokens(line, LANG, _SYN))


def code_block(lines: list[str], max_w: float, size: float = 30) -> VGroup:
    rows = VGroup(*[MarkupText(highlight(l.lstrip()) if l.strip() else " ", font=MONO, font_size=size) for l in lines])
    rows.arrange(DOWN, aligned_edge=LEFT, buff=0.22)
    cw = MarkupText("MMMMMMMMMM", font=MONO, font_size=size).width / 10
    for r, l in zip(rows, lines):
        r.shift(RIGHT * cw * (len(l) - len(l.lstrip())))
    if rows.width > max_w:
        rows.scale_to_fit_width(max_w)
    return rows


def window(lines, filename, width=7.9, size=30):
    body = code_block(lines, width - 0.9, size)
    h = body.height + 1.35
    box = RoundedRectangle(corner_radius=0.22, width=width, height=h, fill_color=PANEL, fill_opacity=1,
                           stroke_color=PANEL_EDGE, stroke_width=3)
    bar_y = box.get_top()[1] - 0.36
    dots = VGroup(*[Dot(radius=0.075, color=c) for c in ("#FF5F57", "#FEBC2E", "#28C840")]).arrange(RIGHT, buff=0.14)
    dots.move_to([box.get_left()[0] + 0.55, bar_y, 0])
    fname = Text(filename, font=MONO, font_size=20, color=MUTED).move_to([0, bar_y, 0]).align_to(box, RIGHT).shift(LEFT * 0.35)
    sep = Line([box.get_left()[0], bar_y - 0.3, 0], [box.get_right()[0], bar_y - 0.3, 0], stroke_color=PANEL_EDGE, stroke_width=2)
    body.next_to(sep, DOWN, buff=0.32).align_to(box, LEFT).shift(RIGHT * 0.45)
    return VGroup(box, dots, fname, sep, body)


def wrap_text(text: str, font_size: float, width: float, weight=BOLD, color=WHITE_, font=SANS) -> VGroup:
    words = text.split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if Text(trial, font=font, font_size=font_size, weight=weight).width > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = trial
    lines.append(cur)
    g = VGroup(*[Text(l, font=font, font_size=font_size, weight=weight, color=color) for l in lines])
    return g.arrange(DOWN, buff=0.14)


def option_row(letter: str, text: str, width=7.9, height=1.1) -> VGroup:
    box = RoundedRectangle(corner_radius=0.2, width=width, height=height, fill_color=PANEL, fill_opacity=1,
                           stroke_color="#33333A", stroke_width=3)
    bs = min(0.78, height - 0.3)
    badge = RoundedRectangle(corner_radius=0.14, width=bs, height=bs, fill_color="#1E1E23", fill_opacity=1,
                             stroke_width=0).move_to(box.get_left() + RIGHT * (0.2 + bs / 2))
    let = Text(letter, font=SANS, font_size=36, weight=BOLD, color=WHITE_).move_to(badge)
    mono = any(c in text for c in "<>") or "  " in text
    if mono:
        label = MarkupText(esc(text).replace(" ", " "), font=MONO, font_size=36, color=WHITE_)
    else:
        label = Text(text, font=SANS, font_size=36, weight="MEDIUM", color=WHITE_, disable_ligatures=True)
    if label.width > width - 1.6:
        label.scale_to_fit_width(width - 1.6)
    label.next_to(badge, RIGHT, buff=0.35)
    return VGroup(box, badge, let, label)


class QuizReel(Scene):
    def swap_chap(self, label):
        new = Text(label, font=SANS, font_size=20, weight=BOLD, color=RED).move_to(self.chap).align_to([3.95, 0, 0], RIGHT)
        anim = FadeTransform(self.chap, new)
        self.chap = new
        return anim

    def at(self, t: float):
        dt = t - self.renderer.time
        if dt > 1 / 60:
            self.wait(dt)

    def construct(self):
        P = PLAN
        total = P["total"]

        bg = ImageMobject(P["bg_path"]).scale_to_fit_height(16)
        self.add(bg)

        # ---------- persistent chrome ----------
        pill_txt = Text(P["pill"], font=SANS, font_size=24, weight=BOLD, color=WHITE_)
        pill = RoundedRectangle(corner_radius=0.27, width=pill_txt.width + 0.7, height=0.56,
                                fill_color=RED, fill_opacity=1, stroke_width=0)
        pill_g = VGroup(pill, pill_txt.move_to(pill)).move_to([0, 0, 0]).to_edge(UP, buff=0.95).align_to([-3.95, 0, 0], LEFT)

        chap = Text(LB["hook"], font=SANS, font_size=20, weight=BOLD, color=MUTED)
        chap.move_to(pill_g).align_to([3.95, 0, 0], RIGHT)
        self.chap = chap

        footer = Text(P["footer"], font=SANS, font_size=19, weight=BOLD, color=MUTED).move_to([0, -7.05, 0])
        track = Line([-3.95, -7.45, 0], [3.95, -7.45, 0], stroke_color="#2A2A30", stroke_width=6)
        bar = Line([-3.95, -7.45, 0], [-3.94, -7.45, 0], stroke_color=RED, stroke_width=6)
        knob = Dot(radius=0.09, color=WHITE_).move_to(bar.get_end())

        def upd_bar(m):
            frac = min(1.0, max(0.002, self.renderer.time / total))
            m.put_start_and_end_on([-3.95, -7.45, 0], [-3.95 + 7.9 * frac, -7.45, 0])

        bar.add_updater(upd_bar)
        knob.add_updater(lambda m: m.move_to(bar.get_end()))

        # captions
        caps = P["captions"]
        cap_state = {"i": -2}
        caption = VGroup()

        def upd_caption(m):
            t = self.renderer.time
            idx = -1
            for i, c in enumerate(caps):
                if c["start"] <= t < c["end"]:
                    idx = i
                    break
            if idx == cap_state["i"]:
                return
            cap_state["i"] = idx
            if idx < 0:
                m.become(VGroup())
                return
            words = caps[idx]["text"]
            g = wrap_text(words, 34, 7.6, weight=BOLD)
            if caps[idx].get("accent"):
                g.set_color(RED)
            g.move_to([0, -6.15, 0])
            m.become(g)

        caption.add_updater(upd_caption)

        self.add(track, bar, knob, footer, caption)
        self.play(FadeIn(pill_g, shift=DOWN * 0.2), FadeIn(chap), run_time=0.35)

        # ---------- HOOK: question + code ----------
        q = wrap_text(P["question"], 68, 7.9, weight="HEAVY")
        if q.height > 2.0:
            q.scale_to_fit_height(2.0)
        q.move_to([0, 0, 0]).align_to([0, 6.15, 0], UP)
        underline = Line(LEFT * 0.7, RIGHT * 0.7, stroke_color=RED, stroke_width=8).next_to(q, DOWN, buff=0.3)

        win = window(P["code"], P["filename"], size=36 if len(P["code"]) <= 2 else 33)
        win.next_to(underline, DOWN, buff=0.5)

        self.at(P["t_question"])
        self.play(LaggedStart(*[FadeIn(l, shift=UP * 0.25) for l in q], lag_ratio=0.15), run_time=0.6)
        self.play(GrowFromCenter(underline), FadeIn(win[:4], shift=UP * 0.2), run_time=0.45)
        body = win[4]
        self.play(LaggedStart(*[AddTextLetterByLetter(r, time_per_char=0.03) for r in body], lag_ratio=0.85),
                  run_time=min(1.8, 0.35 + 0.35 * len(body)))

        # ---------- options ----------
        letters = "ABCD"
        n_opt = len(P["options"])
        gap = 0.28
        avail = (win.get_bottom()[1] - 0.55) - (-5.25)
        row_h = max(0.85, min(1.35, (avail - gap * (n_opt - 1)) / n_opt))
        rows = VGroup(*[option_row(letters[i], o, height=row_h) for i, o in enumerate(P["options"])]).arrange(DOWN, buff=gap)
        rows.next_to(win, DOWN, buff=0.55)
        # centre the option block in the free space between code and captions
        free_mid = (win.get_bottom()[1] - 0.3 + (-5.25)) / 2
        rows.move_to([0, max(free_mid, rows.get_y()) if rows.get_bottom()[1] > -5.25 else rows.get_y(), 0])
        if rows.get_bottom()[1] < -5.25:
            rows.shift(UP * (-5.25 - rows.get_bottom()[1]))
        rows.set_y(min(rows.get_y(), free_mid))
        self.at(P["t_options"])
        self.play(self.swap_chap(LB["think"]),
                  LaggedStart(*[FadeIn(r, shift=RIGHT * 0.4) for r in rows], lag_ratio=0.18), run_time=1.1)

        # ---------- countdown ----------
        self.at(P["t_countdown"])
        cd_len = P["t_reveal"] - P["t_countdown"]
        ring_bg = Circle(radius=0.55, stroke_color="#2A2A30", stroke_width=10).move_to([0, -6.2, 0])
        ring = Arc(radius=0.55, start_angle=PI / 2, angle=-TAU, stroke_color=RED, stroke_width=10).move_to(ring_bg)
        tracker = ValueTracker(0)
        ring.add_updater(lambda m: m.become(
            Arc(radius=0.55, start_angle=PI / 2, angle=-TAU * max(0.001, 1 - tracker.get_value()),
                stroke_color=RED, stroke_width=10).move_arc_center_to(ring_bg.get_center())))
        num = Text(str(COUNT), font=SANS, font_size=52, weight="HEAVY", color=WHITE_).move_to(ring_bg)

        def upd_num(m):
            n = max(1, COUNT - int(tracker.get_value() * COUNT))
            if m.text != str(n):
                m.become(Text(str(n), font=SANS, font_size=52, weight="HEAVY", color=WHITE_).move_to(ring_bg))
        num.add_updater(upd_num)
        hint = Text(LB["lock_in"], font=SANS, font_size=22, weight=BOLD, color=MUTED).next_to(ring_bg, LEFT, buff=0.4)
        self.play(FadeIn(ring_bg), FadeIn(ring), FadeIn(num), FadeIn(hint), run_time=0.2)
        self.play(tracker.animate.set_value(1), run_time=max(0.5, cd_len - 0.4), rate_func=linear)
        ring.clear_updaters(); num.clear_updaters()
        self.play(FadeOut(VGroup(ring_bg, ring, num, hint)), run_time=0.2)

        # ---------- REVEAL ----------
        self.at(P["t_reveal"])
        ans = P["answer"]
        good = rows[ans]
        check_bg = Circle(radius=0.3, fill_color=GREEN_OK, fill_opacity=1, stroke_width=0)
        check = VGroup(check_bg, Text("✓", font=SANS, font_size=34, weight="HEAVY", color="#06140C").move_to(check_bg))
        check.move_to(good[0].get_right() + LEFT * 0.55)
        anims = [self.swap_chap(LB["reveal"]),
                 good[0].animate.set_fill(RED_DEEP, 1).set_stroke(RED, 4),
                 good[1].animate.set_fill(RED, 1),
                 good.animate.scale(1.04)]
        for i, r in enumerate(rows):
            if i != ans:
                anims.append(r.animate.set_opacity(0.28))
        self.play(*anims, run_time=0.45)
        self.play(FadeIn(check, scale=1.6), run_time=0.3)
        flash = good[0].copy().set_fill(opacity=0).set_stroke(RED, 10, opacity=0.9)
        self.play(flash.animate.scale(1.12).set_stroke(opacity=0), run_time=0.5)
        self.remove(flash)

        # explanation card replaces the code window
        self.at(P["t_explain"])
        why_tag = Text(LB["why"], font=SANS, font_size=26, weight=BOLD, color=RED)
        rule = wrap_text(P["rule"], 50, 6.8, weight="HEAVY").arrange(DOWN, aligned_edge=LEFT, buff=0.14)
        fix_title = Text(LB["fix"], font=SANS, font_size=22, weight=BOLD, color=MUTED)
        fix = code_block(P["fix"], 6.8, 34)
        inner = VGroup(why_tag, rule, fix_title, fix).arrange(DOWN, aligned_edge=LEFT, buff=0.3)
        card = RoundedRectangle(corner_radius=0.22, width=7.9, height=inner.height + 0.9, fill_color=PANEL,
                                fill_opacity=1, stroke_color=RED, stroke_width=3)
        accent = Rectangle(width=0.12, height=card.height - 0.5, fill_color=RED, fill_opacity=1, stroke_width=0)
        card_g = VGroup(card, accent, inner)
        card.move_to([0, 0, 0]).align_to([0, 6.15, 0], UP)
        space_mid = (6.15 + rows.get_top()[1]) / 2
        if card.height < 6.15 - rows.get_top()[1] - 0.4:
            card.set_y(space_mid)
        accent.move_to(card.get_left() + RIGHT * 0.3)
        inner.move_to(card).align_to(card, LEFT).shift(RIGHT * 0.6)
        self.play(FadeOut(VGroup(q, underline, win), shift=UP * 0.3), FadeIn(card_g, shift=UP * 0.3), run_time=0.5)

        # ---------- TAKEAWAY + NEXT ----------
        self.at(P["t_outro"])
        save = Text(LB["save"], font=SANS, font_size=22, weight=BOLD, color=RED)
        nxt = Text(P["next"], font=SANS, font_size=40, weight="HEAVY", color=WHITE_)
        if nxt.width > 7.2:
            nxt.scale_to_fit_width(7.2)
        handle = Text(PLAN["handle"], font=MONO, font_size=26, color=MUTED)
        end_g = VGroup(Text(LB["up_next"], font=SANS, font_size=20, weight=BOLD, color=RED), nxt, handle).arrange(DOWN, buff=0.25)
        end_box = RoundedRectangle(corner_radius=0.22, width=7.9, height=end_g.height + 0.8, fill_color=RED_DEEP,
                                   fill_opacity=0.25, stroke_color=RED, stroke_width=3)
        end_g.move_to(end_box)
        end_all = VGroup(end_box, end_g).move_to(rows)
        save.next_to(card_g, UP, buff=0.25).align_to(card_g, LEFT)
        self.play(self.swap_chap(LB["takeaway"]),
                  FadeOut(rows, shift=DOWN * 0.3), FadeOut(check, shift=DOWN * 0.3),
                  FadeIn(end_all, shift=UP * 0.3), run_time=0.6)
        self.play(Indicate(nxt, color=RED, scale_factor=1.06), run_time=0.8)

        self.at(total - 0.05)
        bar.clear_updaters(); knob.clear_updaters(); caption.clear_updaters()
