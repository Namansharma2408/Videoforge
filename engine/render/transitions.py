"""
VideoForge Transitions

Scene transitions and effects for smooth video flow.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple, Callable, Any
from enum import Enum
from pathlib import Path
import math

from PIL import Image, ImageFilter

from engine.animation.easing import get_easing, EasingFunction


class TransitionType(str, Enum):
    CUT = "cut"
    FADE = "fade"
    CROSSFADE = "crossfade"
    SLIDE = "slide"
    PUSH = "push"
    WIPE = "wipe"
    ZOOM = "zoom"
    ROTATE = "rotate"
    FLIP = "flip"
    CUBE = "cube"
    PAGE_TURN = "page_turn"
    DISSOLVE = "dissolve"
    BLUR = "blur"
    COLOR_FADE = "color_fade"
    MORPH = "morph"


class TransitionDirection(str, Enum):
    LEFT = "left"
    RIGHT = "right"
    UP = "up"
    DOWN = "down"
    IN = "in"
    OUT = "out"


@dataclass
class TransitionConfig:
    """Configuration for a transition."""
    type: TransitionType = TransitionType.CUT
    duration_frames: int = 30  # At 60fps = 0.5s
    easing: str = "ease_in_out"
    direction: TransitionDirection = TransitionDirection.LEFT
    color: Tuple[int, int, int, int] = (0, 0, 0, 255)  # For color fades
    blur_radius: float = 10.0  # For blur transitions
    custom_shader: str = ""  # For custom effects


class Transition:
    """Base transition class."""

    def __init__(self, config: TransitionConfig, fps: int = 60):
        self.config = config
        self.fps = fps
        self.duration_seconds = config.duration_frames / fps
        self.easing_fn = get_easing(config.easing)

    def apply(self, frame_a: Image.Image, frame_b: Image.Image, progress: float) -> Image.Image:
        """Apply transition between two frames."""
        raise NotImplementedError

    def get_frame_at_progress(self, frame_a: Image.Image, frame_b: Image.Image, progress: float) -> Image.Image:
        """Get interpolated frame at progress (0-1)."""
        eased = self.easing_fn(progress)
        return self.apply(frame_a, frame_b, eased)


class CutTransition(Transition):
    """Hard cut - no transition."""

    def apply(self, frame_a: Image.Image, frame_b: Image.Image, progress: float) -> Image.Image:
        return frame_b if progress >= 1.0 else frame_a


class FadeTransition(Transition):
    """Fade to/from color."""

    def apply(self, frame_a: Image.Image, frame_b: Image.Image, progress: float) -> Image.Image:
        if progress <= 0:
            return frame_a
        if progress >= 1:
            return frame_b

        # Fade out A, fade in B
        result = Image.new("RGBA", frame_a.size, (0, 0, 0, 0))

        # Composite A with decreasing opacity
        a_layer = frame_a.copy()
        a_layer.putalpha(int(255 * (1 - progress)))
        result = Image.alpha_composite(result, a_layer)

        # Composite B with increasing opacity
        b_layer = frame_b.copy()
        b_layer.putalpha(int(255 * progress))
        result = Image.alpha_composite(result, b_layer)

        return result


class CrossfadeTransition(Transition):
    """Crossfade between frames."""

    def apply(self, frame_a: Image.Image, frame_b: Image.Image, progress: float) -> Image.Image:
        if progress <= 0:
            return frame_a
        if progress >= 1:
            return frame_b

        # Simple alpha blend
        return Image.blend(frame_a.convert("RGBA"), frame_b.convert("RGBA"), progress)


class SlideTransition(Transition):
    """Slide transition."""

    def apply(self, frame_a: Image.Image, frame_b: Image.Image, progress: float) -> Image.Image:
        if progress <= 0:
            return frame_a
        if progress >= 1:
            return frame_b

        w, h = frame_a.size
        result = Image.new("RGBA", (w, h), (0, 0, 0, 0))

        dir = self.config.direction
        offset = int(w * progress) if dir in (TransitionDirection.LEFT, TransitionDirection.RIGHT) else int(h * progress)

        if dir == TransitionDirection.LEFT:
            # A slides left, B enters from right
            a_pos = (-offset, 0)
            b_pos = (w - offset, 0)
        elif dir == TransitionDirection.RIGHT:
            a_pos = (offset, 0)
            b_pos = (-w + offset, 0)
        elif dir == TransitionDirection.UP:
            a_pos = (0, -offset)
            b_pos = (0, h - offset)
        else:  # DOWN
            a_pos = (0, offset)
            b_pos = (0, -h + offset)

        result.paste(frame_a, a_pos, frame_a if frame_a.mode == "RGBA" else None)
        result.paste(frame_b, b_pos, frame_b if frame_b.mode == "RGBA" else None)

        return result


class PushTransition(Transition):
    """Push transition - both frames move together."""

    def apply(self, frame_a: Image.Image, frame_b: Image.Image, progress: float) -> Image.Image:
        if progress <= 0:
            return frame_a
        if progress >= 1:
            return frame_b

        w, h = frame_a.size
        result = Image.new("RGBA", (w, h), (0, 0, 0, 0))

        dir = self.config.direction
        offset = int(w * progress) if dir in (TransitionDirection.LEFT, TransitionDirection.RIGHT) else int(h * progress)

        if dir == TransitionDirection.LEFT:
            a_pos = (-offset, 0)
            b_pos = (w - offset, 0)
        elif dir == TransitionDirection.RIGHT:
            a_pos = (offset, 0)
            b_pos = (-w + offset, 0)
        elif dir == TransitionDirection.UP:
            a_pos = (0, -offset)
            b_pos = (0, h - offset)
        else:
            a_pos = (0, offset)
            b_pos = (0, -h + offset)

        # Both visible during transition
        result.paste(frame_a, a_pos, frame_a if frame_a.mode == "RGBA" else None)
        result.paste(frame_b, b_pos, frame_b if frame_b.mode == "RGBA" else None)

        return result


class WipeTransition(Transition):
    """Wipe transition with configurable direction."""

    def apply(self, frame_a: Image.Image, frame_b: Image.Image, progress: float) -> Image.Image:
        if progress <= 0:
            return frame_a
        if progress >= 1:
            return frame_b

        w, h = frame_a.size
        result = Image.new("RGBA", (w, h), (0, 0, 0, 0))

        dir = self.config.direction

        if dir == TransitionDirection.LEFT:
            # Reveal B from left
            reveal_w = int(w * progress)
            result.paste(frame_b.crop((0, 0, reveal_w, h)), (0, 0))
            result.paste(frame_a.crop((reveal_w, 0, w, h)), (reveal_w, 0))
        elif dir == TransitionDirection.RIGHT:
            reveal_w = int(w * progress)
            result.paste(frame_a.crop((0, 0, w - reveal_w, h)), (0, 0))
            result.paste(frame_b.crop((w - reveal_w, 0, w, h)), (w - reveal_w, 0))
        elif dir == TransitionDirection.UP:
            reveal_h = int(h * progress)
            result.paste(frame_b.crop((0, 0, w, reveal_h)), (0, 0))
            result.paste(frame_a.crop((0, reveal_h, w, h)), (0, reveal_h))
        else:  # DOWN
            reveal_h = int(h * progress)
            result.paste(frame_a.crop((0, 0, w, h - reveal_h)), (0, 0))
            result.paste(frame_b.crop((0, h - reveal_h, w, h)), (0, h - reveal_h))

        return result


class ZoomTransition(Transition):
    """Zoom transition."""

    def apply(self, frame_a: Image.Image, frame_b: Image.Image, progress: float) -> Image.Image:
        if progress <= 0:
            return frame_a
        if progress >= 1:
            return frame_b

        w, h = frame_a.size
        result = Image.new("RGBA", (w, h), (0, 0, 0, 0))

        if progress < 0.5:
            # Zoom out A
            scale = 1.0 - progress * 0.5
            new_w, new_h = int(w * scale), int(h * scale)
            scaled = frame_a.resize((new_w, new_h), Image.Resampling.LANCZOS)
            pos = ((w - new_w) // 2, (h - new_h) // 2)
            result.paste(scaled, pos, scaled if scaled.mode == "RGBA" else None)
        else:
            # Zoom in B
            scale = 0.5 + (progress - 0.5)
            new_w, new_h = int(w * scale), int(h * scale)
            scaled = frame_b.resize((new_w, new_h), Image.Resampling.LANCZOS)
            pos = ((w - new_w) // 2, (h - new_h) // 2)
            result.paste(scaled, pos, scaled if scaled.mode == "RGBA" else None)

        return result


class RotateTransition(Transition):
    """Rotate transition."""

    def apply(self, frame_a: Image.Image, frame_b: Image.Image, progress: float) -> Image.Image:
        if progress <= 0:
            return frame_a
        if progress >= 1:
            return frame_b

        w, h = frame_a.size
        result = Image.new("RGBA", (w, h), (0, 0, 0, 0))

        if progress < 0.5:
            # Rotate A out
            angle = progress * 180
            rotated = frame_a.rotate(angle, expand=False, fillcolor=(0, 0, 0, 0))
            result.paste(rotated, (0, 0), rotated if rotated.mode == "RGBA" else None)
        else:
            # Rotate B in
            angle = 180 - (progress - 0.5) * 180
            rotated = frame_b.rotate(angle, expand=False, fillcolor=(0, 0, 0, 0))
            result.paste(rotated, (0, 0), rotated if rotated.mode == "RGBA" else None)

        return result


class BlurTransition(Transition):
    """Blur transition."""

    def apply(self, frame_a: Image.Image, frame_b: Image.Image, progress: float) -> Image.Image:
        if progress <= 0:
            return frame_a
        if progress >= 1:
            return frame_b

        max_blur = self.config.blur_radius

        if progress < 0.5:
            # Blur A out
            blur = max_blur * progress * 2
            blurred = frame_a.filter(ImageFilter.GaussianBlur(radius=blur))
            alpha = int(255 * (1 - progress * 2))
            blurred.putalpha(alpha)
            result = Image.new("RGBA", frame_a.size, (0, 0, 0, 0))
            result.paste(blurred, (0, 0), blurred)
        else:
            # Blur B in
            blur = max_blur * (1 - progress) * 2
            blurred = frame_b.filter(ImageFilter.GaussianBlur(radius=blur))
            alpha = int(255 * (progress - 0.5) * 2)
            blurred.putalpha(alpha)
            result = Image.new("RGBA", frame_b.size, (0, 0, 0, 0))
            result.paste(blurred, (0, 0), blurred)

        return result


class ColorFadeTransition(Transition):
    """Fade through a color."""

    def apply(self, frame_a: Image.Image, frame_b: Image.Image, progress: float) -> Image.Image:
        if progress <= 0:
            return frame_a
        if progress >= 1:
            return frame_b

        w, h = frame_a.size
        color = self.config.color

        if progress < 0.5:
            # Fade A to color
            t = progress * 2
            result = Image.new("RGBA", (w, h), color)
            a_layer = frame_a.copy()
            a_layer.putalpha(int(255 * (1 - t)))
            result = Image.alpha_composite(result, a_layer)
        else:
            # Fade color to B
            t = (progress - 0.5) * 2
            result = Image.new("RGBA", (w, h), color)
            b_layer = frame_b.copy()
            b_layer.putalpha(int(255 * t))
            result = Image.alpha_composite(result, b_layer)

        return result


class DissolveTransition(Transition):
    """Dissolve transition (pixel noise)."""

    def apply(self, frame_a: Image.Image, frame_b: Image.Image, progress: float) -> Image.Image:
        if progress <= 0:
            return frame_a
        if progress >= 1:
            return frame_b

        # Simple dissolve using random threshold
        w, h = frame_a.size
        result = Image.new("RGBA", (w, h), (0, 0, 0, 0))

        # Convert to arrays for pixel manipulation
        import numpy as np
        a_arr = np.array(frame_a.convert("RGBA"))
        b_arr = np.array(frame_b.convert("RGBA"))

        # Generate noise once per transition (could cache)
        noise = np.random.random((h, w))

        # Threshold based on progress
        threshold = progress
        mask = noise < threshold

        # Blend
        result_arr = np.where(mask[:, :, np.newaxis], b_arr, a_arr)
        result = Image.fromarray(result_arr.astype(np.uint8), "RGBA")

        return result


# Transition registry
TRANSITION_CLASSES: Dict[TransitionType, type] = {
    TransitionType.CUT: CutTransition,
    TransitionType.FADE: FadeTransition,
    TransitionType.CROSSFADE: CrossfadeTransition,
    TransitionType.SLIDE: SlideTransition,
    TransitionType.PUSH: PushTransition,
    TransitionType.WIPE: WipeTransition,
    TransitionType.ZOOM: ZoomTransition,
    TransitionType.ROTATE: RotateTransition,
    TransitionType.BLUR: BlurTransition,
    TransitionType.COLOR_FADE: ColorFadeTransition,
    TransitionType.DISSOLVE: DissolveTransition,
}


def create_transition(config: TransitionConfig, fps: int = 60) -> Transition:
    """Factory function to create transition."""
    cls = TRANSITION_CLASSES.get(config.type, CutTransition)
    return cls(config, fps)


def apply_transition(frame_a: Image.Image, frame_b: Image.Image,
                     config: TransitionConfig, progress: float, fps: int = 60) -> Image.Image:
    """Convenience function to apply a transition."""
    transition = create_transition(config, fps)
    return transition.get_frame_at_progress(frame_a, frame_b, progress)


# ============================================================
# TRANSITION PRESETS
# ============================================================

TRANSITION_PRESETS = {
    "default": TransitionConfig(type=TransitionType.CROSSFADE, duration_frames=30, easing="ease_in_out"),
    "fast_cut": TransitionConfig(type=TransitionType.CUT, duration_frames=1),
    "smooth_fade": TransitionConfig(type=TransitionType.FADE, duration_frames=60, easing="ease_in_out"),
    "slide_left": TransitionConfig(type=TransitionType.SLIDE, duration_frames=30, direction=TransitionDirection.LEFT),
    "slide_right": TransitionConfig(type=TransitionType.SLIDE, duration_frames=30, direction=TransitionDirection.RIGHT),
    "slide_up": TransitionConfig(type=TransitionType.SLIDE, duration_frames=30, direction=TransitionDirection.UP),
    "slide_down": TransitionConfig(type=TransitionType.SLIDE, duration_frames=30, direction=TransitionDirection.DOWN),
    "push_left": TransitionConfig(type=TransitionType.PUSH, duration_frames=30, direction=TransitionDirection.LEFT),
    "wipe_left": TransitionConfig(type=TransitionType.WIPE, duration_frames=30, direction=TransitionDirection.LEFT),
    "zoom": TransitionConfig(type=TransitionType.ZOOM, duration_frames=45, easing="ease_in_out"),
    "rotate": TransitionConfig(type=TransitionType.ROTATE, duration_frames=45, easing="ease_in_out"),
    "blur": TransitionConfig(type=TransitionType.BLUR, duration_frames=45, easing="ease_in_out", blur_radius=15),
    "color_fade_black": TransitionConfig(type=TransitionType.COLOR_FADE, duration_frames=45, color=(0, 0, 0, 255)),
    "color_fade_white": TransitionConfig(type=TransitionType.COLOR_FADE, duration_frames=45, color=(255, 255, 255, 255)),
    "dissolve": TransitionConfig(type=TransitionType.DISSOLVE, duration_frames=60, easing="ease_in_out"),
}


def get_transition_preset(name: str) -> TransitionConfig:
    """Get a transition preset by name."""
    return TRANSITION_PRESETS.get(name, TRANSITION_PRESETS["default"])


__all__ = [
    "TransitionType", "TransitionDirection", "TransitionConfig", "Transition",
    "CutTransition", "FadeTransition", "CrossfadeTransition", "SlideTransition",
    "PushTransition", "WipeTransition", "ZoomTransition", "RotateTransition",
    "BlurTransition", "ColorFadeTransition", "DissolveTransition",
    "create_transition", "apply_transition", "get_transition_preset",
    "TRANSITION_PRESETS",
]