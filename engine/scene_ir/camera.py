"""
VideoForge Scene IR - Camera Module

Camera types, settings, and animation definitions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
from enum import Enum
import math

from .models import (
    CameraType,
    CameraSettings,
    Vector3,
    Quaternion,
    Transform,
    AnimationOperation,
    EasingFunction,
    AnimationTrack,
    generate_id,
    StrictModel,
)


class CameraPreset(str, Enum):
    """Predefined camera presets."""
    ORTHOGRAPHIC_FRONT = "orthographic_front"
    ORTHOGRAPHIC_SIDE = "orthographic_side"
    ORTHOGRAPHIC_TOP = "orthographic_top"
    ISOMETRIC = "isometric"
    DIMETRIC = "dimetric"
    TRIMETRIC = "trimetric"
    PERSPECTIVE_FRONT = "perspective_front"
    PERSPECTIVE_SIDE = "perspective_side"
    PERSPECTIVE_THREE_QUARTER = "perspective_three_quarter"
    CLOSE_UP = "close_up"
    WIDE_SHOT = "wide_shot"
    MACRO = "macro"
    LOW_ANGLE = "low_angle"
    HIGH_ANGLE = "high_angle"
    DUTCH_ANGLE = "dutch_angle"


class CameraPathType(str, Enum):
    """Camera path types for animation."""
    ORBIT = "orbit"
    DOLLY = "dolly"
    TRUCK = "truck"
    PAN = "pan"
    TILT = "tilt"
    FOLLOW_PATH = "follow_path"
    TRACK_OBJECT = "track_object"
    CRANE = "crane"
    ZOOM = "zoom"
    FOCUS_PULL = "focus_pull"
    HANDHELD = "handheld"
    STEADICAM = "steadicam"


@dataclass
class CameraKeyframe:
    """Camera keyframe for animation."""
    frame: int
    position: Vector3
    rotation: Quaternion
    focal_length: float = 50.0
    focus_distance: float = 5.0
    aperture_fstop: float = 2.8
    orthographic_scale: float = 5.0
    easing: EasingFunction = EasingFunction.EASE_IN_OUT


@dataclass
class CameraPath:
    """Camera path definition."""
    path_type: CameraPathType
    keyframes: List[CameraKeyframe] = field(default_factory=list)
    target_object_id: Optional[str] = None
    path_points: List[Vector3] = field(default_factory=list)
    parameters: Dict[str, Any] = field(default_factory=dict)

    def add_keyframe(self, keyframe: CameraKeyframe) -> None:
        """Add keyframe, maintaining sorted order."""
        self.keyframes.append(keyframe)
        self.keyframes.sort(key=lambda k: k.frame)

    def evaluate(self, frame: float) -> Tuple[Vector3, Quaternion, Dict[str, float]]:
        """Evaluate camera state at frame."""
        if not self.keyframes:
            return Vector3(), Quaternion(), {}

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
            kf = self.keyframes[0]
            return kf.position, kf.rotation, {
                "focal_length": kf.focal_length,
                "focus_distance": kf.focus_distance,
                "aperture_fstop": kf.aperture_fstop,
                "orthographic_scale": kf.orthographic_scale,
            }

        if next_kf is None:
            kf = self.keyframes[-1]
            return kf.position, kf.rotation, {
                "focal_length": kf.focal_length,
                "focus_distance": kf.focus_distance,
                "aperture_fstop": kf.aperture_fstop,
                "orthographic_scale": kf.orthographic_scale,
            }

        if prev.frame == next_kf.frame:
            kf = next_kf
            return kf.position, kf.rotation, {
                "focal_length": kf.focal_length,
                "focus_distance": kf.focus_distance,
                "aperture_fstop": kf.aperture_fstop,
                "orthographic_scale": kf.orthographic_scale,
            }

        # Interpolate
        t = (frame - prev.frame) / (next_kf.frame - prev.frame)
        easing_fn = get_easing(prev.easing)
        eased_t = easing_fn(t)

        position = lerp_vector(prev.position, next_kf.position, eased_t)
        rotation = slerp_quaternion(prev.rotation, next_kf.rotation, eased_t)

        focal_length = lerp(prev.focal_length, next_kf.focal_length, eased_t)
        focus_distance = lerp(prev.focus_distance, next_kf.focus_distance, eased_t)
        aperture_fstop = lerp(prev.aperture_fstop, next_kf.aperture_fstop, eased_t)
        orthographic_scale = lerp(prev.orthographic_scale, next_kf.orthographic_scale, eased_t)

        return position, rotation, {
            "focal_length": focal_length,
            "focus_distance": focus_distance,
            "aperture_fstop": aperture_fstop,
            "orthographic_scale": orthographic_scale,
        }


class CameraFactory:
    """Factory for creating cameras and camera animations."""

    @staticmethod
    def create_camera(preset: CameraPreset, **overrides) -> CameraSettings:
        """Create camera from preset."""
        settings = CameraSettings()

        if preset == CameraPreset.ORTHOGRAPHIC_FRONT:
            settings.type = CameraType.ORTHOGRAPHIC
            settings.position = Vector3(0, -10, 0)
            settings.rotation = Quaternion.from_euler(Vector3(0, 0, 0))
            settings.orthographic_scale = 5.0
        elif preset == CameraPreset.ORTHOGRAPHIC_SIDE:
            settings.type = CameraType.ORTHOGRAPHIC
            settings.position = Vector3(10, 0, 0)
            settings.rotation = Quaternion.from_euler(Vector3(0, 0, 90))
            settings.orthographic_scale = 5.0
        elif preset == CameraPreset.ORTHOGRAPHIC_TOP:
            settings.type = CameraType.ORTHOGRAPHIC
            settings.position = Vector3(0, 0, 10)
            settings.rotation = Quaternion.from_euler(Vector3(-90, 0, 0))
            settings.orthographic_scale = 5.0
        elif preset == CameraPreset.ISOMETRIC:
            settings.type = CameraType.ORTHOGRAPHIC
            settings.position = Vector3(-10, -10, 10)
            settings.rotation = Quaternion.from_euler(Vector3(45, 0, 45))
            settings.orthographic_scale = 7.0
        elif preset == CameraPreset.DIMETRIC:
            settings.type = CameraType.ORTHOGRAPHIC
            settings.position = Vector3(-12, -6, 8)
            settings.rotation = Quaternion.from_euler(Vector3(30, 0, 45))
            settings.orthographic_scale = 7.0
        elif preset == CameraPreset.TRIMETRIC:
            settings.type = CameraType.ORTHOGRAPHIC
            settings.position = Vector3(-10, -8, 10)
            settings.rotation = Quaternion.from_euler(Vector3(40, 0, 50))
            settings.orthographic_scale = 7.0
        elif preset == CameraPreset.PERSPECTIVE_FRONT:
            settings.type = CameraType.PERSPECTIVE
            settings.position = Vector3(0, -8, 2)
            settings.rotation = Quaternion.from_euler(Vector3(0, 0, 0))
            settings.focal_length = 50.0
        elif preset == CameraPreset.PERSPECTIVE_SIDE:
            settings.type = CameraType.PERSPECTIVE
            settings.position = Vector3(8, 0, 2)
            settings.rotation = Quaternion.from_euler(Vector3(0, 0, 90))
            settings.focal_length = 50.0
        elif preset == CameraPreset.PERSPECTIVE_THREE_QUARTER:
            settings.type = CameraType.PERSPECTIVE
            settings.position = Vector3(-6, -6, 4)
            settings.rotation = Quaternion.from_euler(Vector3(30, 0, 45))
            settings.focal_length = 50.0
        elif preset == CameraPreset.CLOSE_UP:
            settings.type = CameraType.PERSPECTIVE
            settings.position = Vector3(0, -2, 0.5)
            settings.rotation = Quaternion.from_euler(Vector3(0, 0, 0))
            settings.focal_length = 85.0
            settings.clip_start = 0.01
        elif preset == CameraPreset.WIDE_SHOT:
            settings.type = CameraType.PERSPECTIVE
            settings.position = Vector3(0, -15, 5)
            settings.rotation = Quaternion.from_euler(Vector3(15, 0, 0))
            settings.focal_length = 24.0
        elif preset == CameraPreset.MACRO:
            settings.type = CameraType.PERSPECTIVE
            settings.position = Vector3(0, -0.5, 0.1)
            settings.rotation = Quaternion.from_euler(Vector3(0, 0, 0))
            settings.focal_length = 100.0
            settings.clip_start = 0.001
        elif preset == CameraPreset.LOW_ANGLE:
            settings.type = CameraType.PERSPECTIVE
            settings.position = Vector3(0, -5, -2)
            settings.rotation = Quaternion.from_euler(Vector3(-30, 0, 0))
            settings.focal_length = 35.0
        elif preset == CameraPreset.HIGH_ANGLE:
            settings.type = CameraType.PERSPECTIVE
            settings.position = Vector3(0, -5, 6)
            settings.rotation = Quaternion.from_euler(Vector3(60, 0, 0))
            settings.focal_length = 35.0
        elif preset == CameraPreset.DUTCH_ANGLE:
            settings.type = CameraType.PERSPECTIVE
            settings.position = Vector3(0, -6, 2)
            settings.rotation = Quaternion.from_euler(Vector3(0, 0, 15))
            settings.focal_length = 50.0

        # Apply overrides
        for key, value in overrides.items():
            if hasattr(settings, key):
                setattr(settings, key, value)

        return settings

    @staticmethod
    def create_orbit_path(center: Vector3, radius: float, height: float,
                          start_angle: float = 0, end_angle: float = 360,
                          duration_frames: int = 120,
                          target: Optional[Vector3] = None) -> CameraPath:
        """Create orbital camera path."""
        path = CameraPath(path_type=CameraPathType.ORBIT)
        path.parameters = {
            "center": center.to_tuple(),
            "radius": radius,
            "height": height,
        }

        if target:
            path.target_object_id = ""
            path.parameters["target"] = target.to_tuple()

        for i in range(4):  # 4 keyframes for smooth orbit
            frame = i * duration_frames // 3
            angle = math.radians(start_angle + (end_angle - start_angle) * i / 3)
            x = center.x + radius * math.cos(angle)
            y = center.y + radius * math.sin(angle)
            z = center.z + height

            # Calculate rotation to look at center
            dir_vec = Vector3(center.x - x, center.y - y, center.z - z)
            rotation = CameraFactory._look_at_rotation(dir_vec)

            path.add_keyframe(CameraKeyframe(
                frame=frame,
                position=Vector3(x, y, z),
                rotation=rotation,
            ))

        return path

    @staticmethod
    def create_dolly_path(start_pos: Vector3, end_pos: Vector3,
                          duration_frames: int = 60,
                          target: Optional[Vector3] = None) -> CameraPath:
        """Create dolly camera path (move forward/backward)."""
        path = CameraPath(path_type=CameraPathType.DOLLY)

        if target:
            path.target_object_id = ""
            path.parameters["target"] = target.to_tuple()

        # Start
        start_rot = CameraFactory._look_at_rotation(
            Vector3(target.x - start_pos.x, target.y - start_pos.y, target.z - start_pos.z)
        ) if target else Quaternion()
        path.add_keyframe(CameraKeyframe(
            frame=0,
            position=start_pos,
            rotation=start_rot,
        ))

        # End
        end_rot = CameraFactory._look_at_rotation(
            Vector3(target.x - end_pos.x, target.y - end_pos.y, target.z - end_pos.z)
        ) if target else Quaternion()
        path.add_keyframe(CameraKeyframe(
            frame=duration_frames,
            position=end_pos,
            rotation=end_rot,
        ))

        return path

    @staticmethod
    def create_follow_path(path_points: List[Vector3],
                           duration_frames: int = 120,
                           target: Optional[Vector3] = None,
                           look_at_target: bool = True) -> CameraPath:
        """Create camera path following a spline."""
        path = CameraPath(path_type=CameraPathType.FOLLOW_PATH)
        path.path_points = path_points

        if target:
            path.target_object_id = ""
            path.parameters["target"] = target.to_tuple()

        num_keyframes = min(len(path_points), 10)
        for i in range(num_keyframes):
            frame = i * duration_frames // (num_keyframes - 1) if num_keyframes > 1 else 0
            pos = path_points[min(i * len(path_points) // (num_keyframes - 1), len(path_points) - 1)]

            if look_at_target and target:
                dir_vec = Vector3(target.x - pos.x, target.y - pos.y, target.z - pos.z)
                rotation = CameraFactory._look_at_rotation(dir_vec)
            elif i < len(path_points) - 1:
                next_pos = path_points[min((i + 1) * len(path_points) // (num_keyframes - 1), len(path_points) - 1)]
                dir_vec = Vector3(next_pos.x - pos.x, next_pos.y - pos.y, next_pos.z - pos.z)
                rotation = CameraFactory._look_at_rotation(dir_vec)
            else:
                rotation = Quaternion()

            path.add_keyframe(CameraKeyframe(
                frame=frame,
                position=pos,
                rotation=rotation,
            ))

        return path

    @staticmethod
    def create_track_object_path(target_object_id: str,
                                 orbit_radius: float = 5.0,
                                 orbit_height: float = 2.0,
                                 duration_frames: int = 120) -> CameraPath:
        """Create path that tracks an object."""
        path = CameraPath(path_type=CameraPathType.TRACK_OBJECT)
        path.target_object_id = target_object_id
        path.parameters = {
            "orbit_radius": orbit_radius,
            "orbit_height": orbit_height,
        }

        for i in range(4):
            frame = i * duration_frames // 3
            angle = 2 * math.pi * i / 3
            x = orbit_radius * math.cos(angle)
            y = orbit_radius * math.sin(angle)
            z = orbit_height

            dir_vec = Vector3(-x, -y, -z)
            rotation = CameraFactory._look_at_rotation(dir_vec)

            path.add_keyframe(CameraKeyframe(
                frame=frame,
                position=Vector3(x, y, z),
                rotation=rotation,
            ))

        return path

    @staticmethod
    def create_zoom_path(focal_start: float, focal_end: float,
                         duration_frames: int = 30) -> CameraPath:
        """Create zoom (focal length change) path."""
        path = CameraPath(path_type=CameraPathType.ZOOM)

        path.add_keyframe(CameraKeyframe(
            frame=0,
            position=Vector3(),
            rotation=Quaternion(),
            focal_length=focal_start,
        ))
        path.add_keyframe(CameraKeyframe(
            frame=duration_frames,
            position=Vector3(),
            rotation=Quaternion(),
            focal_length=focal_end,
        ))

        return path

    @staticmethod
    def create_focus_pull(start_distance: float, end_distance: float,
                          duration_frames: int = 30) -> CameraPath:
        """Create focus pull (rack focus) path."""
        path = CameraPath(path_type=CameraPathType.FOCUS_PULL)

        path.add_keyframe(CameraKeyframe(
            frame=0,
            position=Vector3(),
            rotation=Quaternion(),
            focus_distance=start_distance,
        ))
        path.add_keyframe(CameraKeyframe(
            frame=duration_frames,
            position=Vector3(),
            rotation=Quaternion(),
            focus_distance=end_distance,
        ))

        return path

    @staticmethod
    def _look_at_rotation(direction: Vector3) -> Quaternion:
        """Calculate quaternion to look in direction."""
        dir_norm = direction.normalized()
        if dir_norm.length() == 0:
            return Quaternion()

        # Calculate rotation from -Z axis (Blender default) to direction
        forward = Vector3(0, 0, -1)
        right = forward.cross(dir_norm)
        if right.length() < 0.001:
            # Direction is parallel to forward
            if dir_norm.z < 0:
                return Quaternion.from_euler(Vector3(0, 0, 0))
            else:
                return Quaternion.from_euler(Vector3(180, 0, 0))

        right = right.normalized()
        up = dir_norm.cross(right)

        # Build rotation matrix
        m = [
            [right.x, up.x, -dir_norm.x],
            [right.y, up.y, -dir_norm.y],
            [right.z, up.z, -dir_norm.z],
        ]

        # Convert to quaternion
        trace = m[0][0] + m[1][1] + m[2][2]
        if trace > 0:
            s = math.sqrt(trace + 1.0) * 2
            w = 0.25 * s
            x = (m[2][1] - m[1][2]) / s
            y = (m[0][2] - m[2][0]) / s
            z = (m[1][0] - m[0][1]) / s
        elif m[0][0] > m[1][1] and m[0][0] > m[2][2]:
            s = math.sqrt(1.0 + m[0][0] - m[1][1] - m[2][2]) * 2
            w = (m[2][1] - m[1][2]) / s
            x = 0.25 * s
            y = (m[0][1] + m[1][0]) / s
            z = (m[0][2] + m[2][0]) / s
        elif m[1][1] > m[2][2]:
            s = math.sqrt(1.0 + m[1][1] - m[0][0] - m[2][2]) * 2
            w = (m[0][2] - m[2][0]) / s
            x = (m[0][1] + m[1][0]) / s
            y = 0.25 * s
            z = (m[1][2] + m[2][1]) / s
        else:
            s = math.sqrt(1.0 + m[2][2] - m[0][0] - m[1][1]) * 2
            w = (m[1][0] - m[0][1]) / s
            x = (m[0][2] + m[2][0]) / s
            y = (m[1][2] + m[2][1]) / s
            z = 0.25 * s

        return Quaternion(w, x, y, z)


def lerp(a: float, b: float, t: float) -> float:
    """Linear interpolation."""
    return a + (b - a) * t


def lerp_vector(a: Vector3, b: Vector3, t: float) -> Vector3:
    """Linear interpolation between vectors."""
    return Vector3(
        lerp(a.x, b.x, t),
        lerp(a.y, b.y, t),
        lerp(a.z, b.z, t)
    )


def slerp_quaternion(q1: Quaternion, q2: Quaternion, t: float) -> Quaternion:
    """Spherical linear interpolation between quaternions."""
    # Compute dot product
    dot = q1.w * q2.w + q1.x * q2.x + q1.y * q2.y + q1.z * q2.z

    # If dot is negative, negate one quaternion to take shorter path
    if dot < 0:
        q2 = Quaternion(-q2.w, -q2.x, -q2.y, -q2.z)
        dot = -dot

    # If quaternions are very close, use linear interpolation
    if dot > 0.9995:
        result = Quaternion(
            q1.w + t * (q2.w - q1.w),
            q1.x + t * (q2.x - q1.x),
            q1.y + t * (q2.y - q1.y),
            q1.z + t * (q2.z - q1.z)
        )
        return normalize_quaternion(result)

    # SLERP
    theta = math.acos(min(1.0, max(-1.0, dot)))
    sin_theta = math.sin(theta)

    if sin_theta < 0.001:
        return q1

    ratio_a = math.sin((1 - t) * theta) / sin_theta
    ratio_b = math.sin(t * theta) / sin_theta

    return Quaternion(
        q1.w * ratio_a + q2.w * ratio_b,
        q1.x * ratio_a + q2.x * ratio_b,
        q1.y * ratio_a + q2.y * ratio_b,
        q1.z * ratio_a + q2.z * ratio_b
    )


def normalize_quaternion(q: Quaternion) -> Quaternion:
    """Normalize quaternion."""
    length = math.sqrt(q.w * q.w + q.x * q.x + q.y * q.y + q.z * q.z)
    if length == 0:
        return Quaternion()
    return Quaternion(q.w / length, q.x / length, q.y / length, q.z / length)


def get_easing(easing: EasingFunction) -> callable:
    """Get easing function by name."""
    from .models import EasingFunction as EF
    from engine.animation.easing import get_easing as get_easing_fn
    try:
        return get_easing_fn(easing.value)
    except Exception:
        return lambda t: t  # linear fallback


class CameraAnimationBuilder:
    """Builder for camera animations."""

    def __init__(self, camera_id: str = ""):
        self.camera_id = camera_id or generate_id("camera_")
        self.paths: List[CameraPath] = []

    def add_orbit(self, center: Vector3, radius: float, height: float,
                  start_angle: float = 0, end_angle: float = 360,
                  duration_frames: int = 120,
                  target: Optional[Vector3] = None) -> "CameraAnimationBuilder":
        path = CameraFactory.create_orbit_path(center, radius, height,
                                               start_angle, end_angle,
                                               duration_frames, target)
        self.paths.append(path)
        return self

    def add_dolly(self, start_pos: Vector3, end_pos: Vector3,
                  duration_frames: int = 60,
                  target: Optional[Vector3] = None) -> "CameraAnimationBuilder":
        path = CameraFactory.create_dolly_path(start_pos, end_pos, duration_frames, target)
        self.paths.append(path)
        return self

    def add_follow_path(self, path_points: List[Vector3],
                        duration_frames: int = 120,
                        target: Optional[Vector3] = None) -> "CameraAnimationBuilder":
        path = CameraFactory.create_follow_path(path_points, duration_frames, target)
        self.paths.append(path)
        return self

    def add_track_object(self, target_object_id: str,
                         orbit_radius: float = 5.0,
                         orbit_height: float = 2.0,
                         duration_frames: int = 120) -> "CameraAnimationBuilder":
        path = CameraFactory.create_track_object_path(target_object_id, orbit_radius, orbit_height, duration_frames)
        self.paths.append(path)
        return self

    def add_zoom(self, focal_start: float, focal_end: float,
                 duration_frames: int = 30) -> "CameraAnimationBuilder":
        path = CameraFactory.create_zoom_path(focal_start, focal_end, duration_frames)
        self.paths.append(path)
        return self

    def add_focus_pull(self, start_distance: float, end_distance: float,
                       duration_frames: int = 30) -> "CameraAnimationBuilder":
        path = CameraFactory.create_focus_pull(start_distance, end_distance, duration_frames)
        self.paths.append(path)
        return self

    def build_tracks(self) -> List[AnimationTrack]:
        """Build animation tracks from paths."""
        tracks = []
        for path in self.paths:
            track = AnimationTrack(
                track_id=generate_id("cam_track_"),
                target_object_id=self.camera_id,
                property_path="transform",
                operation=AnimationOperation.CAMERA_ORBIT,  # Generic camera animation
                start_frame=path.keyframes[0].frame if path.keyframes else 0,
                duration_frames=path.keyframes[-1].frame - path.keyframes[0].frame if len(path.keyframes) > 1 else 60,
                easing=EasingFunction.EASE_IN_OUT,
                parameters={
                    "path_type": path.path_type.value,
                    "keyframes": [
                        {
                            "frame": kf.frame,
                            "position": kf.position.to_tuple(),
                            "rotation": (kf.rotation.w, kf.rotation.x, kf.rotation.y, kf.rotation.z),
                            "focal_length": kf.focal_length,
                            "focus_distance": kf.focus_distance,
                            "aperture_fstop": kf.aperture_fstop,
                            "orthographic_scale": kf.orthographic_scale,
                        }
                        for kf in path.keyframes
                    ],
                    "target_object_id": path.target_object_id,
                    "path_points": [p.to_tuple() for p in path.path_points],
                    "parameters": path.parameters,
                }
            )
            tracks.append(track)
        return tracks


__all__ = [
    "CameraPreset",
    "CameraPathType",
    "CameraKeyframe",
    "CameraPath",
    "CameraFactory",
    "CameraAnimationBuilder",
    "lerp",
    "lerp_vector",
    "slerp_quaternion",
    "normalize_quaternion",
]