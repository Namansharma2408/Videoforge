"""
VideoForge Camera System

Virtual camera for 2D animations with pan, zoom, rotation, and focus.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional, Tuple, Dict, Any, Callable
import math
import uuid

from .keyframes import KeyframeTimeline, PropertyType
from .easing import get_easing
from .interpolation import Interpolator


@dataclass
class CameraState:
    """Complete camera state."""
    # Position (world coordinates)
    x: float = 0.0
    y: float = 0.0

    # Zoom level (1.0 = 100%)
    zoom: float = 1.0

    # Rotation in degrees
    rotation: float = 0.0

    # Viewport size (pixels)
    viewport_width: int = 1920
    viewport_height: int = 1080

    # Focus point (for zoom rotation center)
    focus_x: float = 0.0
    focus_y: float = 0.0

    def __post_init__(self):
        # Clamp zoom
        self.zoom = max(0.01, self.zoom)

    def get_view_matrix(self) -> Tuple[float, float, float, float, float, float]:
        """Get 2D view matrix (a, b, c, d, tx, ty) for transformation."""
        # Transform: translate(-focus) -> rotate -> scale -> translate(focus) -> translate(-position) -> translate(viewport_center)
        cos_r = math.cos(math.radians(self.rotation))
        sin_r = math.sin(math.radians(self.rotation))

        # Scale * Rotation
        a = self.zoom * cos_r
        b = self.zoom * sin_r
        c = -self.zoom * sin_r
        d = self.zoom * cos_r

        # Translation
        # First translate to focus, rotate/scale, translate back
        # Then translate by -position
        # Then translate to viewport center
        fx = self.focus_x
        fy = self.focus_y

        tx = -a * fx - c * fy + fx - a * self.x - c * self.y + self.viewport_width / 2
        ty = -b * fx - d * fy + fy - b * self.x - d * self.y + self.viewport_height / 2

        return (a, b, c, d, tx, ty)

    def world_to_screen(self, x: float, y: float) -> Tuple[float, float]:
        """Convert world coordinates to screen coordinates."""
        a, b, c, d, tx, ty = self.get_view_matrix()
        return (a * x + c * y + tx, b * x + d * y + ty)

    def screen_to_world(self, x: float, y: float) -> Tuple[float, float]:
        """Convert screen coordinates to world coordinates."""
        a, b, c, d, tx, ty = self.get_view_matrix()

        # Inverse matrix
        det = a * d - b * c
        if abs(det) < 1e-10:
            return (0, 0)

        inv_a = d / det
        inv_b = -b / det
        inv_c = -c / det
        inv_d = a / det
        inv_tx = (c * ty - d * tx) / det
        inv_ty = (b * tx - a * ty) / det

        return (inv_a * x + inv_c * y + inv_tx, inv_b * x + inv_d * y + inv_ty)

    def get_visible_bounds(self) -> Tuple[float, float, float, float]:
        """Get visible world bounds (left, top, right, bottom)."""
        corners = [
            self.screen_to_world(0, 0),
            self.screen_to_world(self.viewport_width, 0),
            self.screen_to_world(self.viewport_width, self.viewport_height),
            self.screen_to_world(0, self.viewport_height),
        ]
        xs = [c[0] for c in corners]
        ys = [c[1] for c in corners]
        return (min(xs), min(ys), max(xs), max(ys))

    def copy(self) -> 'CameraState':
        return CameraState(
            x=self.x, y=self.y, zoom=self.zoom, rotation=self.rotation,
            viewport_width=self.viewport_width, viewport_height=self.viewport_height,
            focus_x=self.focus_x, focus_y=self.focus_y,
        )


class Camera:
    """Animatable camera with keyframe support."""

    def __init__(self, viewport_width: int = 1920, viewport_height: int = 1080,
                 fps: int = 60):
        self.viewport_width = viewport_width
        self.viewport_height = viewport_height
        self.fps = fps

        # Current state
        self.state = CameraState(
            viewport_width=viewport_width,
            viewport_height=viewport_height,
        )

        # Target state (for interpolation)
        self.target_state: Optional[CameraState] = None
        self.transition_frames: int = 0
        self.transition_elapsed: int = 0
        self.transition_easing: str = "ease_in_out"

        # Keyframe timeline
        self.timeline = KeyframeTimeline(fps=fps, name="camera")

        # Initialize default keyframes
        self.timeline.set_keyframe("x", 0, 0.0)
        self.timeline.set_keyframe("y", 0, 0.0)
        self.timeline.set_keyframe("zoom", 0, 1.0)
        self.timeline.set_keyframe("rotation", 0, 0.0)
        self.timeline.set_keyframe("focus_x", 0, 0.0)
        self.timeline.set_keyframe("focus_y", 0, 0.0)

        # Shake effect
        self.shake_intensity: float = 0.0
        self.shake_duration: int = 0
        self.shake_elapsed: int = 0
        self.shake_offset_x: float = 0.0
        self.shake_offset_y: float = 0.0

    def update(self, frame: int) -> None:
        """Update camera state for frame."""
        # Get values from timeline
        self.state.x = self.timeline.get_value("x", frame) or 0.0
        self.state.y = self.timeline.get_value("y", frame) or 0.0
        self.state.zoom = self.timeline.get_value("zoom", frame) or 1.0
        self.state.rotation = self.timeline.get_value("rotation", frame) or 0.0
        self.state.focus_x = self.timeline.get_value("focus_x", frame) or 0.0
        self.state.focus_y = self.timeline.get_value("focus_y", frame) or 0.0

        # Apply transition if active
        if self.target_state and self.transition_frames > 0:
            t = self.transition_elapsed / self.transition_frames
            easing_fn = get_easing(self.transition_easing)
            eased_t = easing_fn(min(1.0, t))

            self.state.x = Interpolator.number(self.state.x, self.target_state.x, eased_t)
            self.state.y = Interpolator.number(self.state.y, self.target_state.y, eased_t)
            self.state.zoom = Interpolator.number(self.state.zoom, self.target_state.zoom, eased_t)
            self.state.rotation = Interpolator.angle(self.state.rotation, self.target_state.rotation, eased_t)
            self.state.focus_x = Interpolator.number(self.state.focus_x, self.target_state.focus_x, eased_t)
            self.state.focus_y = Interpolator.number(self.state.focus_y, self.target_state.focus_y, eased_t)

            self.transition_elapsed += 1
            if self.transition_elapsed >= self.transition_frames:
                self.target_state = None
                self.transition_frames = 0
                self.transition_elapsed = 0

        # Apply shake
        if self.shake_elapsed < self.shake_duration:
            progress = self.shake_elapsed / self.shake_duration
            # Decay shake
            intensity = self.shake_intensity * (1 - progress)
            import random
            self.shake_offset_x = random.uniform(-intensity, intensity)
            self.shake_offset_y = random.uniform(-intensity, intensity)
            self.shake_elapsed += 1
        else:
            self.shake_offset_x = 0.0
            self.shake_offset_y = 0.0

    def get_state(self) -> CameraState:
        """Get current state with shake applied."""
        s = self.state.copy()
        s.x += self.shake_offset_x
        s.y += self.shake_offset_y
        return s

    # ============================================================
    # KEYFRAME METHODS
    # ============================================================

    def set_position(self, frame: int, x: float, y: float, easing: str = "ease_in_out") -> None:
        self.timeline.set_keyframe("x", frame, x, easing)
        self.timeline.set_keyframe("y", frame, y, easing)

    def set_zoom(self, frame: int, zoom: float, easing: str = "ease_in_out") -> None:
        self.timeline.set_keyframe("zoom", frame, max(0.01, zoom), easing)

    def set_rotation(self, frame: int, rotation: float, easing: str = "ease_in_out") -> None:
        self.timeline.set_keyframe("rotation", frame, rotation, easing)

    def set_focus(self, frame: int, x: float, y: float, easing: str = "ease_in_out") -> None:
        self.timeline.set_keyframe("focus_x", frame, x, easing)
        self.timeline.set_keyframe("focus_y", frame, y, easing)

    def look_at(self, frame: int, x: float, y: float, easing: str = "ease_in_out") -> None:
        """Pan camera to look at world position."""
        self.set_position(frame, x, y, easing)

    def zoom_to(self, frame: int, zoom: float, focus_x: float = None, focus_y: float = None,
                easing: str = "ease_in_out") -> None:
        """Zoom to level at focus point."""
        if focus_x is not None and focus_y is not None:
            self.set_focus(frame, focus_x, focus_y, easing)
        self.set_zoom(frame, zoom, easing)

    def pan(self, frame: int, dx: float, dy: float, easing: str = "ease_in_out") -> None:
        """Relative pan."""
        current_x = self.timeline.get_value("x", frame) or 0.0
        current_y = self.timeline.get_value("y", frame) or 0.0
        self.set_position(frame, current_x + dx, current_y + dy, easing)

    def rotate(self, frame: int, degrees: float, easing: str = "ease_in_out") -> None:
        """Relative rotation."""
        current = self.timeline.get_value("rotation", frame) or 0.0
        self.set_rotation(frame, current + degrees, easing)

    # ============================================================
    # TRANSITIONS
    # ============================================================

    def transition_to(self, target: CameraState, frames: int, easing: str = "ease_in_out") -> None:
        """Start transition to target state."""
        self.target_state = target.copy()
        self.transition_frames = frames
        self.transition_elapsed = 0
        self.transition_easing = easing

    def transition_to_position(self, x: float, y: float, frames: int, easing: str = "ease_in_out") -> None:
        target = self.state.copy()
        target.x = x
        target.y = y
        self.transition_to(target, frames, easing)

    def transition_to_zoom(self, zoom: float, frames: int, easing: str = "ease_in_out") -> None:
        target = self.state.copy()
        target.zoom = max(0.01, zoom)
        self.transition_to(target, frames, easing)

    # ============================================================
    # EFFECTS
    # ============================================================

    def shake(self, intensity: float, frames: int) -> None:
        """Add screen shake effect."""
        self.shake_intensity = intensity
        self.shake_duration = frames
        self.shake_elapsed = 0

    def shake_once(self, intensity: float) -> None:
        """Single frame shake."""
        import random
        self.shake_offset_x = random.uniform(-intensity, intensity)
        self.shake_offset_y = random.uniform(-intensity, intensity)

    # ============================================================
    # UTILITIES
    # ============================================================

    def get_view_matrix(self) -> Tuple[float, float, float, float, float, float]:
        return self.get_state().get_view_matrix()

    def world_to_screen(self, x: float, y: float) -> Tuple[float, float]:
        return self.get_state().world_to_screen(x, y)

    def screen_to_world(self, x: float, y: float) -> Tuple[float, float]:
        return self.get_state().screen_to_world(x, y)

    def get_visible_bounds(self) -> Tuple[float, float, float, float]:
        return self.get_state().get_visible_bounds()

    def is_point_visible(self, x: float, y: float, margin: float = 50) -> bool:
        """Check if world point is visible in viewport."""
        bounds = self.get_visible_bounds()
        return (bounds[0] - margin <= x <= bounds[2] + margin and
                bounds[1] - margin <= y <= bounds[3] + margin)


class CameraController:
    """High-level camera controller for common patterns."""

    def __init__(self, camera: Camera):
        self.camera = camera

    def follow(self, frame: int, target_x: float, target_y: float,
               lead_distance: float = 100, easing: str = "ease_out") -> None:
        """Make camera follow a moving target with lead."""
        # Predict target position (simplified)
        self.camera.set_position(frame, target_x, target_y, easing)

    def orbit(self, frame: int, center_x: float, center_y: float,
              radius: float, angle_degrees: float, easing: str = "linear") -> None:
        """Orbit around a point."""
        angle_rad = math.radians(angle_degrees)
        x = center_x + radius * math.cos(angle_rad)
        y = center_y + radius * math.sin(angle_rad)
        self.camera.set_position(frame, x, y, easing)
        # Rotate to face center
        self.camera.set_rotation(frame, angle_degrees + 90, easing)

    def reveal(self, frame: int, bounds: Tuple[float, float, float, float],
               padding: float = 50, easing: str = "ease_in_out") -> None:
        """Zoom and pan to reveal bounds."""
        left, top, right, bottom = bounds
        width = right - left
        height = bottom - top

        # Calculate required zoom
        zoom_x = (self.camera.viewport_width - 2 * padding) / width
        zoom_y = (self.camera.viewport_height - 2 * padding) / height
        zoom = min(zoom_x, zoom_y, 5.0)  # Cap at 5x

        center_x = (left + right) / 2
        center_y = (top + bottom) / 2

        self.camera.zoom_to(frame, zoom, center_x, center_y, easing)

    def slide_transition(self, frame: int, direction: str, distance: float,
                         easing: str = "ease_in_out") -> None:
        """Slide transition (push current view)."""
        current_x = self.camera.timeline.get_value("x", frame) or 0.0
        current_y = self.camera.timeline.get_value("y", frame) or 0.0

        if direction == "left":
            self.camera.set_position(frame, current_x - distance, current_y, easing)
        elif direction == "right":
            self.camera.set_position(frame, current_x + distance, current_y, easing)
        elif direction == "up":
            self.camera.set_position(frame, current_x, current_y - distance, easing)
        elif direction == "down":
            self.camera.set_position(frame, current_x, current_y + distance, easing)


__all__ = [
    "CameraState", "Camera", "CameraController",
]