"""Base template interface."""
from __future__ import annotations
from abc import ABC, abstractmethod
from PIL import Image


class BaseThumbnailTemplate(ABC):
    template_id = None
    name = None

    @abstractmethod
    def render(self, canvas, config):
        pass

    def validate(self, config):
        return True
