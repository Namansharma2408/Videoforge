"""
VideoForge Blender Renderer Adapter - Version Detection

Detects Blender executable and version information.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from pathlib import Path
import subprocess
import re
import platform
import os
import json

from engine.renderers.base import RendererCapability, RendererCapabilities


@dataclass
class BlenderVersion:
    """Blender version information."""
    major: int
    minor: int
    patch: int
    suffix: str = ""

    @property
    def version_string(self) -> str:
        return f"{self.major}.{self.minor}.{self.patch}{self.suffix}"

    @property
    def version_tuple(self) -> Tuple[int, int, int]:
        return (self.major, self.minor, self.patch)

    def __ge__(self, other: "BlenderVersion") -> bool:
        return self.version_tuple >= other.version_tuple

    def __lt__(self, other: "BlenderVersion") -> bool:
        return self.version_tuple < other.version_tuple

    @classmethod
    def parse(cls, version_str: str) -> "BlenderVersion":
        """Parse version string like '4.2.3' or '3.6.5'."""
        # Handle strings like "Blender 4.2.3"
        match = re.search(r'(\d+)\.(\d+)\.(\d+)([a-zA-Z0-9\-]*)', version_str)
        if match:
            return cls(int(match.group(1)), int(match.group(2)), int(match.group(3)), match.group(4))
        # Fallback
        parts = version_str.split('.')
        return cls(int(parts[0]), int(parts[1]) if len(parts) > 1 else 0,
                   int(parts[2]) if len(parts) > 2 else 0)


@dataclass
class BlenderExecutable:
    """Blender executable information."""
    path: Path
    version: BlenderVersion
    python_version: str = ""
    python_path: str = ""
    is_valid: bool = True
    error_message: str = ""

    @property
    def version_string(self) -> str:
        return self.version.version_string


class BlenderDetector:
    """Detects Blender installations."""

    # Common installation paths by platform
    COMMON_PATHS = {
        "linux": [
            "/usr/bin/blender",
            "/usr/local/bin/blender",
            "/opt/blender/blender",
            "/snap/bin/blender",
            "/var/lib/flatpak/exports/bin/org.blender.Blender",
            "~/.local/bin/blender",
            "/Applications/Blender.app/Contents/MacOS/Blender",  # Sometimes on Linux via flatpak
        ],
        "darwin": [
            "/Applications/Blender.app/Contents/MacOS/Blender",
            "/Applications/Blender*.app/Contents/MacOS/Blender",
            "~/Applications/Blender.app/Contents/MacOS/Blender",
            "/usr/local/bin/blender",
            "/opt/homebrew/bin/blender",
        ],
        "windows": [
            "C:\\Program Files\\Blender Foundation\\Blender*.*.*\\blender.exe",
            "C:\\Program Files\\Blender Foundation\\Blender\\blender.exe",
            "C:\\Program Files (x86)\\Blender Foundation\\Blender*.*.*\\blender.exe",
            "C:\\Program Files (x86)\\Blender Foundation\\Blender\\blender.exe",
            "%LOCALAPPDATA%\\Programs\\Blender Foundation\\Blender*.*.*\\blender.exe",
            "%LOCALAPPDATA%\\Programs\\Blender Foundation\\Blender\\blender.exe",
            "%PROGRAMFILES%\\Blender Foundation\\Blender*.*.*\\blender.exe",
        ],
    }

    @classmethod
    def find_blender(cls, preferred_version: Optional[str] = None) -> List[BlenderExecutable]:
        """Find all Blender installations."""
        system = platform.system().lower()
        paths = cls.COMMON_PATHS.get(system, cls.COMMON_PATHS["linux"])

        executables = []
        for path_pattern in paths:
            expanded = cls._expand_path(path_pattern)
            if expanded.is_file() and os.access(expanded, os.X_OK):
                exe = cls._probe_blender(expanded)
                if exe and exe.is_valid:
                    executables.append(exe)
            elif expanded.parent.exists():
                # Check glob patterns
                for match in expanded.parent.glob(expanded.name):
                    if match.is_file() and os.access(match, os.X_OK):
                        exe = cls._probe_blender(match)
                        if exe and exe.is_valid:
                            executables.append(exe)

        # Sort by version (newest first)
        executables.sort(key=lambda e: e.version.version_tuple, reverse=True)

        # Filter by preferred version if specified
        if preferred_version:
            preferred = BlenderVersion.parse(preferred_version)
            executables = [e for e in executables if e.version >= preferred]

        return executables

    @classmethod
    def _expand_path(cls, path: str) -> Path:
        """Expand environment variables and user home."""
        path = os.path.expandvars(path)
        path = os.path.expanduser(path)
        return Path(path)

    @classmethod
    def _probe_blender(cls, path: Path) -> Optional[BlenderExecutable]:
        """Probe Blender executable for version and Python info."""
        try:
            # Get version
            result = subprocess.run(
                [str(path), "--version"],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode != 0:
                return BlenderExecutable(path=path, version=BlenderVersion(0, 0, 0),
                                       is_valid=False, error_message="Version check failed")

            version_str = result.stdout.strip()
            version = BlenderVersion.parse(version_str)

            # Get Python version
            python_version = ""
            python_path = ""
            try:
                py_result = subprocess.run(
                    [str(path), "--python-expr", "import sys; print(sys.version); print(sys.executable)"],
                    capture_output=True, text=True, timeout=10
                )
                if py_result.returncode == 0:
                    lines = py_result.stdout.strip().split('\n')
                    if len(lines) >= 2:
                        python_version = lines[0]
                        python_path = lines[1]
            except Exception:
                pass

            return BlenderExecutable(
                path=path,
                version=version,
                python_version=python_version,
                python_path=python_path,
                is_valid=True,
            )
        except subprocess.TimeoutExpired:
            return BlenderExecutable(path=path, version=BlenderVersion(0, 0, 0),
                                   is_valid=False, error_message="Timeout")
        except Exception as e:
            return BlenderExecutable(path=path, version=BlenderVersion(0, 0, 0),
                                   is_valid=False, error_message=str(e))

    @classmethod
    def get_best_blender(cls, min_version: str = "3.0") -> Optional[BlenderExecutable]:
        """Get best available Blender meeting minimum version."""
        min_ver = BlenderVersion.parse(min_version)
        executables = cls.find_blender()
        for exe in executables:
            if exe.version >= min_ver:
                return exe
        return None


class BlenderCapabilityChecker:
    """Checks Blender capabilities for a specific version."""

    # Capability matrix by version
    CAPABILITY_MATRIX = {
        (3, 0): {
            RendererCapability.RENDER_CYCLES: True,
            RendererCapability.RENDER_EEVEE: True,
            RendererCapability.GEOMETRY_NODES: True,
            RendererCapability.GPU_CUDA: True,
            RendererCapability.GPU_OPTIX: True,
            RendererCapability.COMPOSITING: True,
            RendererCapability.SCRIPTING: True,
            RendererCapability.PYTHON_API: True,
        },
        (3, 6): {
            RendererCapability.RENDER_CYCLES: True,
            RendererCapability.RENDER_EEVEE: True,
            RendererCapability.RENDER_WORKBENCH: True,
            RendererCapability.GEOMETRY_NODES: True,
            RendererCapability.GPU_CUDA: True,
            RendererCapability.GPU_OPTIX: True,
            RendererCapability.GPU_HIP: True,
            RendererCapability.GPU_METAL: True,
            RendererCapability.COMPOSITING: True,
            RendererCapability.SCRIPTING: True,
            RendererCapability.PYTHON_API: True,
        },
        (4, 0): {
            RendererCapability.RENDER_CYCLES: True,
            RendererCapability.RENDER_EEVEE: True,
            RendererCapability.RENDER_WORKBENCH: True,
            RendererCapability.GEOMETRY_NODES: True,
            RendererCapability.GPU_CUDA: True,
            RendererCapability.GPU_OPTIX: True,
            RendererCapability.GPU_HIP: True,
            RendererCapability.GPU_METAL: True,
            RendererCapability.COMPOSITING: True,
            RendererCapability.SCRIPTING: True,
            RendererCapability.PYTHON_API: True,
            RendererCapability.VOLUMETRICS: True,
            RendererCapability.MOTION_BLUR: True,
        },
        (4, 2): {
            RendererCapability.RENDER_CYCLES: True,
            RendererCapability.RENDER_EEVEE: True,
            RendererCapability.RENDER_WORKBENCH: True,
            RendererCapability.GEOMETRY_NODES: True,
            RendererCapability.GPU_CUDA: True,
            RendererCapability.GPU_OPTIX: True,
            RendererCapability.GPU_HIP: True,
            RendererCapability.GPU_METAL: True,
            RendererCapability.COMPOSITING: True,
            RendererCapability.SCRIPTING: True,
            RendererCapability.PYTHON_API: True,
            RendererCapability.VOLUMETRICS: True,
            RendererCapability.MOTION_BLUR: True,
            RendererCapability.DEPTH_OF_FIELD: True,
        },
    }

    @classmethod
    def get_capabilities(cls, version: BlenderVersion) -> RendererCapabilities:
        """Get capabilities for Blender version."""
        caps = RendererCapabilities(
            renderer_type="blender",
            version=version.version_string,
        )

        # Find matching capability set
        for (major, minor), cap_dict in sorted(cls.CAPABILITY_MATRIX.items()):
            if version.major > major or (version.major == major and version.minor >= minor):
                caps.supported_capabilities = [c for c, v in cap_dict.items() if v]

        # Add GPU backends based on platform
        import platform
        system = platform.system().lower()
        if system == "linux":
            caps.gpu_backends = ["CUDA", "OptiX", "HIP"]
        elif system == "darwin":
            caps.gpu_backends = ["Metal"]
        elif system == "windows":
            caps.gpu_backends = ["CUDA", "OptiX", "HIP"]

        # Standard formats
        caps.supported_formats = ["PNG", "JPEG", "OPEN_EXR", "TIFF", "WEBP", "FFmpeg"]
        caps.color_spaces = ["sRGB", "Filmic", "AgX", "Raw", "Linear"]
        caps.max_resolution = (3840, 2160)
        caps.max_fps = 120

        return caps

    @classmethod
    def check_extension(cls, blender_path: Path, extension_name: str) -> bool:
        """Check if Blender extension is available."""
        try:
            result = subprocess.run(
                [str(blender_path), "--python-expr",
                 f"import bpy; print({extension_name} in bpy.context.preferences.addons)"],
                capture_output=True, text=True, timeout=15
            )
            return "True" in result.stdout
        except Exception:
            return False


__all__ = [
    "BlenderVersion",
    "BlenderExecutable",
    "BlenderDetector",
    "BlenderCapabilityChecker",
]