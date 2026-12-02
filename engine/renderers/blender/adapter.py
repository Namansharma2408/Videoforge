"""
VideoForge Blender Renderer Adapter - Main Adapter

Main Blender adapter integrating all components.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Any
from pathlib import Path
import json
import tempfile
import shutil

from engine.renderers.base import (
    RendererAdapter,
    RendererType,
    RendererCapabilities,
    RenderJob,
    RenderResult,
    ValidationResult,
    RendererCapability,
)
from engine.renderers.blender.version import BlenderDetector, BlenderCapabilityChecker, BlenderExecutable
from engine.renderers.blender.process import BlenderProcessManager, BlenderProcessConfig, run_blender_script
from engine.renderers.blender.job import BlenderJobSpec, RenderManifest, BlenderJobResult, create_blender_job
from engine.renderers.blender.scene_factory import generate_blender_script
from engine.scene_ir.base import SceneIR


class BlenderAdapter(RendererAdapter):
    """Blender renderer adapter."""

    def __init__(self, blender_executable: Optional[BlenderExecutable] = None,
                 max_concurrent: int = 1):
        self.blender_exe = blender_executable or BlenderDetector.get_best_blender()
        if not self.blender_exe:
            raise RuntimeError("No valid Blender executable found")

        self.process_manager = BlenderProcessManager(max_concurrent=max_concurrent)
        self._capabilities = BlenderCapabilityChecker.get_capabilities(self.blender_exe.version)

    @property
    def renderer_type(self) -> RendererType:
        return RendererType.BLENDER

    def get_capabilities(self) -> RendererCapabilities:
        return self._capabilities

    def validate_scene(self, scene_ir_path: str) -> ValidationResult:
        """Validate scene for Blender rendering."""
        result = ValidationResult()

        try:
            # Load and validate scene IR
            with open(scene_ir_path, 'r') as f:
                data = json.load(f)

            # Basic validation
            if "scene" not in data:
                result.add_error("Missing scene data")
            if "objects" not in data:
                result.add_warning("No objects in scene")
            if "timeline" not in data:
                result.add_warning("No timeline in scene")

            # Check for unsupported features
            scene = data.get("scene", {})
            if scene.get("renderer") != "blender":
                result.add_warning("Scene renderer not set to blender")

        except Exception as e:
            result.add_error(f"Validation failed: {e}")

        return result

    def estimate_render(self, job: RenderJob) -> Dict[str, Any]:
        """Estimate render time and resources."""
        # Load scene to estimate complexity
        try:
            with open(job.scene_ir_path, 'r') as f:
                data = json.load(f)

            object_count = len(data.get("objects", []))
            frame_count = data.get("timeline", {}).get("duration_frames", 250)
            samples = job.override_settings.get("samples", 256)

            # Rough estimation: ~1 second per frame per 10 objects per 100 samples on GPU
            base_time_per_frame = (object_count / 10) * (samples / 100) * 0.5
            estimated_seconds = frame_count * base_time_per_frame

            return {
                "estimated_duration_seconds": estimated_seconds,
                "estimated_memory_gb": min(8, max(2, object_count * 0.1)),
                "recommended_gpu": True,
                "frame_count": frame_count,
                "object_count": object_count,
            }
        except Exception:
            return {
                "estimated_duration_seconds": 300,
                "estimated_memory_gb": 4,
                "recommended_gpu": True,
            }

    def prepare_job(self, job: RenderJob) -> str:
        """Prepare render job - create job directory and script."""
        # Create job directory
        job_dir = Path(tempfile.mkdtemp(prefix=f"vf_blender_{job.job_id}_"))

        # Load scene IR
        with open(job.scene_ir_path, 'r') as f:
            scene_data = json.load(f)

        # Reconstruct SceneIR (simplified)
        scene_ir = self._load_scene_ir(scene_data)

        # Create Blender job spec
        blender_job = create_blender_job(
            scene_ir=scene_ir,
            output_dir=job_dir,
            quality=job.quality,
            **job.override_settings
        )
        blender_job.output_path = str(job_dir / "output.mp4")

        # Save job spec
        blender_job.save(job_dir / "job_spec.json")

        # Generate Blender script
        script = generate_blender_script(scene_ir, blender_job)
        script_path = job_dir / "render_script.py"
        script_path.write_text(script, encoding="utf-8")

        # Save scene IR for reference
        (job_dir / "scene_ir.json").write_text(json.dumps(scene_data, indent=2))

        return str(job_dir)

    def _load_scene_ir(self, data: Dict) -> SceneIR:
        """Load SceneIR from dictionary (simplified)."""
        # This is a placeholder - full implementation would properly deserialize
        from engine.scene_ir.base import SceneGraph, SceneIR
        from engine.scene_ir.models import SceneProperties, ObjectProperties, AnimationTrack, Timeline

        scene = SceneProperties(**data.get("scene", {}))
        graph = SceneGraph()
        for obj_data in data.get("objects", []):
            obj = ObjectProperties(**obj_data)
            graph.add_object(obj)
        timeline = Timeline(**data.get("timeline", {}))
        return SceneIR(scene=scene, graph=graph, timeline=timeline)

    def render(self, job_dir: str, job: RenderJob) -> RenderResult:
        """Execute render job."""
        job_path = Path(job_dir)
        script_path = job_path / "render_script.py"

        if not script_path.exists():
            return RenderResult(
                job_id=job.job_id,
                success=False,
                error_message="Render script not found",
            )

        # Configure process
        config = BlenderProcessConfig(
            blender_executable=self.blender_exe,
            script_path=script_path,
            working_dir=job_path,
            timeout=job.override_settings.get("timeout", 3600),
        )

        # Start process
        process = self.process_manager.start_render(job.job_id, config)

        # Wait for completion
        result = self.process_manager.wait_for_job(job.job_id, config.timeout)

        # Check output
        output_path = job_path / "output.mp4"
        manifest_path = job_path / "manifest.json"

        success = result.returncode == 0 and output_path.exists()

        # Load manifest if exists
        manifest = None
        if manifest_path.exists():
            try:
                manifest = RenderManifest.load(manifest_path)
            except Exception:
                pass

        if not success and result.timed_out:
            error_msg = "Render timed out"
        elif not success and result.crashed:
            error_msg = f"Blender crashed: {result.stderr[:500]}"
        elif not success:
            error_msg = f"Render failed with code {result.returncode}: {result.stderr[:500]}"
        else:
            error_msg = ""

        return RenderResult(
            job_id=job.job_id,
            success=success,
            output_path=str(output_path) if output_path.exists() else None,
            manifest_path=str(manifest_path) if manifest_path.exists() else None,
            duration_seconds=result.duration,
            error_message=error_msg,
            warnings=[],
            stats={
                "returncode": result.returncode,
                "stdout_lines": len(result.stdout.splitlines()),
                "stderr_lines": len(result.stderr.splitlines()),
            },
        )

    def cancel(self, job_id: str) -> bool:
        """Cancel running job."""
        return self.process_manager.cancel_job(job_id)

    def inspect_output(self, output_path: str) -> Dict[str, Any]:
        """Inspect rendered output."""
        path = Path(output_path)
        if not path.exists():
            return {"error": "Output file not found"}

        import subprocess
        try:
            # Use ffprobe to inspect video
            probe = subprocess.run([
                "ffprobe", "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=codec_name,width,height,r_frame_rate,nb_frames,duration",
                "-of", "json", str(path)
            ], capture_output=True, text=True, check=True)

            info = json.loads(probe.stdout)
            stream = info.get("streams", [{}])[0]

            return {
                "path": str(path),
                "size_bytes": path.stat().st_size,
                "codec": stream.get("codec_name"),
                "width": stream.get("width"),
                "height": stream.get("height"),
                "fps": stream.get("r_frame_rate"),
                "frames": stream.get("nb_frames"),
                "duration": stream.get("duration"),
            }
        except Exception as e:
            return {"error": str(e), "path": str(path), "size_bytes": path.stat().st_size}

    def cleanup(self, job_dir: str) -> None:
        """Clean up job directory."""
        try:
            shutil.rmtree(job_dir, ignore_errors=True)
        except Exception:
            pass


def create_blender_adapter(blender_path: Optional[str] = None,
                           max_concurrent: int = 1) -> BlenderAdapter:
    """Factory function to create Blender adapter."""
    if blender_path:
        exe = BlenderDetector._probe_blender(Path(blender_path))
        if not exe or not exe.is_valid:
            raise ValueError(f"Invalid Blender executable: {blender_path}")
    else:
        exe = None
    return BlenderAdapter(exe, max_concurrent)


__all__ = [
    "BlenderAdapter",
    "create_blender_adapter",
]