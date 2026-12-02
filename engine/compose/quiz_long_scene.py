"""Manim scene for one segment of the quiz_long renderer (16:9): the intro, one question, or the
results/outro. engine/compose/renderers/quiz_long.py writes the plan (COMPOSE_PLAN); times are
seconds from the segment start. The chrome (header, question dots, global progress bar) is
identical at segment edges, so cuts between segments are invisible. All words on screen come
from the plan's `labels` (spec quiz.labels over engine defaults).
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
config.pixel_width = int(os.environ.get("COMPOSE_W", "1920"))
config.pixel_height = int(os.environ.get("COMPOSE_H", "1080"))
config.frame_width = 16
config.frame_height = 9
config.frame_rate = int(os.environ.get("COMPOSE_FPS", "30"))

_C, _SYN = PLAN["palette"], PLAN["syntax"]
config.background_color = _C["bg"]
RED = _C["accent"]
RED_DEEP = _C["accent_deep"]
WHITE_ = _C["text"]
MUTED = _C["muted"]
DIM = _C["dim"]
PANEL = _C["panel"]
PANEL_EDGE = _C["panel_edge"]
GREEN_OK = _C["good"]
SANS = PLAN["fonts"]["sans"]
MONO = PLAN["fonts"]["mono"]
LANG = PLAN.get("language", "auto")
LB = PLAN["labels"]

LEFT_X, RIGHT_X, COL_W = -3.85, 3.85, 7.3
TOP_Y = 2.95
HEADER_Y = 3.88
BAR_Y = -4.3


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def highlight(line: str) -> str:
    return "".join(f'<span foreground="{col}">{esc(tok).replace(" ", "\u00a0")}</span>' for tok, col in syntax.tokens(line, LANG, _SYN))


def code_block(lines: list[str], max_w: float, size: float = 30) -> VGroup:
    rows = VGroup(*[MarkupText(highlight(l.lstrip()) if l.strip() else " ", font=MONO, font_size=size) for l in lines])
    rows.arrange(DOWN, aligned_edge=LEFT, buff=0.2)
    cw = MarkupText("MMMMMMMMMM", font=MONO, font_size=size).width / 10
    for r, l in zip(rows, lines):
        r.shift(RIGHT * cw * (len(l) - len(l.lstrip())))
    if rows.width > max_w:
        rows.scale_to_fit_width(max_w)
    return rows


def window(lines, filename, width=COL_W, size=30):
    body = code_block(lines, width - 0.9, size)
    h = body.height + 1.25
    box = RoundedRectangle(corner_radius=0.2, width=width, height=h, fill_color=PANEL, fill_opacity=1,
                           stroke_color=PANEL_EDGE, stroke_width=3)
    bar_y = box.get_top()[1] - 0.32
    dots = VGroup(*[Dot(radius=0.065, color=c) for c in ("#FF5F57", "#FEBC2E", "#28C840")]).arrange(RIGHT, buff=0.12)
    dots.move_to([box.get_left()[0] + 0.5, bar_y, 0])
    fname = Text(filename, font=MONO, font_size=18, color=MUTED).move_to([0, bar_y, 0]).align_to(box, RIGHT).shift(LEFT * 0.32)
    sep = Line([box.get_left()[0], bar_y - 0.27, 0], [box.get_right()[0], bar_y - 0.27, 0], stroke_color=PANEL_EDGE, stroke_width=2)
    body.next_to(sep, DOWN, buff=0.3).align_to(box, LEFT).shift(RIGHT * 0.42)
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
    return g.arrange(DOWN, buff=0.12, aligned_edge=LEFT)


def option_row(letter: str, text: str, width=COL_W, height=1.0) -> VGroup:
    box = RoundedRectangle(corner_radius=0.18, width=width, height=height, fill_color=PANEL, fill_opacity=1,
                           stroke_color="#33333A", stroke_width=3)
    bs = min(0.7, height - 0.28)
    badge = RoundedRectangle(corner_radius=0.13, width=bs, height=bs, fill_color="#1E1E23", fill_opacity=1,
                             stroke_width=0).move_to(box.get_left() + RIGHT * (0.18 + bs / 2))
    let = Text(letter, font=SANS, font_size=32, weight=BOLD, color=WHITE_).move_to(badge)
    mono = any(c in text for c in "<>") or "  " in text
    if mono:
        label = MarkupText(esc(text).replace(" ", " "), font=MONO, font_size=32, color=WHITE_)
    else:
        label = Text(text, font=SANS, font_size=32, weight="MEDIUM", color=WHITE_, disable_ligatures=True)
    if label.width > width - 1.9:
        label.scale_to_fit_width(width - 1.9)
    label.next_to(badge, RIGHT, buff=0.32)
    return VGroup(box, badge, let, label)


def pill(text, color=RED, size=22, text_color=WHITE_):
    t = Text(text, font=SANS, font_size=size, weight=BOLD, color=text_color)
    p = RoundedRectangle(corner_radius=0.25, width=t.width + 0.6, height=0.5, fill_color=color, fill_opacity=1, stroke_width=0)
    return VGroup(p, t.move_to(p))


class LongSegment(Scene):
    def at(self, t: float):
        dt = t - self.renderer.time
        if dt > 1 / 60:
            self.wait(dt)

    # ------------------------------------------------------------ chrome
    def chrome(self, animate: bool):
        P = PLAN
        brand = pill(P["brand"])
        brand.move_to([0, HEADER_Y, 0]).align_to([-7.55, 0, 0], LEFT)
        sub = Text(LB["header_sub"], font=SANS, font_size=20, weight=BOLD, color=MUTED)
        sub.next_to(brand, RIGHT, buff=0.3)

        status = Text(P["status"], font=SANS, font_size=24, weight=BOLD, color=WHITE_)
        status.move_to([0, HEADER_Y, 0]).align_to([7.55, 0, 0], RIGHT)

        # 20 question dots, right side, left of the status label
        n, cur = P["n_questions"], P["current"]
        dots = VGroup()
        for i in range(1, n + 1):
            if i < cur:
                d = Dot(radius=0.065, color=RED)
            elif i == cur:
                d = Dot(radius=0.1, color=WHITE_)
            else:
                d = Dot(radius=0.065, color=DIM)
            dots.add(d)
        dots.arrange(RIGHT, buff=0.12).next_to(status, LEFT, buff=0.4)

        # global progress bar across the whole video
        track = Line([-7.55, BAR_Y, 0], [7.55, BAR_Y, 0], stroke_color="#24242A", stroke_width=5)
        bar = Line([-7.55, BAR_Y, 0], [-7.54, BAR_Y, 0], stroke_color=RED, stroke_width=5)
        off, grand = P["offset"], P["grand_total"]

        def upd_bar(m):
            frac = min(1.0, max(0.001, (off + self.renderer.time) / grand))
            m.put_start_and_end_on([-7.55, BAR_Y, 0], [-7.55 + 15.1 * frac, BAR_Y, 0])

        bar.add_updater(upd_bar)
        handle = Text(P["handle"], font=MONO, font_size=17, color=MUTED).move_to([0, BAR_Y + 0.3, 0]).align_to([-7.55, 0, 0], LEFT)
        section = Text(P["section_label"], font=SANS, font_size=17, weight=BOLD, color=MUTED).move_to([0, BAR_Y + 0.3, 0]).align_to([7.55, 0, 0], RIGHT)

        self.bar = bar
        self.dots = dots
        static = VGroup(brand, sub, status, dots, track, handle, section)
        self.add(track, bar)
        if animate:
            self.play(FadeIn(static, shift=DOWN * 0.1), run_time=0.5)
        else:
            self.add(static)
            if cur >= 1 and P["kind"] == "question":
                self.play(Flash(dots[cur - 1], color=WHITE_, line_length=0.12, flash_radius=0.18), run_time=0.4)

    # ------------------------------------------------------------ dispatch
    def construct(self):
        bg = ImageMobject(PLAN["bg_path"]).scale_to_fit_height(9)
        self.add(bg)
        kind = PLAN["kind"]
        self.chrome(animate=(kind == "intro"))
        getattr(self, f"seg_{kind}")()
        self.at(PLAN["total"] - 0.02)
        self.bar.clear_updaters()

    # ------------------------------------------------------------ intro
    def seg_intro(self):
        P = PLAN
        tag = Text(LB["intro_kicker"], font=SANS, font_size=30, weight=BOLD, color=RED)
        l1 = Text(LB["intro_line1"], font=SANS, font_size=128, weight="HEAVY", color=WHITE_)
        l2 = Text(LB["intro_line2"], font=SANS, font_size=128, weight="HEAVY", color=RED)
        sub = Text(LB["intro_sub"], font=SANS, font_size=30,
                   weight="MEDIUM", color=MUTED)
        title = VGroup(tag, l1, l2, sub).arrange(DOWN, aligned_edge=LEFT, buff=0.18)
        sub.shift(DOWN * 0.15)
        title.move_to([0, 1.05, 0]).align_to([-7.0, 0, 0], LEFT)

        qmark = Text("?", font=SANS, font_size=560, weight="HEAVY", color=RED).set_opacity(0.0)
        qmark.set_stroke(RED, 3, opacity=0.35).move_to([5.2, 1.0, 0])

        self.at(0.25)
        self.play(FadeIn(tag, shift=UP * 0.2), run_time=0.3)
        self.play(FadeIn(l1, shift=UP * 0.3), run_time=0.4)
        self.play(FadeIn(l2, shift=UP * 0.3), FadeIn(qmark, scale=1.15), run_time=0.45)
        self.play(FadeIn(sub, shift=UP * 0.15), run_time=0.4)

        cards = VGroup()
        specs = LB["intro_cards"]
        for big, head, small in specs:
            box = RoundedRectangle(corner_radius=0.2, width=4.6, height=1.55, fill_color=PANEL, fill_opacity=1,
                                   stroke_color="#33333A", stroke_width=3)
            badge = RoundedRectangle(corner_radius=0.16, width=1.05, height=1.05, fill_color=RED, fill_opacity=1,
                                     stroke_width=0).move_to(box.get_left() + RIGHT * 0.78)
            bt = Text(big, font=SANS, font_size=40 if len(big) < 3 else 28, weight="HEAVY", color=WHITE_).move_to(badge)
            ht = Text(head, font=SANS, font_size=28, weight="HEAVY", color=WHITE_)
            st = Text(small, font=SANS, font_size=21, weight="MEDIUM", color=MUTED)
            txt = VGroup(ht, st).arrange(DOWN, aligned_edge=LEFT, buff=0.1).next_to(badge, RIGHT, buff=0.3)
            cards.add(VGroup(box, badge, bt, txt))
        cards.arrange(RIGHT, buff=0.35).move_to([0, -2.55, 0])

        self.at(P["t_rules"])
        self.play(LaggedStart(*[FadeIn(c, shift=UP * 0.3) for c in cards], lag_ratio=0.5), run_time=1.6)

        go = pill(LB["go"], size=30)
        go.scale(1.25).move_to([0, -2.55, 0])
        self.at(P["t_go"])
        self.play(FadeOut(cards, shift=DOWN * 0.2), FadeIn(go, scale=0.7), run_time=0.45)
        self.play(Indicate(go, color=WHITE_, scale_factor=1.08), run_time=0.6)
        self.at(P["total"] - 0.45)
        self.play(FadeOut(VGroup(title, qmark, go), shift=UP * 0.2), run_time=0.4)

    # ------------------------------------------------------------ question
    def seg_question(self):
        P = PLAN
        label = Text(LB["question"].format(n=P["current"]), font=SANS, font_size=24, weight=BOLD, color=RED)
        q = wrap_text(P["question"], 50, COL_W, weight="HEAVY")
        if q.height > 1.5:
            q.scale_to_fit_height(1.5)
        head = VGroup(label, q).arrange(DOWN, aligned_edge=LEFT, buff=0.16)
        head.move_to([0, 0, 0]).align_to([0, TOP_Y, 0], UP).align_to([LEFT_X - COL_W / 2, 0, 0], LEFT)

        n_lines = len(P["code"])
        win = window(P["code"], P["filename"], size=34 if n_lines <= 2 else 30)
        win.next_to(head, DOWN, buff=0.4).align_to(head, LEFT)

        self.at(P["t_question"])
        self.play(FadeIn(label, shift=RIGHT * 0.2),
                  LaggedStart(*[FadeIn(l, shift=UP * 0.2) for l in q], lag_ratio=0.15), run_time=0.5)
        self.play(FadeIn(win[:4], shift=UP * 0.2), run_time=0.4)
        body = win[4]
        self.play(LaggedStart(*[AddTextLetterByLetter(r, time_per_char=0.025) for r in body], lag_ratio=0.85),
                  run_time=min(1.6, 0.35 + 0.3 * len(body)))

        # options in the right column
        letters = "ABCD"
        rows = VGroup(*[option_row(letters[i], o) for i, o in enumerate(P["options"])]).arrange(DOWN, buff=0.26)
        rows.move_to([RIGHT_X, 0.3, 0])
        self.at(P["t_options"])
        self.play(LaggedStart(*[FadeIn(r, shift=LEFT * 0.4) for r in rows], lag_ratio=0.18), run_time=1.0)

        # countdown
        self.at(P["t_countdown"])
        cd_len = P["t_reveal"] - P["t_countdown"]
        center = [0, -3.35, 0]
        ring_bg = Circle(radius=0.42, stroke_color="#2A2A30", stroke_width=9).move_to(center)
        tracker = ValueTracker(0)
        ring = Arc(radius=0.42, start_angle=PI / 2, angle=-TAU, stroke_color=RED, stroke_width=9).move_arc_center_to(center)
        ring.add_updater(lambda m: m.become(
            Arc(radius=0.42, start_angle=PI / 2, angle=-TAU * max(0.001, 1 - tracker.get_value()),
                stroke_color=RED, stroke_width=9).move_arc_center_to(center)))
        secs = P["countdown_seconds"]
        num = Text(str(secs), font=SANS, font_size=40, weight="HEAVY", color=WHITE_).move_to(center)

        def upd_num(m):
            k = max(1, secs - int(tracker.get_value() * secs))
            if m.text != str(k):
                m.become(Text(str(k), font=SANS, font_size=40, weight="HEAVY", color=WHITE_).move_to(center))

        num.add_updater(upd_num)
        hint_l = Text(LB["lock_in"], font=SANS, font_size=20, weight=BOLD, color=MUTED).next_to(ring_bg, LEFT, buff=0.4)
        hint_r = Text(LB["pause"], font=SANS, font_size=20, weight=BOLD, color=MUTED).next_to(ring_bg, RIGHT, buff=0.4)
        self.play(FadeIn(ring_bg), FadeIn(ring), FadeIn(num), FadeIn(hint_l), FadeIn(hint_r), run_time=0.2)
        self.play(tracker.animate.set_value(1), run_time=max(0.5, cd_len - 0.4), rate_func=linear)
        ring.clear_updaters()
        num.clear_updaters()
        self.play(FadeOut(VGroup(ring_bg, ring, num, hint_l, hint_r)), run_time=0.2)

        # reveal
        self.at(P["t_reveal"])
        ans = P["answer"]
        good = rows[ans]
        check_bg = Circle(radius=0.27, fill_color=GREEN_OK, fill_opacity=1, stroke_width=0)
        check = VGroup(check_bg, Text("✓", font=SANS, font_size=30, weight="HEAVY", color="#06140C").move_to(check_bg))
        check.move_to(good[0].get_right() + LEFT * 0.5)
        anims = [good[0].animate.set_fill(RED_DEEP, 1).set_stroke(RED, 4),
                 good[1].animate.set_fill(RED, 1),
                 good.animate.scale(1.03)]
        for i, r in enumerate(rows):
            if i != ans:
                anims.append(r.animate.set_opacity(0.28))
        self.play(*anims, run_time=0.45)
        self.play(FadeIn(check, scale=1.6), run_time=0.3)
        flash = good[0].copy().set_fill(opacity=0).set_stroke(RED, 9, opacity=0.9)
        self.play(flash.animate.scale(1.08).set_stroke(opacity=0), run_time=0.5)
        self.remove(flash)

        # explanation replaces the code window
        self.at(P["t_explain"])
        why = Text(LB["why"], font=SANS, font_size=24, weight=BOLD, color=RED)
        rule = wrap_text(P["rule"], 40, COL_W - 1.3, weight="HEAVY")
        fix_t = Text(LB["fix"], font=SANS, font_size=20, weight=BOLD, color=MUTED)
        fix = code_block(P["fix"], COL_W - 1.3, 30)
        inner = VGroup(why, rule, fix_t, fix).arrange(DOWN, aligned_edge=LEFT, buff=0.26)
        card = RoundedRectangle(corner_radius=0.2, width=COL_W, height=inner.height + 0.85, fill_color=PANEL,
                                fill_opacity=1, stroke_color=RED, stroke_width=3)
        card.next_to(head, DOWN, buff=0.4).align_to(head, LEFT)
        accent = Rectangle(width=0.11, height=card.height - 0.45, fill_color=RED, fill_opacity=1, stroke_width=0)
        accent.move_to(card.get_left() + RIGHT * 0.28)
        inner.move_to(card).align_to(card, LEFT).shift(RIGHT * 0.58)
        card_g = VGroup(card, accent, inner)
        self.play(FadeOut(win, shift=UP * 0.2), FadeIn(card_g, shift=UP * 0.2), run_time=0.5)

        # clean hand-off to the next segment
        self.at(P["total"] - 0.45)
        self.play(FadeOut(VGroup(head, card_g, rows, check), shift=LEFT * 0.3), run_time=0.4)

    # ------------------------------------------------------------ outro
    def seg_outro(self):
        P = PLAN
        tag = Text(LB["results_kicker"], font=SANS, font_size=28, weight=BOLD, color=RED)
        title = Text(LB["results_title"], font=SANS, font_size=86, weight="HEAVY", color=WHITE_)
        head = VGroup(tag, title).arrange(DOWN, aligned_edge=LEFT, buff=0.15)
        head.move_to([0, 2.4, 0]).align_to([-7.0, 0, 0], LEFT)
        self.at(0.25)
        self.play(FadeIn(tag, shift=UP * 0.2), FadeIn(title, shift=UP * 0.3), run_time=0.5)

        tiers = [(s, n, {"accent": RED, "muted": MUTED}.get(c, c)) for s, n, c in LB["tiers"]]
        rows = VGroup()
        for score, name, col in tiers:
            box = RoundedRectangle(corner_radius=0.16, width=7.6, height=0.82, fill_color=PANEL, fill_opacity=1,
                                   stroke_color="#33333A", stroke_width=3)
            s = Text(LB["tier_score"].format(score=score), font=SANS, font_size=32, weight="HEAVY", color=col)
            s.move_to(box.get_left() + RIGHT * 1.45)
            nm = Text(name, font=SANS, font_size=30, weight=BOLD, color=WHITE_).move_to(box).align_to(box, LEFT).shift(RIGHT * 3.1)
            rows.add(VGroup(box, s, nm))
        rows.arrange(DOWN, buff=0.2).next_to(head, DOWN, buff=0.5).align_to(head, LEFT)

        self.at(P["t_tiers"])
        self.play(LaggedStart(*[FadeIn(r, shift=RIGHT * 0.3) for r in rows], lag_ratio=0.35), run_time=1.6)

        # comment prompt, right side
        bubble = RoundedRectangle(corner_radius=0.3, width=5.6, height=2.6, fill_color=RED_DEEP, fill_opacity=0.28,
                                  stroke_color=RED, stroke_width=3).move_to([4.3, -0.1, 0])
        c1 = Text(LB["comment"], font=SANS, font_size=30, weight="HEAVY", color=WHITE_)
        c2 = Text(LB["comment_big"], font=SANS, font_size=72, weight="HEAVY", color=RED)
        cg = VGroup(c1, c2).arrange(DOWN, buff=0.25).move_to(bubble)
        self.at(P["t_comment"])
        self.play(FadeIn(VGroup(bubble, cg), shift=UP * 0.3), run_time=0.5)
        self.play(Indicate(c2, color=WHITE_, scale_factor=1.1), run_time=0.8)

        # end card: left side only, the right half stays clear for YouTube end-screen elements
        self.at(P["t_end"])
        thanks = Text(LB["end_kicker"], font=SANS, font_size=28, weight=BOLD, color=RED)
        big = VGroup(Text(LB["end_line1"], font=SANS, font_size=70, weight="HEAVY", color=WHITE_),
                     Text(LB["end_line2"], font=SANS, font_size=70, weight="HEAVY", color=RED)).arrange(DOWN, aligned_edge=LEFT, buff=0.1)
        sub_btn = pill(LB["button"], size=30).scale(1.15)
        hnd = Text(P["handle"], font=MONO, font_size=30, color=MUTED)
        end = VGroup(thanks, big, VGroup(sub_btn, hnd).arrange(RIGHT, buff=0.45)).arrange(DOWN, aligned_edge=LEFT, buff=0.4)
        end.move_to([0, 0.1, 0]).align_to([-7.0, 0, 0], LEFT)
        self.play(FadeOut(VGroup(head, rows, bubble, cg), shift=UP * 0.2), run_time=0.45)
        self.play(FadeIn(end, shift=UP * 0.3), run_time=0.6)
        self.play(Indicate(sub_btn, color=WHITE_, scale_factor=1.08), run_time=0.8)
