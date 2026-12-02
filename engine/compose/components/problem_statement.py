"""problem_statement: statement card on the left, worked example on the right, rule chips below.

Data:
  statement: [paragraph, ...]
  example: {"label": "EXAMPLE", "name": "nums", "array": [...], "target_label": "target", "target": 9,
            "highlight": [0, 1], "equation": true, "output_label": "Output", "output": "[0, 1]"}
  rules: [str, ...]
Moments: statement.N (default: start), example, highlight, output, rule.N.
"""
from manim import DOWN, LEFT, RIGHT, UP, Circumscribe, FadeIn, Indicate, LaggedStart, VGroup

from engine.compose import kit as K


def play(s, P):
    lab = K.T("PROBLEM", 22, "accent", "HEAVY")
    st = VGroup(*[K.wrap(p, 34, 6.6, weight="MEDIUM") for p in P["statement"]]).arrange(DOWN, aligned_edge=LEFT, buff=0.3)
    inner = VGroup(lab, st).arrange(DOWN, aligned_edge=LEFT, buff=0.28)
    box = K.accent_card(inner, 7.5).move_to([-3.75, 1.55, 0])
    s.at(s.m("statement.0", s.m("start")))
    s.play(FadeIn(VGroup(box[0], box[1]), shift=UP * 0.2), FadeIn(lab), run_time=0.45)
    for k, para in enumerate(st):
        s.at(s.m(f"statement.{k}", s.renderer.time))
        s.play(FadeIn(para, shift=UP * 0.15), run_time=0.5)
    shown = [box]

    ex = P["example"]
    exl = K.T(ex.get("label", "EXAMPLE"), 22, "accent", "HEAVY")
    arr = K.ArrayV(ex["array"], cell=1.05, size=42, name=ex.get("name"))
    tgt = VGroup(K.M(ex.get("target_label", "target"), 28, "muted"), K.M("=", 28, "muted"),
                 K.T(str(ex["target"]), 42, "accent", "HEAVY")).arrange(RIGHT, buff=0.2)
    colg = VGroup(exl, arr, tgt).arrange(DOWN, aligned_edge=LEFT, buff=0.4).move_to([4.1, 1.55, 0])
    s.at(s.m("example"))
    s.play(FadeIn(exl), *([FadeIn(arr.name)] if ex.get("name") else []),
           LaggedStart(*[FadeIn(VGroup(c, v, i), shift=DOWN * 0.25) for c, v, i in zip(arr.cells, arr.vals, arr.idx)],
                       lag_ratio=0.15), run_time=0.9)
    s.play(FadeIn(tgt, shift=UP * 0.15), run_time=0.35)
    shown.append(colg)

    hl = ex.get("highlight", [])
    anchor = tgt
    if hl and s.has("highlight"):
        s.at(s.m("highlight"))
        for k in hl:
            s.play(arr.mark(k, "good", "good_deep"), arr.vals[k].animate.set_color(K.C["good"]), run_time=0.4)
        if ex.get("equation", True):
            parts = []
            for j, k in enumerate(hl):
                if j:
                    parts.append(K.T("+", 40, "muted"))
                parts.append(K.T(str(ex["array"][k]), 44, "good", "HEAVY"))
            parts += [K.T("=", 40, "muted"), K.T(str(ex["target"]), 44, "accent", "HEAVY")]
            eq = VGroup(*parts).arrange(RIGHT, buff=0.25).next_to(tgt, DOWN, buff=0.45).align_to(tgt, LEFT)
            s.play(FadeIn(eq, shift=UP * 0.15), run_time=0.45)
            shown.append(eq)
            anchor = eq
        s.play(*[Indicate(arr.idx[k], color=K.C["good"], scale_factor=1.6) for k in hl], run_time=0.8)

    if ex.get("output") and s.has("output"):
        s.at(s.m("output"))
        outl = VGroup(K.T(ex.get("output_label", "Output"), 30, "muted"), K.M(ex["output"], 44, "good")).arrange(RIGHT, buff=0.35)
        outl.next_to(anchor, DOWN, buff=0.4).align_to(anchor, LEFT)
        s.play(FadeIn(outl, shift=UP * 0.15), run_time=0.45)
        s.play(Circumscribe(outl[1], color=K.C["good"], buff=0.12), run_time=0.8)
        shown.append(outl)

    rules = P.get("rules", [])
    if rules:
        chips = K.chip_row([K.numbered(k + 1, r, 26, r=0.24) for k, r in enumerate(rules)]).move_to([0, -2.85, 0])
        for k, chip in enumerate(chips):
            s.at(s.m(f"rule.{k}"))
            s.play(FadeIn(chip, shift=UP * 0.2), run_time=0.4)
        shown.append(chips)
    s.leave(*shown)
