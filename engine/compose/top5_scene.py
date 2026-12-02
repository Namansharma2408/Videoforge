"""Manim scene for the top5_reel renderer (9:16).

engine/compose/renderers/top5_reel.py writes the plan (COMPOSE_PLAN). The plan supplies every timing
(seconds from the start), image paths (backgrounds, logos/flags) and colours, so the same scene renders
any ranking: languages, shells, countries (photo backgrounds + flags), companies...

Beats: hook ("TOP 5" slam, mystery ladder, WAIT FOR #1 sticker) -> #5..#2 cards (logo glow, rank, chips,
code/command flair or place pin; each logo flies into its ladder slot) -> "#1 is..." tension -> drop:
flash, crown, confetti -> final ranking list + comment CTA.
"""
from __future__ import annotations

import json
import os
import random

from manim import *  # noqa: F403

PLAN = json.loads(open(os.environ["COMPOSE_PLAN"], encoding="utf-8").read())
config.pixel_width = int(os.environ.get("COMPOSE_W", "1080"))
config.pixel_height = int(os.environ.get("COMPOSE_H", "1920"))
config.frame_width = 9
config.frame_height = 16
config.frame_rate = int(os.environ.get("COMPOSE_FPS", "30"))

_C = PLAN["palette"]
config.background_color = _C["bg"]
WHITE_ = _C["text"]
MUTED = _C["muted"]
GOLD_ = _C["gold"]
PANEL = _C["panel"]
SANS = PLAN["fonts"]["sans"]
MONO = PLAN["fonts"]["mono"]
LB = PLAN["labels"]
SLOT_Y = 5.95
SLOT_X = {5: -3.0, 4: -1.5, 3: 0.0, 2: 1.5, 1: 3.0}
LOGO_Y = 1.55


def fit(m, max_w, max_h):
    s = min(max_w / m.width, max_h / m.height)
    return m.scale(s)


def wrap_text(text, font_size, width, weight=BOLD, color=WHITE_, font=SANS, buff=0.12):
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if Text(trial, font=font, font_size=font_size, weight=weight).width > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return VGroup(*[Text(l, font=font, font_size=font_size, weight=weight, color=color) for l in lines]).arrange(DOWN, buff=buff)


def chip(text, col):
    t = Text(text, font=SANS, font_size=27, weight=BOLD, color=WHITE_)
    box = RoundedRectangle(corner_radius=0.26, width=t.width + 0.5, height=0.58, fill_color=col, fill_opacity=0.22,
                           stroke_color=col, stroke_width=3)
    return VGroup(box, t.move_to(box))


def kenburns(m, rate=0.010):
    m.add_updater(lambda mob, dt: mob.scale(1 + rate * dt))
    return m


