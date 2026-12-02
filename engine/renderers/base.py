"""
VideoForge Renderer Adapter System - Base Classes

Common interfaces for renderer adapters.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol
from enum import Enum
from pathlib import Path
from abc import ABC, abstractmethod

from engine.scene_ir.models import (
    SceneProperties,
    ObjectProperties,
    AnimationTrack,
    Timeline,
    RendererType,
    QualityProfile,
    AssetReference,
)


class RendererCapability(str, Enum):
    """Renderer capabilities."""
    GEOMETRY_PRIMITIVES = "geometry_primitives"
    GEOMETRY_NODES = "geometry_nodes"
    CUSTOM_MESHES = "custom_meshes"
    MATERIALS_PBR = "materials_pbr"
    MATERIALS_CUSTOM = "materials_custom"
    CAMERA_PERSPECTIVE = "camera_perspective"
    CAMERA_ORTHOGRAPHIC = "camera_orthographic"
    CAMERA_ANIMATION = "camera_animation"
    LIGHTING_PHYSICAL = "lighting_physical"
    LIGHTING_HDRI = "lighting_hdri"
    ANIMATION_KEYFRAME = "animation_keyframe"
    ANIMATION_PROCEDURAL = "animation_procedural"
    PARTICLES = "particles"
    VOLUMETRICS = "volumetrics"
    DEPTH_OF_FIELD = "depth_of_field"
    MOTION_BLUR = "motion_blur"
    RENDER_CYCLES = "render_cycles"
    RENDER_EEVEE = "render_eevee"
    RENDER_WORKBENCH = "render_workbench"
    GPU_CUDA = "gpu_cuda"
    GPU_OPTIX = "gpu_optix"
    GPU_HIP = "gpu_hip"
    GPU_METAL = "gpu_metal"
    CPU_RENDER = "cpu_render"
    OUTPUT_VIDEO = "output_video"
    OUTPUT_IMAGE_SEQUENCE = "output_image_sequence"
    OUTPUT_MULTILAYER = "output_multilayer"
    COMPOSITING = "compositing"
    SCRIPTING = "scripting"
    PYTHON_API = "python_api"


@dataclass
class RendererCapabilities:
    """Renderer capability report."""
    renderer_type: RendererType
    version: str
    supported_capabilities: List[RendererCapability] = field(default_factory=list)
    max_resolution: Tuple[int, int] = (3840, 2160)
    max_fps: int = 120
    supported_formats: List[str] = field(default_factory=list)
    color_spaces: List[str] = field(default_factory=list)
    gpu_backends: List[str] = field(default_factory=list)
    limitations: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RenderJob:
    """Render job specification."""
    job_id: str
    scene_ir_path: str
    output_path: str
    quality: QualityProfile = QualityProfile.PRODUCTION
    frame_range: Optional[Tuple[int, int]] = None
    override_settings: Dict[str, Any] = field(default_factory=dict)
    priority: int = 0
    tags: List[str] = field(default_factory=list)


@dataclass
class RenderResult:
    """Render job result."""
    job_id: str
    success: bool
    output_path: Optional[str] = None
    manifest_path: Optional[str] = None
    duration_seconds: float = 0.0
    error_message: str = ""
    warnings: List[str] = field(default_factory=list)
    stats: Dict[str, Any] = field(default_factory=dict)


class RendererAdapter(ABC):
    """Abstract base class for renderer adapters."""

    @property
    @abstractmethod
    def renderer_type(self) -> RendererType:
        """Return renderer type."""
        pass

    @abstractmethod
    def get_capabilities(self) -> RendererCapabilities:
        """Get renderer capabilities."""
        pass

    @abstractmethod
    def validate_scene(self, scene_ir_path: str) -> ValidationResult:
        """Validate scene for this renderer."""
        pass

    @abstractmethod
    def estimate_render(self, job: RenderJob) -> Dict[str, Any]:
        """Estimate render time and resources."""
        pass

    @abstractmethod
    def prepare_job(self, job: RenderJob) -> str:
        """Prepare render job, return job directory."""
        pass

    @abstractmethod
    def render(self, job_dir: str, job: RenderJob) -> RenderResult:
        """Execute render job."""
        pass

    @abstractmethod
    def cancel(self, job_id: str) -> bool:
        """Cancel running job."""
        pass

    @abstractmethod
    def inspect_output(self, output_path: str) -> Dict[str, Any]:
        """Inspect rendered output."""
        pass

    @abstractmethod
    def cleanup(self, job_dir: str) -> None:
        """Clean up job directory."""
        pass


class ValidationResult:
    """Validation result for scene."""
    def __init__(self, valid: bool = True):
        self.valid = valid
        self.errors: List[str] = []
        self.warnings: List[str] = []

    def add_error(self, message: str) -> None:
        self.valid = False
        self.errors.append(message)

    def add_warning(self, message: str) -> None:
        self.warnings.append(message)


class RendererRegistry:
    """Registry for renderer adapters."""

    _adapters: Dict[RendererType, RendererAdapter] = {}

    @classmethod
    def register(cls, adapter: RendererAdapter) -> None:
        """Register a renderer adapter."""
        cls._adapters[adapter.renderer_type] = adapter

    @classmethod
    def get(cls, renderer_type: RendererType) -> Optional[RendererAdapter]:
        """Get adapter by type."""
        return cls._adapters.get(renderer_type)

    @classmethod
    def list_available(cls) -> List[RendererType]:
        """List available renderers."""
        return list(cls._adapters.keys())

    @classmethod
    def get_best_for_scene(cls, scene_ir_path: str) -> Optional[RendererAdapter]:
        """Get best renderer for a scene (based on validation)."""
        best = None
        best_score = -1
        for adapter in cls._adapters.values():
            result = adapter.validate_scene(scene_ir_path)
            if result.valid:
                score = len(adapter.get_capabilities().supported_capabilities)
                if score > best_score:
                    best_score = score
                    best = adapter
        return best


__all__ = [
    "RendererCapability",
    "RendererCapabilities",
    "RenderJob",
    "RenderResult",
    "RendererAdapter",
    "ValidationResult",
    "RendererRegistry",
]