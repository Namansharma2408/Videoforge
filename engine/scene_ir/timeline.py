"""
VideoForge Scene IR - Timeline Module

Timeline management, events, and frame-based scheduling.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set
from enum import Enum
import uuid

from .models import (
    Timeline,
    TimelineEvent,
    AnimationTrack,
    EasingFunction,
    Vector3,
    generate_id,
    StrictModel,
)


class TimelineEventType(str, Enum):
    """Types of timeline events."""
    # Scene events
    SCENE_START = "scene_start"
    SCENE_END = "scene_end"
    SCENE_TRANSITION = "scene_transition"

    # Object events
    OBJECT_SPAWN = "object_spawn"
    OBJECT_DESPAWN = "object_despawn"
    OBJECT_TRIGGER = "object_trigger"

    # Animation events
    ANIMATION_START = "animation_start"
    ANIMATION_END = "animation_end"
    ANIMATION_LOOP = "animation_loop"

    # Camera events
    CAMERA_CUT = "camera_cut"
    CAMERA_BLEND = "camera_blend"
    CAMERA_SHAKE = "camera_shake"

    # Audio events
    AUDIO_START = "audio_start"
    AUDIO_END = "audio_end"
    AUDIO_MARKER = "audio_marker"
    NARRATION_CUE = "narration_cue"

    # Visual effects
    EFFECT_TRIGGER = "effect_trigger"
    PARTICLE_BURST = "particle_burst"
    LIGHT_FLASH = "light_flash"

    # Educational events
    HIGHLIGHT_CONCEPT = "highlight_concept"
    SHOW_FORMULA = "show_formula"
    REVEAL_ANSWER = "reveal_answer"
    QUIZ_QUESTION = "quiz_question"

    # Custom
    CUSTOM = "custom"


@dataclass
class TimelineMarker:
    """Named marker at a specific frame."""
    name: str
    frame: int
    description: str = ""
    color: Tuple[float, float, float, float] = (1.0, 1.0, 0.0, 1.0)


@dataclass
class TimelineSegment:
    """A segment of the timeline with specific properties."""
    name: str
    start_frame: int
    end_frame: int
    description: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def duration(self) -> int:
        return self.end_frame - self.start_frame

    def contains(self, frame: int) -> bool:
        return self.start_frame <= frame < self.end_frame


class TimelineManager:
    """Manages timeline state and operations."""

    def __init__(self, fps: int = 60, duration_frames: int = 600):
        self.fps = fps
        self.duration_frames = duration_frames
        self.tracks: Dict[str, AnimationTrack] = {}
        self.events: List[TimelineEvent] = []
        self.markers: Dict[str, TimelineMarker] = {}
        self.segments: List[TimelineSegment] = []
        self._frame_cache: Dict[int, Dict[str, Any]] = {}
        self._dirty = True

    def add_track(self, track: AnimationTrack) -> None:
        """Add animation track."""
        self.tracks[track.track_id] = track
        self._dirty = True

    def remove_track(self, track_id: str) -> bool:
        """Remove animation track."""
        if track_id in self.tracks:
            del self.tracks[track_id]
            self._dirty = True
            return True
        return False

    def get_track(self, track_id: str) -> Optional[AnimationTrack]:
        """Get track by ID."""
        return self.tracks.get(track_id)

    def add_event(self, event: TimelineEvent) -> None:
        """Add timeline event."""
        self.events.append(event)
        self.events.sort(key=lambda e: e.frame)
        self._dirty = True

    def remove_event(self, event_id: str) -> bool:
        """Remove event by ID."""
        for i, event in enumerate(self.events):
            if event.event_id == event_id:
                self.events.pop(i)
                self._dirty = True
                return True
        return False

    def get_events_at_frame(self, frame: int) -> List[TimelineEvent]:
        """Get all events at specific frame."""
        return [e for e in self.events if e.frame == frame]

    def get_events_in_range(self, start_frame: int, end_frame: int) -> List[TimelineEvent]:
        """Get events in frame range."""
        return [e for e in self.events if start_frame <= e.frame < end_frame]

    def add_marker(self, marker: TimelineMarker) -> None:
        """Add timeline marker."""
        self.markers[marker.name] = marker

    def get_marker(self, name: str) -> Optional[TimelineMarker]:
        """Get marker by name."""
        return self.markers.get(name)

    def get_marker_at_frame(self, frame: int) -> Optional[TimelineMarker]:
        """Get marker at frame."""
        for marker in self.markers.values():
            if marker.frame == frame:
                return marker
        return None

    def add_segment(self, segment: TimelineSegment) -> None:
        """Add timeline segment."""
        self.segments.append(segment)
        self.segments.sort(key=lambda s: s.start_frame)

    def get_segment_at_frame(self, frame: int) -> Optional[TimelineSegment]:
        """Get segment containing frame."""
        for segment in self.segments:
            if segment.contains(frame):
                return segment
        return None

    def evaluate_frame(self, frame: int) -> Dict[str, Any]:
        """Evaluate all tracks at frame."""
        if frame in self._frame_cache and not self._dirty:
            return self._frame_cache[frame]

        state = {}
        for track_id, track in self.tracks.items():
            # Get target object state
            target_state = {}
            for prop_path in ["position", "rotation", "scale", "opacity", "visible"]:
                value = self._get_track_property(track, prop_path, frame)
                if value is not None:
                    target_state[prop_path] = value

            if target_state:
                state[track.target_object_id] = target_state

        self._frame_cache[frame] = state
        return state

    def _get_track_property(self, track: AnimationTrack, prop_path: str, frame: int) -> Any:
        """Get property value from track at frame."""
        # This is simplified - actual implementation would parse track parameters
        return None

    def invalidate_cache(self) -> None:
        """Invalidate frame cache."""
        self._frame_cache.clear()
        self._dirty = True

    def get_active_tracks_at_frame(self, frame: int) -> List[AnimationTrack]:
        """Get tracks active at frame."""
        active = []
        for track in self.tracks.values():
            track_start = track.start_frame
            track_end = track.start_frame + track.duration_frames
            if track_start <= frame < track_end:
                active.append(track)
        return active

    def get_timeline_summary(self) -> Dict[str, Any]:
        """Get summary of timeline."""
        return {
            "fps": self.fps,
            "duration_frames": self.duration_frames,
            "duration_seconds": self.duration_frames / self.fps,
            "track_count": len(self.tracks),
            "event_count": len(self.events),
            "marker_count": len(self.markers),
            "segment_count": len(self.segments),
        }


class TimelineBuilder:
    """Builder for constructing timelines."""

    def __init__(self, fps: int = 60, duration_seconds: float = 10.0):
        self.manager = TimelineManager(fps, int(duration_seconds * fps))

    def set_duration(self, seconds: float) -> "TimelineBuilder":
        self.manager.duration_frames = int(seconds * self.manager.fps)
        return self

    def set_fps(self, fps: int) -> "TimelineBuilder":
        self.manager.fps = fps
        self.manager.duration_frames = int(self.manager.duration_frames * fps / self.manager.fps)
        return self

    def add_animation(self, track: AnimationTrack) -> "TimelineBuilder":
        self.manager.add_track(track)
        return self

    def add_event(self, frame: int, event_type: TimelineEventType,
                  data: Dict[str, Any] = None, description: str = "") -> "TimelineBuilder":
        event = TimelineEvent(
            event_id=generate_id("evt_"),
            frame=frame,
            event_type=event_type.value,
            data=data or {},
        )
        self.manager.add_event(event)
        return self

    def add_marker(self, name: str, frame: int,
                   description: str = "",
                   color: Tuple[float, float, float, float] = (1.0, 1.0, 0.0, 1.0)) -> "TimelineBuilder":
        marker = TimelineMarker(name=name, frame=frame, description=description, color=color)
        self.manager.add_marker(marker)
        return self

    def add_segment(self, name: str, start_frame: int, end_frame: int,
                    description: str = "") -> "TimelineBuilder":
        segment = TimelineSegment(name=name, start_frame=start_frame, end_frame=end_frame, description=description)
        self.manager.add_segment(segment)
        return self

    def add_narration_cue(self, frame: int, text: str, duration: float = 0) -> "TimelineBuilder":
        return self.add_event(frame, TimelineEventType.NARRATION_CUE, {
            "text": text,
            "duration": duration,
        })

    def add_camera_cut(self, frame: int, camera_id: str) -> "TimelineBuilder":
        return self.add_event(frame, TimelineEventType.CAMERA_CUT, {
            "camera_id": camera_id,
        })

    def add_highlight(self, frame: int, concept: str, duration: int = 30) -> "TimelineBuilder":
        return self.add_event(frame, TimelineEventType.HIGHLIGHT_CONCEPT, {
            "concept": concept,
            "duration": duration,
        })

    def build(self) -> TimelineManager:
        return self.manager


def frames_to_seconds(frames: int, fps: int) -> float:
    return frames / fps


def seconds_to_frames(seconds: float, fps: int) -> int:
    return round(seconds * fps)


def frame_to_timecode(frame: int, fps: int) -> str:
    """Convert frame number to HH:MM:SS:FF timecode."""
    total_seconds = frame / fps
    hours = int(total_seconds // 3600)
    minutes = int((total_seconds % 3600) // 60)
    seconds = int(total_seconds % 60)
    frames_remainder = frame % fps
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}:{frames_remainder:02d}"


def timecode_to_frame(timecode: str, fps: int) -> int:
    """Convert HH:MM:SS:FF timecode to frame number."""
    parts = timecode.split(":")
    if len(parts) == 4:
        h, m, s, f = map(int, parts)
    elif len(parts) == 3:
        h, m, s = map(int, parts)
        f = 0
    else:
        raise ValueError(f"Invalid timecode format: {timecode}")
    return ((h * 3600 + m * 60 + s) * fps) + f


class FrameRange:
    """Represents a range of frames."""

    def __init__(self, start: int, end: int):
        if start > end:
            raise ValueError("Start frame must be <= end frame")
        self.start = start
        self.end = end

    def __contains__(self, frame: int) -> bool:
        return self.start <= frame <= self.end

    def __len__(self) -> int:
        return self.end - self.start + 1

    def overlaps(self, other: "FrameRange") -> bool:
        return not (self.end < other.start or other.end < self.start)

    def intersection(self, other: "FrameRange") -> Optional["FrameRange"]:
        if not self.overlaps(other):
            return None
        return FrameRange(max(self.start, other.start), min(self.end, other.end))

    def union(self, other: "FrameRange") -> "FrameRange":
        return FrameRange(min(self.start, other.start), max(self.end, other.end))

    def shift(self, offset: int) -> "FrameRange":
        return FrameRange(self.start + offset, self.end + offset)

    def scale(self, factor: float, pivot: int = 0) -> "FrameRange":
        return FrameRange(
            int(pivot + (self.start - pivot) * factor),
            int(pivot + (self.end - pivot) * factor)
        )

    def to_dict(self) -> Dict[str, int]:
        return {"start": self.start, "end": self.end}

    @classmethod
    def from_dict(cls, data: Dict[str, int]) -> "FrameRange":
        return cls(data["start"], data["end"])


class MultiTimeline:
    """Manages multiple timelines (e.g., for multi-camera or multi-scene)."""

    def __init__(self, fps: int = 60):
        self.fps = fps
        self.timelines: Dict[str, TimelineManager] = {}
        self.active_timeline: Optional[str] = None

    def create_timeline(self, name: str, duration_seconds: float = 10.0) -> TimelineManager:
        """Create new timeline."""
        timeline = TimelineManager(self.fps, int(duration_seconds * self.fps))
        self.timelines[name] = timeline
        if self.active_timeline is None:
            self.active_timeline = name
        return timeline

    def get_timeline(self, name: str) -> Optional[TimelineManager]:
        return self.timelines.get(name)

    def set_active(self, name: str) -> bool:
        if name in self.timelines:
            self.active_timeline = name
            return True
        return False

    def evaluate_all_at_frame(self, frame: int) -> Dict[str, Dict[str, Any]]:
        """Evaluate all timelines at frame."""
        return {name: tl.evaluate_frame(frame) for name, tl in self.timelines.items()}

    def get_total_duration(self) -> int:
        return max((tl.duration_frames for tl in self.timelines.values()), default=0)


__all__ = [
    "TimelineEventType",
    "TimelineMarker",
    "TimelineSegment",
    "TimelineManager",
    "TimelineBuilder",
    "FrameRange",
    "MultiTimeline",
    "frames_to_seconds",
    "seconds_to_frames",
    "frame_to_timecode",
    "timecode_to_frame",
]