"""Renderer adapters and registry public API."""
from .base import (
    RendererAdapter, RendererType, RendererCapabilities, RenderJob,
    RenderResult, ValidationResult, RendererCapability,
    RendererRegistry as BaseRendererRegistry,
)
from .registry import (
    RendererRegistry, register, get, list_types,
    register_adapter, get_adapter,
)

# Register the Blender adapter class lazily. Import errors are logged rather
# than hiding unrelated renderer functionality.
try:
    from .blender.adapter import BlenderAdapter
    RendererRegistry.register_adapter(BlenderAdapter, RendererType.BLENDER)
except Exception:
    import logging
    logging.getLogger(__name__).exception("Blender adapter registration failed")

ExtendedRendererRegistry = RendererRegistry

__all__ = [
    "RendererAdapter", "RendererType", "RendererCapabilities", "RenderJob",
    "RenderResult", "ValidationResult", "RendererCapability",
    "BaseRendererRegistry", "RendererRegistry", "ExtendedRendererRegistry",
    "register", "get", "list_types", "register_adapter", "get_adapter",
]
