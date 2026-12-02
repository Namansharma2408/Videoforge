"""
VideoForge Animation Groups

Sequential, parallel, and staggered animation groups.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Callable, Union
from enum import Enum
import uuid

from .keyframes import KeyframeTimeline, PropertyType
from .easing import EasingFunction, get_easing


class GroupMode(str, Enum):
    SEQUENTIAL = "sequential"      # Play one after another
    PARALLEL = "parallel"          # Play all at once
    STAGGERED = "staggered"        # Play with delays
    OVERLAPPING = "overlapping"    # Overlap by percentage


@dataclass
class AnimationItem:
    """An item in an animation group."""
    timeline: KeyframeTimeline
    delay_frames: int = 0
    speed: float = 1.0
    label: str = ""
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])

    def get_duration(self) -> int:
        return int(self.timeline.get_duration() / self.speed)


@dataclass
class AnimationGroup:
    """A group of animations with playback control."""
    mode: GroupMode = GroupMode.PARALLEL
    items: List[AnimationItem] = field(default_factory=list)
    stagger_delay: int = 5  # Frames between staggered items
    overlap_ratio: float = 0.0  # 0.0 to 1.0 for overlapping
    loop: bool = False
    on_complete: Optional[Callable] = None

    def add(self, timeline: KeyframeTimeline, delay: int = 0, speed: float = 1.0,
            label: str = "") -> AnimationItem:
        """Add an animation to the group."""
        item = AnimationItem(timeline, delay, speed, label)
        self.items.append(item)
        return item

    def remove(self, item_id: str) -> bool:
        """Remove item by ID."""
        for i, item in enumerate(self.items):
            if item.id == item_id:
                self.items.pop(i)
                return True
        return False

    def get_total_duration(self) -> int:
        """Get total duration in frames."""
        if not self.items:
            return 0

        if self.mode == GroupMode.PARALLEL:
            return max(item.delay_frames + item.get_duration() for item in self.items)

        elif self.mode == GroupMode.SEQUENTIAL:
            total = 0
            for item in self.items:
                total += item.get_duration()
            return total

        elif self.mode == GroupMode.STAGGERED:
            if not self.items:
                return 0
            first_duration = self.items[0].get_duration()
            return first_duration + (len(self.items) - 1) * self.stagger_delay

        elif self.mode == GroupMode.OVERLAPPING:
            if not self.items:
                return 0
            item_duration = self.items[0].get_duration()
            overlap = int(item_duration * self.overlap_ratio)
            step = item_duration - overlap
            return item_duration + (len(self.items) - 1) * step

        return 0

    def get_state_at_frame(self, frame: int) -> Dict[str, Any]:
        """Get combined state of all items at frame."""
        combined = {}

        for item in self.items:
            item_frame = frame - item.delay_frames

            if self.mode == GroupMode.STAGGERED:
                # Each item starts after stagger_delay
                index = self.items.index(item)
                item_frame = frame - index * self.stagger_delay

            elif self.mode == GroupMode.OVERLAPPING:
                index = self.items.index(item)
                item_duration = item.get_duration()
                overlap = int(item_duration * self.overlap_ratio)
                step = item_duration - overlap
                item_frame = frame - index * step

            if item_frame < 0:
                continue

            # Apply speed
            item_frame = int(item_frame / item.speed)

            # Get state
            if item_frame <= item.timeline.get_duration():
                state = item.timeline.get_all_values(item_frame)
                # Prefix with label if present
                if item.label:
                    prefixed = {f"{item.label}.{k}": v for k, v in state.items()}
                    combined.update(prefixed)
                else:
                    combined.update(state)

        return combined


class SequenceBuilder:
    """Builder for creating complex animation sequences."""

    def __init__(self):
        self.sequences: List[AnimationGroup] = []
        self.current_group: Optional[AnimationGroup] = None

    def parallel(self) -> 'SequenceBuilder':
        """Start a parallel group."""
        group = AnimationGroup(mode=GroupMode.PARALLEL)
        self.sequences.append(group)
        self.current_group = group
        return self

    def sequential(self) -> 'SequenceBuilder':
        """Start a sequential group."""
        group = AnimationGroup(mode=GroupMode.SEQUENTIAL)
        self.sequences.append(group)
        self.current_group = group
        return self

    def staggered(self, delay: int = 5) -> 'SequenceBuilder':
        """Start a staggered group."""
        group = AnimationGroup(mode=GroupMode.STAGGERED, stagger_delay=delay)
        self.sequences.append(group)
        self.current_group = group
        return self

    def overlapping(self, ratio: float = 0.3) -> 'SequenceBuilder':
        """Start an overlapping group."""
        group = AnimationGroup(mode=GroupMode.OVERLAPPING, overlap_ratio=ratio)
        self.sequences.append(group)
        self.current_group = group
        return self

    def add(self, timeline: KeyframeTimeline, delay: int = 0, speed: float = 1.0,
            label: str = "") -> 'SequenceBuilder':
        """Add animation to current group."""
        if self.current_group:
            self.current_group.add(timeline, delay, speed, label)
        return self

    def wait(self, frames: int) -> 'SequenceBuilder':
        """Add wait time to current group."""
        if self.current_group:
            # Add dummy animation with wait
            from .keyframes import KeyframeTimeline
            dummy = KeyframeTimeline()
            dummy.set_keyframe("wait", 0, 0)
            dummy.set_keyframe("wait", frames, 0)
            self.current_group.add(dummy)
        return self

    def label(self, label: str) -> 'SequenceBuilder':
        """Add label to last added item."""
        if self.current_group and self.current_group.items:
            self.current_group.items[-1].label = label
        return self

    def loop(self, enabled: bool = True) -> 'SequenceBuilder':
        """Set loop on current group."""
        if self.current_group:
            self.current_group.loop = enabled
        return self

    def on_complete(self, callback: Callable) -> 'SequenceBuilder':
        """Set completion callback on current group."""
        if self.current_group:
            self.current_group.on_complete = callback
        return self

    def build(self) -> List[AnimationGroup]:
        """Build and return all sequences."""
        return self.sequences


class MasterTimeline:
    """Master timeline that plays multiple groups in sequence."""

    def __init__(self, fps: int = 60):
        self.fps = fps
        self.groups: List[AnimationGroup] = []
        self.group_delays: List[int] = []  # Delay before each group
        self._total_duration: int = 0

    def add_group(self, group: AnimationGroup, delay: int = 0) -> None:
        """Add a group with optional delay."""
        self.groups.append(group)
        self.group_delays.append(delay)
        self._recalculate_duration()

    def add_groups(self, groups: List[AnimationGroup], delay_between: int = 0) -> None:
        """Add multiple groups with delay between."""
        for i, group in enumerate(groups):
            self.add_group(group, delay_between * i)

    def _recalculate_duration(self) -> None:
        self._total_duration = 0
        for group, delay in zip(self.groups, self.group_delays):
            self._total_duration = max(self._total_duration,
                                       delay + group.get_total_duration())

    def get_duration(self) -> int:
        return self._total_duration

    def get_state_at_frame(self, frame: int) -> Dict[str, Any]:
        """Get combined state at frame."""
        combined = {}

        for group, delay in zip(self.groups, self.group_delays):
            group_frame = frame - delay
            if group_frame >= 0:
                state = group.get_state_at_frame(group_frame)
                combined.update(state)

        return combined


# Convenience functions
def sequence(*timelines: KeyframeTimeline, delay: int = 0) -> AnimationGroup:
    """Create sequential animation group."""
    group = AnimationGroup(mode=GroupMode.SEQUENTIAL)
    for i, tl in enumerate(timelines):
        group.add(tl, delay * i)
    return group


def parallel(*timelines: KeyframeTimeline) -> AnimationGroup:
    """Create parallel animation group."""
    group = AnimationGroup(mode=GroupMode.PARALLEL)
    for tl in timelines:
        group.add(tl)
    return group


def staggered(*timelines: KeyframeTimeline, delay: int = 5) -> AnimationGroup:
    """Create staggered animation group."""
    group = AnimationGroup(mode=GroupMode.STAGGERED, stagger_delay=delay)
    for tl in timelines:
        group.add(tl)
    return group


def overlapping(*timelines: KeyframeTimeline, ratio: float = 0.3) -> AnimationGroup:
    """Create overlapping animation group."""
    group = AnimationGroup(mode=GroupMode.OVERLAPPING, overlap_ratio=ratio)
    for tl in timelines:
        group.add(tl)
    return group


__all__ = [
    "GroupMode", "AnimationItem", "AnimationGroup", "SequenceBuilder",
    "MasterTimeline", "sequence", "parallel", "staggered", "overlapping",
]