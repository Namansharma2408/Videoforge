"""Central registry for renderer adapters."""
from __future__ import annotations

import importlib
import logging
import pkgutil
from typing import Dict, List, Optional, Type

from .base import RendererAdapter, RendererRegistry as BaseRegistry
from engine.scene_ir.models import RendererType

logger = logging.getLogger(__name__)


class RendererRegistry(BaseRegistry):
    """Lazy registry supporting adapter instances and adapter classes."""

    _adapters: Dict[RendererType, RendererAdapter] = {}
    _adapter_classes: Dict[RendererType, Type[RendererAdapter]] = {}

    @classmethod
    def register_adapter(
        cls,
        adapter_class: Type[RendererAdapter],
        renderer_type: Optional[RendererType] = None,
    ) -> None:
        if not isinstance(adapter_class, type) or not issubclass(adapter_class, RendererAdapter):
            raise TypeError("adapter_class must be a RendererAdapter subclass")
        if renderer_type is None:
            # Avoid requiring Blender to be installed merely to register its adapter.
            renderer_type = getattr(adapter_class, "RENDERER_TYPE", None)
            if renderer_type is None:
                try:
                    renderer_type = adapter_class().renderer_type
                except Exception as exc:
                    logger.warning("Could not determine renderer type for %s: %s", adapter_class, exc)
                    return
        cls._adapter_classes[renderer_type] = adapter_class
        cls._adapters.pop(renderer_type, None)
        logger.info("Registered renderer adapter class: %s", renderer_type.value)

    @classmethod
    def register(cls, adapter: RendererAdapter) -> None:
        if not isinstance(adapter, RendererAdapter):
            raise TypeError("adapter must implement RendererAdapter")
        cls._adapters[adapter.renderer_type] = adapter
        cls._adapter_classes[adapter.renderer_type] = type(adapter)

    @classmethod
    def get_adapter(cls, renderer_type: RendererType) -> Optional[RendererAdapter]:
        adapter = cls._adapters.get(renderer_type)
        if adapter is not None:
            return adapter
        adapter_class = cls._adapter_classes.get(renderer_type)
        if adapter_class is None:
            return None
        try:
            adapter = adapter_class()
        except Exception as exc:
            logger.warning("Could not instantiate %s adapter: %s", renderer_type.value, exc)
            return None
        cls._adapters[renderer_type] = adapter
        return adapter

    @classmethod
    def get(cls, renderer_type: RendererType) -> Optional[RendererAdapter]:
        return cls.get_adapter(renderer_type)

    @classmethod
    def list_available(cls) -> List[RendererType]:
        return sorted(set(cls._adapters) | set(cls._adapter_classes), key=lambda item: item.value)

    @classmethod
    def list_types(cls) -> List[RendererType]:
        return cls.list_available()

    @classmethod
    def is_available(cls, renderer_type: RendererType) -> bool:
        return renderer_type in cls._adapters or renderer_type in cls._adapter_classes

    @classmethod
    def get_capabilities(cls, renderer_type: RendererType):
        adapter = cls.get_adapter(renderer_type)
        return adapter.get_capabilities() if adapter else None

    @classmethod
    def discover_adapters(cls, package: str = "engine.renderers") -> int:
        count = 0
        try:
            pkg = importlib.import_module(package)
            for _, module_name, is_package in pkgutil.iter_modules(pkg.__path__, pkg.__name__ + "."):
                if not is_package and "adapter" in module_name:
                    try:
                        module = importlib.import_module(module_name)
                    except Exception as exc:
                        logger.debug("Could not import adapter module %s: %s", module_name, exc)
                        continue
                    for value in vars(module).values():
                        if (isinstance(value, type) and value is not RendererAdapter
                                and issubclass(value, RendererAdapter)):
                            before = len(cls._adapter_classes)
                            cls.register_adapter(value)
                            count += len(cls._adapter_classes) > before
        except Exception as exc:
            logger.warning("Adapter discovery failed: %s", exc)
        return count


def register(adapter: RendererAdapter) -> None:
    RendererRegistry.register(adapter)


def get(renderer_type: RendererType) -> Optional[RendererAdapter]:
    return RendererRegistry.get_adapter(renderer_type)


def register_adapter(adapter_class: Type[RendererAdapter], renderer_type: Optional[RendererType] = None) -> None:
    RendererRegistry.register_adapter(adapter_class, renderer_type)


def get_adapter(renderer_type: RendererType) -> Optional[RendererAdapter]:
    return RendererRegistry.get_adapter(renderer_type)


def list_types() -> List[RendererType]:
    return RendererRegistry.list_available()


__all__ = ["RendererRegistry", "register", "get", "register_adapter", "get_adapter", "list_types"]
