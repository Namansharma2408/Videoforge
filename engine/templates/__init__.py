"""
VideoForge 3D Template System

Procedural templates for educational 3D animations.
"""

from .base import (
    Template3D,
    TemplateParameter,
    TemplateParameterType,
    TemplateRegistry,
    register_template,
    get_template,
    list_templates,
)
from .geometry import (
    CircleTemplate,
    SphereTemplate,
    CubeTemplate,
    CylinderTemplate,
    TorusTemplate,
)
from .math import (
    FunctionSurfaceTemplate,
    VectorFieldTemplate,
    ParametricCurveTemplate,
)
from .physics import (
    ProjectileMotionTemplate,
    PendulumTemplate,
    SpringTemplate,
    InclinedPlaneTemplate,
)
from .cs import (
    ArrayTemplate,
    LinkedListTemplate,
    BinaryTreeTemplate,
    GraphTemplate,
)

__all__ = [
    "Template3D",
    "TemplateParameter",
    "TemplateParameterType",
    "TemplateRegistry",
    "register_template",
    "get_template",
    "list_templates",
    "CircleTemplate",
    "SphereTemplate",
    "CubeTemplate",
    "CylinderTemplate",
    "TorusTemplate",
    "FunctionSurfaceTemplate",
    "VectorFieldTemplate",
    "ParametricCurveTemplate",
    "ProjectileMotionTemplate",
    "PendulumTemplate",
    "SpringTemplate",
    "InclinedPlaneTemplate",
    "ArrayTemplate",
    "LinkedListTemplate",
    "BinaryTreeTemplate",
    "GraphTemplate",
]