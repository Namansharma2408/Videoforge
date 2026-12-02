"""complexity_compare: two approach cards (time + space), an arrow from the weaker to the better
one, then a pattern card and a tip card.

Data:
  cards: [{"name": "Brute force", "time": "O(n²)", "space": "O(1)"},
          {"name": "Hash map", "time": "O(n)", "space": "O(n)", "best": true}]   (exactly two)
  pattern: {"kicker": "PATTERN", "text": "..."}; tip: {"kicker": "INTERVIEW TIP", "text": "..."}
Moments: time + space (the best card's values), other (the other card + arrow), pattern, tip.
"""
from manim import DOWN, LEFT, RIGHT, UP, Arrow, FadeIn, GrowArrow, VGroup

from engine.compose import kit as K


def _card(c):
    good = bool(c.get("best"))
    box = K.card(6.2, 2.9, stroke="good" if good else "edge", sw=4 if good else 3)
    rows = VGroup()
    for lab, val, colr in (("TIME", c["time"], "good" if good else "accent"), ("SPACE", c["space"], "warm" if good else "good")):
        rows.add(VGroup(K.T(lab, 22, "muted", "HEAVY"), K.T(val, 56, colr, "HEAVY")).arrange(DOWN, aligned_edge=LEFT, buff=0.06))
    rows.arrange(RIGHT, buff=1.0)
    inner = VGroup(K.T(c["name"], 32, "text", "HEAVY"), rows).arrange(DOWN, aligned_edge=LEFT, buff=0.4)
    g = VGroup(box, inner.move_to(box))
    g.rows = rows
    g.name = inner[0]
    return g


def play(s, P):
    if len(P["cards"]) != 2:
        raise ValueError("complexity_compare needs exactly two cards")
    other_c, best_c = sorted(P["cards"], key=lambda c: bool(c.get("best")))
    other, best = _card(other_c), _card(best_c)
    VGroup(other, best).arrange(RIGHT, buff=1.3).move_to([0, 1.55, 0])
    s.at(s.m("time", s.m("start")))
    s.play(FadeIn(best[0], shift=UP * 0.2), FadeIn(best.name), run_time=0.45)
    s.play(FadeIn(best.rows[0], scale=1.2), run_time=0.45)
    s.at(s.m("space", s.renderer.time))
    s.play(FadeIn(best.rows[1], scale=1.2), run_time=0.45)
    shown = [other, best]
    if s.has("other"):
        s.at(s.m("other"))
        s.play(FadeIn(other, shift=RIGHT * 0.3), run_time=0.5)
        arrow = Arrow(other.get_right(), best.get_left(), buff=0.12, color=K.C["good"], stroke_width=8,
                      max_tip_length_to_length_ratio=0.4)
        s.play(GrowArrow(arrow), run_time=0.4)
        shown.append(arrow)
    y = -1.25
    for key, stroke, kcol in (("pattern", "panel_edge", "accent"), ("tip", "#4A3A2A", "warm")):
        blk = P.get(key)
        if not blk:
            continue
        txt = VGroup(K.T(blk["kicker"], 22, kcol, "HEAVY"), K.T(blk["text"], 34 if key == "pattern" else 32, "text",
                                                                 "HEAVY" if key == "pattern" else "BOLD"))
        txt.arrange(DOWN, aligned_edge=LEFT, buff=0.12)
        if txt.width > 12.7:
            txt.scale_to_fit_width(12.7)
        box = K.card(13.7, 1.3, stroke=stroke)
        g = VGroup(box, txt.move_to(box).align_to(box, LEFT).shift(RIGHT * 0.5)).move_to([0, y, 0])
        s.at(s.m(key))
        s.play(FadeIn(g, shift=UP * 0.2), run_time=0.5)
        shown.append(g)
        y -= 1.55
    s.leave(*shown)
