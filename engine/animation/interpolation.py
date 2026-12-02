"""
VideoForge Animation Interpolation

Frame-based interpolation for values, colors, transforms, and paths.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple, Union
from enum import Enum
import math

from .easing import EasingFunction, get_easing, linear


@dataclass
class Keyframe:
    """A single keyframe with value and timing."""
    frame: int
    value: Any
    easing: str = "linear"
    hold: bool = False  # Hold this value until next keyframe


class Interpolator:
    """Base interpolator for different value types."""

    @staticmethod
    def interpolate(a: Any, b: Any, t: float) -> Any:
        """Interpolate between two values."""
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            return Interpolator.number(a, b, t)
        elif isinstance(a, tuple) and isinstance(b, tuple) and len(a) == len(b):
            return tuple(Interpolator.interpolate(ai, bi, t) for ai, bi in zip(a, b))
        elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
            return [Interpolator.interpolate(ai, bi, t) for ai, bi in zip(a, b)]
        elif isinstance(a, dict) and isinstance(b, dict):
            return {k: Interpolator.interpolate(a.get(k), b.get(k), t) for k in set(a) | set(b)}
        else:
            # Discrete - return a for t < 0.5, b otherwise
            return b if t >= 0.5 else a

    @staticmethod
    def number(a: float, b: float, t: float) -> float:
        return a + (b - a) * t

    @staticmethod
    def color(a: Tuple[int, int, int, int], b: Tuple[int, int, int, int], t: float) -> Tuple[int, int, int, int]:
        return tuple(round(Interpolator.number(ai, bi, t)) for ai, bi in zip(a, b))

    @staticmethod
    def angle(a: float, b: float, t: float, shortest: bool = True) -> float:
        """Interpolate angles (in degrees)."""
        if shortest:
            diff = (b - a + 180) % 360 - 180
            return (a + diff * t) % 360
        return a + (b - a) * t

    @staticmethod
    def point(a: Tuple[float, float], b: Tuple[float, float], t: float) -> Tuple[float, float]:
        return (Interpolator.number(a[0], b[0], t), Interpolator.number(a[1], b[1], t))

    @staticmethod
    def rect(a: Tuple[float, float, float, float],
             b: Tuple[float, float, float, float], t: float) -> Tuple[float, float, float, float]:
        return (Interpolator.number(a[0], b[0], t),
                Interpolator.number(a[1], b[1], t),
                Interpolator.number(a[2], b[2], t),
                Interpolator.number(a[3], b[3], t))

    @staticmethod
    def transform(a: Dict[str, Any], b: Dict[str, Any], t: float) -> Dict[str, Any]:
        """Interpolate transform dictionaries."""
        result = {}
        all_keys = set(a.keys()) | set(b.keys())
        for key in all_keys:
            if key in a and key in b:
                result[key] = Interpolator.interpolate(a[key], b[key], t)
            elif key in a:
                result[key] = a[key]
            else:
                result[key] = b[key]
        return result


@dataclass
class AnimationTrack:
    """A track animating a single property."""
    property_path: str  # e.g., "position.x", "color", "transform.rotation"
    keyframes: List[Keyframe]
    interpolator: Callable = Interpolator.interpolate

    def get_value_at_frame(self, frame: int) -> Any:
        """Get interpolated value at specific frame."""
        if not self.keyframes:
            return None

        # Find surrounding keyframes
        prev = None
        next_kf = None

        for kf in self.keyframes:
            if kf.frame <= frame:
                prev = kf
            if kf.frame >= frame and next_kf is None:
                next_kf = kf
                break

        if prev is None:
            return self.keyframes[0].value
        if next_kf is None:
            return prev.value

        if prev.frame == next_kf.frame:
            return next_kf.value

        if prev.hold:
            return prev.value

        # Calculate progress
        local_t = (frame - prev.frame) / (next_kf.frame - prev.frame)
        easing_fn = get_easing(prev.easing)
        eased_t = easing_fn(local_t)

        return self.interpolator(prev.value, next_kf.value, eased_t)


class AnimationTimeline:
    """Manages multiple tracks for an object."""

    def __init__(self, fps: int = 60):
        self.fps = fps
        self.tracks: Dict[str, AnimationTrack] = {}
        self.duration_frames: int = 0

    def add_track(self, track: AnimationTrack) -> None:
        self.tracks[track.property_path] = track
        # Update duration
        if track.keyframes:
            last_frame = max(kf.frame for kf in track.keyframes)
            self.duration_frames = max(self.duration_frames, last_frame)

    def get_state_at_frame(self, frame: int) -> Dict[str, Any]:
        """Get all animated property values at frame."""
        state = {}
        for path, track in self.tracks.items():
            state[path] = track.get_value_at_frame(frame)
        return state

    def set_value(self, path: str, value: Any, frame: int = 0, easing: str = "linear") -> None:
        """Set a keyframe value."""
        if path not in self.tracks:
            self.tracks[path] = AnimationTrack(path, [])
        track = self.tracks[path]
        # Add or update keyframe
        for i, kf in enumerate(track.keyframes):
            if kf.frame == frame:
                track.keyframes[i] = Keyframe(frame, value, easing)
                return
        track.keyframes.append(Keyframe(frame, value, easing))
        track.keyframes.sort(key=lambda k: k.frame)
        self.duration_frames = max(self.duration_frames, frame)


def interpolate_keyframes(keyframes: List[Keyframe],
                          frame: int,
                          interpolator: Callable = Interpolator.interpolate) -> Any:
    """Convenience function to interpolate keyframes at a frame."""
    if not keyframes:
        return None

    # Find surrounding keyframes
    prev = None
    next_kf = None

    for kf in keyframes:
        if kf.frame <= frame:
            prev = kf
        if kf.frame >= frame and next_kf is None:
            next_kf = kf
            break

    if prev is None:
        return keyframes[0].value
    if next_kf is None:
        return prev.value

    if prev.frame == next_kf.frame:
        return next_kf.value

    if prev.hold:
        return prev.value

    local_t = (frame - prev.frame) / (next_kf.frame - prev.frame)
    easing_fn = get_easing(prev.easing)
    eased_t = easing_fn(local_t)

    return interpolator(prev.value, next_kf.value, eased_t)


# ============================================================
# PATH INTERPOLATION
# ============================================================

@dataclass
class PathPoint:
    """A point on a path with optional control points."""
    x: float
    y: float
    cp1: Optional[Tuple[float, float]] = None  # Control point 1 (for cubic bezier)
    cp2: Optional[Tuple[float, float]] = None  # Control point 2 (for cubic bezier)


class PathInterpolator:
    """Interpolates along a path."""

    def __init__(self, points: List[PathPoint]):
        self.points = points
        self._segment_lengths: List[float] = []
        self._total_length: float = 0
        self._compute_lengths()

    def _compute_lengths(self) -> None:
        """Compute approximate segment lengths."""
        for i in range(len(self.points) - 1):
            p1 = self.points[i]
            p2 = self.points[i + 1]

            if p1.cp1 and p1.cp2 and p2.cp1:
                # Cubic bezier segment
                length = self._bezier_length(p1, p2)
            else:
                # Linear segment
                length = math.hypot(p2.x - p1.x, p2.y - p1.y)

            self._segment_lengths.append(length)
            self._total_length += length

    def _bezier_length(self, p1: PathPoint, p2: PathPoint, steps: int = 10) -> float:
        """Approximate bezier curve length."""
        length = 0
        prev_x, prev_y = p1.x, p1.y

        for i in range(1, steps + 1):
            t = i / steps
            # Cubic bezier formula
            omt = 1 - t
            x = (omt**3 * p1.x +
                 3 * omt**2 * t * (p1.cp1[0] if p1.cp1 else p1.x) +
                 3 * omt * t**2 * (p2.cp1[0] if p2.cp1 else p2.x) +
                 t**3 * p2.x)
            y = (omt**3 * p1.y +
                 3 * omt**2 * t * (p1.cp1[1] if p1.cp1 else p1.y) +
                 3 * omt * t**2 * (p2.cp1[1] if p2.cp1 else p2.y) +
                 t**3 * p2.y)
            length += math.hypot(x - prev_x, y - prev_y)
            prev_x, prev_y = x, y

        return length

    def get_point_at_progress(self, progress: float) -> Tuple[float, float]:
        """Get point at progress (0-1) along path."""
        if progress <= 0:
            return (self.points[0].x, self.points[0].y)
        if progress >= 1:
            return (self.points[-1].x, self.points[-1].y)

        target_dist = progress * self._total_length
        accumulated = 0

        for i, seg_length in enumerate(self._segment_lengths):
            if accumulated + seg_length >= target_dist:
                # Point is in this segment
                local_t = (target_dist - accumulated) / seg_length if seg_length > 0 else 0
                return self._interpolate_segment(i, local_t)
            accumulated += seg_length

        return (self.points[-1].x, self.points[-1].y)

    def _interpolate_segment(self, index: int, t: float) -> Tuple[float, float]:
        """Interpolate within a segment."""
        p1 = self.points[index]
        p2 = self.points[index + 1]

        if p1.cp1 and p1.cp2 and p2.cp1:
            # Cubic bezier
            omt = 1 - t
            x = (omt**3 * p1.x +
                 3 * omt**2 * t * p1.cp1[0] +
                 3 * omt * t**2 * p2.cp1[0] +
                 t**3 * p2.x)
            y = (omt**3 * p1.y +
                 3 * omt**2 * t * p1.cp1[1] +
                 3 * omt * t**2 * p2.cp1[1] +
                 t**3 * p2.y)
            return (x, y)
        else:
            # Linear
            return (p1.x + (p2.x - p1.x) * t, p1.y + (p2.y - p1.y) * t)


__all__ = [
    "Keyframe", "Interpolator", "AnimationTrack", "AnimationTimeline",
    "interpolate_keyframes", "PathPoint", "PathInterpolator",
]