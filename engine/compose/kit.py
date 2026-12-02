"""Manim building blocks shared by all compose components.

Colours, fonts and syntax colours come from the spec (brand block) through `setup(plan)`;
nothing here hard-codes a series look. Components read colours as kit.C["accent"] etc.
Gotcha: some glyphs ("•", ">>>") crash Manim Text in JetBrains Mono, so keep them out of
monospace text.
"""
from __future__ import annotations

from manim import (BOLD, DOWN, LEFT, PI, RIGHT, UP, Circle, Dot, Line, MarkupText, Rectangle,
                   RoundedRectangle, Text, Triangle, VGroup)

from engine.compose import syntax

C: dict[str, str] = {}
SYN: dict[str, str] = {}
SANS = "Fira Sans"
MONO = "JetBrainsMono Nerd Font Mono"


def setup(plan: dict) -> None:
    global SANS, MONO
    C.clear()
    C.update(plan["palette"])
    SYN.clear()
    SYN.update(plan["syntax"])
    SANS, MONO = plan["fonts"]["sans"], plan["fonts"]["mono"]


def col(name: str) -> str:
    """A colour token from the palette, or a literal #hex."""
    return name if name.startswith("#") else C[name]


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def T(text, size=30, color="text", weight=BOLD):
    return Text(text, font=SANS, font_size=size, color=col(color), weight=weight, disable_ligatures=True)


def M(text, size=30, color="text"):
    # calt=0: JetBrains Mono merges "..." / "->" into one glyph, which breaks Manim's per-char split (IndexError)
    return MarkupText(f'<span font_features="calt=0,liga=0">{esc(text)}</span>', font=MONO, font_size=size,
                      color=col(color), disable_ligatures=True)


def code_line(line: str, size: float, language="python"):
    if not line.strip():
        # Text(" ") has no glyphs and crashes Manim (IndexError); an invisible glyph keeps the row height
        return M("|", size).set_opacity(0)
    mk = "".join(f'<span foreground="{c}">{esc(t).replace(" ", " ")}</span>'
                 for t, c in syntax.tokens(line, language, SYN))
    # calt=0: no programming ligatures, so code shows the real characters (i++, <>, ->, !=, <=)
    return MarkupText(f'<span font_features="calt=0,liga=0">{mk}</span>', font=MONO, font_size=size, disable_ligatures=True)


def code_rows(lines, size=28, buff=0.2, language="python"):
    rows = VGroup(*[code_line(l.lstrip(), size, language) for l in lines]).arrange(DOWN, aligned_edge=LEFT, buff=buff)
    cw = M("MMMMMMMMMM", size).width / 10
    for r, l in zip(rows, lines):
        r.shift(RIGHT * cw * (len(l) - len(l.lstrip())))
    return rows


def card(width, height, stroke="edge", fill="panel", sw=3, r=0.2):
    return RoundedRectangle(corner_radius=r, width=width, height=height, fill_color=col(fill), fill_opacity=1,
                            stroke_color=col(stroke), stroke_width=sw)


def window(lines, filename, width, size=28, buff=0.2, language="python", max_h=None):
    """Editor window: traffic lights, file name, highlighted code. `.body` holds the code rows."""
    body = code_rows(lines, size, buff, language)
    if body.width > width - 0.9:
        body.scale_to_fit_width(width - 0.9)
    if max_h and body.height > max_h - 1.25:
        body.scale_to_fit_height(max_h - 1.25)
    box = card(width, body.height + 1.25, stroke="panel_edge")
    bar_y = box.get_top()[1] - 0.32
    dots = VGroup(*[Dot(radius=0.065, color=c) for c in ("#FF5F57", "#FEBC2E", "#28C840")]).arrange(RIGHT, buff=0.12)
    dots.move_to([box.get_left()[0] + 0.5, bar_y, 0])
    fname = M(filename, 18, "muted").move_to([0, bar_y, 0]).align_to(box, RIGHT).shift(LEFT * 0.32)
    sep = Line([box.get_left()[0], bar_y - 0.27, 0], [box.get_right()[0], bar_y - 0.27, 0],
               stroke_color=col("panel_edge"), stroke_width=2)
    body.next_to(sep, DOWN, buff=0.3).align_to(box, LEFT).shift(RIGHT * 0.45)
    g = VGroup(box, dots, fname, sep, body)
    g.body = body
    return g


def pill(text, color="accent", size=22, text_color="text", h=0.5):
    t = T(text, size, text_color)
    p = RoundedRectangle(corner_radius=h / 2, width=t.width + 0.6, height=h, fill_color=col(color), fill_opacity=1,
                         stroke_width=0)
    return VGroup(p, t.move_to(p))


def numbered(n, text, size=26, r=0.26, mono=False, language="python"):
    badge = Circle(radius=r, fill_color=col("accent"), fill_opacity=1, stroke_width=0)
    lab = code_line(text, size, language) if mono else T(text, size, "text", BOLD)
    return VGroup(VGroup(badge, T(str(n), int(size * 0.92), "text", "HEAVY").move_to(badge)), lab).arrange(RIGHT, buff=0.25)


def chip_row(items, height=0.85, buff=0.3, max_w=15.0):
    """Row of rounded chips; each item is a mobject placed centred in its chip."""
    chips = VGroup()
    for g in items:
        b = card(g.width + 0.6, height, stroke="#33333A")
        chips.add(VGroup(b, g.move_to(b)))
    chips.arrange(RIGHT, buff=buff)
    if chips.width > max_w:
        chips.scale_to_fit_width(max_w)
    return chips