class Top5Reel(Scene):
    def at(self, t):
        dt = t - self.renderer.time
        if dt > 1 / 60:
            self.wait(dt)

    def swap_bg(self, path, rt=0.45):
        new = kenburns(ImageMobject(path).set_height(16.2))
        self.add(new)
        self.bring_to_back(new)
        old = self.bg
        old.clear_updaters()
        self.bg = new
        return FadeOut(old, run_time=rt)

    # ------------------------------------------------------------------ pieces
    def ladder(self, P):
        slots, labels = {}, {}
        for rank, x in SLOT_X.items():
            gold = rank == 1
            c = Circle(radius=0.47, stroke_color=GOLD_ if gold else "#3A3A46", stroke_width=5 if gold else 4,
                       fill_color=PANEL, fill_opacity=0.88).move_to([x, SLOT_Y, 0])
            lab = Text("?" if gold else str(rank), font=SANS, font_size=40, weight=HEAVY,
                       color=GOLD_ if gold else MUTED).move_to(c)
            hash_ = Text(f"#{rank}", font=SANS, font_size=19, weight=BOLD, color=GOLD_ if gold else MUTED).next_to(c, DOWN, buff=0.1)
            slots[rank] = VGroup(c, hash_)
            labels[rank] = lab
        return slots, labels

    def card(self, it):
        col, rank = it["ui"], it["rank"]
        gold = rank == 1
        rcol = GOLD_ if gold else col
        g = {}
        g["ghost"] = Text(str(rank), font=SANS, font_size=700, weight=HEAVY, color=rcol).set_opacity(0.07).move_to([1.9, 1.7, 0])
        g["rank"] = Text(f"#{rank}", font=SANS, font_size=150, weight=HEAVY, color=rcol).move_to([-2.95, 4.25, 0])
        logo = ImageMobject(it["logo_path"])
        if it["is_flag"]:
            fit(logo, 5.0, 3.4).move_to([0, LOGO_Y, 0])
            frame = RoundedRectangle(corner_radius=0.12, width=logo.width + 0.16, height=logo.height + 0.16,
                                     stroke_color=WHITE_, stroke_width=7, fill_opacity=0).move_to(logo)
            g["ring"] = frame
        else:
            fit(logo, 4.4, 3.0).move_to([0, LOGO_Y, 0])
            ring = DashedVMobject(Circle(radius=2.45, stroke_color=rcol, stroke_width=5), num_dashes=46).move_to([0, LOGO_Y, 0])
            ring.add_updater(lambda m, dt: m.rotate(0.35 * dt))
            g["ring"] = ring
        g["logo"] = logo
        name = Text(it["name"], font=SANS, font_size=92, weight=HEAVY, color=WHITE_)
        if name.width > 8.2:
            name.scale_to_fit_width(8.2)
        g["name"] = name.move_to([0, -1.12, 0])
        tag = Text(it["tag"].upper(), font=SANS, font_size=30, weight=BOLD, color=rcol).move_to([0, -2.12, 0])
        if it["is_flag"]:  # photo backgrounds: give the tag a dark plate so it stays readable
            plate = RoundedRectangle(corner_radius=0.2, width=tag.width + 0.5, height=0.52, fill_color="#000000",
                                     fill_opacity=0.6, stroke_width=0).move_to(tag)
            tag = VGroup(plate, tag.set_color(WHITE_))
        g["tag"] = tag
        chips = VGroup(*[chip(c, col) for c in it["chips"]]).arrange(RIGHT, buff=0.2)
        if chips.width > 8.3:
            chips.scale_to_fit_width(8.3)
        g["chips"] = chips.move_to([0, -2.9, 0])
        if it.get("snippet"):
            line = it["snippet"][0]
            txt = Text(line, font=MONO, font_size=30, color="#ECECF1")
            prompt = Text("❯", font=MONO, font_size=30, color=col)
            row = VGroup(prompt, txt).arrange(RIGHT, buff=0.22)
            if row.width > 7.3:
                row.scale_to_fit_width(7.3)
            box = RoundedRectangle(corner_radius=0.18, width=8.0, height=0.98, fill_color=PANEL, fill_opacity=0.92,
                                   stroke_color=col, stroke_width=2.5).move_to([0, -3.95, 0])
            row.move_to(box).align_to(box, LEFT).shift(RIGHT * 0.35)
            g["box"], g["prompt"], g["code"] = box, prompt, txt
        elif it.get("place"):
            pin = VGroup(Circle(radius=0.17, fill_color=rcol, fill_opacity=1, stroke_width=0),
                         Triangle(fill_color=rcol, fill_opacity=1, stroke_width=0).scale(0.15).rotate(PI).shift(DOWN * 0.22))
            pin.add(Dot(radius=0.06, color=PANEL).move_to(pin[0]))
            place = Text(it["place"], font=SANS, font_size=40, weight=BOLD, color=WHITE_)
            row = VGroup(pin, place).arrange(RIGHT, buff=0.22)
            box = RoundedRectangle(corner_radius=0.45, width=row.width + 0.8, height=0.9, fill_color=PANEL,
                                   fill_opacity=0.78, stroke_width=0).move_to([0, -3.95, 0])
            row.move_to(box)
            g["box"], g["place"] = box, row
        return g

    def enter_card(self, g, it, first_extra=(), first_rt=0.6):
        anims = [FadeIn(g["ghost"], scale=1.25),
                 FadeIn(g["rank"], scale=2.2, rate_func=rush_from),
                 FadeIn(g["logo"], scale=0.4, rate_func=lambda t: smooth(t) * (1 + 0.12 * np.sin(np.pi * t))),
                 Create(g["ring"]) if not it["is_flag"] else Create(g["ring"]),
                 FadeIn(g["name"], shift=UP * 0.35),
                 FadeIn(g["tag"], shift=UP * 0.2)]
        self.play(*anims, *first_extra, run_time=first_rt)
        self.add(g["ring"])
        extra = [LaggedStart(*[FadeIn(c, shift=UP * 0.25, scale=0.8) for c in g["chips"]], lag_ratio=0.25)]
        if "box" in g:
            extra.append(FadeIn(g["box"]))
        if "prompt" in g:
            extra.append(FadeIn(g["prompt"]))
        if "place" in g:
            extra.append(FadeIn(g["place"], shift=UP * 0.2))
        self.play(*extra, run_time=0.6)
        if "code" in g:
            self.play(AddTextLetterByLetter(g["code"], time_per_char=0.035), run_time=min(1.1, 0.035 * len(g["code"].text) + 0.1))

    def confetti(self, center, n=70):
        rng = random.Random(7)
        cols = [GOLD_] + PLAN["confetti"] + [WHITE_]
        bits, anims = [], []
        for _ in range(n):
            r = Rectangle(width=0.09, height=0.17, fill_color=rng.choice(cols), fill_opacity=1, stroke_width=0)
            r.move_to(center).rotate(rng.uniform(0, PI))
            ang = rng.uniform(0, 2 * PI)
            dist = rng.uniform(2.5, 6.5)
            end = np.array(center) + np.array([np.cos(ang) * dist, np.sin(ang) * dist * 1.1 - 1.8, 0])
            bits.append(r)
            anims.append(r.animate(rate_func=rush_from).move_to(end).rotate(rng.uniform(2, 8)).set_opacity(0))
        self.add(*bits)
        return anims, bits

    # ------------------------------------------------------------------ main
    def construct(self):
        P = PLAN
        total = P["total"]
        items = P["items"]
        accent = P["accent_ui"]

        self.bg = kenburns(ImageMobject(P["hook_bg"]).set_height(16.2))
        self.add(self.bg)

        # persistent chrome: top progress bar, header, footer, captions
        track = Line([-4.5, 7.93, 0], [4.5, 7.93, 0], stroke_color="#22222A", stroke_width=10)
        bar = Line([-4.5, 7.93, 0], [-4.49, 7.93, 0], stroke_color=accent, stroke_width=10)
        bar.add_updater(lambda m: m.put_start_and_end_on([-4.5, 7.93, 0], [-4.5 + 9 * min(1, max(0.002, self.renderer.time / total)), 7.93, 0]))
        pill_t = Text("TOP 5", font=SANS, font_size=30, weight=HEAVY, color="#0A0A0C")
        pill = RoundedRectangle(corner_radius=0.27, width=pill_t.width + 0.6, height=0.6, fill_color=accent, fill_opacity=1, stroke_width=0)
        pill_g = VGroup(pill, pill_t.move_to(pill)).move_to([-3.95, 7.12, 0], aligned_edge=LEFT)
        topic = Text(P["topic"], font=SANS, font_size=28, weight=BOLD, color=WHITE_)
        if topic.width > 6.2:
            topic.scale_to_fit_width(6.2)
        topic.next_to(pill_g, RIGHT, buff=0.3)
        footer = Text(P["footer"], font=SANS, font_size=20, weight=BOLD, color=MUTED).set_opacity(0.75).move_to([0, -7.55, 0])

        caps = P["captions"]
        cap_state = {"i": -2}
        caption = Group()

        def upd_caption(m):
            t = self.renderer.time
            idx = next((i for i, c in enumerate(caps) if c["start"] <= t < c["end"]), -1)
            if idx == cap_state["i"]:
                return
            cap_state["i"] = idx
            if idx < 0:
                m.become(VGroup())
                return
            g = wrap_text(caps[idx]["text"], 40, 7.6, weight=HEAVY, color=GOLD_ if caps[idx].get("accent") else WHITE_)
            box = RoundedRectangle(corner_radius=0.22, width=g.width + 0.6, height=g.height + 0.38, fill_color="#000000",
                                   fill_opacity=0.58, stroke_width=0)
            grp = VGroup(box, g.move_to(box)).move_to([0, -5.55, 0])
            m.become(grp)

        caption = VGroup()
        caption.add_updater(upd_caption)
        self.add(track, bar, footer, caption)

        # ---------- hook ----------
        top = Text(LB["top"], font=SANS, font_size=150, weight=HEAVY, color=WHITE_).move_to([0, 4.35, 0])
        five = Text(LB["five"], font=SANS, font_size=430, weight=HEAVY, color=GOLD_).move_to([0, 1.25, 0])
        five_glow = five.copy().set_fill(opacity=0).set_stroke(accent, width=14, opacity=0.55)
        title = wrap_text(P["topic"], 70, 8.2, weight=HEAVY, color=accent).move_to([0, -1.95, 0])
        st_t = Text(LB["wait"], font=SANS, font_size=38, weight=HEAVY, color="#0A0A0C")
        sticker = VGroup(RoundedRectangle(corner_radius=0.2, width=st_t.width + 0.6, height=0.82, fill_color=GOLD_,
                                          fill_opacity=1, stroke_width=0), st_t)
        st_t.move_to(sticker[0])
        sticker.rotate(-6 * DEGREES).move_to([0, -3.75, 0])
        slots, labels = self.ladder(P)
        self._slots, self._labels, self.minis = slots, labels, []

        self.play(FadeIn(five, scale=3.0, rate_func=rush_from), FadeIn(five_glow, scale=3.0, rate_func=rush_from),
                  FadeIn(top, shift=DOWN * 0.8), run_time=0.45)
        self.play(FadeIn(title, shift=UP * 0.4), FadeIn(pill_g, shift=DOWN * 0.2), FadeIn(topic, shift=DOWN * 0.2), run_time=0.4)
        self.play(LaggedStart(*[GrowFromCenter(VGroup(slots[r], labels[r])) for r in (5, 4, 3, 2, 1)], lag_ratio=0.15),
                  FadeIn(sticker, scale=1.8, rate_func=rush_from), run_time=0.7)
        self.play(Wiggle(sticker, scale_value=1.12, rotation_angle=0.05 * TAU), Indicate(labels[1], color=GOLD_, scale_factor=1.4), run_time=0.8)
        five.add_updater(lambda m, dt: m.scale(1 + 0.012 * dt))
        five_glow.add_updater(lambda m, dt: m.scale(1 + 0.012 * dt))

        hook_parts = [top, five, five_glow, title, sticker]
        prev = None
        for it in items:
            g = self.card(it)
            if it["rank"] == 1:
                # tension beat: "...and number one is" with a glowing mystery slot
                self.at(it["t_tension"] - 0.45)
                anims = [self.swap_bg(P["tension_bg"])]
                if prev:
                    anims += self.exit_parts(prev)
                self.play(*anims, run_time=0.45)
                q = Text("#1", font=SANS, font_size=260, weight=HEAVY, color=GOLD_).move_to([0, 2.0, 0])
                qm = Text("?", font=SANS, font_size=420, weight=HEAVY, color=WHITE_).set_opacity(0.9).move_to([0, -1.2, 0])
                self.play(FadeIn(q, scale=0.5), FadeIn(qm, scale=1.6), run_time=0.4)
                self.play(qm.animate(rate_func=there_and_back).scale(1.15), q.animate(rate_func=there_and_back).set_color(WHITE_),
                          Indicate(labels[1], color=GOLD_, scale_factor=1.5), run_time=max(0.3, it["t_start"] - self.renderer.time - 0.05))
                self.at(it["t_start"])
                flash = Rectangle(width=9.2, height=16.2, fill_color=WHITE_, fill_opacity=0.85, stroke_width=0)
                self.add(flash)
                fade_bg = self.swap_bg(it["bg_path"], rt=0.05)
                self.play(fade_bg, FadeOut(q, scale=2), FadeOut(qm, scale=2), FadeOut(flash), run_time=0.3)
                crown = VGroup(Polygon([-0.9, 0, 0], [-1.1, 0.95, 0], [-0.45, 0.45, 0], [0, 1.15, 0], [0.45, 0.45, 0],
                                       [1.1, 0.95, 0], [0.9, 0, 0], fill_color=GOLD_, fill_opacity=1, stroke_width=0))
                crown.move_to([0, LOGO_Y + 2.05, 0]).rotate(-8 * DEGREES)
                bits, parts = self.confetti([0, LOGO_Y, 0])
                self.enter_card_gold(g, it, crown, bits)
                self.remove(*parts)
            else:
                t_in = it["t_start"]
                self.at(t_in - 0.45)
                anims = [self.swap_bg(it["bg_path"])]
                if prev is None:
                    anims += [FadeOut(m, scale=0.7) for m in hook_parts]
                    for m in (five, five_glow):
                        m.clear_updaters()
                else:
                    anims += self.exit_parts(prev)
                self.play(*anims, run_time=0.45)
                self.enter_card(g, it)
            prev = (g, it)

        # ---------- outro: final ranking ----------
        self.at(P["t_outro"] - 0.45)
        g, it = prev
        g["ring"].clear_updaters()
        self.play(self.swap_bg(P["outro_bg"]), *[FadeOut(m) for k, m in g.items() if k not in ("crown",)], run_time=0.45)
        self.remove(*[m for m in g.values()])
        head = Text(LB["final"], font=SANS, font_size=58, weight=HEAVY, color=WHITE_).move_to([0, 4.35, 0])
        rows = Group()
        for k, it in enumerate(sorted(items, key=lambda x: x["rank"])):
            y = 3.05 - k * 1.22
            rc = GOLD_ if it["rank"] == 1 else it["ui"]
            plate = RoundedRectangle(corner_radius=0.22, width=7.9, height=1.02, fill_color=PANEL, fill_opacity=0.86,
                                     stroke_color=rc, stroke_width=4 if it["rank"] == 1 else 2).move_to([0, y, 0])
            num = Text(f"#{it['rank']}", font=SANS, font_size=50, weight=HEAVY, color=rc).move_to([-3.25, y, 0])
            lg = fit(ImageMobject(it["logo_path"]), 1.05, 0.72).move_to([-2.0, y, 0])
            nm = Text(it["name"], font=SANS, font_size=44, weight=HEAVY, color=WHITE_)
            if nm.width > 4.6:
                nm.scale_to_fit_width(4.6)
            nm.move_to([-1.2, y, 0], aligned_edge=LEFT)
            rows.add(Group(plate, num, lg, nm))
        cta = Text(LB["cta"], font=SANS, font_size=66, weight=HEAVY, color=GOLD_).move_to([0, -3.2, 0])
        f_t = Text("FOLLOW FOR MORE TOP 5s", font=SANS, font_size=30, weight=HEAVY, color="#0A0A0C")
        fol = VGroup(RoundedRectangle(corner_radius=0.3, width=f_t.width + 0.7, height=0.72, fill_color=accent, fill_opacity=1,
                                      stroke_width=0), f_t)
        f_t.move_to(fol[0])
        fol.move_to([0, -4.15, 0])
        ladder_bits = [slots[r] for r in slots] + [m for m in self.minis]
        self.play(FadeOut(Group(*ladder_bits), shift=UP * 0.4), FadeIn(head, shift=DOWN * 0.3), run_time=0.4)
        self.play(LaggedStart(*[FadeIn(r, shift=LEFT * 1.2) for r in rows], lag_ratio=0.18), run_time=1.1)
        self.play(FadeIn(cta, scale=1.5, rate_func=rush_from), FadeIn(fol, shift=UP * 0.3), run_time=0.45)
        self.play(Indicate(rows[0], color=GOLD_, scale_factor=1.05), Wiggle(cta, scale_value=1.08), run_time=1.0)
        self.at(total - 0.05)

    def exit_parts(self, prev):
        g, it = prev
        logo = g["logo"]
        slot = self._slots[it["rank"]][0]
        target = slot.get_center()
        s = min(0.66 / logo.width, 0.62 / logo.height)
        g["ring"].clear_updaters()
        self.minis.append(logo)
        rest = [m for k, m in g.items() if k != "logo"]
        return [logo.animate.scale(s).move_to(target), *[FadeOut(m, scale=0.85) for m in rest],
                FadeOut(self._labels[it["rank"]]), slot.animate.set_stroke(GOLD_ if it["rank"] == 1 else it["ui"], width=6)]

    def enter_card_gold(self, g, it, crown, confetti):
        self.enter_card(g, it, first_extra=confetti, first_rt=1.1)
        slot = self._slots[1][0]
        mini = fit(ImageMobject(it["logo_path"]), 0.66, 0.62).move_to(slot)
        self.minis.append(mini)
        self.play(FadeIn(crown, shift=DOWN * 0.6, scale=1.4, rate_func=rush_from), FadeOut(self._labels[1]), FadeIn(mini, scale=2),
                  slot.animate.set_stroke(GOLD_, width=7), run_time=0.4)
        g["crown"] = crown
        crown.add_updater(lambda m, dt: m.rotate(0.6 * dt * np.sin(self.renderer.time * 3) * 0.2))
