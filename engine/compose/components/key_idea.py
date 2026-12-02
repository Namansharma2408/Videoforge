"""key_idea: reframe the question, show the formula, a worked example, the question it raises,
a lookup table that answers it, and the resulting plan as numbered steps.

Data:
  kicker: "FLIP THE QUESTION"; old: struck-through question; new: the better question
  formula, example: [[text, colour], ...] (monospace rows)
  question: [[text, colour], ...] (parts coloured "good" get a pulse)
  table: {"title", "subtitle", "columns": [a, b], "rows": [[k, v], ...], "highlight_row": 2,
          "footnote": [[text, colour], ...]}
  steps: [str, ...]
Moments: header (default start), formula, example, question, table, rows, steps.
"""
from manim import DOWN, LEFT, RIGHT, UP, Create, FadeIn, FadeOut, Indicate, LaggedStart, Line, VGroup

from engine.compose import kit as K


def play(s, P):
    lab = K.T(P["kicker"], 24, "accent", "HEAVY")
    old = K.T(P["old"], 34, "muted", "MEDIUM")
    new = K.T(P["new"], 40, "text", "HEAVY")
    head = VGroup(lab, old, new).arrange(DOWN, aligned_edge=LEFT, buff=0.22).move_to([0, 2.3, 0]).align_to([-7.0, 0, 0], LEFT)
    strike = Line(old.get_left(), old.get_right(), stroke_color=K.C["accent"], stroke_width=4)
    s.at(s.m("header", s.m("start")))
    s.play(FadeIn(lab, shift=UP * 0.15), FadeIn(old, shift=UP * 0.15), run_time=0.45)
    s.play(Create(strike), run_time=0.4)
    s.play(FadeIn(new, shift=UP * 0.2), run_time=0.45)
    shown = [head, strike]

    left = None
    if P.get("formula"):
        f = K.tokens_row(P["formula"], 56, buff=0.3)
        box = K.card(f.width + 1.0, 1.5, stroke="panel_edge")
        left = VGroup(box, f.move_to(box)).move_to([-3.4, -0.35, 0])
        s.at(s.m("formula"))
        s.play(FadeIn(box, shift=UP * 0.2), LaggedStart(*[FadeIn(m, shift=UP * 0.15) for m in f], lag_ratio=0.2), run_time=0.9)
        shown.append(left)
    if P.get("example"):
        ex = K.tokens_row(P["example"], 48)
        ex.next_to(left, DOWN, buff=0.45) if left else ex.move_to([-3.4, -0.35, 0])
        s.at(s.m("example"))
        s.play(LaggedStart(*[FadeIn(m, shift=UP * 0.15) for m in ex], lag_ratio=0.12), run_time=0.9)
        shown.append(ex)
        left = ex
    q = None
    if P.get("question"):
        q = K.tokens_row(P["question"], 36, mono=False, buff=0.15)
        q.next_to(left, DOWN, buff=0.45) if left else q.move_to([-3.4, -1.5, 0])
        s.at(s.m("question"))
        s.play(FadeIn(q, shift=UP * 0.2), run_time=0.45)
        hot = [m for m, (_, c) in zip(q, P["question"]) if c == "good"]
        if hot:
            s.play(*[Indicate(m, color=K.C["good"], scale_factor=1.4) for m in hot], run_time=0.7)

    tb = P.get("table")
    if tb:
        t = K.TableV(tb.get("title", "seen"), tb.get("subtitle", "hash map"), tuple(tb.get("columns", ("value", "index"))),
                     rows=len(tb["rows"])).move_to([4.6, -0.2, 0])
        rows = [t.make_row(k, a, b) for k, (a, b) in enumerate(tb["rows"])]
        s.at(s.m("table"))
        s.play(FadeIn(t, shift=LEFT * 0.3), run_time=0.5)
        s.at(s.m("rows", s.m("table") + 1.0))
        s.play(LaggedStart(*[FadeIn(r, shift=DOWN * 0.15) for r in rows], lag_ratio=0.35), run_time=1.2)
        anims = []
        if tb.get("highlight_row") is not None:
            anims.append(rows[tb["highlight_row"]][0].animate.set_stroke(K.C["good"], 4).set_fill(K.C["good_deep"], 1))
        if tb.get("footnote"):
            fn = K.tokens_row(tb["footnote"], 30, mono=False, buff=0.25).next_to(t, DOWN, buff=0.3)
            anims.append(FadeIn(fn, shift=UP * 0.15))
            shown.append(fn)
        if anims:
            s.play(*anims, run_time=0.5)
        shown += [t, *rows]

    if P.get("steps"):
        chips = K.chip_row([K.numbered(k + 1, txt) for k, txt in enumerate(P["steps"])]).move_to([0, -3.3, 0])
        s.at(s.m("steps"))
        if q is not None:
            s.play(FadeOut(q, shift=DOWN * 0.1), run_time=0.25)
            q = None
        s.play(LaggedStart(*[FadeIn(c, shift=UP * 0.2) for c in chips], lag_ratio=0.6), run_time=2.4)
        shown.append(chips)
    if q is not None:
        shown.append(q)
    s.leave(*shown)
