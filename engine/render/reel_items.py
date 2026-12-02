"""Template-aware content for the 9:16 reel card.

The reel card used to draw only code, recap points and a single description,
so flowcharts, steps, lists, comparisons, tables, data structures and analogies
rendered as an empty panel. This module draws them inside the shared card and
returns one box per item, in reveal order. The frame renderer hides the boxes
that are not revealed yet (by pasting the empty card over them) and fades each
one in as the scene plays.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from PIL import Image, ImageDraw

Box = Tuple[int, int, int, int]

ITEM_TEMPLATES = {
    "flowchart", "step_by_step", "list_reveal", "compare_two", "table_pattern",
    "data_structure", "analogy", "outro_cta", "definition", "hook_question", "callout_tip",
}

# Short label for the chapter chip when the scene title comes from the chapter.
KIND_LABELS = {
    "flowchart": "FLOW", "step_by_step": "STEP BY STEP", "list_reveal": "KEY IDEAS",
    "compare_two": "COMPARE", "table_pattern": "AT A GLANCE", "data_structure": "STRUCTURE",
    "analogy": "ANALOGY", "callout_tip": "KEY INSIGHT",
}


def _hex(value: str, alpha: int = 255) -> Tuple[int, int, int, int]:
    value = value.lstrip("#")
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16), alpha)


def _mix(a: str, b: str, t: float) -> Tuple[int, int, int, int]:
    ca, cb = _hex(a), _hex(b)
    return tuple(int(ca[i] + (cb[i] - ca[i]) * t) for i in range(3)) + (255,)


@dataclass
class Kit:
    """Everything the drawers need from the card renderer."""
    image: Image.Image
    scale: float
    font: Callable[[str, str, float], Any]          # (family, style, px) -> PIL font
    icon: Callable[[str, int], Optional[Image.Image]]
    wrap: Callable[[ImageDraw.ImageDraw, str, Any, int], List[str]]
    fg: str
    muted: str
    main: str        # accent_1
    soft: str        # accent_2
    panel: str       # bg_2
    sand: str        # bg_3
    bg: str          # bg_1

    @property
    def draw(self) -> ImageDraw.ImageDraw:
        return ImageDraw.Draw(self.image)

    def s(self, v: float) -> int:
        return int(round(v * self.scale))

    # -- text helpers -------------------------------------------------------
    def fit(self, text: str, family: str, style: str, size: float, max_w: int,
            min_size: float = 22, max_lines: int = 1) -> Tuple[Any, List[str]]:
        size = self.s(size)
        floor = self.s(min_size)
        d = self.draw
        while True:
            f = self.font(family, style, size)
            lines = self.wrap(d, text, f, max_w)
            if len(lines) <= max_lines and all(d.textbbox((0, 0), ln, font=f)[2] <= max_w for ln in lines):
                return f, lines
            if size <= floor:
                return f, lines[:max_lines]
            size -= max(1, self.s(2))

    def text_block(self, lines: Sequence[str], f: Any, x: int, y: int, fill, *, center_w: int = 0,
                   gap: int = 6) -> int:
        d = self.draw
        asc = d.textbbox((0, 0), "Ag", font=f)
        lh = asc[3] - asc[1] + self.s(gap)
        for ln in lines:
            if center_w:
                w = d.textbbox((0, 0), ln, font=f)[2]
                d.text((x + (center_w - w) // 2, y), ln, font=f, fill=fill)
            else:
                d.text((x, y), ln, font=f, fill=fill)
            y += lh
        return y

    def line_h(self, f: Any, n: int, gap: int = 6) -> int:
        bb = self.draw.textbbox((0, 0), "Ag", font=f)
        return n * (bb[3] - bb[1] + self.s(gap)) - self.s(gap)

    def paste_icon(self, icon_id: Optional[str], cx: int, cy: int, size: int, color: str) -> None:
        if not icon_id:
            return
        img = self.icon(icon_id, size)
        if img is None:
            return
        tinted = Image.new("RGBA", img.size, _hex(color))
        tinted.putalpha(img.getchannel("A"))
        self.image.alpha_composite(tinted, (cx - img.width // 2, cy - img.height // 2))

    def arrow(self, x0: int, y0: int, x1: int, y1: int, color, width: int = 0) -> None:
        d = self.draw
        width = width or max(2, self.s(4))
        d.line((x0, y0, x1, y1), fill=color, width=width)
        head = self.s(13)
        if abs(x1 - x0) >= abs(y1 - y0):
            sgn = 1 if x1 >= x0 else -1
            d.polygon([(x1, y1), (x1 - sgn * head, y1 - head * 0.7), (x1 - sgn * head, y1 + head * 0.7)], fill=color)
        else:
            sgn = 1 if y1 >= y0 else -1
            d.polygon([(x1, y1), (x1 - head * 0.7, y1 - sgn * head), (x1 + head * 0.7, y1 - sgn * head)], fill=color)


def _txt(v: Any) -> str:
    if isinstance(v, dict):
        return str(v.get("text") or v.get("title") or v.get("label") or "")
    return str(v)


# ---------------------------------------------------------------------------
# Drawers. Each returns reveal boxes (x0, y0, x1, y1) in order.
# ---------------------------------------------------------------------------

def _flowchart(k: Kit, c: Dict, box: Box) -> List[Box]:
    nodes = [n for n in c.get("nodes", []) if isinstance(n, dict)][:9]
    edges = [e for e in c.get("edges", []) if isinstance(e, dict)]
    if not nodes:
        return []
    x0, y0, x1, y1 = box
    ids = [str(n.get("id")) for n in nodes]
    pos = {nid: i for i, nid in enumerate(ids)}
    chain, jumps = {}, []
    for e in edges:
        a, b = pos.get(str(e.get("from"))), pos.get(str(e.get("to")))
        if a is None or b is None:
            continue
        if b == a + 1:
            chain[a] = str(e.get("label") or "")
        else:
            jumps.append((a, b, str(e.get("label") or "")))

    n = len(nodes)
    gutter = k.s(190) if jumps else 0
    col_w = min(k.s(640), (x1 - x0) - gutter)
    cx0 = x0 + ((x1 - x0) - gutter - col_w) // 2
    cx1 = cx0 + col_w
    row = (y1 - y0) / n
    node_h = int(min(k.s(104), row * 0.64))
    d = k.draw
    centers, boxes = [], []
    for i, node in enumerate(nodes):
        top = int(y0 + i * row + (row - node_h) / 2)
        bot = top + node_h
        shape = str(node.get("shape") or "process")
        if shape in ("start", "end"):
            d.rounded_rectangle((cx0, top, cx1, bot), radius=node_h // 2, fill=_mix(k.soft, k.panel, .45),
                                outline=_hex(k.main), width=max(2, k.s(3)))
        elif shape == "decision":
            inset = node_h // 2
            d.polygon([(cx0 + inset, top), (cx1 - inset, top), (cx1, (top + bot) // 2), (cx1 - inset, bot),
                       (cx0 + inset, bot), (cx0, (top + bot) // 2)], fill=_hex(k.sand), outline=_hex(k.main))
            d.line([(cx0 + inset, top), (cx1 - inset, top), (cx1, (top + bot) // 2), (cx1 - inset, bot),
                    (cx0 + inset, bot), (cx0, (top + bot) // 2), (cx0 + inset, top)],
                   fill=_hex(k.main), width=max(2, k.s(3)))
        else:
            d.rounded_rectangle((cx0, top, cx1, bot), radius=k.s(22), fill=_hex(k.panel),
                                outline=_hex(k.main), width=max(2, k.s(3)))
            # small index badge
        f, lines = k.fit(str(node.get("text", "")), "sans", "semibold", 40, col_w - k.s(100), 24, 1)
        th = k.line_h(f, len(lines))
        k.text_block(lines, f, cx0, (top + bot) // 2 - th // 2 - k.s(4), _hex(k.fg), center_w=col_w)
        centers.append((top, bot))
        reveal_top = int(y0 + i * row) if i else top - k.s(6)
        boxes.append((cx0 - k.s(8), reveal_top, cx1 + k.s(8) + (k.s(150) if gutter == 0 else 0),
                      min(int(y0 + (i + 1) * row) if i < n - 1 else bot + k.s(6), y1)))

    mid = (cx0 + cx1) // 2
    lab_font = k.font("sans", "semibold", k.s(26))
    for i in range(n - 1):
        if i not in chain:
            continue
        a_bot, b_top = centers[i][1], centers[i + 1][0]
        k.arrow(mid, a_bot + k.s(4), mid, b_top - k.s(6), _hex(k.main))
        if chain[i]:
            d.text((mid + k.s(18), (a_bot + b_top) // 2 - k.s(16)), chain[i], font=lab_font, fill=_hex(k.muted))

    for j, (a, b, label) in enumerate(jumps):
        lane = cx1 + k.s(34) + j * k.s(40)
        ya = (centers[a][0] + centers[a][1]) // 2
        yb = (centers[b][0] + centers[b][1]) // 2
        col = _hex(k.main)
        w = max(2, k.s(4))
        d.line((cx1, ya, lane, ya), fill=col, width=w)
        d.line((lane, ya, lane, yb), fill=col, width=w)
        k.arrow(lane, yb, cx1 + k.s(6), yb, col)
        if label:
            lf, ll = k.fit(label, "sans", "semibold", 26, x1 - lane - k.s(14), 18, 2)
            k.text_block(ll, lf, lane + k.s(12), (ya + yb) // 2 - k.line_h(lf, len(ll)) // 2, _hex(k.muted))
    if jumps:
        boxes.append((cx1 + k.s(4), y0, x1 + k.s(30), y1))
    return boxes


def _steps(k: Kit, c: Dict, box: Box) -> List[Box]:
    steps = [s for s in c.get("steps", []) if isinstance(s, dict)][:6]
    if not steps:
        return []
    x0, y0, x1, y1 = box
    n = len(steps)
    row = (y1 - y0) / n
    r = int(min(k.s(40), row * 0.28))
    d = k.draw
    bubble_x = x0 + r + k.s(6)
    text_x = bubble_x + r + k.s(34)
    icon_size = int(min(k.s(64), row * 0.45))
    text_w = x1 - text_x - icon_size - k.s(24)
    boxes = []
    for i, st in enumerate(steps):
        top = int(y0 + i * row)
        cy = int(top + row / 2)
        if i < n - 1:
            d.line((bubble_x, cy + r, bubble_x, int(cy + row - r)), fill=_hex(k.soft), width=max(2, k.s(4)))
        d.ellipse((bubble_x - r, cy - r, bubble_x + r, cy + r), fill=_hex(k.main))
        nf = k.font("display", "bold", int(r * 1.05))
        num = str(i + 1)
        bb = d.textbbox((0, 0), num, font=nf)
        d.text((bubble_x - (bb[2] - bb[0]) // 2 - bb[0], cy - (bb[3] - bb[1]) // 2 - bb[1]), num, font=nf,
               fill=_hex(k.panel))
        tf, tl = k.fit(str(st.get("title", "")), "display", "semibold", 44, text_w, 28, 1)
        detail = str(st.get("detail") or "")
        df, dl = (k.fit(detail, "sans", "regular", 32, text_w, 22, 2) if detail else (None, []))
        th = k.line_h(tf, 1) + (k.s(10) + k.line_h(df, len(dl)) if dl else 0)
        ty = cy - th // 2 - k.s(4)
        ty = k.text_block(tl, tf, text_x, ty, _hex(k.fg))
        if dl:
            k.text_block(dl, df, text_x, ty + k.s(4), _hex(k.muted))
        k.paste_icon(st.get("icon"), x1 - icon_size // 2 - k.s(4), cy, icon_size, k.main)
        boxes.append((x0 - k.s(10), top, x1 + k.s(10), int(top + row)))
    return boxes


def _list(k: Kit, c: Dict, box: Box) -> List[Box]:
    items = [i for i in c.get("items", []) if i][:6]
    if not items:
        return []
    x0, y0, x1, y1 = box
    n = len(items)
    row = (y1 - y0) / n
    d = k.draw
    disc = int(min(k.s(92), row * 0.62))
    text_x = x0 + disc + k.s(32)
    boxes = []
    for i, it in enumerate(items):
        top = int(y0 + i * row)
        cy = int(top + row / 2)
        icon_id = it.get("icon") if isinstance(it, dict) else None
        d.ellipse((x0, cy - disc // 2, x0 + disc, cy + disc // 2), fill=_mix(k.soft, k.panel, .55),
                  outline=_hex(k.main), width=max(2, k.s(3)))
        if icon_id:
            k.paste_icon(icon_id, x0 + disc // 2, cy, int(disc * 0.56), k.main)
        else:
            d.ellipse((x0 + disc // 2 - k.s(9), cy - k.s(9), x0 + disc // 2 + k.s(9), cy + k.s(9)), fill=_hex(k.main))
        f, lines = k.fit(_txt(it), "sans", "semibold", 42, x1 - text_x, 28, 2)
        th = k.line_h(f, len(lines))
        k.text_block(lines, f, text_x, cy - th // 2 - k.s(4), _hex(k.fg))
        if i < n - 1:
            ly = int(top + row)
            d.line((text_x, ly, x1, ly), fill=_hex(k.sand), width=max(1, k.s(2)))
        boxes.append((x0 - k.s(10), top, x1 + k.s(10), int(top + row)))
    return boxes


def _compare(k: Kit, c: Dict, box: Box) -> List[Box]:
    rows = [r for r in c.get("rows", []) if isinstance(r, dict)][:6]
    x0, y0, x1, y1 = box
    d = k.draw
    gap = k.s(22)
    col_w = (x1 - x0 - gap) // 2
    lx, rx = x0, x0 + col_w + gap
    head_h = k.s(150)
    boxes = []
    for side, (cx, title, icon_id, fill) in enumerate((
            (lx, c.get("left_title", ""), c.get("left_icon"), _mix(k.sand, k.panel, .2)),
            (rx, c.get("right_title", ""), c.get("right_icon"), _mix(k.soft, k.panel, .45)))):
        d.rounded_rectangle((cx, y0, cx + col_w, y0 + head_h), radius=k.s(26), fill=fill,
                            outline=_hex(k.main), width=max(2, k.s(3)))
        has_icon = bool(icon_id)
        if has_icon:
            k.paste_icon(icon_id, cx + col_w // 2, y0 + k.s(44), k.s(52), k.main)
        f, lines = k.fit(str(title), "display", "semibold", 38, col_w - k.s(30), 24, 2)
        ty = y0 + (k.s(84) if has_icon else head_h // 2 - k.line_h(f, len(lines)) // 2)
        k.text_block(lines, f, cx, ty, _hex(k.fg), center_w=col_w)
    boxes.append((x0 - k.s(8), y0 - k.s(8), x1 + k.s(8), y0 + head_h + k.s(8)))
    if not rows:
        return boxes
    body_top = y0 + head_h + k.s(26)
    row = (y1 - body_top) / len(rows)
    cell_h = int(min(k.s(130), row - k.s(16)))
    vs_font = k.font("display", "bold", k.s(26))
    for i, r in enumerate(rows):
        top = int(body_top + i * row)
        for cx, val in ((lx, r.get("left", "")), (rx, r.get("right", ""))):
            d.rounded_rectangle((cx, top, cx + col_w, top + cell_h), radius=k.s(20), fill=_hex(k.panel),
                                outline=_hex(k.sand), width=max(2, k.s(2)))
            f, lines = k.fit(str(val), "sans", "medium", 36, col_w - k.s(36), 22, 2)
            k.text_block(lines, f, cx, top + cell_h // 2 - k.line_h(f, len(lines)) // 2 - k.s(4), _hex(k.fg),
                         center_w=col_w)
        mx = x0 + col_w + gap // 2
        d.ellipse((mx - k.s(22), top + cell_h // 2 - k.s(22), mx + k.s(22), top + cell_h // 2 + k.s(22)),
                  fill=_hex(k.main))
        bb = d.textbbox((0, 0), "vs", font=vs_font)
        d.text((mx - (bb[2] - bb[0]) // 2 - bb[0], top + cell_h // 2 - (bb[3] - bb[1]) // 2 - bb[1]), "vs",
               font=vs_font, fill=_hex(k.panel))
        boxes.append((x0 - k.s(8), top - k.s(6), x1 + k.s(8), top + cell_h + k.s(8)))
    return boxes


def _table(k: Kit, c: Dict, box: Box) -> List[Box]:
    headers = [str(h) for h in c.get("headers", [])][:4]
    rows = [r for r in c.get("rows", []) if isinstance(r, (list, tuple))][:6]
    if not headers:
        return []
    x0, y0, x1, y1 = box
    d = k.draw
    ncol = len(headers)
    n = len(rows) + 1
    row = min((y1 - y0) / n, k.s(140))
    top0 = int(y0 + ((y1 - y0) - row * n) / 2)
    # first column narrower when there are two columns of short labels
    widths = [(x1 - x0) / ncol] * ncol
    if ncol == 2:
        widths = [(x1 - x0) * 0.46, (x1 - x0) * 0.54]
    xs = [x0]
    for w in widths:
        xs.append(xs[-1] + w)
    boxes = []
    for r in range(n):
        top = int(top0 + r * row)
        bot = int(top + row - k.s(10))
        is_head = r == 0
        fill = _mix(k.main, k.panel, .15) if is_head else (_hex(k.panel) if r % 2 else _mix(k.sand, k.panel, .55))
        d.rounded_rectangle((x0, top, x1, bot), radius=k.s(20), fill=fill)
        cells = headers if is_head else [str(v) for v in list(rows[r - 1])[:ncol]]
        for ci, val in enumerate(cells):
            cw = int(xs[ci + 1] - xs[ci])
            style, family, size = ("bold", "display", 36) if is_head else (("semibold" if ci == 0 else "regular"), "sans", 38)
            f, lines = k.fit(val, family, style, size, cw - k.s(40), 22, 2)
            color = _hex(k.panel) if is_head else _hex(k.fg)
            k.text_block(lines, f, int(xs[ci]), (top + bot) // 2 - k.line_h(f, len(lines)) // 2 - k.s(4), color,
                         center_w=cw)
        if not is_head and ncol > 1:
            for ci in range(1, ncol):
                d.line((int(xs[ci]), top + k.s(18), int(xs[ci]), bot - k.s(18)), fill=_hex(k.sand), width=max(1, k.s(2)))
        boxes.append((x0 - k.s(6), top - k.s(4), x1 + k.s(6), bot + k.s(6)))
    # reveal header together with the first row
    if len(boxes) > 1:
        boxes[1] = (boxes[0][0], boxes[0][1], boxes[1][2], boxes[1][3])
        boxes.pop(0)
    return boxes


def _structure(k: Kit, c: Dict, box: Box) -> List[Box]:
    kind = str(c.get("kind") or "array")
    values = [_txt(v) for v in c.get("values", [])][:8]
    if not values:
        return []
    x0, y0, x1, y1 = box
    d = k.draw
    n = len(values)
    boxes = []
    if kind == "stack":
        # values[0] at the bottom, last value on top; reveal bottom-up.
        cell_w = min(k.s(560), x1 - x0 - k.s(120))
        cx0 = x0 + ((x1 - x0) - cell_w) // 2
        row = (y1 - y0) / n
        h = int(min(k.s(96), row - k.s(14)))
        for i, v in enumerate(values):
            bot = int(y1 - i * row)
            top = bot - h
            t = i / max(1, n - 1)
            d.rounded_rectangle((cx0, top, cx0 + cell_w, bot), radius=k.s(18), fill=_mix(k.panel, k.soft, .25 + .5 * t),
                                outline=_hex(k.main), width=max(2, k.s(3)))
            f, lines = k.fit(v, "sans", "semibold", 38, cell_w - k.s(40), 22, 1)
            k.text_block(lines, f, cx0, (top + bot) // 2 - k.line_h(f, 1) // 2 - k.s(4), _hex(k.fg), center_w=cell_w)
            boxes.append((cx0 - k.s(8), top - k.s(8), x1, bot + k.s(8)))
        lf = k.font("sans", "semibold", k.s(26))
        top_y = int(y1 - (n - 1) * row) - h // 2
        k.arrow(cx0 + cell_w + k.s(70), top_y, cx0 + cell_w + k.s(16), top_y, _hex(k.main))
        d.text((cx0 + cell_w + k.s(18), top_y - k.s(52)), "TOP", font=lf, fill=_hex(k.muted))
        return boxes

    # array / queue / others: horizontal when it fits, otherwise vertical.
    probe = k.font("sans", "semibold", k.s(34))
    widest = max(d.textbbox((0, 0), v, font=probe)[2] for v in values)
    cell_w_h = (x1 - x0) // n
    lf = k.font("sans", "semibold", k.s(26))
    if widest + k.s(24) <= cell_w_h:
        h = k.s(140)
        top = (y0 + y1) // 2 - h // 2
        for i, v in enumerate(values):
            cx = x0 + i * cell_w_h
            d.rounded_rectangle((cx + k.s(4), top, cx + cell_w_h - k.s(4), top + h), radius=k.s(16),
                                fill=_mix(k.soft, k.panel, .55 if i % 2 else .7), outline=_hex(k.main), width=max(2, k.s(3)))
            f, lines = k.fit(v.strip() or "␣", "sans", "semibold", 34, cell_w_h - k.s(20), 18, 1)
            k.text_block(lines, f, cx, top + h // 2 - k.line_h(f, 1) // 2 - k.s(4), _hex(k.fg), center_w=cell_w_h)
            idx = str(i)
            bb = d.textbbox((0, 0), idx, font=lf)
            d.text((cx + (cell_w_h - bb[2]) // 2, top + h + k.s(16)), idx, font=lf, fill=_hex(k.muted))
            boxes.append((cx, top - k.s(8), cx + cell_w_h, top + h + k.s(60)))
        if kind == "queue":
            d.text((x0, top - k.s(52)), "FRONT", font=lf, fill=_hex(k.muted))
            bb = d.textbbox((0, 0), "BACK", font=lf)
            d.text((x1 - bb[2], top - k.s(52)), "BACK", font=lf, fill=_hex(k.muted))
        return boxes

    row = (y1 - y0) / n
    h = int(min(k.s(92), row - k.s(14)))
    cell_w = min(k.s(600), x1 - x0 - k.s(150))
    cx0 = x0 + k.s(110)
    for i, v in enumerate(values):
        top = int(y0 + i * row + (row - h) / 2)
        d.rounded_rectangle((cx0, top, cx0 + cell_w, top + h), radius=k.s(18),
                            fill=_mix(k.soft, k.panel, .5 if i == n - 1 else .78), outline=_hex(k.main), width=max(2, k.s(3)))
        f, lines = k.fit(v, "sans", "semibold", 36, cell_w - k.s(40), 22, 1)
        k.text_block(lines, f, cx0, top + h // 2 - k.line_h(f, 1) // 2 - k.s(4), _hex(k.fg), center_w=cell_w)
        tag = ("FRONT" if i == 0 else "BACK" if i == n - 1 else str(i)) if kind == "queue" else str(i)
        tf = k.fit(tag, "sans", "semibold", 26, k.s(96), 16, 1)[0]
        bb = d.textbbox((0, 0), tag, font=tf)
        d.text((cx0 - k.s(18) - bb[2], top + h // 2 - (bb[3] - bb[1]) // 2 - bb[1]), tag, font=tf, fill=_hex(k.muted))
        if i < n - 1 and kind in ("queue", "linked_list"):
            k.arrow(cx0 + cell_w // 2, top + h + k.s(2), cx0 + cell_w // 2, int(top + row) - k.s(4), _hex(k.soft))
        boxes.append((x0, top - k.s(6), x1, int(top + row)))
    return boxes


def _analogy(k: Kit, c: Dict, box: Box) -> List[Box]:
    x0, y0, x1, y1 = box
    d = k.draw
    left, right = c.get("left") or {}, c.get("right") or {}
    disc = k.s(250)
    cy = y0 + (y1 - y0) * 0.38
    w = x1 - x0
    boxes = []
    for side, (cx, item) in enumerate(((x0 + w // 4, left), (x0 + 3 * w // 4, right))):
        fill = _mix(k.sand, k.panel, .2) if side == 0 else _mix(k.soft, k.panel, .45)
        d.ellipse((cx - disc // 2, int(cy - disc // 2), cx + disc // 2, int(cy + disc // 2)), fill=fill,
                  outline=_hex(k.main), width=max(2, k.s(4)))
        k.paste_icon(item.get("asset"), cx, int(cy), int(disc * 0.5), k.main)
        f, lines = k.fit(str(item.get("label", "")), "display", "semibold", 38, w // 2 - k.s(30), 24, 2)
        k.text_block(lines, f, cx - w // 4, int(cy + disc // 2 + k.s(28)), _hex(k.fg), center_w=w // 2)
        boxes.append((cx - w // 4, int(cy - disc // 2 - k.s(10)), cx + w // 4, int(cy + disc // 2 + k.s(150))))
    k.arrow(x0 + w // 2 - k.s(34), int(cy), x0 + w // 2 + k.s(34), int(cy), _hex(k.main), max(3, k.s(6)))
    rel = str(c.get("relation") or "")
    if rel:
        f, lines = k.fit(rel, "display", "bold", 44, w - k.s(80), 28, 2)
        th = k.line_h(f, len(lines))
        py = int(y1 - th - k.s(70))
        d.rounded_rectangle((x0 + k.s(30), py - k.s(26), x1 - k.s(30), py + th + k.s(34)), radius=k.s(40),
                            fill=_hex(k.main))
        k.text_block(lines, f, x0, py, _hex(k.panel), center_w=w)
        boxes.append((x0, py - k.s(34), x1, py + th + k.s(42)))
    return boxes


def _outro(k: Kit, c: Dict, box: Box) -> List[Box]:
    x0, y0, x1, y1 = box
    d = k.draw
    w = x1 - x0
    boxes = []
    sub = str(c.get("subline") or "")
    y = y0 + k.s(40)
    if sub:
        f, lines = k.fit(sub, "sans", "medium", 46, w - k.s(40), 28, 3)
        th = k.line_h(f, len(lines), 10)
        k.text_block(lines, f, x0, y, _hex(k.fg), center_w=w, gap=10)
        boxes.append((x0, y - k.s(10), x1, y + th + k.s(16)))
        y += th + k.s(50)
    nxt = str(c.get("next_video_title") or "")
    if nxt:
        f, lines = k.fit(nxt, "display", "semibold", 40, w - k.s(120), 24, 2)
        th = k.line_h(f, len(lines))
        ph = th + k.s(70)
        top = max(y, (y0 + y1) // 2 - ph // 2)
        d.rounded_rectangle((x0 + k.s(20), top, x1 - k.s(20), top + ph), radius=k.s(30),
                            fill=_mix(k.soft, k.panel, .45), outline=_hex(k.main), width=max(2, k.s(3)))
        k.text_block(lines, f, x0, top + k.s(32), _hex(k.fg), center_w=w)
        boxes.append((x0, top - k.s(8), x1, top + ph + k.s(8)))
        y = top + ph + k.s(40)
    label = "FOLLOW FOR THE NEXT PART" if nxt else "FOLLOW FOR MORE"
    f = k.font("display", "bold", k.s(34))
    bb = d.textbbox((0, 0), label, font=f)
    pw, ph = bb[2] + k.s(80), k.s(84)
    top = min(y1 - ph - k.s(30), max(y, y1 - ph - k.s(60)))
    px = x0 + (w - pw) // 2
    d.rounded_rectangle((px, top, px + pw, top + ph), radius=ph // 2, fill=_hex(k.main))
    d.text((px + k.s(40), top + (ph - (bb[3] - bb[1])) // 2 - bb[1]), label, font=f, fill=_hex(k.panel))
    boxes.append((px - k.s(8), top - k.s(8), px + pw + k.s(8), top + ph + k.s(8)))
    return boxes


def _definition(k: Kit, c: Dict, box: Box) -> List[Box]:
    x0, y0, x1, y1 = box
    w = x1 - x0
    d = k.draw
    boxes = []
    icon_id = c.get("icon")
    y = y0 + k.s(10)
    if icon_id:
        k.paste_icon(icon_id, x0 + w // 2, y + k.s(70), k.s(140), k.main)
        y += k.s(170)
    f, lines = k.fit(str(c.get("definition", "")), "sans", "medium", 46, w - k.s(30), 28, 4)
    th = k.line_h(f, len(lines), 12)
    k.text_block(lines, f, x0, y, _hex(k.fg), center_w=w, gap=12)
    boxes.append((x0, y0, x1, y + th + k.s(16)))
    ex = str(c.get("example") or "")
    if ex:
        ef, el = k.fit(ex, "mono", "medium", 38, w - k.s(80), 22, 2)
        eh = k.line_h(ef, len(el))
        top = max(y + th + k.s(50), y1 - eh - k.s(80))
        d.rounded_rectangle((x0 + k.s(10), top, x1 - k.s(10), top + eh + k.s(56)), radius=k.s(24),
                            fill=_mix(k.soft, k.panel, .55), outline=_hex(k.main), width=max(2, k.s(3)))
        k.text_block(el, ef, x0, top + k.s(24), _hex(k.fg), center_w=w)
        boxes.append((x0, top - k.s(8), x1, top + eh + k.s(64)))
    return boxes


def _hook(k: Kit, c: Dict, box: Box) -> List[Box]:
    x0, y0, x1, y1 = box
    d = k.draw
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2 - k.s(30)
    for r, t in ((k.s(250), .82), (k.s(190), .6)):
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=_mix(k.soft, k.panel, t))
    d.ellipse((cx - k.s(140), cy - k.s(140), cx + k.s(140), cy + k.s(140)), fill=_hex(k.panel),
              outline=_hex(k.main), width=max(3, k.s(5)))
    k.paste_icon(c.get("icon"), cx, cy, k.s(150), k.main)
    f = k.font("display", "bold", k.s(30))
    label = "LET'S FIND OUT"
    bb = d.textbbox((0, 0), label, font=f)
    pw, ph = bb[2] + k.s(64), k.s(66)
    top = min(y1 - ph - k.s(10), cy + k.s(275))
    d.rounded_rectangle((cx - pw // 2, top, cx + pw // 2, top + ph), radius=ph // 2, fill=_hex(k.main))
    d.text((cx - (bb[2] - bb[0]) // 2 - bb[0], top + (ph - (bb[3] - bb[1])) // 2 - bb[1]), label, font=f,
           fill=_hex(k.panel))
    return [(x0, y0, x1, y1)]


def _callout(k: Kit, c: Dict, box: Box) -> List[Box]:
    x0, y0, x1, y1 = box
    d = k.draw
    w = x1 - x0
    warn = str(c.get("kind") or "tip") in ("warning", "warn", "caution")
    label = "WATCH OUT" if warn else "PRO TIP"
    cx = (x0 + x1) // 2
    r = k.s(110)
    cy = y0 + r + k.s(20)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=_mix(k.soft, k.panel, .5), outline=_hex(k.main),
              width=max(3, k.s(4)))
    k.paste_icon(c.get("icon"), cx, cy, int(r * 1.05), k.main)
    lf = k.font("display", "bold", k.s(30))
    bb = d.textbbox((0, 0), label, font=lf)
    pw, ph = bb[2] + k.s(56), k.s(60)
    pt = cy + r + k.s(30)
    d.rounded_rectangle((cx - pw // 2, pt, cx + pw // 2, pt + ph), radius=ph // 2, fill=_hex(k.main))
    d.text((cx - (bb[2] - bb[0]) // 2 - bb[0], pt + (ph - (bb[3] - bb[1])) // 2 - bb[1]), label, font=lf,
           fill=_hex(k.panel))
    f, lines = k.fit(str(c.get("text", "")), "sans", "semibold", 46, w - k.s(60), 28, 4)
    th = k.line_h(f, len(lines), 12)
    ty = pt + ph + max(k.s(40), (y1 - (pt + ph) - th) // 2)
    bar = max(4, k.s(8))
    d.rounded_rectangle((x0 + k.s(4), ty - k.s(10), x0 + k.s(4) + bar, ty + th + k.s(6)), radius=bar // 2,
                        fill=_hex(k.main))
    k.text_block(lines, f, x0 + k.s(10), ty, _hex(k.fg), center_w=w - k.s(10), gap=12)
    return [(x0, y0, x1, pt + ph + k.s(10)), (x0, pt + ph + k.s(10), x1, y1)]


DRAWERS = {
    "flowchart": _flowchart, "step_by_step": _steps, "list_reveal": _list, "compare_two": _compare,
    "table_pattern": _table, "data_structure": _structure, "analogy": _analogy, "outro_cta": _outro,
    "definition": _definition, "hook_question": _hook, "callout_tip": _callout,
}


def scene_title(template: str, content: Dict, chapter: str) -> Optional[str]:
    """Title for item templates that have no title field of their own."""
    if template == "compare_two":
        return f"{content.get('left_title', '')} vs {content.get('right_title', '')}"
    if template in KIND_LABELS and chapter:
        return chapter
    return None


def draw_items(k: Kit, template: str, content: Dict, box: Box) -> List[Box]:
    fn = DRAWERS.get(template)
    if fn is None:
        return []
    boxes = fn(k, content, box)
    W, H = k.image.size
    return [(max(0, int(a)), max(0, int(b)), min(W, int(c)), min(H, int(d))) for a, b, c, d in boxes]
