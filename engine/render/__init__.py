"""
VideoForge Render Package

Professional rendering pipeline with design system integration.
"""

from .pipeline import (
    QualityPreset, RenderConfig, SceneRenderTask, SceneRenderResult,
    QUALITY_PRESETS, RESOLUTIONS, FPS_OPTIONS,
    render_video
)

from .visual import render_card, render_thumbnail

from .frames import (
    RenderContext, FrameRenderer, render_segment_frames,
    _parse_actions_to_timelines, _encode_frames_to_video
)

from .data_viz import (
    ChartType, DataSeries, AxisConfig, ChartConfig,
    DataTransformer, ChartRenderer, render_chart,
    FunctionPlotter, NetworkGraphRenderer
)

from .transitions import (
    TransitionType, TransitionDirection, TransitionConfig, Transition,
    CutTransition, FadeTransition, CrossfadeTransition, SlideTransition,
    PushTransition, WipeTransition, ZoomTransition, RotateTransition,
    BlurTransition, ColorFadeTransition, DissolveTransition,
    create_transition, apply_transition, get_transition_preset,
    TRANSITION_PRESETS
)

__all__ = [
    # Pipeline
    "QualityPreset", "RenderConfig", "SceneRenderTask", "SceneRenderResult",
    "QUALITY_PRESETS", "RESOLUTIONS", "FPS_OPTIONS",
    "render_video",

    # Visual
    "render_card", "render_thumbnail",

    # Frames
    "RenderContext", "FrameRenderer", "render_segment_frames",
    "_parse_actions_to_timelines", "_encode_frames_to_video",

    # Data Viz
    "ChartType", "DataSeries", "AxisConfig", "ChartConfig",
    "DataTransformer", "ChartRenderer", "render_chart",
    "FunctionPlotter", "NetworkGraphRenderer",

    # Transitions
    "TransitionType", "TransitionDirection", "TransitionConfig", "Transition",
    "CutTransition", "FadeTransition", "CrossfadeTransition", "SlideTransition",
    "PushTransition", "WipeTransition", "ZoomTransition", "RotateTransition",
    "BlurTransition", "ColorFadeTransition", "DissolveTransition",
    "create_transition", "apply_transition", "get_transition_preset",
    "TRANSITION_PRESETS",
]