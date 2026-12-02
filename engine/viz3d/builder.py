"""Scene builder used by every viz3d template.

Templates never talk to Blender. They place *things* in world space through a
``Builder`` and attach animations in frames. The builder also owns timing:
it knows the lead-in, narration window and tail of the scene, and maps
narration beats (``focus_item``, ``trace_path``, ``reveal_all``...) onto frames
so 3D animations land on the words that mention them.

World conventions: X to the right, Z up, the camera looks along +Y. Content
"boards" (charts, trees, flows) stand in the X-Z plane; text faces -Y.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


@dataclass
class Timing:
    fps: int
    total: int
    lead_in: int
    narration: int
    # Set when an emphasis beat lands early: the reveal must be complete
    # before the narration points at something.
    reveal_cap: Optional[int] = None

    @property
    def reveal_start(self) -> int:
        return max(1, self.lead_in)

    @property
    def reveal_end(self) -> int:
        """Reveals finish by ~55% of the narration so viewers see the whole."""
        end = self.lead_in + max(self.fps, int(self.narration * 0.55))
        if self.reveal_cap is not None:
            end = max(self.reveal_start + 1, min(end, self.reveal_cap))
        return end

    @property
    def focus_start(self) -> int:
        return self.lead_in + int(self.narration * 0.62)

    def seconds(self, s: float) -> int:
        return max(1, int(round(s * self.fps)))


@dataclass
class Cue:
    cue: str
    frame: int
    args: Dict[str, Any] = field(default_factory=dict)


def wrap(text: str, width: int, max_lines: int = 3) -> str:
    """Greedy word wrap for 3D labels; trims with an ellipsis past max_lines."""
    words = str(text).split()
    if not words:
        return ""
    lines, cur = [], ""
    for word in words:
        if len(word) > width:
            word = word[: width - 1] + "…"
        if cur and len(cur) + 1 + len(word) > width:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1][: max(1, width - 1)].rstrip() + "…"
    return "\n".join(lines)


def fit_size(text: str, max_width: float, size: float, min_size: float = 0.12) -> float:
    """Shrink a label's size until its longest line fits ``max_width`` world units."""
    longest = max((len(line) for line in str(text).split("\n")), default=1)
    est = longest * 0.56 * size  # average glyph advance of the UI sans fonts
    if est <= max_width:
        return size
    return max(min_size, size * max_width / est)


def slug(text: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(text).lower()).strip("_") or "x"


