"""code_show: the same solution in other languages, one editor window at a time (e.g. C++ then Java),
with a side card naming the language and how the code was checked.

Data:
  codes: [{"language": "cpp", "label": "C++", "file": "solution.cpp", "code": [...],
           "line": <narration line id> (default: the Nth line), "arg_types": [...] (verifier override),
           "verify": true}]
  side_kicker: "SAME IDEA IN"; checked_label: "COMPILED + TESTED"
  Every cpp/java item is compiled exactly as shown and run on the terminal_run tests before the
  render starts (engine/compose/verify.py); the build fails if it does not compile or the outputs differ.
Lines: give each line `hold` (seconds) to keep its code on screen that long, e.g. 5.
Moments: code.N.
"""
from manim import DOWN, LEFT, RIGHT, UP, AddTextLetterByLetter, FadeIn, FadeOut, LaggedStart, Line, Rectangle, VGroup, linear

from engine.compose import kit as K

LABELS = {"cpp": "C++", "java": "Java", "python": "Python"}
FILES = {"cpp": "solution.cpp", "java": "Solution.java", "python": "solution.py"}


def _side(P, item, check):
    box = K.card(3.6, 5.2, stroke="accent").move_to([5.55, -0.25, 0])
    top = box.get_top()[1]
    x0 = box.get_left()[0] + 0.32
    kick = K.T(P.get("side_kicker", "SAME IDEA IN"), 20, "accent", "HEAVY")
    name = K.T(item.get("label") or LABELS.get(item["language"], item["language"]), 64, "text", "HEAVY")
    if name.width > 3.0:
        name.scale_to_fit_width(3.0)
    head = VGroup(kick, name).arrange(DOWN, aligned_edge=LEFT, buff=0.12)
    head.move_to([0, top - 0.35 - head.height / 2, 0]).align_to([x0, 0, 0], LEFT)
    rows = VGroup()
    if check:
        rows.add(K.T(P.get("checked_label", "COMPILED + TESTED"), 20, "muted", "HEAVY"))
        for txt in (check["compiler"], f"{check['passed']} / {check['passed']} examples"):
            r = VGroup(K.check_mark(True, 0.15), K.T(txt, 24, "text")).arrange(RIGHT, buff=0.18)
            rows.add(r)
        rows.arrange(DOWN, aligned_edge=LEFT, buff=0.22)
        if rows.width > 3.0:
            rows.scale_to_fit_width(3.0)
        rows.next_to(head, DOWN, buff=0.55).align_to(head, LEFT)
    track = Line([x0, box.get_bottom()[1] + 0.4, 0], [box.get_right()[0] - 0.32, box.get_bottom()[1] + 0.4, 0],
                 stroke_color=K.C["panel_edge"], stroke_width=6)
    return VGroup(box, head, rows, track), track


def play(s, P):
    codes = P["codes"]
    checks = P.get("checks") or {}
    shown = []
    for k, item in enumerate(codes):
        lang = item["language"]
        win = K.window(item["code"], item.get("file") or FILES.get(lang, "solution"), 10.6, 26, buff=0.13,
                       language=lang, max_h=6.1)
        win.move_to([-1.75, -0.25, 0])
        side, track = _side(P, item, checks.get(str(k)) or checks.get(k))
        s.at(s.m(f"code.{k}"))
        if shown:
            s.play(*[FadeOut(m, shift=UP * 0.15) for m in shown], run_time=0.35)
        s.play(FadeIn(win[:4], shift=UP * 0.2), FadeIn(side, shift=LEFT * 0.2), run_time=0.45)
        s.play(LaggedStart(*[AddTextLetterByLetter(r, time_per_char=0.01) for r in win.body], lag_ratio=0.25),
               run_time=min(1.4, 0.4 + 0.07 * len(item["code"])))
        # a bar that fills while this code stays up, so viewers can see how long they have
        end = s.m(f"code.{k + 1}") if k + 1 < len(codes) else P["total"] - 0.4
        left = end - s.renderer.time - 0.4
        if left > 0.3:
            fill = Rectangle(width=0.01, height=0.06, fill_color=K.C["accent"], fill_opacity=1, stroke_width=0)
            fill.move_to(track.get_start(), aligned_edge=LEFT)
            s.add(fill)
            s.play(fill.animate.stretch_to_fit_width(track.get_length()).move_to(track.get_start(), aligned_edge=LEFT),
                   run_time=left, rate_func=linear)
            side.add(fill)
        shown = [win, side]
    s.leave(*shown)
