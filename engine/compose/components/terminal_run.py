"""terminal_run: a terminal window that runs test calls one by one and prints their outputs.

Data:
  title: "bash - python3 solution.py"
  tests: [{"id": <line id>, "call": "twoSum([2, 7, 11, 15], 9)", "args": [...], "out": "[0, 1]"}]
         `out` is checked against the spec's solution when one is given (build fails on mismatch).
  pass_label: "{n} / {n} EXAMPLES PASSED"
  language: "python"
Moments: run (default start), <test id> for each test, pass.
"""
from manim import DOWN, LEFT, RIGHT, UP, AddTextLetterByLetter, Dot, FadeIn, Indicate, Line, VGroup

from engine.compose import kit as K


def play(s, P):
    term = K.card(13.4, 6.0, fill="#0C0C0E").move_to([0, -0.35, 0])
    bar_y = term.get_top()[1] - 0.32
    dots = VGroup(*[Dot(radius=0.065, color=c) for c in ("#FF5F57", "#FEBC2E", "#28C840")]).arrange(RIGHT, buff=0.12)
    dots.move_to([term.get_left()[0] + 0.5, bar_y, 0])
    title = K.M(P.get("title", "bash - python3 solution.py"), 18, "muted").move_to([0, bar_y, 0])
    sep = Line([term.get_left()[0], bar_y - 0.27, 0], [term.get_right()[0], bar_y - 0.27, 0],
               stroke_color=K.C["edge"], stroke_width=2)
    s.at(s.m("run", s.m("start")))
    s.play(FadeIn(VGroup(term, dots, title, sep), shift=UP * 0.2), run_time=0.5)
    x0 = term.get_left()[0] + 0.5
    y = sep.get_start()[1] - 0.55
    shown = [term, dots, title, sep]
    lang = P.get("language", "python")
    for t in P["tests"]:
        s.at(s.m(t["id"]))
        cmd = VGroup(K.T("❯", 30, "accent", "HEAVY"), K.code_line(t["call"], 28, lang)).arrange(RIGHT, buff=0.25)
        cmd.move_to([0, y, 0]).align_to([x0, 0, 0], LEFT)
        out = K.M(t.get("display_out", t["out"]), 30, "good").move_to([0, y - 0.6, 0]).align_to([x0, 0, 0], LEFT)
        ok = K.check_mark(True, 0.2).move_to([term.get_right()[0] - 0.6, y - 0.6, 0])
        s.play(AddTextLetterByLetter(cmd[1], time_per_char=0.02), FadeIn(cmd[0]), run_time=0.8)
        s.play(FadeIn(out, shift=RIGHT * 0.15), FadeIn(ok, scale=1.4), run_time=0.35)
        shown += [cmd, out, ok]
        y -= 1.45
    if s.has("pass"):
        n = len(P["tests"])
        p = K.pill(P.get("pass_label", "✓  {n} / {n} EXAMPLES PASSED").format(n=n), "good", 26, "ink", h=0.62)
        p.move_to([0, term.get_bottom()[1] + 0.6, 0])
        s.at(s.m("pass"))
        s.play(FadeIn(p, scale=0.8), run_time=0.4)
        s.play(Indicate(p, color=K.C["text"], scale_factor=1.06), run_time=0.6)
        shown.append(p)
    s.leave(*shown)
