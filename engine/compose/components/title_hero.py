"""title_hero: big title, subtitle, chips, an optional array teaser and feature cards.

Data:
  kicker, title, subtitle: str
  chips: [{"text", "color" (token/#hex), "text_color"}]
  teaser: {"array": [...], "target_label": "target", "target": 9, "highlight": [0, 1], "result": "[0, 1]"}
  cards: [{"big", "head", "small"}]
Moments: reveal (teaser answer), cards.
"""
from manim import DOWN, LEFT, RIGHT, UP, FadeIn, LaggedStart, RoundedRectangle, Transform, VGroup

from engine.compose import kit as K


def play(s, P):
    tag = K.T(P["kicker"], 30, "accent", "HEAVY")
    big = K.T(P["title"], 140, "text", "HEAVY")
    if big.width > 8.6:
        big.scale_to_fit_width(8.6)
    sub = K.T(P["subtitle"], 32, "muted", "MEDIUM")
    parts = [tag, big, sub]
    chips = VGroup(*[K.pill(c["text"], c.get("color", "#2A2A31"), 20, c.get("text_color", "text"))
                     for c in P.get("chips", [])])
    if len(chips):
        chips.arrange(RIGHT, buff=0.2)
        parts.append(chips)
    title = VGroup(*parts).arrange(DOWN, aligned_edge=LEFT, buff=0.22)
    title.move_to([0, 1.25, 0]).align_to([-7.0, 0, 0], LEFT)

    s.at(0.25)
    s.play(FadeIn(tag, shift=UP * 0.2), run_time=0.3)
    s.play(FadeIn(big, shift=UP * 0.3), run_time=0.45)
    extra = [LaggedStart(*[FadeIn(c, scale=0.8) for c in chips], lag_ratio=0.3)] if len(chips) else []
    s.play(FadeIn(sub, shift=UP * 0.15), *extra, run_time=0.6)
    shown = [title]

    tz = P.get("teaser")
    if tz:
        arr = K.ArrayV(tz["array"], cell=0.95, size=38).move_to([4.6, 1.4, 0])
        tgt = VGroup(K.M(f"{tz.get('target_label', 'target')} =", 28, "muted"), K.T(str(tz["target"]), 40, "accent", "HEAVY"))
        tgt.arrange(RIGHT, buff=0.2).next_to(arr, UP, buff=0.45)
        q = K.T("?", 64, "accent", "HEAVY").next_to(arr, DOWN, buff=0.55)
        s.play(LaggedStart(*[FadeIn(c, shift=DOWN * 0.3) for c in arr.cells], lag_ratio=0.15),
               FadeIn(arr.vals), FadeIn(arr.idx), FadeIn(tgt), run_time=0.8)
        s.play(FadeIn(q, scale=1.4), run_time=0.3)
        if s.has("reveal"):
            s.at(s.m("reveal"))
            s.play(*[arr.mark(k, "good", "good_deep") for k in tz.get("highlight", [])],
                   Transform(q, K.T(tz.get("result", "!"), 48, "good", "HEAVY").move_to(q)), run_time=0.6)
        shown += [arr, tgt, q]

    if P.get("cards"):
        cards = VGroup()
        for c in P["cards"]:
            box = K.card(4.6, 1.5, stroke="#33333A")
            badge = RoundedRectangle(corner_radius=0.16, width=1.25, height=1.05, fill_color=K.C["accent"], fill_opacity=1,
                                     stroke_width=0).move_to(box.get_left() + RIGHT * 0.85)
            bt = K.T(c["big"], 34 if len(c["big"]) <= 2 else 26, "text", "HEAVY").move_to(badge)
            txt = VGroup(K.T(c["head"], 27, "text", "HEAVY"), K.T(c.get("small", ""), 20, "muted", "MEDIUM"))
            txt.arrange(DOWN, aligned_edge=LEFT, buff=0.1).next_to(badge, RIGHT, buff=0.3)
            cards.add(VGroup(box, badge, bt, txt))
        cards.arrange(RIGHT, buff=0.3).move_to([0, -2.6, 0])
        if cards.width > 15:
            cards.scale_to_fit_width(15)
        s.at(s.m("cards"))
        s.play(LaggedStart(*[FadeIn(c, shift=UP * 0.3) for c in cards], lag_ratio=0.5), run_time=1.6)
        shown.append(cards)
    s.leave(*shown)
