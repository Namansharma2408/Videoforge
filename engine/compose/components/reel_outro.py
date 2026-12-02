"""reel_outro (9:16): complexity cards, a "tests pass" pill, then the call to action pointing at the
full video, and a follow button.

Data:
  complexity: [{"label": "TIME", "big": "O(n)", "color": "good"}, {"label": "SPACE", "big": "O(n)", "color": "warm"}]
  pass_label: "✓  ALL EXAMPLES PASS"
  cta: {"kicker": "FULL VIDEO ON YOUTUBE", "lines": ["Dry run + C++ & Java"], "button": "FOLLOW FOR MORE"}
Moments: start (complexity), pass, cta. The registry holds the segment open 3 s after `cta`.
"""
from manim import DOWN, RIGHT, UP, FadeIn, Indicate, VGroup

from engine.compose import kit as K


def play(s, P):
    shown = []
    cx = P.get("complexity") or []
    if cx:
        cards = VGroup()
        for c in cx:
            inner = VGroup(K.T(c["label"], 26, "muted", "HEAVY"), K.T(c["big"], 76, c.get("color", "text"), "HEAVY"))
            if inner[1].width > 3.45:
                inner[1].scale_to_fit_width(3.45)
            inner.arrange(DOWN, buff=0.1)
            box = K.card(3.9, 2.4, stroke=c.get("color", "edge"), sw=4)
            cards.add(VGroup(box, inner.move_to(box)))
        cards.arrange(RIGHT, buff=0.4).move_to([0, 4.3, 0])
        s.at(s.m("start"))
        for c in cards:
            s.play(FadeIn(c, shift=UP * 0.2), run_time=0.35)
        shown.append(cards)
    if P.get("pass_label") and s.has("pass"):
        p = K.pill(P["pass_label"], "good", 30, "ink", h=0.78).move_to([0, 2.25, 0])
        s.at(s.m("pass"))
        s.play(FadeIn(p, scale=0.8), run_time=0.35)
        s.play(Indicate(p, color=K.C["text"], scale_factor=1.06), run_time=0.5)
        shown.append(p)
    cta = P.get("cta")
    if cta and s.has("cta"):
        body = VGroup(K.T(cta.get("kicker", "FULL VIDEO ON YOUTUBE"), 30, "accent", "HEAVY"),
                      *[K.T(line, 50, "text", "HEAVY") for line in cta.get("lines", [])]).arrange(DOWN, buff=0.22)
        if body.width > 7.6:
            body.scale_to_fit_width(7.6)
        box = K.card(8.4, body.height + 1.0, stroke="accent", fill="#1A0A0E")
        g = VGroup(box, body.move_to(box)).move_to([0, -0.1, 0]).align_to([0, 1.3, 0], UP)
        btn = K.pill(cta.get("button", "FOLLOW FOR MORE"), size=34).scale(1.15).next_to(g, DOWN, buff=0.5)
        s.at(s.m("cta"))
        s.play(FadeIn(g, shift=UP * 0.25), run_time=0.45)
        s.play(FadeIn(btn, scale=0.8), run_time=0.35)
        s.play(Indicate(btn, color=K.C["text"], scale_factor=1.08), run_time=0.7)
        shown += [g, btn]
    s.at(P["total"] - 0.05)
