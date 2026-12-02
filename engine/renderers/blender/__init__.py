"""
VideoForge Blender Renderer Adapter Package

Blender integration for VideoForge 3D educational animation engine.
"""

from .adapter import BlenderAdapter, create_blender_adapter
from .version import BlenderDetector, BlenderCapabilityChecker, BlenderExecutable, BlenderVersion
from .process import BlenderProcess, BlenderProcessManager, BlenderProcessConfig, ProcessResult, run_blender_script
from .job import BlenderJobSpec, RenderManifest, BlenderJobResult, create_blender_job, compute_scene_hash
from .scene_factory import BlenderSceneFactory, generate_blender_script

__all__ = [
    # Adapter
    "BlenderAdapter",
    "create_blender_adapter",
    # Version detection
    "BlenderDetector",
    "BlenderCapabilityChecker",
    "BlenderExecutable",
    "BlenderVersion",
    # Process management
    "BlenderProcess",
    "BlenderProcessManager",
    "BlenderProcessConfig",
    "ProcessResult",
    "run_blender_script",
    # Job specification
    "BlenderJobSpec",
    "RenderManifest",
    "BlenderJobResult",
    "create_blender_job",
    "compute_scene_hash",
    # Scene factory
    "BlenderSceneFactory",
    "generate_blender_script",
]