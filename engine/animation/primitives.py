"""
VideoForge Animation Primitives

Reusable animation primitives for common effects.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple, Callable, Union
from enum import Enum
import uuid
import math

from .keyframes import KeyframeTimeline, PropertyType
from .easing import get_easing
from .interpolation import Interpolator
from .groups import AnimationGroup, GroupMode, parallel, sequence, staggered


@dataclass
class AnimationPrimitive:
    """Base class for animation primitives."""
    name: str
    target: str  # Property path to animate
    duration_frames: int
    start_frame: int = 0
    easing: str = "ease_in_out"
    delay_frames: int = 0
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])

    def build(self, timeline: KeyframeTimeline) -> None:
        """Build keyframes on timeline."""
        raise NotImplementedError

    def get_end_frame(self) -> int:
        return self.start_frame + self.delay_frames + self.duration_frames


# ============================================================
# TRANSFORM PRIMITIVES
# ============================================================

class FadeIn(AnimationPrimitive):
    """Fade in from transparent to opaque."""
    def __init__(self, target: str = "opacity", duration_frames: int = 30,
                 start_frame: int = 0, easing: str = "ease_out", from_value: float = 0.0,
                 to_value: float = 1.0):
        super().__init__("fade_in", target, duration_frames, start_frame, easing)
        self.from_value = from_value
        self.to_value = to_value

    def build(self, timeline: KeyframeTimeline) -> None:
        f = self.start_frame + self.delay_frames
        timeline.set_keyframe(self.target, f, self.from_value, "linear")
        timeline.set_keyframe(self.target, f + self.duration_frames, self.to_value, self.easing)


class FadeOut(AnimationPrimitive):
    """Fade out from opaque to transparent."""
    def __init__(self, target: str = "opacity", duration_frames: int = 30,
                 start_frame: int = 0, easing: str = "ease_in", from_value: float = 1.0,
                 to_value: float = 0.0):
        super().__init__("fade_out", target, duration_frames, start_frame, easing)
        self.from_value = from_value
        self.to_value = to_value

    def build(self, timeline: KeyframeTimeline) -> None:
        f = self.start_frame + self.delay_frames
        timeline.set_keyframe(self.target, f, self.from_value, "linear")
        timeline.set_keyframe(self.target, f + self.duration_frames, self.to_value, self.easing)


class SlideIn(AnimationPrimitive):
    """Slide in from a direction."""
    DIRECTIONS = {
        "left": (-1, 0),
        "right": (1, 0),
        "up": (0, -1),
        "down": (0, 1),
    }

    def __init__(self, target_x: str = "x", target_y: str = "y",
                 direction: str = "left", distance: float = 100,
                 duration_frames: int = 30, start_frame: int = 0,
                 easing: str = "ease_out"):
        super().__init__("slide_in", f"{target_x},{target_y}", duration_frames, start_frame, easing)
        self.target_x = target_x
        self.target_y = target_y
        self.direction = direction
        self.distance = distance

    def build(self, timeline: KeyframeTimeline) -> None:
        f = self.start_frame + self.delay_frames
        dx, dy = self.DIRECTIONS.get(self.direction, (-1, 0))

        # Get current position
        curr_x = timeline.get_value(self.target_x, f) or 0
        curr_y = timeline.get_value(self.target_y, f) or 0

        timeline.set_keyframe(self.target_x, f, curr_x + dx * self.distance, "linear")
        timeline.set_keyframe(self.target_y, f, curr_y + dy * self.distance, "linear")
        timeline.set_keyframe(self.target_x, f + self.duration_frames, curr_x, self.easing)
        timeline.set_keyframe(self.target_y, f + self.duration_frames, curr_y, self.easing)


class SlideOut(AnimationPrimitive):
    """Slide out to a direction."""
    DIRECTIONS = {
        "left": (-1, 0),
        "right": (1, 0),
        "up": (0, -1),
        "down": (0, 1),
    }

    def __init__(self, target_x: str = "x", target_y: str = "y",
                 direction: str = "left", distance: float = 100,
                 duration_frames: int = 30, start_frame: int = 0,
                 easing: str = "ease_in"):
        super().__init__("slide_out", f"{target_x},{target_y}", duration_frames, start_frame, easing)
        self.target_x = target_x
        self.target_y = target_y
        self.direction = direction
        self.distance = distance

    def build(self, timeline: KeyframeTimeline) -> None:
        f = self.start_frame + self.delay_frames
        dx, dy = self.DIRECTIONS.get(self.direction, (-1, 0))

        curr_x = timeline.get_value(self.target_x, f) or 0
        curr_y = timeline.get_value(self.target_y, f) or 0

        timeline.set_keyframe(self.target_x, f, curr_x, "linear")
        timeline.set_keyframe(self.target_y, f, curr_y, "linear")
        timeline.set_keyframe(self.target_x, f + self.duration_frames, curr_x + dx * self.distance, self.easing)
        timeline.set_keyframe(self.target_y, f + self.duration_frames, curr_y + dy * self.distance, self.easing)


class ScaleIn(AnimationPrimitive):
    """Scale in from zero."""
    def __init__(self, target: str = "scale", duration_frames: int = 30,
                 start_frame: int = 0, easing: str = "ease_out_back",
                 from_value: float = 0.0, to_value: float = 1.0):
        super().__init__("scale_in", target, duration_frames, start_frame, easing)
        self.from_value = from_value
        self.to_value = to_value

    def build(self, timeline: KeyframeTimeline) -> None:
        f = self.start_frame + self.delay_frames
        timeline.set_keyframe(self.target, f, self.from_value, "linear")
        timeline.set_keyframe(self.target, f + self.duration_frames, self.to_value, self.easing)


class ScaleOut(AnimationPrimitive):
    """Scale out to zero."""
    def __init__(self, target: str = "scale", duration_frames: int = 30,
                 start_frame: int = 0, easing: str = "ease_in_back",
                 from_value: float = 1.0, to_value: float = 0.0):
        super().__init__("scale_out", target, duration_frames, start_frame, easing)
        self.from_value = from_value
        self.to_value = to_value

    def build(self, timeline: KeyframeTimeline) -> None:
        f = self.start_frame + self.delay_frames
        timeline.set_keyframe(self.target, f, self.from_value, "linear")
        timeline.set_keyframe(self.target, f + self.duration_frames, self.to_value, self.easing)


class Rotate(AnimationPrimitive):
    """Rotate to angle."""
    def __init__(self, target: str = "rotation", angle: float = 360,
                 duration_frames: int = 60, start_frame: int = 0,
                 easing: str = "linear", relative: bool = True):
        super().__init__("rotate", target, duration_frames, start_frame, easing)
        self.angle = angle
        self.relative = relative

    def build(self, timeline: KeyframeTimeline) -> None:
        f = self.start_frame + self.delay_frames
        curr = timeline.get_value(self.target, f) or 0
        target_angle = curr + self.angle if self.relative else self.angle
        timeline.set_keyframe(self.target, f, curr, "linear")
        timeline.set_keyframe(self.target, f + self.duration_frames, target_angle, self.easing)


class MoveTo(AnimationPrimitive):
    """Move to absolute position."""
    def __init__(self, target_x: str = "x", target_y: str = "y",
                 x: float = 0, y: float = 0, duration_frames: int = 30,
                 start_frame: int = 0, easing: str = "ease_in_out"):
        super().__init__("move_to", f"{target_x},{target_y}", duration_frames, start_frame, easing)
        self.target_x = target_x
        self.target_y = target_y
        self.x = x
        self.y = y

    def build(self, timeline: KeyframeTimeline) -> None:
        f = self.start_frame + self.delay_frames
        timeline.set_keyframe(self.target_x, f, timeline.get_value(self.target_x, f) or 0, "linear")
        timeline.set_keyframe(self.target_y, f, timeline.get_value(self.target_y, f) or 0, "linear")
        timeline.set_keyframe(self.target_x, f + self.duration_frames, self.x, self.easing)
        timeline.set_keyframe(self.target_y, f + self.duration_frames, self.y, self.easing)


class MoveBy(AnimationPrimitive):
    """Move by relative offset."""
    def __init__(self, target_x: str = "x", target_y: str = "y",
                 dx: float = 0, dy: float = 0, duration_frames: int = 30,
                 start_frame: int = 0, easing: str = "ease_in_out"):
        super().__init__("move_by", f"{target_x},{target_y}", duration_frames, start_frame, easing)
        self.target_x = target_x
        self.target_y = target_y
        self.dx = dx
        self.dy = dy

    def build(self, timeline: KeyframeTimeline) -> None:
        f = self.start_frame + self.delay_frames
        curr_x = timeline.get_value(self.target_x, f) or 0
        curr_y = timeline.get_value(self.target_y, f) or 0
        timeline.set_keyframe(self.target_x, f, curr_x, "linear")
        timeline.set_keyframe(self.target_y, f, curr_y, "linear")
        timeline.set_keyframe(self.target_x, f + self.duration_frames, curr_x + self.dx, self.easing)
        timeline.set_keyframe(self.target_y, f + self.duration_frames, curr_y + self.dy, self.easing)


# ============================================================
# EFFECT PRIMITIVES
# ============================================================

class Highlight(AnimationPrimitive):
    """Highlight with color change."""
    def __init__(self, target: str = "color", color: Tuple[int, int, int, int] = (255, 255, 0, 255),
                 duration_frames: int = 30, start_frame: int = 0,
                 easing: str = "ease_in_out", restore: bool = True):
        super().__init__("highlight", target, duration_frames, start_frame, easing)
        self.color = color
        self.restore = restore
        self.original_color: Optional[Tuple[int, int, int, int]] = None

    def build(self, timeline: KeyframeTimeline) -> None:
        f = self.start_frame + self.delay_frames
        if self.restore:
            self.original_color = timeline.get_value(self.target, f)
        timeline.set_keyframe(self.target, f, self.original_color or (255, 255, 255, 255), "linear")
        timeline.set_keyframe(self.target, f + self.duration_frames // 2, self.color, self.easing)
        if self.restore and self.original_color:
            timeline.set_keyframe(self.target, f + self.duration_frames, self.original_color, self.easing)


class Pulse(AnimationPrimitive):
    """Pulse scale up and down."""
    def __init__(self, target: str = "scale", scale: float = 1.2,
                 duration_frames: int = 60, start_frame: int = 0,
                 easing: str = "ease_in_out", cycles: int = 1):
        super().__init__("pulse", target, duration_frames, start_frame, easing)
        self.scale = scale
        self.cycles = cycles

    def build(self, timeline: KeyframeTimeline) -> None:
        f = self.start_frame + self.delay_frames
        cycle_duration = self.duration_frames // max(1, self.cycles)

        for i in range(self.cycles):
            cycle_start = f + i * cycle_duration
            mid = cycle_start + cycle_duration // 2
            end = cycle_start + cycle_duration

            timeline.set_keyframe(self.target, cycle_start, 1.0, "linear")
            timeline.set_keyframe(self.target, mid, self.scale, self.easing)
            timeline.set_keyframe(self.target, end, 1.0, self.easing)


class Bounce(AnimationPrimitive):
    """Bounce effect (vertical)."""
    def __init__(self, target_y: str = "y", height: float = 50,
                 duration_frames: int = 60, start_frame: int = 0,
                 easing: str = "ease_out_bounce", bounces: int = 2):
        super().__init__("bounce", target_y, duration_frames, start_frame, easing)
        self.height = height
        self.bounces = bounces

    def build(self, timeline: KeyframeTimeline) -> None:
        f = self.start_frame + self.delay_frames
        base_y = timeline.get_value(self.target, f) or 0
        segment = self.duration_frames // (self.bounces * 2)

        for i in range(self.bounces):
            up_start = f + i * segment * 2
            up_end = up_start + segment
            down_end = up_end + segment

            timeline.set_keyframe(self.target, up_start, base_y, "linear")
            timeline.set_keyframe(self.target, up_end, base_y - self.height, self.easing)
            timeline.set_keyframe(self.target, down_end, base_y, self.easing)


class Shake(AnimationPrimitive):
    """Shake effect (horizontal)."""
    def __init__(self, target_x: str = "x", intensity: float = 10,
                 duration_frames: int = 30, start_frame: int = 0,
                 easing: str = "linear", frequency: int = 5):
        super().__init__("shake", target_x, duration_frames, start_frame, easing)
        self.intensity = intensity
        self.frequency = frequency

    def build(self, timeline: KeyframeTimeline) -> None:
        f = self.start_frame + self.delay_frames
        base_x = timeline.get_value(self.target, f) or 0
        segment = self.duration_frames // self.frequency

        for i in range(self.frequency):
            shake_start = f + i * segment
            shake_end = shake_start + segment
            offset = self.intensity if i % 2 == 0 else -self.intensity

            timeline.set_keyframe(self.target, shake_start, base_x, "linear")
            timeline.set_keyframe(self.target, shake_end, base_x + offset, self.easing)

        # Return to base
        timeline.set_keyframe(self.target, f + self.duration_frames, base_x, "linear")


class DrawPath(AnimationPrimitive):
    """Draw path progressively (stroke-dashoffset)."""
    def __init__(self, target: str = "stroke_dashoffset", path_length: float = 1000,
                 duration_frames: int = 60, start_frame: int = 0,
                 easing: str = "ease_in_out", reverse: bool = False):
        super().__init__("draw_path", target, duration_frames, start_frame, easing)
        self.path_length = path_length
        self.reverse = reverse

    def build(self, timeline: KeyframeTimeline) -> None:
        f = self.start_frame + self.delay_frames
        start_val = self.path_length if not self.reverse else 0
        end_val = 0 if not self.reverse else self.path_length

        timeline.set_keyframe(self.target, f, start_val, "linear")
        timeline.set_keyframe(self.target, f + self.duration_frames, end_val, self.easing)


class Typewriter(AnimationPrimitive):
    """Typewriter text reveal."""
    def __init__(self, target: str = "text_progress", text_length: int = 100,
                 duration_frames: int = 100, start_frame: int = 0,
                 easing: str = "linear"):
        super().__init__("typewriter", target, duration_frames, start_frame, easing)
        self.text_length = text_length

    def build(self, timeline: KeyframeTimeline) -> None:
        f = self.start_frame + self.delay_frames
        timeline.set_keyframe(self.target, f, 0, "linear")
        timeline.set_keyframe(self.target, f + self.duration_frames, self.text_length, self.easing)


class NumberCounter(AnimationPrimitive):
    """Animate number counting."""
    def __init__(self, target: str = "number", from_value: float = 0,
                 to_value: float = 100, duration_frames: int = 60,
                 start_frame: int = 0, easing: str = "ease_out",
                 decimals: int = 0):
        super().__init__("number_counter", target, duration_frames, start_frame, easing)
        self.from_value = from_value
        self.to_value = to_value
        self.decimals = decimals

    def build(self, timeline: KeyframeTimeline) -> None:
        f = self.start_frame + self.delay_frames
        timeline.set_keyframe(self.target, f, self.from_value, "linear")
        timeline.set_keyframe(self.target, f + self.duration_frames, self.to_value, self.easing)


class Morph(AnimationPrimitive):
    """Morph between two shapes (requires path interpolation)."""
    def __init__(self, target: str = "path", from_path: str = "", to_path: str = "",
                 duration_frames: int = 60, start_frame: int = 0,
                 easing: str = "ease_in_out"):
        super().__init__("morph", target, duration_frames, start_frame, easing)
        self.from_path = from_path
        self.to_path = to_path

    def build(self, timeline: KeyframeTimeline) -> None:
        f = self.start_frame + self.delay_frames
        timeline.set_keyframe(self.target, f, self.from_path, "linear")
        timeline.set_keyframe(self.target, f + self.duration_frames, self.to_path, self.easing)


# ============================================================
# COMPOSITE PRIMITIVES
# ============================================================

class StaggeredGroup:
    """Apply primitives to multiple targets with stagger."""

    def __init__(self, primitives: List[AnimationPrimitive], stagger_frames: int = 5):
        self.primitives = primitives
        self.stagger_frames = stagger_frames

    def build(self, timelines: Dict[str, KeyframeTimeline]) -> None:
        for i, (target, timeline) in enumerate(timelines.items()):
            for prim in self.primitives:
                # Create copy with adjusted start frame
                prim_copy = self._copy_primitive(prim)
                prim_copy.start_frame += i * self.stagger_frames
                prim_copy.target = target
                prim_copy.build(timeline)

    def _copy_primitive(self, prim: AnimationPrimitive) -> AnimationPrimitive:
        # Simple copy - in practice would use deepcopy
        new_prim = prim.__class__(**{
            k: v for k, v in prim.__dict__.items()
            if k != 'id'
        })
        new_prim.id = uuid.uuid4().hex[:8]
        return new_prim


class EntranceAnimation:
    """Standard entrance animation (fade + slide + scale)."""

    @staticmethod
    def create(target_prefix: str = "", duration_frames: int = 40,
               slide_direction: str = "up", slide_distance: float = 50) -> List[AnimationPrimitive]:
        return [
            FadeIn(f"{target_prefix}opacity", duration_frames, 0, "ease_out"),
            SlideIn(f"{target_prefix}x", f"{target_prefix}y", slide_direction, slide_distance,
                    duration_frames, 0, "ease_out"),
            ScaleIn(f"{target_prefix}scale", duration_frames, 0, "ease_out_back"),
        ]


class ExitAnimation:
    """Standard exit animation."""

    @staticmethod
    def create(target_prefix: str = "", duration_frames: int = 30,
               slide_direction: str = "down", slide_distance: float = 50) -> List[AnimationPrimitive]:
        return [
            FadeOut(f"{target_prefix}opacity", duration_frames, 0, "ease_in"),
            SlideOut(f"{target_prefix}x", f"{target_prefix}y", slide_direction, slide_distance,
                     duration_frames, 0, "ease_in"),
            ScaleOut(f"{target_prefix}scale", duration_frames, 0, "ease_in_back"),
        ]


class EmphasisAnimation:
    """Emphasis animation (pulse, highlight, etc.)."""

    @staticmethod
    def pulse(target: str = "scale", scale: float = 1.15,
              duration_frames: int = 40, cycles: int = 1) -> Pulse:
        return Pulse(target, scale, duration_frames, 0, "ease_in_out", cycles)

    @staticmethod
    def highlight(target: str = "color", color: Tuple[int, int, int, int] = (255, 255, 0, 255),
                  duration_frames: int = 30) -> Highlight:
        return Highlight(target, color, duration_frames, 0, "ease_in_out")

    @staticmethod
    def shake(target_x: str = "x", intensity: float = 8,
              duration_frames: int = 20) -> Shake:
        return Shake(target_x, intensity, duration_frames, 0, "linear", 4)

    @staticmethod
    def bounce(target_y: str = "y", height: float = 30,
               duration_frames: int = 50) -> Bounce:
        return Bounce(target_y, height, duration_frames, 0, "ease_out_bounce", 2)


# ============================================================
# PRIMITIVE BUILDER
# ============================================================

class PrimitiveBuilder:
    """Fluent builder for animation primitives."""

    def __init__(self):
        self.primitives: List[AnimationPrimitive] = []
        self.current_frame = 0

    def fade_in(self, target: str = "opacity", duration: int = 30, **kwargs) -> 'PrimitiveBuilder':
        self.primitives.append(FadeIn(target, duration, self.current_frame, **kwargs))
        return self

    def fade_out(self, target: str = "opacity", duration: int = 30, **kwargs) -> 'PrimitiveBuilder':
        self.primitives.append(FadeOut(target, duration, self.current_frame, **kwargs))
        return self

    def slide_in(self, target_x: str = "x", target_y: str = "y", direction: str = "left",
                 distance: float = 100, duration: int = 30, **kwargs) -> 'PrimitiveBuilder':
        self.primitives.append(SlideIn(target_x, target_y, direction, distance, duration,
                                       self.current_frame, **kwargs))
        return self

    def slide_out(self, target_x: str = "x", target_y: str = "y", direction: str = "left",
                  distance: float = 100, duration: int = 30, **kwargs) -> 'PrimitiveBuilder':
        self.primitives.append(SlideOut(target_x, target_y, direction, distance, duration,
                                        self.current_frame, **kwargs))
        return self

    def scale_in(self, target: str = "scale", duration: int = 30, **kwargs) -> 'PrimitiveBuilder':
        self.primitives.append(ScaleIn(target, duration, self.current_frame, **kwargs))
        return self

    def scale_out(self, target: str = "scale", duration: int = 30, **kwargs) -> 'PrimitiveBuilder':
        self.primitives.append(ScaleOut(target, duration, self.current_frame, **kwargs))
        return self

    def rotate(self, target: str = "rotation", angle: float = 360, duration: int = 60,
               **kwargs) -> 'PrimitiveBuilder':
        self.primitives.append(Rotate(target, angle, duration, self.current_frame, **kwargs))
        return self

    def move_to(self, target_x: str = "x", target_y: str = "y", x: float = 0, y: float = 0,
                duration: int = 30, **kwargs) -> 'PrimitiveBuilder':
        self.primitives.append(MoveTo(target_x, target_y, x, y, duration, self.current_frame, **kwargs))
        return self

    def move_by(self, target_x: str = "x", target_y: str = "y", dx: float = 0, dy: float = 0,
                duration: int = 30, **kwargs) -> 'PrimitiveBuilder':
        self.primitives.append(MoveBy(target_x, target_y, dx, dy, duration, self.current_frame, **kwargs))
        return self

    def highlight(self, target: str = "color", color: Tuple[int, int, int, int] = (255, 255, 0, 255),
                  duration: int = 30, **kwargs) -> 'PrimitiveBuilder':
        self.primitives.append(Highlight(target, color, duration, self.current_frame, **kwargs))
        return self

    def pulse(self, target: str = "scale", scale: float = 1.2, duration: int = 60,
              cycles: int = 1, **kwargs) -> 'PrimitiveBuilder':
        self.primitives.append(Pulse(target, scale, duration, self.current_frame, **kwargs, cycles=cycles))
        return self

    def bounce(self, target_y: str = "y", height: float = 50, duration: int = 60,
               **kwargs) -> 'PrimitiveBuilder':
        self.primitives.append(Bounce(target_y, height, duration, self.current_frame, **kwargs))
        return self

    def shake(self, target_x: str = "x", intensity: float = 10, duration: int = 30,
              **kwargs) -> 'PrimitiveBuilder':
        self.primitives.append(Shake(target_x, intensity, duration, self.current_frame, **kwargs))
        return self

    def typewriter(self, target: str = "text_progress", text_length: int = 100,
                   duration: int = 100, **kwargs) -> 'PrimitiveBuilder':
        self.primitives.append(Typewriter(target, text_length, duration, self.current_frame, **kwargs))
        return self

    def counter(self, target: str = "number", from_val: float = 0, to_val: float = 100,
                duration: int = 60, **kwargs) -> 'PrimitiveBuilder':
        self.primitives.append(NumberCounter(target, from_val, to_val, duration, self.current_frame, **kwargs))
        return self

    def wait(self, frames: int) -> 'PrimitiveBuilder':
        self.current_frame += frames
        return self

    def at_frame(self, frame: int) -> 'PrimitiveBuilder':
        self.current_frame = frame
        return self

    def after(self, other: AnimationPrimitive) -> 'PrimitiveBuilder':
        self.current_frame = other.get_end_frame()
        return self

    def build(self, timeline: KeyframeTimeline) -> int:
        """Build all primitives on timeline, return end frame."""
        max_frame = 0
        for prim in self.primitives:
            prim.build(timeline)
            max_frame = max(max_frame, prim.get_end_frame())
        return max_frame


# Convenience functions
def create_entrance(timeline: KeyframeTimeline, target_prefix: str = "",
                    duration: int = 40, direction: str = "up") -> int:
    """Apply entrance animation."""
    builder = PrimitiveBuilder()
    for prim in EntranceAnimation.create(target_prefix, duration, direction):
        builder.primitives.append(prim)
    return builder.build(timeline)


def create_exit(timeline: KeyframeTimeline, target_prefix: str = "",
                duration: int = 30, direction: str = "down") -> int:
    """Apply exit animation."""
    builder = PrimitiveBuilder()
    for prim in ExitAnimation.create(target_prefix, duration, direction):
        builder.primitives.append(prim)
    return builder.build(timeline)


def create_emphasis(timeline: KeyframeTimeline, target: str, type: str = "pulse",
                    **kwargs) -> int:
    """Apply emphasis animation."""
    builder = PrimitiveBuilder()
    if type == "pulse":
        builder.primitives.append(EmphasisAnimation.pulse(target, **kwargs))
    elif type == "highlight":
        builder.primitives.append(EmphasisAnimation.highlight(target, **kwargs))
    elif type == "shake":
        builder.primitives.append(EmphasisAnimation.shake(target, **kwargs))
    elif type == "bounce":
        builder.primitives.append(EmphasisAnimation.bounce(target, **kwargs))
    return builder.build(timeline)


__all__ = [
    "AnimationPrimitive", "FadeIn", "FadeOut", "SlideIn", "SlideOut",
    "ScaleIn", "ScaleOut", "Rotate", "MoveTo", "MoveBy",
    "Highlight", "Pulse", "Bounce", "Shake", "DrawPath", "Typewriter",
    "NumberCounter", "Morph",
    "StaggeredGroup", "EntranceAnimation", "ExitAnimation", "EmphasisAnimation",
    "PrimitiveBuilder", "create_entrance", "create_exit", "create_emphasis",
]