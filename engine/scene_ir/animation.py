"""
VideoForge Scene IR - Animation Module

Animation operations, tracks, and timeline management.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Callable, Union
from enum import Enum
import uuid

from .models import (
    AnimationOperation,
    EasingFunction,
    AnimationTrack,
    Vector3,
    Quaternion,
    Transform,
    generate_id,
    StrictModel,
)


class AnimationCategory(str, Enum):
    """Categories of animations."""
    TRANSFORM = "transform"
    VISIBILITY = "visibility"
    DRAWING = "drawing"
    STRUCTURAL = "structural"
    EMPHASIS = "emphasis"
    CAMERA = "camera"
    GRAPH = "graph"
    MATHEMATICAL = "mathematical"
    PARTICLE = "particle"
    PHYSICS = "physics"
    CHARACTER = "character"


class PropertyType(str, Enum):
    """Types of animatable properties."""
    NUMBER = "number"
    COLOR = "color"
    POINT = "point"
    VECTOR = "vector"
    RECT = "rect"
    ANGLE = "angle"
    TRANSFORM = "transform"
    PATH = "path"
    OPACITY = "opacity"
    SCALE = "scale"
    CUSTOM = "custom"


class InterpolationType(str, Enum):
    """Interpolation types for keyframes."""
    LINEAR = "linear"
    BEZIER = "bezier"
    CONSTANT = "constant"
    ELASTIC = "elastic"
    BOUNCE = "bounce"
    BACK = "back"
    SINE = "sine"


@dataclass
class Keyframe:
    """Enhanced keyframe with spatial interpolation support."""
    frame: int
    value: Any
    easing: EasingFunction = EasingFunction.LINEAR
    interpolation: InterpolationType = InterpolationType.LINEAR
    # Spatial interpolation for motion paths
    handle_left: Optional[Tuple[float, float]] = None  # (frame_offset, value_offset)
    handle_right: Optional[Tuple[float, float]] = None
    # Temporal easing
    easing_amplitude: float = 1.0
    easing_period: float = 0.3
    # Label for identification
    label: str = ""
    # Unique ID
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])

    def __post_init__(self):
        if isinstance(self.value, (int, float)):
            self.property_type = PropertyType.NUMBER
        elif isinstance(self.value, (tuple, list)) and len(self.value) in (2, 3):
            self.property_type = PropertyType.POINT if len(self.value) == 2 else PropertyType.VECTOR
        elif isinstance(self.value, (tuple, list)) and len(self.value) == 4:
            self.property_type = PropertyType.COLOR
        elif isinstance(self.value, dict):
            self.property_type = PropertyType.TRANSFORM
        else:
            self.property_type = PropertyType.CUSTOM


@dataclass
class PropertyAnimation:
    """Animation for a single property."""
    property_path: str
    property_type: PropertyType
    keyframes: List[Keyframe] = field(default_factory=list)
    default_interpolation: InterpolationType = InterpolationType.LINEAR

    def add_keyframe(self, keyframe: Keyframe) -> None:
        """Add keyframe, maintaining sorted order."""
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

    def get_value_at_frame(self, frame: float) -> Any:
        """Get interpolated value at frame (supports sub-frame)."""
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

        if prev.interpolation == InterpolationType.CONSTANT or prev.easing == EasingFunction.STEP_START:
            return prev.value

        # Calculate progress
        local_t = (frame - prev.frame) / (next_kf.frame - prev.frame)
        easing_fn = get_easing_function(prev.easing)
        eased_t = easing_fn(local_t)

        return interpolate_values(prev.value, next_kf.value, eased_t, prev.property_type)


@dataclass
class AnimationTimeline:
    """Complete animation timeline for an object."""
    object_id: str
    properties: Dict[str, PropertyAnimation] = field(default_factory=dict)
    _duration_frames: int = 0
    _labels: Dict[str, int] = field(default_factory=dict)
    _markers: Dict[int, Dict[str, Any]] = field(default_factory=dict)

    def animate(self, property_path: str, property_type: PropertyType = PropertyType.NUMBER) -> PropertyAnimation:
        """Get or create property animation."""
        if property_path not in self.properties:
            self.properties[property_path] = PropertyAnimation(property_path, property_type)
        return self.properties[property_path]

    def set_keyframe(self, property_path: str, frame: int, value: Any,
                     easing: EasingFunction = EasingFunction.LINEAR,
                     interpolation: InterpolationType = InterpolationType.LINEAR,
                     property_type: Optional[PropertyType] = None,
                     label: str = "") -> Keyframe:
        """Set a keyframe."""
        if property_type is None:
            if isinstance(value, (int, float)):
                property_type = PropertyType.NUMBER
            elif isinstance(value, (tuple, list)) and len(value) in (2, 3):
                property_type = PropertyType.POINT if len(value) == 2 else PropertyType.VECTOR
            elif isinstance(value, (tuple, list)) and len(value) == 4:
                property_type = PropertyType.COLOR
            elif isinstance(value, dict):
                property_type = PropertyType.TRANSFORM
            else:
                property_type = PropertyType.CUSTOM

        prop = self.animate(property_path, property_type)
        kf = Keyframe(
            frame=frame,
            value=value,
            easing=easing,
            interpolation=interpolation,
            label=label,
        )
        prop.add_keyframe(kf)

        self._duration_frames = max(self._duration_frames, frame)

        if label:
            self._labels[label] = frame

        return kf

    def get_value(self, property_path: str, frame: float) -> Any:
        """Get interpolated value at frame."""
        if property_path not in self.properties:
            return None
        return self.properties[property_path].get_value_at_frame(frame)

    def get_all_values(self, frame: float) -> Dict[str, Any]:
        """Get all property values at frame."""
        return {name: prop.get_value_at_frame(frame)
                for name, prop in self.properties.items()}

    def get_duration(self) -> int:
        return self._duration_frames

    def add_label(self, label: str, frame: int) -> None:
        self._labels[label] = frame

    def get_frame_for_label(self, label: str) -> Optional[int]:
        return self._labels.get(label)

    def add_marker(self, frame: int, **metadata) -> None:
        self._markers[frame] = metadata

    def get_marker(self, frame: int) -> Optional[Dict[str, Any]]:
        return self._markers.get(frame)


class AnimationBuilder:
    """Builder for creating complex animations."""

    def __init__(self, object_id: str):
        self.object_id = object_id
        self.timeline = AnimationTimeline(object_id)

    def fade_in(self, start_frame: int, duration: int,
                easing: EasingFunction = EasingFunction.EASE_IN_OUT) -> "AnimationBuilder":
        self.timeline.set_keyframe("opacity", start_frame, 0.0, easing)
        self.timeline.set_keyframe("opacity", start_frame + duration, 1.0, easing)
        return self

    def fade_out(self, start_frame: int, duration: int,
                 easing: EasingFunction = EasingFunction.EASE_IN_OUT) -> "AnimationBuilder":
        self.timeline.set_keyframe("opacity", start_frame, 1.0, easing)
        self.timeline.set_keyframe("opacity", start_frame + duration, 0.0, easing)
        return self

    def scale_in(self, start_frame: int, duration: int,
                 from_scale: float = 0.0, to_scale: float = 1.0,
                 easing: EasingFunction = EasingFunction.EASE_OUT_BACK) -> "AnimationBuilder":
        self.timeline.set_keyframe("scale", start_frame, from_scale, easing)
        self.timeline.set_keyframe("scale", start_frame + duration, to_scale, easing)
        return self

    def scale_out(self, start_frame: int, duration: int,
                  from_scale: float = 1.0, to_scale: float = 0.0,
                  easing: EasingFunction = EasingFunction.EASE_IN_BACK) -> "AnimationBuilder":
        self.timeline.set_keyframe("scale", start_frame, from_scale, easing)
        self.timeline.set_keyframe("scale", start_frame + duration, to_scale, easing)
        return self

    def rotate(self, start_frame: int, duration: int,
               from_angle: float = 0.0, to_angle: float = 360.0,
               axis: str = "z",
               easing: EasingFunction = EasingFunction.LINEAR) -> "AnimationBuilder":
        prop = f"rotation.{axis}"
        self.timeline.set_keyframe(prop, start_frame, from_angle, easing)
        self.timeline.set_keyframe(prop, start_frame + duration, to_angle, easing)
        return self

    def translate(self, start_frame: int, duration: int,
                  from_pos: Vector3, to_pos: Vector3,
                  easing: EasingFunction = EasingFunction.EASE_IN_OUT) -> "AnimationBuilder":
        self.timeline.set_keyframe("position", start_frame, from_pos.to_tuple(), easing)
        self.timeline.set_keyframe("position", start_frame + duration, to_pos.to_tuple(), easing)
        return self

    def move_along_path(self, start_frame: int, duration: int,
                        path_points: List[Vector3],
                        easing: EasingFunction = EasingFunction.EASE_IN_OUT) -> "AnimationBuilder":
        # Create keyframes at path points
        num_points = len(path_points)
        if num_points < 2:
            return self

        for i, point in enumerate(path_points):
            if num_points == 1:
                frame = start_frame
            else:
                frame = start_frame + int(i * duration / (num_points - 1))
            self.timeline.set_keyframe("position", frame, point.to_tuple(), easing)

        return self

    def follow_object(self, start_frame: int, duration: int,
                      target_object_id: str,
                      offset: Vector3 = None) -> "AnimationBuilder":
        self.timeline.set_keyframe("follow_target", start_frame, target_object_id)
        self.timeline.set_keyframe("follow_offset", start_frame, offset.to_tuple() if offset else (0, 0, 0))
        return self

    def reveal(self, start_frame: int, duration: int = 0,
               easing: EasingFunction = EasingFunction.EASE_IN_OUT) -> "AnimationBuilder":
        self.timeline.set_keyframe("visible", start_frame, False)
        if duration > 0:
            self.timeline.set_keyframe("visible", start_frame + duration, True, easing)
        else:
            self.timeline.set_keyframe("visible", start_frame + 1, True, easing)
        return self

    def hide(self, start_frame: int, duration: int = 0,
             easing: EasingFunction = EasingFunction.EASE_IN_OUT) -> "AnimationBuilder":
        self.timeline.set_keyframe("visible", start_frame, True)
        if duration > 0:
            self.timeline.set_keyframe("visible", start_frame + duration, False, easing)
        else:
            self.timeline.set_keyframe("visible", start_frame + 1, False, easing)
        return self

    def draw(self, start_frame: int, duration: int,
             easing: EasingFunction = EasingFunction.EASE_IN_OUT) -> "AnimationBuilder":
        self.timeline.set_keyframe("draw_progress", start_frame, 0.0, easing)
        self.timeline.set_keyframe("draw_progress", start_frame + duration, 1.0, easing)
        return self

    def extrude(self, start_frame: int, duration: int,
                from_depth: float = 0.0, to_depth: float = 1.0,
                easing: EasingFunction = EasingFunction.EASE_IN_OUT) -> "AnimationBuilder":
        self.timeline.set_keyframe("extrusion_depth", start_frame, from_depth, easing)
        self.timeline.set_keyframe("extrusion_depth", start_frame + duration, to_depth, easing)
        return self

    def assemble(self, start_frame: int, duration: int,
                 easing: EasingFunction = EasingFunction.EASE_IN_OUT) -> "AnimationBuilder":
        self.timeline.set_keyframe("assemble_progress", start_frame, 0.0, easing)
        self.timeline.set_keyframe("assemble_progress", start_frame + duration, 1.0, easing)
        return self

    def explode(self, start_frame: int, duration: int,
                center: Vector3 = None,
                force: float = 1.0,
                easing: EasingFunction = EasingFunction.EASE_OUT) -> "AnimationBuilder":
        self.timeline.set_keyframe("explode_progress", start_frame, 0.0, easing)
        self.timeline.set_keyframe("explode_progress", start_frame + duration, 1.0, easing)
        if center:
            self.timeline.set_keyframe("explode_center", start_frame, center.to_tuple())
        self.timeline.set_keyframe("explode_force", start_frame, force)
        return self

    def morph(self, start_frame: int, duration: int,
              target_shape: str,
              easing: EasingFunction = EasingFunction.EASE_IN_OUT) -> "AnimationBuilder":
        self.timeline.set_keyframe("morph_progress", start_frame, 0.0, easing)
        self.timeline.set_keyframe("morph_progress", start_frame + duration, 1.0, easing)
        self.timeline.set_keyframe("morph_target", start_frame, target_shape)
        return self

    def transform(self, start_frame: int, duration: int,
                  from_transform: Transform, to_transform: Transform,
                  easing: EasingFunction = EasingFunction.EASE_IN_OUT) -> "AnimationBuilder":
        self.timeline.set_keyframe("position", start_frame, from_transform.position.to_tuple(), easing)
        self.timeline.set_keyframe("position", start_frame + duration, to_transform.position.to_tuple(), easing)
        self.timeline.set_keyframe("rotation", start_frame, from_transform.rotation, easing)
        self.timeline.set_keyframe("rotation", start_frame + duration, to_transform.rotation, easing)
        self.timeline.set_keyframe("scale", start_frame, from_transform.scale.to_tuple(), easing)
        self.timeline.set_keyframe("scale", start_frame + duration, to_transform.scale.to_tuple(), easing)
        return self

    def highlight(self, start_frame: int, duration: int,
                  color: Tuple[float, float, float, float] = (1.0, 1.0, 0.0, 1.0),
                  easing: EasingFunction = EasingFunction.EASE_IN_OUT) -> "AnimationBuilder":
        self.timeline.set_keyframe("highlight_color", start_frame, color, easing)
        self.timeline.set_keyframe("highlight_intensity", start_frame, 0.0, easing)
        self.timeline.set_keyframe("highlight_intensity", start_frame + duration // 2, 1.0, easing)
        self.timeline.set_keyframe("highlight_intensity", start_frame + duration, 0.0, easing)
        return self

    def pulse(self, start_frame: int, duration: int,
              min_scale: float = 1.0, max_scale: float = 1.2,
              easing: EasingFunction = EasingFunction.EASE_IN_OUT) -> "AnimationBuilder":
        self.timeline.set_keyframe("scale", start_frame, min_scale, easing)
        self.timeline.set_keyframe("scale", start_frame + duration // 2, max_scale, easing)
        self.timeline.set_keyframe("scale", start_frame + duration, min_scale, easing)
        return self

    def bounce(self, start_frame: int, duration: int,
               height: float = 1.0,
               bounces: int = 2,
               easing: EasingFunction = EasingFunction.EASE_OUT_BOUNCE) -> "AnimationBuilder":
        for i in range(bounces + 1):
            frame = start_frame + int(i * duration / bounces)
            if i % 2 == 0:
                y = height * (1 - i / bounces)
            else:
                y = 0
            self.timeline.set_keyframe("position.y", frame, y, easing)
        return self

    def shake(self, start_frame: int, duration: int,
              magnitude: float = 0.2,
              frequency: int = 10) -> "AnimationBuilder":
        import random
        for i in range(frequency):
            frame = start_frame + int(i * duration / frequency)
            x = random.uniform(-magnitude, magnitude)
            self.timeline.set_keyframe("position.x", frame, x, EasingFunction.LINEAR)
        return self

    def spring(self, start_frame: int, duration: int,
               from_value: float = 0.0, to_value: float = 1.0,
               stiffness: float = 100.0, damping: float = 10.0) -> "AnimationBuilder":
        # Spring animation uses custom easing
        self.timeline.set_keyframe("spring_progress", start_frame, from_value, EasingFunction.SPRING)
        self.timeline.set_keyframe("spring_progress", start_frame + duration, to_value, EasingFunction.SPRING)
        self.timeline.set_keyframe("spring_stiffness", start_frame, stiffness)
        self.timeline.set_keyframe("spring_damping", start_frame, damping)
        return self

    def orbit(self, start_frame: int, duration: int,
              center: Vector3, radius: float,
              start_angle: float = 0.0, end_angle: float = 360.0,
              axis: str = "z",
              easing: EasingFunction = EasingFunction.LINEAR) -> "AnimationBuilder":
        self.timeline.set_keyframe("orbit_center", start_frame, center.to_tuple())
        self.timeline.set_keyframe("orbit_radius", start_frame, radius)
        self.timeline.set_keyframe("orbit_axis", start_frame, axis)
        self.timeline.set_keyframe("orbit_angle", start_frame, start_angle, easing)
        self.timeline.set_keyframe("orbit_angle", start_frame + duration, end_angle, easing)
        return self

    def spin(self, start_frame: int, duration: int,
             axis: str = "z",
             rotations: float = 1.0,
             easing: EasingFunction = EasingFunction.LINEAR) -> "AnimationBuilder":
        self.timeline.set_keyframe(f"rotation.{axis}", start_frame, 0.0, easing)
        self.timeline.set_keyframe(f"rotation.{axis}", start_frame + duration, rotations * 360.0, easing)
        return self

    def flip(self, start_frame: int, duration: int,
             axis: str = "x",
             easing: EasingFunction = EasingFunction.EASE_IN_OUT) -> "AnimationBuilder":
        self.timeline.set_keyframe(f"rotation.{axis}", start_frame, 0.0, easing)
        self.timeline.set_keyframe(f"rotation.{axis}", start_frame + duration, 180.0, easing)
        return self

    def wave(self, start_frame: int, duration: int,
             amplitude: float = 1.0,
             frequency: float = 2.0,
             axis: str = "y",
             easing: EasingFunction = EasingFunction.EASE_IN_OUT_SINE) -> "AnimationBuilder":
        self.timeline.set_keyframe("wave_amplitude", start_frame, amplitude)
        self.timeline.set_keyframe("wave_frequency", start_frame, frequency)
        self.timeline.set_keyframe("wave_axis", start_frame, axis)
        self.timeline.set_keyframe("wave_phase", start_frame, 0.0, easing)
        self.timeline.set_keyframe("wave_phase", start_frame + duration, frequency * 2 * math.pi, easing)
        return self

    def build(self) -> AnimationTimeline:
        return self.timeline

    def build_tracks(self) -> List[AnimationTrack]:
        """Convert the timeline properties to AnimationTrack objects."""
        tracks = []
        for prop_name, prop_anim in self.timeline.properties.items():
            if not prop_anim.keyframes:
                continue
            operation = (
                AnimationOperation.TRANSLATE if prop_name == "position" else
                AnimationOperation.ROTATE if prop_name.startswith("rotation") else
                AnimationOperation.TRANSFORM if prop_name == "scale" else
                AnimationOperation.FADE_IN if prop_name == "opacity" else
                AnimationOperation.REVEAL if prop_name == "visible" else
                AnimationOperation.TRANSFORM
            )
            atrack = AnimationTrack(
                track_id=generate_id("track_"),
                target_object_id=self.object_id,
                property_path=prop_name,
                operation=operation,
                start_frame=prop_anim.keyframes[0].frame,
                duration_frames=max(1, prop_anim.keyframes[-1].frame - prop_anim.keyframes[0].frame),
                easing=prop_anim.keyframes[0].easing,
                initial_value=prop_anim.keyframes[0].value,
                final_value=prop_anim.keyframes[-1].value,
            )
            tracks.append(atrack)
        return tracks


def get_easing_function(easing: EasingFunction) -> Callable[[float], float]:
    """Get easing function by enum."""
    from engine.animation.easing import get_easing as get_easing_fn
    try:
        return get_easing_fn(easing.value)
    except Exception:
        return lambda t: t  # linear fallback


def interpolate_values(a: Any, b: Any, t: float, prop_type: PropertyType) -> Any:
    """Interpolate between two values based on property type."""
    if prop_type == PropertyType.NUMBER:
        return a + (b - a) * t
    elif prop_type in (PropertyType.POINT, PropertyType.VECTOR, PropertyType.COLOR):
        return tuple(a[i] + (b[i] - a[i]) * t for i in range(len(a)))
    elif prop_type == PropertyType.QUATERNION:
        # SLERP for quaternions
        return slerp_quaternion(a, b, t)
    elif prop_type == PropertyType.TRANSFORM:
        # Interpolate transform components
        result = {}
        all_keys = set(a.keys()) | set(b.keys())
        for key in all_keys:
            if key in a and key in b:
                if key == "rotation":
                    result[key] = slerp_quaternion(a[key], b[key], t)
                elif key in ("position", "scale"):
                    result[key] = tuple(a[key][i] + (b[key][i] - a[key][i]) * t for i in range(3))
                else:
                    result[key] = a[key] + (b[key] - a[key]) * t if isinstance(a[key], (int, float)) else b[key]
            elif key in a:
                result[key] = a[key]
            else:
                result[key] = b[key]
        return result
    else:
        # Discrete
        return b if t >= 0.5 else a


def slerp_quaternion(q1: Any, q2: Any, t: float) -> Any:
    """Spherical linear interpolation between quaternions."""
    # Handle both Quaternion objects and tuples
    if hasattr(q1, 'w'):
        w1, x1, y1, z1 = q1.w, q1.x, q1.y, q1.z
    else:
        w1, x1, y1, z1 = q1

    if hasattr(q2, 'w'):
        w2, x2, y2, z2 = q2.w, q2.x, q2.y, q2.z
    else:
        w2, x2, y2, z2 = q2

    dot = w1 * w2 + x1 * x2 + y1 * y2 + z1 * z2

    if dot < 0:
        w2, x2, y2, z2 = -w2, -x2, -y2, -z2
        dot = -dot

    if dot > 0.9995:
        return (w1 + t * (w2 - w1), x1 + t * (x2 - x1), y1 + t * (y2 - y1), z1 + t * (z2 - z1))

    import math
    theta = math.acos(min(1.0, max(-1.0, dot)))
    sin_theta = math.sin(theta)

    if sin_theta < 0.001:
        return q1

    ratio_a = math.sin((1 - t) * theta) / sin_theta
    ratio_b = math.sin(t * theta) / sin_theta

    return (
        w1 * ratio_a + w2 * ratio_b,
        x1 * ratio_a + x2 * ratio_b,
        y1 * ratio_a + y2 * ratio_b,
        z1 * ratio_a + z2 * ratio_b
    )


import math


class AnimationLibrary:
    """Library of reusable animation presets."""

    @staticmethod
    def create_entrance_animation(object_id: str, start_frame: int = 0,
                                   style: str = "fade_scale") -> AnimationTimeline:
        """Create entrance animation for an object."""
        builder = AnimationBuilder(object_id)

        if style == "fade_scale":
            builder.fade_in(start_frame, 30).scale_in(start_frame, 30, 0.5, 1.0, EasingFunction.EASE_OUT_BACK)
        elif style == "slide_up":
            builder.fade_in(start_frame, 30).translate(start_frame, 30, Vector3(0, -2, 0), Vector3(0, 0, 0))
        elif style == "slide_down":
            builder.fade_in(start_frame, 30).translate(start_frame, 30, Vector3(0, 2, 0), Vector3(0, 0, 0))
        elif style == "slide_left":
            builder.fade_in(start_frame, 30).translate(start_frame, 30, Vector3(2, 0, 0), Vector3(0, 0, 0))
        elif style == "slide_right":
            builder.fade_in(start_frame, 30).translate(start_frame, 30, Vector3(-2, 0, 0), Vector3(0, 0, 0))
        elif style == "zoom":
            builder.fade_in(start_frame, 30).scale_in(start_frame, 30, 2.0, 1.0, EasingFunction.EASE_OUT)
        elif style == "draw":
            builder.draw(start_frame, 60)

        return builder.build()

    @staticmethod
    def create_exit_animation(object_id: str, start_frame: int,
                               style: str = "fade_scale") -> AnimationTimeline:
        """Create exit animation for an object."""
        builder = AnimationBuilder(object_id)

        if style == "fade_scale":
            builder.fade_out(start_frame, 30).scale_out(start_frame, 30, 1.0, 0.5, EasingFunction.EASE_IN_BACK)
        elif style == "slide_up":
            builder.fade_out(start_frame, 30).translate(start_frame, 30, Vector3(0, 0, 0), Vector3(0, 2, 0))
        elif style == "slide_down":
            builder.fade_out(start_frame, 30).translate(start_frame, 30, Vector3(0, 0, 0), Vector3(0, -2, 0))
        elif style == "slide_left":
            builder.fade_out(start_frame, 30).translate(start_frame, 30, Vector3(0, 0, 0), Vector3(-2, 0, 0))
        elif style == "slide_right":
            builder.fade_out(start_frame, 30).translate(start_frame, 30, Vector3(0, 0, 0), Vector3(2, 0, 0))
        elif style == "zoom":
            builder.fade_out(start_frame, 30).scale_out(start_frame, 30, 1.0, 2.0, EasingFunction.EASE_IN)

        return builder.build()

    @staticmethod
    def create_emphasis_animation(object_id: str, start_frame: int,
                                   style: str = "pulse") -> AnimationTimeline:
        """Create emphasis animation for an object."""
        builder = AnimationBuilder(object_id)

        if style == "pulse":
            builder.pulse(start_frame, 60, 1.0, 1.2)
        elif style == "bounce":
            builder.bounce(start_frame, 60, 0.5, 3)
        elif style == "shake":
            builder.shake(start_frame, 40, 0.15, 8)
        elif style == "spin":
            builder.spin(start_frame, 60, "z", 1.0)
        elif style == "highlight":
            builder.highlight(start_frame, 60, (1.0, 1.0, 0.0, 1.0))
        elif style == "glow":
            builder.highlight(start_frame, 60, (0.0, 1.0, 1.0, 1.0))

        return builder.build()

    @staticmethod
    def create_graph_animation(object_id: str, start_frame: int,
                                style: str = "reveal_nodes") -> AnimationTimeline:
        """Create graph-specific animation."""
        builder = AnimationBuilder(object_id)

        if style == "reveal_nodes":
            builder.fade_in(start_frame, 30).scale_in(start_frame, 30, 0.0, 1.0, EasingFunction.EASE_OUT_BACK)
        elif style == "reveal_edges":
            builder.draw(start_frame, 60)
        elif style == "highlight_node":
            builder.highlight(start_frame, 40, (1.0, 0.5, 0.0, 1.0))
        elif style == "trace_path":
            builder.draw(start_frame, 90)

        return builder.build()

    @staticmethod
    def create_math_animation(object_id: str, start_frame: int,
                               style: str = "draw_equation") -> AnimationTimeline:
        """Create mathematical animation."""
        builder = AnimationBuilder(object_id)

        if style == "draw_equation":
            builder.draw(start_frame, 60)
        elif style == "transform":
            builder.morph(start_frame, 60, "target_shape")
        elif style == "reveal_terms":
            builder.fade_in(start_frame, 30)

        return builder.build()


# Operation to builder method mapping
OPERATION_BUILDERS = {
    AnimationOperation.FADE_IN: "fade_in",
    AnimationOperation.FADE_OUT: "fade_out",
    AnimationOperation.SCALE_IN: "scale_in",
    AnimationOperation.SCALE_OUT: "scale_out",
    AnimationOperation.ROTATE: "rotate",
    AnimationOperation.TRANSLATE: "translate",
    AnimationOperation.MOVE_ALONG_PATH: "move_along_path",
    AnimationOperation.FOLLOW_OBJECT: "follow_object",
    AnimationOperation.REVEAL: "reveal",
    AnimationOperation.HIDE: "hide",
    AnimationOperation.DRAW: "draw",
    AnimationOperation.EXTRUDE: "extrude",
    AnimationOperation.ASSEMBLE: "assemble",
    AnimationOperation.EXPLODE: "explode",
    AnimationOperation.MORPH: "morph",
    AnimationOperation.TRANSFORM: "transform",
    AnimationOperation.HIGHLIGHT: "highlight",
    AnimationOperation.PULSE: "pulse",
    AnimationOperation.BOUNCE: "bounce",
    AnimationOperation.SHAKE: "shake",
    AnimationOperation.SPRING: "spring",
    AnimationOperation.ORBIT: "orbit",
    AnimationOperation.SPIN: "spin",
    AnimationOperation.FLIP: "flip",
    AnimationOperation.WAVE: "wave",
}


def create_animation_from_operation(operation: AnimationOperation,
                                     object_id: str,
                                     start_frame: int,
                                     duration: int,
                                     parameters: Dict[str, Any],
                                     easing: EasingFunction = EasingFunction.EASE_IN_OUT) -> AnimationTimeline:
    """Create animation timeline from operation specification."""
    builder = AnimationBuilder(object_id)
    method_name = OPERATION_BUILDERS.get(operation)

    if method_name and hasattr(builder, method_name):
        method = getattr(builder, method_name)
        # Extract relevant parameters
        kwargs = {"start_frame": start_frame, "duration": duration, "easing": easing}
        kwargs.update(parameters)
        method(**kwargs)

    return builder.build()


__all__ = [
    "AnimationCategory",
    "InterpolationType",
    "Keyframe",
    "PropertyAnimation",
    "AnimationTimeline",
    "AnimationBuilder",
    "AnimationLibrary",
    "OPERATION_BUILDERS",
    "create_animation_from_operation",
    "get_easing_function",
    "interpolate_values",
    "slerp_quaternion",
]