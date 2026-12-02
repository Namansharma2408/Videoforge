"""recap_outro: numbered recap steps, an optional "up next" card, then the end card. The end card
keeps the right half of the frame clear for YouTube end-screen elements.

Data:
  kicker: "RECAP"; title: "Two Sum in 3 steps"
  steps: [str, ...]; steps_language: "python" (steps are drawn as code) or "text"
  next: {"kicker": "UP NEXT", "title": "Valid Anagram", "sub": "LeetCode #242"}   (optional)
  end: {"kicker": "THANKS FOR WATCHING", "line1": "Subscribe for", "line2": "more LeetCode", "button": "SUBSCRIBE"}
Moments: recap (default start), step.N, next, end. The registry holds the segment open
14 s after `end`.
"""
from manim import DOWN, LEFT, RIGHT, UP, FadeIn, FadeOut, Indicate, VGroup

from engine.compose import kit as K


def play(s, P):
    head = VGroup(K.T(P.get("kicker", "RECAP"), 26, "accent", "HEAVY"), K.T(P["title"], 70, "text", "HEAVY"))
    head.arrange(DOWN, aligned_edge=LEFT, buff=0.12).move_to([0, 2.45, 0]).align_to([-7.0, 0, 0], LEFT)
    if head.width > 14:
        head.scale_to_fit_width(14)
    s.at(s.m("recap", s.m("start")))
    s.play(FadeIn(head, shift=UP * 0.2), run_time=0.45)
    lang = P.get("steps_language", "python")
    rows = VGroup()
    for k, r in enumerate(P["steps"]):
        g = K.numbered(k + 1, r, 34, r=0.3, mono=lang != "text", language=lang if lang != "text" else "python")
        box = K.card(8.6, 1.0, stroke="#33333A")
        if g.width > 8.0:
            g.scale_to_fit_width(8.0)
        g.move_to(box).align_to(box, LEFT).shift(RIGHT * 0.3)
        rows.add(VGroup(box, g))
    rows.arrange(DOWN, buff=0.22).next_to(head, DOWN, buff=0.5).align_to(head, LEFT)
    for k, row in enumerate(rows):
        s.at(s.m(f"step.{k}"))
        s.play(FadeIn(row, shift=RIGHT * 0.3), run_time=0.45)
    shown = [head, rows]

    nx = P.get("next")
    if nx and s.has("next"):
        nbox = K.card(5.2, 2.3, stroke="accent", fill="#1A0A0E").move_to([4.6, 0.2, 0])
        ng = VGroup(K.T(nx.get("kicker", "UP NEXT"), 22, "accent", "HEAVY"), K.T(nx["title"], 46, "text", "HEAVY"),
                    *([K.T(nx["sub"], 22, "muted")] if nx.get("sub") else [])).arrange(DOWN, aligned_edge=LEFT, buff=0.15)
        if ng.width > 4.6:
            ng.scale_to_fit_width(4.6)
        ng.move_to(nbox)
        s.at(s.m("next"))
        s.play(FadeIn(VGroup(nbox, ng), shift=LEFT * 0.3), run_time=0.5)
        shown += [nbox, ng]

    e = P["end"]
    big = VGroup(K.T(e["line1"], 66, "text", "HEAVY"), K.T(e.get("line2", ""), 66, "accent", "HEAVY")).arrange(DOWN, aligned_edge=LEFT, buff=0.1)
    btn = K.pill(e.get("button", "SUBSCRIBE"), size=30).scale(1.15)
    end = VGroup(K.T(e.get("kicker", "THANKS FOR WATCHING"), 28, "accent"), big,
                 VGroup(btn, K.M(P["handle"], 30, "muted")).arrange(RIGHT, buff=0.45)).arrange(DOWN, aligned_edge=LEFT, buff=0.4)
    if end.width > 7.2:
        end.scale_to_fit_width(7.2)
    end.move_to([0, 0.1, 0]).align_to([-7.0, 0, 0], LEFT)
    s.at(s.m("end"))
    s.play(FadeOut(VGroup(*shown), shift=UP * 0.2), run_time=0.45)
    s.play(FadeIn(end, shift=UP * 0.3), run_time=0.6)
    s.play(Indicate(btn, color=K.C["text"], scale_factor=1.08), run_time=0.8)
