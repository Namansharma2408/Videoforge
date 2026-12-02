"""
VideoForge Scene IR - Lighting Module

Light types, presets, and lighting configurations.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
from enum import Enum
import math

from .models import (
    LightType,
    LightSettings,
    LightingPreset,
    Vector3,
    Quaternion,
    generate_id,
    StrictModel,
)


class LightPreset(str, Enum):
    """Individual light presets."""
    KEY_LIGHT = "key_light"
    FILL_LIGHT = "fill_light"
    RIM_LIGHT = "rim_light"
    BACK_LIGHT = "back_light"
    BACKGROUND_LIGHT = "background_light"
    ACCENT_LIGHT = "accent_light"
    POINT_LIGHT = "point_light"
    SPOT_LIGHT = "spot_light"
    AREA_LIGHT = "area_light"
    SUN_LIGHT = "sun_light"
    HDRI_LIGHT = "hdri_light"


@dataclass
class LightKeyframe:
    """Light keyframe for animation."""
    frame: int
    energy: float
    color: Tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0)
    position: Optional[Vector3] = None
    rotation: Optional[Quaternion] = None


class LightFactory:
    """Factory for creating lights and lighting setups."""

    @staticmethod
    def create_light(preset: LightPreset, **overrides) -> LightSettings:
        """Create light from preset."""
        settings = LightSettings()

        if preset == LightPreset.KEY_LIGHT:
            settings.type = LightType.AREA
            settings.position = Vector3(3, -3, 4)
            settings.rotation = Quaternion.from_euler(Vector3(-45, 0, 30))
            settings.energy = 500.0
            settings.color = (1.0, 0.95, 0.9, 1.0)
            settings.size = 2.0
        elif preset == LightPreset.FILL_LIGHT:
            settings.type = LightType.AREA
            settings.position = Vector3(-3, -3, 2)
            settings.rotation = Quaternion.from_euler(Vector3(-30, 0, -30))
            settings.energy = 200.0
            settings.color = (0.9, 0.95, 1.0, 1.0)
            settings.size = 3.0
        elif preset == LightPreset.RIM_LIGHT:
            settings.type = LightType.SPOT
            settings.position = Vector3(0, 3, 3)
            settings.rotation = Quaternion.from_euler(Vector3(45, 0, 180))
            settings.energy = 300.0
            settings.color = (0.9, 0.9, 1.0, 1.0)
            settings.size = 0.5
        elif preset == LightPreset.BACK_LIGHT:
            settings.type = LightType.SPOT
            settings.position = Vector3(0, 4, 2)
            settings.rotation = Quaternion.from_euler(Vector3(60, 0, 180))
            settings.energy = 150.0
            settings.color = (0.8, 0.9, 1.0, 1.0)
            settings.size = 1.0
        elif preset == LightPreset.BACKGROUND_LIGHT:
            settings.type = LightType.AREA
            settings.position = Vector3(0, 5, 0)
            settings.rotation = Quaternion.from_euler(Vector3(90, 0, 0))
            settings.energy = 100.0
            settings.color = (0.5, 0.5, 0.6, 1.0)
            settings.size = 5.0
        elif preset == LightPreset.ACCENT_LIGHT:
            settings.type = LightType.POINT
            settings.position = Vector3(2, 2, 2)
            settings.energy = 100.0
            settings.color = (1.0, 0.5, 0.2, 1.0)
        elif preset == LightPreset.POINT_LIGHT:
            settings.type = LightType.POINT
            settings.position = Vector3(0, 0, 3)
            settings.energy = 100.0
            settings.color = (1.0, 1.0, 1.0, 1.0)
        elif preset == LightPreset.SPOT_LIGHT:
            settings.type = LightType.SPOT
            settings.position = Vector3(0, -3, 4)
            settings.rotation = Quaternion.from_euler(Vector3(-45, 0, 0))
            settings.energy = 200.0
            settings.color = (1.0, 1.0, 1.0, 1.0)
            settings.size = 0.5
        elif preset == LightPreset.AREA_LIGHT:
            settings.type = LightType.AREA
            settings.position = Vector3(0, -4, 3)
            settings.rotation = Quaternion.from_euler(Vector3(-45, 0, 0))
            settings.energy = 300.0
            settings.color = (1.0, 0.95, 0.9, 1.0)
            settings.size = 3.0
        elif preset == LightPreset.SUN_LIGHT:
            settings.type = LightType.SUN
            settings.rotation = Quaternion.from_euler(Vector3(-45, 0, 30))
            settings.energy = 5.0
            settings.color = (1.0, 0.95, 0.9, 1.0)
        elif preset == LightPreset.HDRI_LIGHT:
            settings.type = LightType.HDRI
            settings.hdri_path = ""
            settings.hdri_strength = 1.0

        # Apply overrides
        for key, value in overrides.items():
            if hasattr(settings, key):
                setattr(settings, key, value)

        return settings

    @staticmethod
    def create_three_point_lighting(key_energy: float = 500.0,
                                     fill_energy: float = 200.0,
                                     rim_energy: float = 300.0,
                                     key_color: Tuple[float, float, float] = (1.0, 0.95, 0.9),
                                     fill_color: Tuple[float, float, float] = (0.9, 0.95, 1.0),
                                     rim_color: Tuple[float, float, float] = (0.9, 0.9, 1.0)) -> List[LightSettings]:
        """Create classic three-point lighting setup."""
        key = LightFactory.create_light(LightPreset.KEY_LIGHT)
        key.energy = key_energy
        key.color = (*key_color, 1.0)

        fill = LightFactory.create_light(LightPreset.FILL_LIGHT)
        fill.energy = fill_energy
        fill.color = (*fill_color, 1.0)

        rim = LightFactory.create_light(LightPreset.RIM_LIGHT)
        rim.energy = rim_energy
        rim.color = (*rim_color, 1.0)

        return [key, fill, rim]

    @staticmethod
    def create_four_point_lighting(background_energy: float = 100.0,
                                    background_color: Tuple[float, float, float] = (0.5, 0.5, 0.6),
                                    **three_point_kwargs) -> List[LightSettings]:
        """Create four-point lighting with background light."""
        lights = LightFactory.create_three_point_lighting(**three_point_kwargs)

        bg = LightFactory.create_light(LightPreset.BACKGROUND_LIGHT)
        bg.energy = background_energy
        bg.color = (*background_color, 1.0)

        lights.append(bg)
        return lights

    @staticmethod
    def create_studio_lighting(preset: LightingPreset) -> List[LightSettings]:
        """Create studio lighting from preset."""
        if preset == LightingPreset.SOFT_STUDIO:
            return LightFactory.create_four_point_lighting(
                key_energy=400.0,
                fill_energy=200.0,
                rim_energy=150.0,
                background_energy=80.0,
                key_color=(1.0, 0.98, 0.95),
                fill_color=(0.95, 0.98, 1.0),
                rim_color=(0.95, 0.95, 1.0),
                background_color=(0.4, 0.4, 0.5),
            )
        elif preset == LightingPreset.CINEMATIC_THREE_POINT:
            return LightFactory.create_three_point_lighting(
                key_energy=800.0,
                fill_energy=200.0,
                rim_energy=400.0,
                key_color=(1.0, 0.9, 0.8),
                fill_color=(0.8, 0.9, 1.0),
                rim_color=(0.9, 0.9, 1.0),
            )
        elif preset == LightingPreset.SCIENTIFIC_LABORATORY:
            return [
                LightFactory.create_light(LightPreset.KEY_LIGHT, energy=300.0, color=(1.0, 1.0, 1.0, 1.0)),
                LightFactory.create_light(LightPreset.FILL_LIGHT, energy=150.0, color=(0.9, 1.0, 1.0, 1.0)),
                LightFactory.create_light(LightPreset.AREA_LIGHT, position=Vector3(0, 0, 5), rotation=Quaternion.from_euler(Vector3(90, 0, 0)), energy=200.0, size=4.0, color=(1.0, 1.0, 1.0, 1.0)),
            ]
        elif preset == LightingPreset.DARK_TECHNOLOGY:
            return [
                LightFactory.create_light(LightPreset.RIM_LIGHT, energy=500.0, color=(0.0, 0.8, 1.0, 1.0), position=Vector3(0, 4, 3)),
                LightFactory.create_light(LightPreset.ACCENT_LIGHT, energy=200.0, color=(0.5, 0.0, 1.0, 1.0), position=Vector3(-3, -3, 2)),
                LightFactory.create_light(LightPreset.ACCENT_LIGHT, energy=200.0, color=(1.0, 0.0, 0.5, 1.0), position=Vector3(3, -3, 2)),
                LightFactory.create_light(LightPreset.POINT_LIGHT, energy=50.0, color=(0.1, 0.1, 0.2, 1.0), position=Vector3(0, 0, 5)),
            ]
        elif preset == LightingPreset.NEON:
            return [
                LightFactory.create_light(LightPreset.ACCENT_LIGHT, energy=300.0, color=(0.0, 1.0, 1.0, 1.0), position=Vector3(-3, -2, 2)),
                LightFactory.create_light(LightPreset.ACCENT_LIGHT, energy=300.0, color=(1.0, 0.0, 1.0, 1.0), position=Vector3(3, -2, 2)),
                LightFactory.create_light(LightPreset.ACCENT_LIGHT, energy=300.0, color=(0.5, 1.0, 0.0, 1.0), position=Vector3(0, 3, 2)),
                LightFactory.create_light(LightPreset.POINT_LIGHT, energy=20.0, color=(0.05, 0.05, 0.1, 1.0), position=Vector3(0, 0, 5)),
            ]
        elif preset == LightingPreset.RIM_LIGHTING:
            return LightFactory.create_three_point_lighting(
                key_energy=100.0,
                fill_energy=50.0,
                rim_energy=800.0,
                key_color=(0.8, 0.8, 0.9),
                fill_color=(0.7, 0.8, 0.9),
                rim_color=(1.0, 1.0, 1.0),
            )
        elif preset == LightingPreset.HIGH_KEY:
            return LightFactory.create_four_point_lighting(
                key_energy=600.0,
                fill_energy=500.0,
                rim_energy=200.0,
                background_energy=400.0,
                key_color=(1.0, 1.0, 1.0),
                fill_color=(1.0, 1.0, 1.0),
                rim_color=(1.0, 1.0, 1.0),
                background_color=(1.0, 1.0, 1.0),
            )
        elif preset == LightingPreset.LOW_KEY:
            return LightFactory.create_three_point_lighting(
                key_energy=300.0,
                fill_energy=50.0,
                rim_energy=200.0,
                key_color=(1.0, 0.8, 0.6),
                fill_color=(0.6, 0.7, 0.8),
                rim_color=(0.9, 0.9, 1.0),
            )
        elif preset == LightingPreset.PRODUCT_STUDIO:
            return [
                LightFactory.create_light(LightPreset.AREA_LIGHT, position=Vector3(0, 0, 4), rotation=Quaternion.from_euler(Vector3(90, 0, 0)), energy=400.0, size=3.0, color=(1.0, 1.0, 1.0, 1.0)),
                LightFactory.create_light(LightPreset.AREA_LIGHT, position=Vector3(3, -3, 2), rotation=Quaternion.from_euler(Vector3(-30, 0, 30)), energy=200.0, size=2.0, color=(1.0, 0.95, 0.9, 1.0)),
                LightFactory.create_light(LightPreset.AREA_LIGHT, position=Vector3(-3, -3, 2), rotation=Quaternion.from_euler(Vector3(-30, 0, -30)), energy=150.0, size=2.0, color=(0.95, 0.98, 1.0, 1.0)),
                LightFactory.create_light(LightPreset.RIM_LIGHT, energy=300.0, position=Vector3(0, 3, 3)),
            ]
        elif preset == LightingPreset.CLASSROOM:
            return LightFactory.create_four_point_lighting(
                key_energy=300.0,
                fill_energy=250.0,
                rim_energy=100.0,
                background_energy=150.0,
                key_color=(1.0, 0.98, 0.95),
                fill_color=(0.98, 1.0, 0.98),
                rim_color=(1.0, 1.0, 1.0),
                background_color=(0.8, 0.85, 0.9),
            )
        elif preset == LightingPreset.OUTDOOR:
            return [
                LightFactory.create_light(LightPreset.SUN_LIGHT, energy=8.0, color=(1.0, 0.95, 0.9, 1.0), rotation=Quaternion.from_euler(Vector3(-45, 0, 30))),
                LightFactory.create_light(LightPreset.AREA_LIGHT, position=Vector3(0, 0, 10), rotation=Quaternion.from_euler(Vector3(90, 0, 0)), energy=2.0, size=20.0, color=(0.6, 0.8, 1.0, 1.0)),
            ]
        elif preset == LightingPreset.ABSTRACT_ENVIRONMENT:
            return [
                LightFactory.create_light(LightPreset.HDRI_LIGHT, hdri_strength=1.0),
                LightFactory.create_light(LightPreset.ACCENT_LIGHT, energy=200.0, color=(0.0, 1.0, 1.0, 1.0), position=Vector3(-3, -2, 2)),
                LightFactory.create_light(LightPreset.ACCENT_LIGHT, energy=200.0, color=(1.0, 0.0, 1.0, 1.0), position=Vector3(3, -2, 2)),
            ]

        # Default fallback
        return LightFactory.create_three_point_lighting()


class LightingBuilder:
    """Builder for lighting setups."""

    def __init__(self):
        self.lights: List[LightSettings] = []
        self.hdri_path: Optional[str] = None
        self.hdri_strength: float = 1.0
        self.hdri_rotation: float = 0.0
        self.ambient_color: Tuple[float, float, float] = (0.0, 0.0, 0.0)
        self.ambient_strength: float = 0.0

    def add_light(self, light: LightSettings) -> "LightingBuilder":
        self.lights.append(light)
        return self

    def add_preset(self, preset: LightPreset, **overrides) -> "LightingBuilder":
        self.lights.append(LightFactory.create_light(preset, **overrides))
        return self

    def add_studio_preset(self, preset: LightingPreset) -> "LightingBuilder":
        self.lights.extend(LightFactory.create_studio_lighting(preset))
        return self

    def add_three_point(self, **kwargs) -> "LightingBuilder":
        self.lights.extend(LightFactory.create_three_point_lighting(**kwargs))
        return self

    def add_four_point(self, **kwargs) -> "LightingBuilder":
        self.lights.extend(LightFactory.create_four_point_lighting(**kwargs))
        return self

    def set_hdri(self, path: str, strength: float = 1.0, rotation: float = 0.0) -> "LightingBuilder":
        self.hdri_path = path
        self.hdri_strength = strength
        self.hdri_rotation = rotation
        return self

    def set_ambient(self, color: Tuple[float, float, float], strength: float = 0.1) -> "LightingBuilder":
        self.ambient_color = color
        self.ambient_strength = strength
        return self

    def build(self) -> Dict[str, Any]:
        """Build lighting configuration."""
        return {
            "lights": [light.model_dump() for light in self.lights],
            "hdri": {
                "path": self.hdri_path,
                "strength": self.hdri_strength,
                "rotation": self.hdri_rotation,
            } if self.hdri_path else None,
            "ambient": {
                "color": self.ambient_color,
                "strength": self.ambient_strength,
            },
        }


# Educational theme lighting configurations
EDUCATIONAL_LIGHTING_PRESETS = {
    "dark_cinematic_education": LightingPreset.CINEMATIC_THREE_POINT,
    "black_red_technology": LightingPreset.DARK_TECHNOLOGY,
    "gold_mathematical_studio": LightingPreset.PRODUCT_STUDIO,
    "clean_scientific_laboratory": LightingPreset.SCIENTIFIC_LABORATORY,
    "minimal_white_studio": LightingPreset.HIGH_KEY,
    "neon_technology": LightingPreset.NEON,
    "blue_scientific": LightingPreset.SCIENTIFIC_LABORATORY,
    "abstract_glass": LightingPreset.ABSTRACT_ENVIRONMENT,
    "metallic_product_studio": LightingPreset.PRODUCT_STUDIO,
    "chalkboard_mathematics": LightingPreset.CLASSROOM,
    "futuristic_classroom": LightingPreset.CLASSROOM,
}


def get_educational_lighting(theme: str) -> List[LightSettings]:
    """Get lighting setup for educational theme."""
    preset = EDUCATIONAL_LIGHTING_PRESETS.get(theme, LightingPreset.CINEMATIC_THREE_POINT)
    return LightFactory.create_studio_lighting(preset)


class LightAnimationBuilder:
    """Builder for light animations."""

    def __init__(self, light_id: str = ""):
        self.light_id = light_id or generate_id("light_")
        self.keyframes: List[LightKeyframe] = []

    def add_keyframe(self, frame: int, energy: float,
                     color: Optional[Tuple[float, float, float, float]] = None,
                     position: Optional[Vector3] = None,
                     rotation: Optional[Quaternion] = None) -> "LightAnimationBuilder":
        self.keyframes.append(LightKeyframe(
            frame=frame,
            energy=energy,
            color=color or (1.0, 1.0, 1.0, 1.0),
            position=position,
            rotation=rotation,
        ))
        self.keyframes.sort(key=lambda k: k.frame)
        return self

    def pulse(self, start_frame: int, duration: int,
              min_energy: float, max_energy: float,
              color: Optional[Tuple[float, float, float, float]] = None) -> "LightAnimationBuilder":
        """Add pulsing animation."""
        self.add_keyframe(start_frame, min_energy, color)
        self.add_keyframe(start_frame + duration // 2, max_energy, color)
        self.add_keyframe(start_frame + duration, min_energy, color)
        return self

    def fade_in(self, start_frame: int, duration: int,
                target_energy: float,
                color: Optional[Tuple[float, float, float, float]] = None) -> "LightAnimationBuilder":
        """Add fade in animation."""
        self.add_keyframe(start_frame, 0.0, color)
        self.add_keyframe(start_frame + duration, target_energy, color)
        return self

    def fade_out(self, start_frame: int, duration: int,
                 start_energy: float,
                 color: Optional[Tuple[float, float, float, float]] = None) -> "LightAnimationBuilder":
        """Add fade out animation."""
        self.add_keyframe(start_frame, start_energy, color)
        self.add_keyframe(start_frame + duration, 0.0, color)
        return self

    def color_transition(self, start_frame: int, duration: int,
                         start_color: Tuple[float, float, float, float],
                         end_color: Tuple[float, float, float, float],
                         energy: float) -> "LightAnimationBuilder":
        """Add color transition animation."""
        self.add_keyframe(start_frame, energy, start_color)
        self.add_keyframe(start_frame + duration, energy, end_color)
        return self

    def orbit(self, start_frame: int, duration: int,
              center: Vector3, radius: float, height: float,
              energy: float,
              color: Optional[Tuple[float, float, float, float]] = None) -> "LightAnimationBuilder":
        """Add orbital animation around a center point."""
        for i in range(4):
            frame = start_frame + i * duration // 3
            angle = 2 * math.pi * i / 3
            pos = Vector3(
                center.x + radius * math.cos(angle),
                center.y + radius * math.sin(angle),
                center.z + height
            )
            # Light looks at center
            dir_vec = Vector3(center.x - pos.x, center.y - pos.y, center.z - pos.z)
            rotation = LightFactory._look_at_rotation(dir_vec)
            self.add_keyframe(frame, energy, color, pos, rotation)
        return self

    @staticmethod
    def _look_at_rotation(direction: Vector3) -> Quaternion:
        """Calculate quaternion to look in direction."""
        dir_norm = direction.normalized()
        if dir_norm.length() == 0:
            return Quaternion()

        forward = Vector3(0, 0, -1)
        right = forward.cross(dir_norm)
        if right.length() < 0.001:
            if dir_norm.z < 0:
                return Quaternion.from_euler(Vector3(0, 0, 0))
            else:
                return Quaternion.from_euler(Vector3(180, 0, 0))

        right = right.normalized()
        up = dir_norm.cross(right)

        m = [
            [right.x, up.x, -dir_norm.x],
            [right.y, up.y, -dir_norm.y],
            [right.z, up.z, -dir_norm.z],
        ]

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

    def build_track(self) -> AnimationTrack:
        """Build animation track from keyframes."""
        if not self.keyframes:
            return None

        return AnimationTrack(
            track_id=generate_id("light_track_"),
            target_object_id=self.light_id,
            property_path="light",
            operation=AnimationOperation.CAMERA_ORBIT,  # Reuse generic
            start_frame=self.keyframes[0].frame,
            duration_frames=self.keyframes[-1].frame - self.keyframes[0].frame if len(self.keyframes) > 1 else 60,
            easing=EasingFunction.EASE_IN_OUT,
            parameters={
                "keyframes": [
                    {
                        "frame": kf.frame,
                        "energy": kf.energy,
                        "color": kf.color,
                        "position": kf.position.to_tuple() if kf.position else None,
                        "rotation": (kf.rotation.w, kf.rotation.x, kf.rotation.y, kf.rotation.z) if kf.rotation else None,
                    }
                    for kf in self.keyframes
                ],
            }
        )


__all__ = [
    "LightPreset",
    "LightKeyframe",
    "LightFactory",
    "LightingBuilder",
    "LightAnimationBuilder",
    "EDUCATIONAL_LIGHTING_PRESETS",
    "get_educational_lighting",
]