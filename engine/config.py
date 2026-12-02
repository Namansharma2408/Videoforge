"""
VideoForge Configuration Loader

Loads and validates configuration from videoforge.toml
"""

from __future__ import annotations
import os
from pathlib import Path
from typing import Any, Dict, Optional, Union
import functools

try:
    import tomllib
except ImportError:
    import tomli as tomllib


@functools.lru_cache(maxsize=1)
def load_config(config_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """
    Load configuration from TOML file.

    Args:
        config_path: Path to config file. If None, searches standard locations.

    Returns:
        Configuration dictionary with all settings.
    """
    if config_path is None:
        # Search standard locations
        search_paths = [
            Path.cwd() / "videoforge.toml",
            Path(__file__).parent.parent.parent / "videoforge.toml",
            Path.home() / ".config" / "videoforge" / "config.toml",
        ]
        for p in search_paths:
            if p.exists():
                config_path = p
                break

    if config_path is None or not Path(config_path).exists():
        # Return default config
        return _default_config()

    with open(config_path, "rb") as f:
        config = tomllib.load(f)

    # Apply environment variable overrides
    config = _apply_env_overrides(config)

    return config


def _default_config() -> Dict[str, Any]:
    """Return default configuration."""
    return {
        "render": {
            "default_quality": "final",
            "default_fps": 60,
            "default_resolution": "1080x1920",
            "workers": 0,
            "max_retries": 1,
            "scene_timeout_seconds": 1800,
            "max_ram_per_worker_gb": 2,
            "cache_strategy": "content_addressed",
            "video_codec": "libx264",
            "pixel_format": "yuv420p",
            "color_space": "bt709",
            "color_primaries": "bt709",
            "color_transfer": "bt709",
            "color_range": "tv",
            "profile": "high",
            "level": "4.2",
            "force_cfr": True,
            "min_fps": 24,
            "max_fps": 60,
        },
        "audio": {
            "default_voice": "af_heart",
            "default_speed": 0.95,
            "default_provider": "kokoro",
            "sentence_gap_seconds": 0.25,
            "paragraph_gap_seconds": 0.5,
            "sample_rate": 48000,
            "channels": 2,
            "bit_depth": 24,
            "loudnorm_target": -14,
            "loudnorm_tp": -1.5,
            "loudnorm_lra": 11,
            # The window the finished file has to land in. A file outside it
            # is corrected with a static gain after the render.
            "loudnorm_window_low": -15,
            "loudnorm_window_high": -13,
            "output_format": "aac",
            "output_bitrate": "320k",
        },
        "timing": {
            "lead_in_seconds": 0.4,
            "tail_seconds": 0.6,
            "default_transition_duration_seconds": 0.5,
            "default_transition_type": "crossfade",
            "default_animation_duration_frames": 30,
            "default_easing": "ease_in_out",
        },
        "design": {
            "default_theme": "midnight_technology",
            "default_density": "balanced",
            "safe_area_margin_percent": 5,
            "color_management": True,
            "rendering_intent": "relative_colorimetric",
        },
        "math": {
            "enabled": True,
            "compiler": "latex",
            "dvisvgm_options": "--no-fonts --exact --bbox=min",
            "timeout_seconds": 30,
            "packages": [
                "amsmath", "amssymb", "amsfonts", "amsthm",
                "mathtools", "physics", "siunitx",
                "tikz", "pgfplots",
                "xcolor"
            ],
            "document_class": "standalone",
            "document_options": "border=2pt,varwidth=20cm",
            "cache_dir": "data/cache/latex",
            "max_cache_size_mb": 500,
        },
        "icons": {
            "enabled": True,
            "default_source": "lucide",
            "fallback_style": "combined",
            "default_icon_size": 64,
            "icon_size_scale_factor": 1.0,
            "use_semantic_mapping": True,
            "strict_semantic": False,
            "cache_dir": "data/cache/icons",
            "max_cache_size_mb": 200,
        },
        "animation": {
            "enabled": True,
            "default_fps": 60,
            "default_easing": "ease_in_out",
            "camera_enabled": True,
            "default_camera_fov": 90,
            "shake_enabled": True,
            "max_keyframes_per_object": 1000,
            "interpolation_precision": "float32",
        },
        "transitions": {
            "enabled": True,
            "available": [
                "cut", "fade", "crossfade", "slide", "push",
                "wipe", "zoom", "rotate", "flip", "cube",
                "page_turn", "dissolve", "blur", "color_fade", "morph"
            ],
            "default_durations": {
                "cut": 1,
                "fade": 30,
                "crossfade": 30,
                "slide": 30,
                "push": 30,
                "wipe": 30,
                "zoom": 45,
                "rotate": 45,
                "blur": 45,
                "color_fade": 45,
                "dissolve": 60,
                "morph": 60
            },
        },
        "data_viz": {
            "enabled": True,
            "default_chart_width": 800,
            "default_chart_height": 500,
            "default_colors": ["primary", "secondary", "accent", "success", "warning", "danger"],
            "axis_label_font_size": 12,
            "tick_font_size": 10,
            "title_font_size": 16,
            "legend_font_size": 11,
            "force_directed_iterations": 50,
            "node_repulsion": 1000,
            "edge_attraction": 0.001,
        },
        "cache": {
            "base_dir": "data/cache",
            "max_total_size_gb": 5,
            "cleanup_interval_days": 30,
            "audio_cache_mb": 1000,
            "latex_cache_mb": 500,
            "icon_cache_mb": 200,
            "scene_cache_mb": 2000,
            "math_cache_mb": 500,
            "use_content_hash": True,
            "hash_algorithm": "sha256",
        },
        "qa": {
            "enabled": True,
            "checks": list(range(1, 33)),
            "frame_count_tolerance": 0,
            "av_sync_tolerance_seconds": 0.03,
            "loudness_min_lufs": -15,
            "loudness_max_lufs": -13,
            "silence_threshold_db": -50,
            "silence_duration_seconds": 1.5,
            "black_threshold": 0.98,
            "black_duration_seconds": 0.2,
            "freeze_threshold_db": -60,
            "freeze_duration_seconds": 4,
            "subtitle_max_lines": 2,
            "subtitle_max_chars_per_line": 42,
            "subtitle_max_cps": 17.0,
            "thumbnail_max_size_bytes": 2000000,
            "thumbnail_dimensions": [1280, 720],
            "min_chapters": 3,
            "min_chapter_interval_seconds": 10,
        },
        "assets": {
            "manifests_dir": "assets/manifests",
            "assets_dir": "assets",
            "icon_dir": "assets/icons",
            "illustration_dir": "assets/illustrations",
            "image_dir": "assets/images",
            "emoji_dir": "assets/emoji",
            "mascot_dir": "assets/mascots",
            "music_dir": "assets/music",
            "sfx_dir": "assets/sfx",
            "generate_missing_resolutions": True,
            "target_resolutions": ["480p", "720p", "1080p", "1440p", "4k"],
        },
        "paths": {
            "output_dir": "output",
            "cache_dir": "data/cache",
            "temp_dir": "data/temp",
            "logs_dir": "data/logs",
        },
        "logging": {
            "level": "INFO",
            "format": "json",
            "file": "data/logs/videoforge.log",
            "max_size_mb": 100,
            "backup_count": 5,
        },
        "development": {
            "debug": False,
            "profile": False,
            "verbose_ffmpeg": False,
            "skip_qa": False,
            "keep_intermediates": False,
        },
    }


def _apply_env_overrides(config: Dict[str, Any]) -> Dict[str, Any]:
    """Apply environment variable overrides to config."""
    env_mapping = {
        "VIDEOFORGE_RENDER_QUALITY": ("render", "default_quality"),
        "VIDEOFORGE_RENDER_FPS": ("render", "default_fps", int),
        "VIDEOFORGE_RENDER_RESOLUTION": ("render", "default_resolution"),
        "VIDEOFORGE_RENDER_WORKERS": ("render", "workers", int),
        "VIDEOFORGE_AUDIO_VOICE": ("audio", "default_voice"),
        "VIDEOFORGE_AUDIO_SPEED": ("audio", "default_speed", float),
        "VIDEOFORGE_AUDIO_PROVIDER": ("audio", "default_provider"),
        "VIDEOFORGE_DESIGN_THEME": ("design", "default_theme"),
        "VIDEOFORGE_DESIGN_DENSITY": ("design", "default_density"),
        "VIDEOFORGE_MATH_ENABLED": ("math", "enabled", lambda x: x.lower() == "true"),
        "VIDEOFORGE_ICONS_ENABLED": ("icons", "enabled", lambda x: x.lower() == "true"),
        "VIDEOFORGE_ANIMATION_ENABLED": ("animation", "enabled", lambda x: x.lower() == "true"),
        "VIDEOFORGE_CACHE_DIR": ("paths", "cache_dir"),
        "VIDEOFORGE_OUTPUT_DIR": ("paths", "output_dir"),
        "VIDEOFORGE_LOG_LEVEL": ("logging", "level"),
        "VIDEOFORGE_DEBUG": ("development", "debug", lambda x: x.lower() == "true"),
        "VIDEOFORGE_SKIP_QA": ("development", "skip_qa", lambda x: x.lower() == "true"),
    }

    for env_var, (section, key, *converter) in env_mapping.items():
        value = os.environ.get(env_var)
        if value is not None:
            if section not in config:
                config[section] = {}
            conv = converter[0] if converter else str
            try:
                config[section][key] = conv(value)
            except (ValueError, TypeError):
                pass  # Ignore invalid values

    return config


def get_config_section(section: str, config_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Get a specific configuration section."""
    config = load_config(config_path)
    return config.get(section, {})


def get_render_config(config_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Get render configuration."""
    return get_config_section("render", config_path)


def get_audio_config(config_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Get audio configuration."""
    return get_config_section("audio", config_path)


def get_timing_config(config_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Get timing configuration."""
    return get_config_section("timing", config_path)


def get_design_config(config_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Get design configuration."""
    return get_config_section("design", config_path)


def get_math_config(config_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Get math configuration."""
    return get_config_section("math", config_path)


def get_icons_config(config_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Get icons configuration."""
    return get_config_section("icons", config_path)


def get_animation_config(config_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Get animation configuration."""
    return get_config_section("animation", config_path)


def get_transitions_config(config_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Get transitions configuration."""
    return get_config_section("transitions", config_path)


def get_data_viz_config(config_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Get data visualization configuration."""
    return get_config_section("data_viz", config_path)


def get_cache_config(config_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Get cache configuration."""
    return get_config_section("cache", config_path)


def get_qa_config(config_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Get QA configuration."""
    return get_config_section("qa", config_path)


def get_assets_config(config_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Get assets configuration."""
    return get_config_section("assets", config_path)


def get_paths_config(config_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Get paths configuration."""
    return get_config_section("paths", config_path)


def get_logging_config(config_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Get logging configuration."""
    return get_config_section("logging", config_path)


def get_development_config(config_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Get development configuration."""
    return get_config_section("development", config_path)


def reload_config() -> Dict[str, Any]:
    """Force reload configuration (clears cache)."""
    load_config.cache_clear()
    return load_config()


__all__ = [
    "load_config", "get_config_section",
    "get_render_config", "get_audio_config", "get_timing_config",
    "get_design_config", "get_math_config", "get_icons_config",
    "get_animation_config", "get_transitions_config", "get_data_viz_config",
    "get_cache_config", "get_qa_config", "get_assets_config",
    "get_paths_config", "get_logging_config", "get_development_config",
    "reload_config",
]
