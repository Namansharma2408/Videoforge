"""reel_idea (9:16): the key insight as a formula, a worked example, the question it turns into,
and the lookup table that answers it.

Data:
  kicker: "THE TRICK"
  formula: [[text, colour], ...]; example: [[text, colour], ...]; question: [[text, colour], ...]
  table: {"title": "seen", "subtitle": "hash map", "columns": ["value", "index"], "rows": [[4, 0], ...],
          "highlight_row": 2, "footnote": [[text, colour], ...]}
Moments: start, formula, example, question, table.
"""
from manim import DOWN, UP, FadeIn, Indicate, SurroundingRectangle, VGroup

from engine.compose import kit as K


def _row(parts, size, mono=True, max_w=8.2):
    r = K.tokens_row(parts, size, mono=mono, buff=0.22)
    if r.width > max_w:
        r.scale_to_fit_width(max_w)
    return r


def play(s, P):
    kick = K.T(P.get("kicker", "THE TRICK"), 34, "accent", "HEAVY").move_to([0, 5.4, 0])
    s.at(s.m("start"))
    s.play(FadeIn(kick, shift=UP * 0.2), run_time=0.35)
    shown = [kick]
    y = 4.1
    for key, size, mono in (("formula", 58, True), ("example", 50, True), ("question", 40, False)):
        if not P.get(key):
            continue
        r = _row(P[key], size, mono)
        if key == "formula":
            box = K.card(8.6, r.height + 0.8, stroke="accent")
            r = VGroup(box, r.move_to(box))
        r.move_to([0, y, 0])
        s.at(s.m(key, s.renderer.time))
        s.play(FadeIn(r, shift=UP * 0.2), run_time=0.45)
        shown.append(r)
        y -= 1.45 if key != "example" else 1.3
    tb = P.get("table")
    if tb and s.has("table"):
        rows = tb.get("rows", [])
        t = K.TableV(tb.get("title", "seen"), tb.get("subtitle", "hash map"), tuple(tb.get("columns", ("value", "index"))),
                     width=6.4, rows=max(1, len(rows)), row_h=0.66)
        t.move_to([0, 0, 0]).align_to([0, y - 0.1, 0], UP)
        made = VGroup(*[t.make_row(k, a, b) for k, (a, b) in enumerate(rows)])
        s.at(s.m("table"))
        s.play(FadeIn(t, shift=UP * 0.2), run_time=0.4)
        s.play(*[FadeIn(r, shift=UP * 0.1) for r in made], run_time=0.45)
        shown += [t, made]
        hr = tb.get("highlight_row")
        if hr is not None:
            ring = SurroundingRectangle(made[hr], color=K.C["good"], buff=0.06, corner_radius=0.12, stroke_width=5)
            s.play(FadeIn(ring), Indicate(made[hr], color=K.C["good"], scale_factor=1.06), run_time=0.6)
            shown.append(ring)
        if tb.get("footnote"):
            fn = _row(tb["footnote"], 34, mono=False).next_to(t, DOWN, buff=0.3)
            s.play(FadeIn(fn, shift=UP * 0.1), run_time=0.3)
            shown.append(fn)
    s.leave(*shown)
