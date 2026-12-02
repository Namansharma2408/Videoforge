"""
VideoForge Keyframe System

Keyframe-based animation with timeline management.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Callable, Union, Tuple
from enum import Enum
import uuid

from .interpolation import Keyframe as BaseKeyframe, AnimationTrack, AnimationTimeline, Interpolator
from .easing import EasingFunction, get_easing


class PropertyType(str, Enum):
    """Types of animatable properties."""
    NUMBER = "number"
    COLOR = "color"
    POINT = "point"
    RECT = "rect"
    ANGLE = "angle"
    TRANSFORM = "transform"
    PATH = "path"
    OPACITY = "opacity"
    SCALE = "scale"
    CUSTOM = "custom"


@dataclass
class Keyframe:
    """Enhanced keyframe with metadata."""
    frame: int
    value: Any
    easing: str = "linear"
    hold: bool = False
    # Spatial interpolation for motion paths
    spatial_easing: str = "linear"
    # Temporal easing
    temporal_easing: str = "linear"
    # Label for identification
    label: str = ""
    # Unique ID
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])

    def __post_init__(self):
        if isinstance(self.value, (int, float)):
            self.property_type = PropertyType.NUMBER
        elif isinstance(self.value, tuple) and len(self.value) in (2, 3, 4):
            if len(self.value) == 2:
                self.property_type = PropertyType.POINT
            elif len(self.value) == 4:
                self.property_type = PropertyType.RECT
            else:
                self.property_type = PropertyType.CUSTOM
        elif isinstance(self.value, dict):
            self.property_type = PropertyType.TRANSFORM
        else:
            self.property_type = PropertyType.CUSTOM


@dataclass
class PropertyAnimation:
    """Animation for a single property."""
    property_name: str
    property_type: PropertyType
    keyframes: List[Keyframe] = field(default_factory=list)
    # Default interpolation
    default_interpolator: Callable = Interpolator.interpolate

    def add_keyframe(self, keyframe: Keyframe) -> None:
        """Add keyframe, maintaining sorted order."""
        # Remove existing at same frame
        self.keyframes = [kf for kf in self.keyframes if kf.frame != keyframe.frame]
        self.keyframes.append(keyframe)
        self.keyframes.sort(key=lambda k: k.frame)

    def remove_keyframe(self, frame: int) -> bool:
        """Remove keyframe at frame."""
        for i, kf in enumerate(self.keyframes):
            if kf.frame == frame:
                self.keyframes.pop(i)
                return True
        return False

    def get_value_at_frame(self, frame: int) -> Any:
        """Get interpolated value at frame."""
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

        return self.default_interpolator(prev.value, next_kf.value, eased_t)

    def get_keyframe_at_frame(self, frame: int) -> Optional[Keyframe]:
        """Get exact keyframe at frame."""
        for kf in self.keyframes:
            if kf.frame == frame:
                return kf
        return None


class KeyframeTimeline:
    """Complete keyframe timeline for an object."""

    def __init__(self, fps: int = 60, name: str = ""):
        self.fps = fps
        self.name = name
        self.properties: Dict[str, PropertyAnimation] = {}
        self._duration_frames: int = 0
        self._labels: Dict[str, int] = {}  # label -> frame
        self._markers: Dict[int, Dict[str, Any]] = {}  # frame -> metadata

    def animate(self, property_name: str, property_type: PropertyType = PropertyType.NUMBER) -> PropertyAnimation:
        """Get or create property animation."""
        if property_name not in self.properties:
            self.properties[property_name] = PropertyAnimation(property_name, property_type)
        return self.properties[property_name]

    def set_keyframe(self, property_name: str, frame: int, value: Any,
                     easing: str = "linear", property_type: Optional[PropertyType] = None,
                     label: str = "") -> Keyframe:
        """Set a keyframe."""
        if property_type is None:
            if isinstance(value, (int, float)):
                property_type = PropertyType.NUMBER
            elif isinstance(value, tuple) and len(value) == 2:
                property_type = PropertyType.POINT
            elif isinstance(value, tuple) and len(value) == 4:
                property_type = PropertyType.RECT
            elif isinstance(value, dict):
                property_type = PropertyType.TRANSFORM
            else:
                property_type = PropertyType.CUSTOM

        prop = self.animate(property_name, property_type)
        kf = Keyframe(frame=frame, value=value, easing=easing, label=label)
        prop.add_keyframe(kf)

        # Update duration
        self._duration_frames = max(self._duration_frames, frame)

        # Register label
        if label:
            self._labels[label] = frame

        return kf

    def set_keyframes(self, property_name: str, keyframes: List[Tuple[int, Any]],
                      easing: str = "linear", property_type: Optional[PropertyType] = None) -> None:
        """Set multiple keyframes at once."""
        for frame, value in keyframes:
            self.set_keyframe(property_name, frame, value, easing, property_type)

    def get_value(self, property_name: str, frame: int) -> Any:
        """Get interpolated value at frame."""
        if property_name not in self.properties:
            return None
        return self.properties[property_name].get_value_at_frame(frame)

    def get_all_values(self, frame: int) -> Dict[str, Any]:
        """Get all property values at frame."""
        return {name: prop.get_value_at_frame(frame)
                for name, prop in self.properties.items()}

    def get_duration(self) -> int:
        """Get timeline duration in frames."""
        return self._duration_frames

    def get_duration_seconds(self) -> float:
        """Get timeline duration in seconds."""
        return self._duration_frames / self.fps

    def add_label(self, label: str, frame: int) -> None:
        """Add a named label at frame."""
        self._labels[label] = frame

    def get_frame_for_label(self, label: str) -> Optional[int]:
        """Get frame for label."""
        return self._labels.get(label)

    def add_marker(self, frame: int, **metadata) -> None:
        """Add metadata marker at frame."""
        self._markers[frame] = metadata

    def get_marker(self, frame: int) -> Optional[Dict[str, Any]]:
        """Get marker at frame."""
        return self._markers.get(frame)

    def copy(self) -> 'KeyframeTimeline':
        """Create a deep copy."""
        new_tl = KeyframeTimeline(self.fps, self.name)
        new_tl._duration_frames = self._duration_frames
        new_tl._labels = self._labels.copy()
        new_tl._markers = {k: v.copy() for k, v in self._markers.items()}

        for name, prop in self.properties.items():
            new_prop = PropertyAnimation(name, prop.property_type)
            new_prop.keyframes = [Keyframe(kf.frame, kf.value, kf.easing, kf.hold,
                                           kf.spatial_easing, kf.temporal_easing,
                                           kf.label, kf.id) for kf in prop.keyframes]
            new_prop.default_interpolator = prop.default_interpolator
            new_tl.properties[name] = new_prop

        return new_tl

    def reverse(self) -> 'KeyframeTimeline':
        """Create reversed timeline."""
        new_tl = KeyframeTimeline(self.fps, self.name + "_reversed")
        new_tl._duration_frames = self._duration_frames

        for name, prop in self.properties.items():
            new_prop = PropertyAnimation(name, prop.property_type)
            for kf in prop.keyframes:
                # Reverse frame
                new_frame = self._duration_frames - kf.frame
                new_kf = Keyframe(new_frame, kf.value, kf.easing, kf.hold,
                                  kf.spatial_easing, kf.temporal_easing,
                                  kf.label, kf.id)
                new_prop.add_keyframe(new_kf)
            new_tl.properties[name] = new_prop

        return new_tl

    def trim(self, start_frame: int, end_frame: int) -> 'KeyframeTimeline':
        """Create trimmed timeline."""
        new_tl = KeyframeTimeline(self.fps, self.name + "_trimmed")

        for name, prop in self.properties.items():
            new_prop = PropertyAnimation(name, prop.property_type)
            for kf in prop.keyframes:
                if start_frame <= kf.frame <= end_frame:
                    # Shift frames
                    new_kf = Keyframe(kf.frame - start_frame, kf.value, kf.easing, kf.hold,
                                      kf.spatial_easing, kf.temporal_easing,
                                      kf.label, kf.id)
                    new_prop.add_keyframe(new_kf)
            if new_prop.keyframes:
                new_tl.properties[name] = new_prop

        new_tl._duration_frames = end_frame - start_frame
        return new_tl


class TimelinePlayer:
    """Plays a keyframe timeline."""

    def __init__(self, timeline: KeyframeTimeline, loop: bool = False):
        self.timeline = timeline
        self.loop = loop
        self.current_frame = 0
        self.playing = False
        self.speed = 1.0
        self.on_frame: Optional[Callable[[int, Dict[str, Any]], None]] = None
        self.on_complete: Optional[Callable[[], None]] = None

    def play(self) -> None:
        self.playing = True

    def pause(self) -> None:
        self.playing = False

    def stop(self) -> None:
        self.playing = False
        self.current_frame = 0

    def seek(self, frame: int) -> Dict[str, Any]:
        """Seek to frame and return state."""
        self.current_frame = max(0, min(frame, self.timeline.get_duration()))
        return self.timeline.get_all_values(self.current_frame)

    def update(self, delta_time: float) -> Dict[str, Any]:
        """Update player by delta time (seconds)."""
        if not self.playing:
            return self.timeline.get_all_values(self.current_frame)

        frame_delta = delta_time * self.timeline.fps * self.speed
        new_frame = self.current_frame + frame_delta

        if new_frame >= self.timeline.get_duration():
            if self.loop:
                new_frame = new_frame % self.timeline.get_duration()
            else:
                new_frame = self.timeline.get_duration()
                self.playing = False
                if self.on_complete:
                    self.on_complete()

        self.current_frame = int(new_frame)
        state = self.timeline.get_all_values(self.current_frame)

        if self.on_frame:
            self.on_frame(self.current_frame, state)

        return state


__all__ = [
    "PropertyType", "Keyframe", "PropertyAnimation", "KeyframeTimeline", "TimelinePlayer",
]
