"""Generator entry point."""
from __future__ import annotations
import json
from pathlib import Path
from .config import ThumbnailConfig
from .renderer import Renderer
from .core.export import export_image


def generate_from_config(config_path, out_path=None):
    data = json.loads(Path(config_path).read_text())
    cfg = ThumbnailConfig.from_dict(data)
    img = Renderer().render(cfg)
    if out_path is None:
        out_path = Path("thumbnail.png")
    fmt = cfg.output.format
    q = cfg.output.quality
    export_image(img, out_path, fmt, q)
    return out_path
