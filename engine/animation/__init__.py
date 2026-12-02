"""
VideoForge Animation Package

Complete animation system with keyframes, easing, interpolation, groups, camera, and primitives.
"""

from .easing import (
    EasingFunction, linear, get_easing, list_easings,
    # All easing functions
    ease_in_quad, ease_out_quad, ease_in_out_quad,
    ease_in_cubic, ease_out_cubic, ease_in_out_cubic,
    ease_in_quart, ease_out_quart, ease_in_out_quart,
    ease_in_quint, ease_out_quint, ease_in_out_quint,
    ease_in_expo, ease_out_expo, ease_in_out_expo,
    ease_in_circ, ease_out_circ, ease_in_out_circ,
    ease_in_back, ease_out_back, ease_in_out_back,
    ease_in_elastic, ease_out_elastic, ease_in_out_elastic,
    ease_in_bounce, ease_out_bounce, ease_in_out_bounce,
    ease_in_sine, ease_out_sine, ease_in_out_sine,
    spring, spring_custom,
    step_start, step_end, steps,
    cubic_bezier,
    EASE, EASE_IN, EASE_OUT, EASE_IN_OUT,
    MATERIAL_STANDARD, MATERIAL_ACCELERATE, MATERIAL_DECELERATE,
    IOS_DEFAULT, IOS_SPRING,
)

from .interpolation import (
    Keyframe, Interpolator, AnimationTrack, AnimationTimeline,
    interpolate_keyframes, PathPoint, PathInterpolator,
)

from .keyframes import (
    PropertyType, Keyframe as EnhancedKeyframe, PropertyAnimation,
    KeyframeTimeline, TimelinePlayer,
)

from .groups import (
    GroupMode, AnimationItem, AnimationGroup, SequenceBuilder,
    MasterTimeline, sequence, parallel, staggered, overlapping,
)

from .camera import (
    CameraState, Camera, CameraController,
)

from .primitives import (
    AnimationPrimitive, FadeIn, FadeOut, SlideIn, SlideOut,
    ScaleIn, ScaleOut, Rotate, MoveTo, MoveBy,
    Highlight, Pulse, Bounce, Shake, DrawPath, Typewriter,
    NumberCounter, Morph,
    StaggeredGroup, EntranceAnimation, ExitAnimation, EmphasisAnimation,
    PrimitiveBuilder, create_entrance, create_exit, create_emphasis,
)

__all__ = [
    # Easing
    "EasingFunction", "linear", "get_easing", "list_easings",
    "ease_in_quad", "ease_out_quad", "ease_in_out_quad",
    "ease_in_cubic", "ease_out_cubic", "ease_in_out_cubic",
    "ease_in_quart", "ease_out_quart", "ease_in_out_quart",
    "ease_in_quint", "ease_out_quint", "ease_in_out_quint",
    "ease_in_expo", "ease_out_expo", "ease_in_out_expo",
    "ease_in_circ", "ease_out_circ", "ease_in_out_circ",
    "ease_in_back", "ease_out_back", "ease_in_out_back",
    "ease_in_elastic", "ease_out_elastic", "ease_in_out_elastic",
    "ease_in_bounce", "ease_out_bounce", "ease_in_out_bounce",
    "ease_in_sine", "ease_out_sine", "ease_in_out_sine",
    "spring", "spring_custom",
    "step_start", "step_end", "steps",
    "cubic_bezier",
    "EASE", "EASE_IN", "EASE_OUT", "EASE_IN_OUT",
    "MATERIAL_STANDARD", "MATERIAL_ACCELERATE", "MATERIAL_DECELERATE",
    "IOS_DEFAULT", "IOS_SPRING",

    # Interpolation
    "Keyframe", "Interpolator", "AnimationTrack", "AnimationTimeline",
    "interpolate_keyframes", "PathPoint", "PathInterpolator",

    # Keyframes
    "PropertyType", "EnhancedKeyframe", "PropertyAnimation",
    "KeyframeTimeline", "TimelinePlayer",

    # Groups
    "GroupMode", "AnimationItem", "AnimationGroup", "SequenceBuilder",
    "MasterTimeline", "sequence", "parallel", "staggered", "overlapping",

    # Camera
    "CameraState", "Camera", "CameraController",

    # Primitives
    "AnimationPrimitive", "FadeIn", "FadeOut", "SlideIn", "SlideOut",
    "ScaleIn", "ScaleOut", "Rotate", "MoveTo", "MoveBy",
    "Highlight", "Pulse", "Bounce", "Shake", "DrawPath", "Typewriter",
    "NumberCounter", "Morph",
    "StaggeredGroup", "EntranceAnimation", "ExitAnimation", "EmphasisAnimation",
    "PrimitiveBuilder", "create_entrance", "create_exit", "create_emphasis",
]