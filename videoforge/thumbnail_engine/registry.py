"""Template registry."""
from __future__ import annotations
REGISTRY = {}


def register(cls):
    REGISTRY[cls.template_id] = cls
    return cls


def get(template_id):
    if template_id not in REGISTRY:
        raise KeyError(f"Unknown template: {template_id}")
    return REGISTRY[template_id]


def list_templates():
    return sorted(REGISTRY.keys())
