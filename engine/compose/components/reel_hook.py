"""reel_hook (9:16): kicker + big title, the example array and target, the question, the answer,
then two complexity chips (the slow way vs the way this reel teaches).

Data:
  kicker: "LEETCODE #1"; title: "TWO SUM"
  array: [2, 7, 11, 15]; name: "nums"; target: 9; target_label: "target"
  question: "Which two add up to 9?"
  highlight: [0, 1]; result: "[0, 1]"; result_label: "return"
  chips: [{"big": "O(n²)", "small": "brute force", "color": "muted"}, {"big": "O(n)", "small": "this trick", "color": "good"}]
Moments: start, question, reveal, chips.
"""
from manim import DOWN, LEFT, RIGHT, UP, FadeIn, GrowFromCenter, Indicate, Line, VGroup

from engine.compose import kit as K


def play(s, P):
    head = VGroup(K.T(P.get("kicker", ""), 30, "accent", "HEAVY"), K.T(P["title"], 104, "text", "HEAVY"))
    head.arrange(DOWN, buff=0.15)
    if head.width > 8.2:
        head.scale_to_fit_width(8.2)
    head.move_to([0, 4.6, 0])
    arr = K.ArrayV(P["array"], cell=1.35, size=54)
    for cell, value in zip(arr.cells, arr.vals):
        if value.width > cell.width * 0.83:
            value.scale_to_fit_width(cell.width * 0.83)
    if arr.width > 8.0:
        arr.scale_to_fit_width(8.0)
    arr.move_to([0, 2.05, 0])
    name = K.M(P.get("name", "nums"), 26, "muted").next_to(arr.cells, UP, buff=0.25).align_to(arr.cells, LEFT)
    tgt = VGroup(K.M(f"{P.get('target_label', 'target')} =", 34, "muted"), K.T(str(P["target"]), 52, "accent", "HEAVY"))
    tgt.arrange(RIGHT, buff=0.25).move_to([0, 0.3, 0])
    if tgt.width > 8.0:
        tgt.scale_to_fit_width(8.0)
    s.at(s.m("start"))
    s.play(FadeIn(head, shift=UP * 0.3), run_time=0.5)
    s.play(FadeIn(arr, shift=UP * 0.2), FadeIn(name), FadeIn(tgt), run_time=0.5)
    shown = [head, arr, name, tgt]

    if P.get("question") and s.has("question"):
        q = K.wrap(P["question"], 44, 8.0, "HEAVY")
        for r in q:
            r.set_x(0)
        box = K.card(8.4, q.height + 0.7, stroke="accent")
        qg = VGroup(box, q.move_to(box)).move_to([0, -1.05, 0])
        s.at(s.m("question"))
        s.play(FadeIn(qg, scale=0.9), run_time=0.45)
        shown.append(qg)

    if P.get("highlight") and s.has("reveal"):
        a, b = P["highlight"][:2]
        res = VGroup(K.T(P.get("result_label", "return"), 34, "muted"), K.M(P["result"], 52, "good")).arrange(RIGHT, buff=0.3)
        rbox = K.card(res.width + 0.8, 1.1, stroke="good", fill="good_deep")
        rg = VGroup(rbox, res.move_to(rbox)).move_to([0, -1.05, 0])
        s.at(s.m("reveal"))
        anims = [arr.mark(a, "good", "good_deep"), arr.mark(b, "good", "good_deep"),
                 arr.vals[a].animate.set_color(K.C["good"]), arr.vals[b].animate.set_color(K.C["good"])]
        if shown[-1] is not tgt:
            anims.append(shown.pop().animate.set_opacity(0))
        s.play(*anims, run_time=0.45)
        s.play(FadeIn(rg, scale=0.8), run_time=0.4)
        shown.append(rg)

    chips = P.get("chips") or []
    if chips and s.has("chips"):
        cards = VGroup()
        for c in chips:
            inner = VGroup(K.T(c["big"], 60, c.get("color", "text"), "HEAVY"), K.T(c.get("small", ""), 26, "muted", "BOLD"))
            inner.arrange(DOWN, buff=0.1)
            box = K.card(3.8, 1.7, stroke="good" if c.get("color") == "good" else "edge", sw=4)
            cards.add(VGroup(box, inner.move_to(box)))
        cards.arrange(RIGHT, buff=0.5).move_to([0, -2.75, 0])
        s.at(s.m("chips"))
        s.play(FadeIn(cards[0], shift=UP * 0.2), run_time=0.35)
        if len(cards) > 1:
            x = Line(cards[0][1][0].get_corner(DOWN + LEFT), cards[0][1][0].get_corner(UP + RIGHT),
                     stroke_color=K.C["accent"], stroke_width=8)
            s.play(GrowFromCenter(x), FadeIn(cards[1], shift=UP * 0.2), run_time=0.45)
            s.play(Indicate(cards[1], color=K.C["good"], scale_factor=1.05), run_time=0.6)
            shown.append(x)
        shown.append(cards)
    s.leave(*shown)
