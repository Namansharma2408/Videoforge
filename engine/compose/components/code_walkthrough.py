"""code_walkthrough: editor window that types the code in, then highlights lines in sync with
the narration while a side card shows a short note for each line.

Data:
  code: [lines] (defaults to the spec's solution.code); file: "solution.py"; language: "python"
  note_label: "NOTE"
Lines: each narration line may carry `hl` (1-based code lines) and `note` (short text rows;
rows containing = { } [ ] are drawn in monospace).
Moments: one per line id.
"""
from manim import DOWN, LEFT, RIGHT, UP, AddTextLetterByLetter, FadeIn, FadeOut, LaggedStart, Rectangle, Transform, VGroup

from engine.compose import kit as K


def play(s, P):
    code = P.get("code") or P["solution_code"]
    reel = P.get("format") == "reel_9x16"
    if reel:   # 9:16: code window on top, note card underneath
        win = K.window(code, P.get("file", "solution.py"), 8.7, 30, buff=0.3, language=P.get("language", "python"), max_h=6.0)
        win.move_to([0, 0, 0]).align_to([0, 5.95, 0], UP)
        nb = K.card(8.7, 2.3, stroke="accent").move_to([0, 0, 0]).align_to([0, win.get_bottom()[1] - 0.35, 0], UP)
        note_w, note_size = 7.6, 40
    else:
        win = K.window(code, P.get("file", "solution.py"), 11.1, 30, buff=0.3,
                       language=P.get("language", "python"), max_h=P.get("max_height"))
        win.move_to([-2.0, -0.15, 0])
        nb = K.card(3.75, 2.6, stroke="accent").move_to([5.6, 0.9, 0])
        note_w, note_size = 3.15, 32
    body = win.body
    nl = K.T(P.get("note_label", "NOTE"), 20, "accent", "HEAVY").next_to(nb.get_corner(LEFT + UP), DOWN + RIGHT, buff=0.3)
    first = P["lines"][0]["id"]
    s.at(s.m(first))
    s.play(FadeIn(win[:4], shift=UP * 0.2), run_time=0.45)
    s.play(FadeIn(nb, shift=LEFT * 0.2), FadeIn(nl), run_time=0.3)
    s.play(LaggedStart(*[AddTextLetterByLetter(r, time_per_char=0.012) for r in body], lag_ratio=0.6),
           run_time=max(0.8, min(2.6, s.end_of(first) - s.renderer.time)))

    bar = note = None
    for ln in P["lines"]:
        s.at(s.m(ln["id"]))
        anims = []
        hl = ln.get("hl") or []
        if hl:
            top, bot = body[hl[0] - 1], body[hl[-1] - 1]
            h = top.get_top()[1] - bot.get_bottom()[1] + 0.2
            cy = (top.get_top()[1] + bot.get_bottom()[1]) / 2
            nbar = Rectangle(width=win[0].width - 0.16, height=h, fill_color=K.C["accent_deep"], fill_opacity=0.22,
                             stroke_color=K.C["accent"], stroke_width=2).move_to([win[0].get_center()[0], cy, 0])
            if bar is None:
                bar = nbar
                anims.append(FadeIn(nbar))
                s.add_foreground_mobject(body)
            else:
                anims.append(Transform(bar, nbar))
            anims += [r.animate.set_opacity(1 if k in hl else 0.4) for k, r in enumerate(body, 1)]
        if ln.get("note"):
            n = VGroup(*[K.M(t, note_size - 2) if any(ch in t for ch in "={}[]") else K.T(t, note_size, "text", "HEAVY")
                         for t in ln["note"]]).arrange(DOWN, aligned_edge=LEFT, buff=0.18)
            if n.width > note_w:
                n.scale_to_fit_width(note_w)
            if reel and n.height > nb.height - 0.75:
                n.scale_to_fit_height(nb.height - 0.75)
            n.next_to(nl, DOWN, buff=0.3).align_to(nl, LEFT)
            anims.append(FadeIn(n, shift=UP * 0.12))
            if note is not None:
                anims.append(FadeOut(note, shift=UP * 0.12))
            note = n
        if anims:
            s.play(*anims, run_time=0.45)
    s.leave(win, nb, nl, *(x for x in (note, bar) if x is not None))