def wrap(text, size, width, weight=BOLD, color="text", buff=0.14):
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if Text(trial, font=SANS, font_size=size, weight=weight).width > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = trial
    lines.append(cur)
    return VGroup(*[Text(l, font=SANS, font_size=size, weight=weight, color=col(color)) for l in lines]).arrange(
        DOWN, buff=buff, aligned_edge=LEFT)


def tokens_row(parts, size=48, mono=True, buff=0.26):
    """[[text, colour], ...] -> a row of text pieces (formulas, equations, questions)."""
    mk = (lambda t, c: M(t, size, c)) if mono else (lambda t, c: T(t, size, c, "HEAVY"))
    return VGroup(*[mk(t, c) for t, c in parts]).arrange(RIGHT, buff=buff)


def check_mark(ok=True, r=0.24):
    c = Circle(radius=r, fill_color=col("good" if ok else "accent"), fill_opacity=1, stroke_width=0)
    s = T("✓" if ok else "✕", int(r * 110), "ink" if ok else "text", "HEAVY").move_to(c)
    return VGroup(c, s)


class ArrayV(VGroup):
    """Row of value cells with index labels underneath and an optional name on the left."""

    def __init__(self, vals, cell=1.15, size=46, name=None):
        super().__init__()
        self.cells, self.vals, self.idx = VGroup(), VGroup(), VGroup()
        for _ in vals:
            self.cells.add(card(cell, cell, stroke="#3A3A44", r=0.14))
        self.cells.arrange(RIGHT, buff=0.14)
        for k, (sq, v) in enumerate(zip(self.cells, vals)):
            self.vals.add(T(str(v), size, "text", "HEAVY").move_to(sq))
            self.idx.add(M(str(k), 22, "muted").next_to(sq, DOWN, buff=0.16))
        self.add(self.cells, self.vals, self.idx)
        if name:
            self.name = M(name, 26, "muted").next_to(self.cells, LEFT, buff=0.35)
            self.add(self.name)

    def mark(self, k, color, fill="panel", sw=5):
        return self.cells[k].animate.set_stroke(col(color), sw).set_fill(col(fill), 1)


def pointer(label, color="accent", size=26):
    tri = Triangle(fill_color=col(color), fill_opacity=1, stroke_width=0).scale(0.13).rotate(PI)
    return VGroup(T(label, size, color, "HEAVY"), tri).arrange(DOWN, buff=0.06)


def ptr_to(p, cell):
    return p.copy().next_to(cell, UP, buff=0.12).get_center()


class TableV(VGroup):
    """Two-column lookup table (e.g. a hash map value -> index) that grows row by row.
    Row positions are read from live mobjects, so the table can be moved after construction."""

    def __init__(self, title="seen", subtitle="hash map", columns=("value", "index"), width=4.6, rows=5, row_h=0.62):
        super().__init__()
        self.w, self.row_h = width, row_h
        head = VGroup(M(title, 30, "warm"), T(subtitle, 20, "muted", "MEDIUM")).arrange(RIGHT, buff=0.25, aligned_edge=DOWN)
        self.box = card(width, 1.15 + rows * row_h)
        head.next_to(self.box.get_top(), DOWN, buff=0.22).align_to(self.box, LEFT).shift(RIGHT * 0.35)
        cx = [self.box.get_left()[0] + width * 0.3, self.box.get_left()[0] + width * 0.72]
        y = head.get_bottom()[1] - 0.32
        self.cols = VGroup(T(columns[0], 20, "muted"), T(columns[1], 20, "muted"))
        self.cols[0].move_to([cx[0], y, 0])
        self.cols[1].move_to([cx[1], y, 0])
        self.rule = Line([self.box.get_left()[0] + 0.25, y - 0.22, 0], [self.box.get_right()[0] - 0.25, y - 0.22, 0],
                         stroke_color=col("edge"), stroke_width=2)
        self.add(self.box, head, self.cols, self.rule)

    @property
    def cx(self):
        return [self.cols[0].get_center()[0], self.cols[1].get_center()[0]]

    @property
    def y0(self):
        return self.rule.get_center()[1] - self.row_h / 2 - 0.06

    def make_empty(self):
        return T("empty", 24, "dim", "MEDIUM").move_to([self.box.get_center()[0], self.y0, 0])

    def make_row(self, k, key, value):
        y = self.y0 - k * self.row_h
        bg = RoundedRectangle(corner_radius=0.1, width=self.w - 0.5, height=self.row_h - 0.1, fill_color=col("panel2"),
                              fill_opacity=1, stroke_color=col("edge"), stroke_width=2).move_to([self.box.get_center()[0], y, 0])
        a = T(str(key), 32, "text", "HEAVY").move_to([self.cx[0], y, 0])
        arr = T("→", 26, "muted").move_to([(self.cx[0] + self.cx[1]) / 2, y, 0])
        b = T(str(value), 32, "warm", "HEAVY").move_to([self.cx[1], y, 0])
        return VGroup(bg, a, arr, b)


def accent_card(inner, width, stroke="panel_edge", pad=0.6):
    """Card with a vertical accent stripe on the left; `inner` is left-aligned inside."""
    box = card(width, inner.height + 1.0, stroke=stroke)
    stripe = Rectangle(width=0.1, height=box.height - 0.5, fill_color=col("accent"), fill_opacity=1, stroke_width=0)
    stripe.move_to(box.get_left() + RIGHT * 0.28)
    inner.move_to(box).align_to(box, LEFT).shift(RIGHT * pad)
    return VGroup(box, stripe, inner)
