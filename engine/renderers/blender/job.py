"""
VideoForge Blender Renderer Adapter - Job Specification

Job specification, manifest, and serialization for Blender rendering.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Union
from pathlib import Path
import json
import hashlib
import uuid
from datetime import datetime

from engine.scene_ir.models import (
    SceneProperties,
    ObjectProperties,
    AnimationTrack,
    Timeline,
    CameraSettings,
    LightSettings,
    MaterialProperties,
    GeometryParameters,
    AssetReference,
    QualityProfile,
    RendererType,
    Vector3,
    Quaternion,
    Transform,
    LightingPreset,
)
from engine.scene_ir.base import SceneGraph, SceneIR


@dataclass
class BlenderJobSpec:
    """Complete Blender job specification."""
    job_id: str
    scene_ir: SceneIR
    quality: QualityProfile = QualityProfile.PRODUCTION
    output_path: str = ""
    frame_start: int = 1
    frame_end: int = 250
    fps: int = 30
    resolution: List[int] = field(default_factory=lambda: [1920, 1080])
    render_engine: str = "CYCLES"  # CYCLES, EEVEE, WORKBENCH
    device: str = "GPU"  # GPU, CPU
    samples: int = 256
    denoiser: str = "OPTIX"  # OPTIX, OPENIMAGEDENOISE, NONE
    file_format: str = "FFMPEG"
    video_codec: str = "H264"
    video_preset: str = "GOOD"
    constant_rate_factor: str = "MEDIUM"
    pixel_format: str = "yuv420p"
    color_space: str = "AgX"
    view_transform: str = "AgX"
    look: str = "None"
    exposure: float = 0.0
    gamma: float = 1.0
    compositor_enabled: bool = True
    motion_blur: bool = False
    motion_blur_shutter: float = 0.5
    use_persistent_data: bool = True
    custom_props: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "job_id": self.job_id,
            "scene": self.scene_ir.scene.model_dump(mode="json"),
            "objects": [obj.model_dump(mode="json") for obj in self.scene_ir.graph.get_all_objects()],
            "timeline": self.scene_ir.timeline.model_dump(mode="json"),
            "quality": self.quality.value,
            "output_path": self.output_path,
            "frame_start": self.frame_start,
            "frame_end": self.frame_end,
            "fps": self.fps,
            "resolution": self.resolution,
            "render_engine": self.render_engine,
            "device": self.device,
            "samples": self.samples,
            "denoiser": self.denoiser,
            "file_format": self.file_format,
            "video_codec": self.video_codec,
            "video_preset": self.video_preset,
            "constant_rate_factor": self.constant_rate_factor,
            "pixel_format": self.pixel_format,
            "color_space": self.color_space,
            "view_transform": self.view_transform,
            "look": self.look,
            "exposure": self.exposure,
            "gamma": self.gamma,
            "compositor_enabled": self.compositor_enabled,
            "motion_blur": self.motion_blur,
            "motion_blur_shutter": self.motion_blur_shutter,
            "use_persistent_data": self.use_persistent_data,
            "custom_props": self.custom_props,
        }

    def to_json(self) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict(), indent=2, default=str)

    def save(self, path: Path) -> None:
        """Save job spec to file."""
        path.write_text(self.to_json(), encoding="utf-8")

    @classmethod
    def from_scene_ir(cls, scene_ir: SceneIR, quality: QualityProfile = QualityProfile.PRODUCTION,
                      output_path: str = "", **overrides) -> "BlenderJobSpec":
        """Create job spec from Scene IR."""
        spec = cls(
            job_id=str(uuid.uuid4()),
            scene_ir=scene_ir,
            quality=quality,
            output_path=output_path,
            frame_end=int(scene_ir.scene.duration * scene_ir.scene.fps),
            fps=scene_ir.scene.fps,
            resolution=scene_ir.scene.resolution,
        )

        # Apply quality settings
        spec.samples = cls._get_samples_for_quality(quality)
        spec.denoiser = cls._get_denoiser_for_quality(quality)

        # Apply overrides
        for key, value in overrides.items():
            if hasattr(spec, key):
                setattr(spec, key, value)

        return spec

    @staticmethod
    def _get_samples_for_quality(quality: QualityProfile) -> int:
        return {
            QualityProfile.PREVIEW: 64,
            QualityProfile.REVIEW: 128,
            QualityProfile.PRODUCTION: 256,
            QualityProfile.MASTER: 512,
        }.get(quality, 256)

    @staticmethod
    def _get_denoiser_for_quality(quality: QualityProfile) -> str:
        return {
            QualityProfile.PREVIEW: "NONE",
            QualityProfile.REVIEW: "OPENIMAGEDENOISE",
            QualityProfile.PRODUCTION: "OPTIX",
            QualityProfile.MASTER: "OPTIX",
        }.get(quality, "OPTIX")


@dataclass
class RenderManifest:
    """Render output manifest."""
    job_id: str
    scene_id: str
    template_id: str
    renderer: str = "blender"
    renderer_version: str = ""
    blender_version: str = ""
    template_version: str = "1.0"
    asset_references: List[Dict[str, Any]] = field(default_factory=list)
    asset_checksums: Dict[str, str] = field(default_factory=dict)
    resolution: List[int] = field(default_factory=lambda: [1920, 1080])
    fps: int = 30
    duration: float = 0.0
    frame_count: int = 0
    render_engine: str = "CYCLES"
    device: str = "GPU"
    samples: int = 256
    denoiser: str = "OPTIX"
    color_management: str = "AgX"
    random_seeds: Dict[str, int] = field(default_factory=dict)
    output_path: str = ""
    output_checksum: str = ""
    render_duration: float = 0.0
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    validation_status: str = "pending"
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return self.__dict__

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)

    def save(self, path: Path) -> None:
        path.write_text(self.to_json(), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "RenderManifest":
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(**data)

    def validate(self) -> bool:
        """Validate manifest integrity."""
        if not self.output_path:
            return False
        path = Path(self.output_path)
        if not path.exists():
            return False
        if self.output_checksum:
            return self._verify_checksum(path)
        return True

    def _verify_checksum(self, path: Path) -> bool:
        """Verify output file checksum."""
        sha256 = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                sha256.update(chunk)
        return sha256.hexdigest() == self.output_checksum


@dataclass
class BlenderJobResult:
    """Result of Blender job execution."""
    job_id: str
    success: bool
    manifest: Optional[RenderManifest] = None
    output_files: List[str] = field(default_factory=list)
    stdout: str = ""
    stderr: str = ""
    duration: float = 0.0
    error_message: str = ""
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "job_id": self.job_id,
            "success": self.success,
            "manifest": self.manifest.to_dict() if self.manifest else None,
            "output_files": self.output_files,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "duration": self.duration,
            "error_message": self.error_message,
            "warnings": self.warnings,
        }


class JobSerializer:
    """Serializes jobs and manifests."""

    @staticmethod
    def serialize_job(job_spec: BlenderJobSpec) -> str:
        return job_spec.to_json()

    @staticmethod
    def deserialize_job(json_str: str) -> BlenderJobSpec:
        data = json.loads(json_str)
        # Note: SceneIR reconstruction would need proper deserialization
        # This is a simplified version
        return BlenderJobSpec(**{k: v for k, v in data.items() if k != "scene_ir"})

    @staticmethod
    def serialize_manifest(manifest: RenderManifest) -> str:
        return manifest.to_json()

    @staticmethod
    def deserialize_manifest(json_str: str) -> RenderManifest:
        data = json.loads(json_str)
        return RenderManifest(**data)


def create_blender_job(scene_ir: SceneIR, output_dir: Path,
                       quality: QualityProfile = QualityProfile.PRODUCTION,
                       **options) -> BlenderJobSpec:
    """Create a Blender job from Scene IR."""
    output_path = str(output_dir / f"{scene_ir.scene.scene_id}.mp4")
    return BlenderJobSpec.from_scene_ir(
        scene_ir=scene_ir,
        quality=quality,
        output_path=output_path,
        **options
    )


def compute_scene_hash(scene_ir: SceneIR) -> str:
    """Compute deterministic hash of scene for caching."""
    data = {
        "scene": scene_ir.scene.model_dump(mode="json"),
        "objects": sorted([obj.model_dump(mode="json") for obj in scene_ir.graph.get_all_objects()],
                         key=lambda x: x["object_id"]),
        "timeline": scene_ir.timeline.model_dump(mode="json"),
    }
    json_str = json.dumps(data, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(json_str.encode()).hexdigest()[:16]


__all__ = [
    "BlenderJobSpec",
    "RenderManifest",
    "BlenderJobResult",
    "JobSerializer",
    "create_blender_job",
    "compute_scene_hash",
]