class Builder:
    def __init__(self, style: Dict[str, Any], timing: Timing, width: int, height: int,
                 cues: Optional[List[Cue]] = None, *, texture_limit: int | None = None):
        self.style = style
        self.timing = timing
        self.width = width
        self.height = height
        self.texture_limit = texture_limit
        self.portrait = height > width
        self.objects: List[Dict[str, Any]] = []
        self._ids: set = set()
        self.cues = cues or []
        self.camera: Dict[str, Any] = {}
        self.notes: List[str] = []
        self._fit_reveal_to_cues()

    # Beats that point at revealed content (as opposed to reveal_all).
    EMPHASIS_CUES = ("focus_item", "trace_path")

    def _fit_reveal_to_cues(self) -> None:
        """Never point at something that has not appeared yet.

        If the first emphasis beat comes before the normal reveal window
        ends, the reveal is compressed to finish just before it. When the
        beat is so early that even a fast reveal would not fit, the beats
        wait for that minimal reveal instead (staying in their order).
        """
        hits = [c for c in self.cues if c.cue in self.EMPHASIS_CUES]
        if not hits:
            return
        t = self.timing
        first = min(c.frame for c in hits)
        settle = t.seconds(0.6)        # last item finishes popping in
        min_reveal = t.seconds(1.4)    # fastest stagger that still reads as one
        if first - settle >= t.reveal_end:
            return
        earliest = t.reveal_start + min_reveal + settle
        if first < earliest:
            shift = earliest - first
            for c in hits:
                c.frame += shift
            first = earliest
        t.reveal_cap = first - settle
        self.notes.append(f"reveal compressed to finish by frame {t.reveal_cap} for an early beat")

    # ---------------------------------------------------------------- ids
    def _new_id(self, base: str) -> str:
        base = slug(base)[:40]
        candidate, n = base, 1
        while candidate in self._ids:
            n += 1
            candidate = f"{base}_{n}"
        self._ids.add(candidate)
        return candidate

    # ------------------------------------------------------------ objects
    def add(self, kind: str, name: str, **props) -> str:
        oid = self._new_id(name)
        obj = {"id": oid, "type": kind}
        obj.update({k: v for k, v in props.items() if v is not None})
        obj.setdefault("anims", [])
        self.objects.append(obj)
        return oid

    def get(self, oid: str) -> Dict[str, Any]:
        for obj in self.objects:
            if obj["id"] == oid:
                return obj
        raise KeyError(oid)

    def anim(self, oid: str, kind: str, start: float, dur: Optional[float] = None, **kw) -> None:
        entry = {"kind": kind, "start": int(round(start)), "dur": int(round(dur or self.timing.seconds(0.5)))}
        entry.update(kw)
        self.get(oid)["anims"].append(entry)

    # Convenience shapes ------------------------------------------------
    def text(self, name: str, text: str, loc, size: float = 0.3, color: Optional[str] = None,
             font: str = "bold", **props) -> str:
        return self.add("text", name, text=str(text), loc=list(loc), size=size,
                        color=color or self.style["text"], material="text", font=font, **props)

    def tube(self, name: str, points: Sequence[Sequence[float]], radius: float = 0.025,
             color: Optional[str] = None, material: str = "neon", emission: float = 0.0, **props) -> str:
        return self.add("tube", name, points=[list(map(float, p)) for p in points], radius=radius,
                        color=color or self.style["primary"], material=material, emission=emission, **props)

    def arrow(self, name: str, points: Sequence[Sequence[float]], radius: float = 0.022,
              color: Optional[str] = None, head: float = 0.11, material: str = "neon",
              start: Optional[int] = None, dur: Optional[int] = None, emission: float = 0.0,
              **props) -> Tuple[str, str]:
        """A tube ending in a cone. The tube draws on; the head pops at the end."""
        pts = [list(map(float, p)) for p in points]
        end, before = pts[-1], pts[-2]
        d = [e - b for e, b in zip(end, before)]
        length = math.sqrt(sum(c * c for c in d)) or 1.0
        unit = [c / length for c in d]
        head_len = head * 1.9
        # Stop the tube where the cone starts so the tip is crisp.
        base = [e - u * head_len for e, u in zip(end, unit)]
        tube_pts = pts[:-1] + [base]
        color = color or self.style["primary"]
        tid = self.tube(name, tube_pts, radius=radius, color=color, material=material, emission=emission, **props)
        hid = self.add("cone", name + "_head", loc=base, radius=head, height=head_len, direction=unit,
                       color=color, material=material, emission=emission,
                       frame=props.get("frame", True))
        if start is not None:
            d_frames = dur or self.timing.seconds(0.6)
            self.anim(tid, "draw", start, d_frames)
            self.anim(hid, "pop", start + d_frames * 0.8, self.timing.seconds(0.3))
        return tid, hid

    def tag(self, name: str, text: str, loc, size: float = 0.22, color: Optional[str] = None,
            fill: Optional[str] = None, **props) -> Tuple[str, str]:
        """A text label sitting on a rounded pill (good for values and badges)."""
        lines = str(text).split("\n")
        chars = max(len(line) for line in lines) if lines else 1
        w = max(size * 1.6, chars * size * 0.62 + size * 1.1)
        h = size * (1.25 * len(lines) + 0.6)
        pill = self.add("box", name + "_pill", loc=list(loc), size=[w, size * 0.35, h], radius=min(h, w) * 0.45,
                        color=fill or self.style["surface"], material="soft", **props)
        tx = self.text(name, text, [loc[0], loc[1] - size * 0.25, loc[2]], size=size,
                       color=color or self.style["text"], **props)
        return pill, tx

    # ---------------------------------------------------------- timing
    def stagger(self, count: int, start: Optional[int] = None, end: Optional[int] = None) -> List[int]:
        """Evenly spread ``count`` reveal start frames across the reveal window."""
        start = self.timing.reveal_start if start is None else start
        end = self.timing.reveal_end if end is None else end
        if count <= 1:
            return [start]
        span = max(1, end - start)
        return [int(start + span * i / (count - 1)) for i in range(count)]

    def cue_frames(self, names: Iterable[str]) -> List[Cue]:
        names = set(names)
        return sorted((c for c in self.cues if c.cue in names), key=lambda c: c.frame)

    def reveal_override(self) -> Optional[int]:
        """Frame of a ``reveal_all`` beat, if the narration asked for one."""
        hits = self.cue_frames({"reveal_all"})
        return hits[0].frame if hits else None

    # ------------------------------------------------------------ camera
    def set_camera(self, **kw) -> None:
        self.camera.update({k: v for k, v in kw.items() if v is not None})

    def ambient_dust(self, center, radius: float, count: int = 45, seed: int = 7) -> None:
        """Soft floating specks behind the subject (dark looks only)."""
        if not self.style["dark"]:
            return
        import random
        rnd = random.Random(seed)
        positions = []
        for _ in range(count):
            positions.append([center[0] + rnd.uniform(-radius * 1.8, radius * 1.8),
                              center[1] + rnd.uniform(radius * 0.6, radius * 2.6),
                              center[2] + rnd.uniform(-radius * 0.2, radius * 0.9),
                              rnd.uniform(0.5, 1.4)])
        oid = self.add("points", "dust", positions=positions, radius=radius * 0.0035,
                       color=self.style["primary"], material="neon", emission=1.2, frame=False, no_shadow=True)
        self.anim(oid, "float", 1, self.timing.total, amp=radius * 0.03, period=6.0)


__all__ = ["Builder", "Cue", "Timing", "wrap", "slug", "fit_size"]
