"""Shadow helpers."""
from __future__ import annotations
from PIL import Image, ImageFilter


def drop_shadow(layer: Image.Image, offset=(8, 8), blur=12, color=(0, 0, 0, 180)) -> Image.Image:
    shadow = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    # create alpha mask
    alpha = layer.split()[3]
    shadow.paste(color, mask=alpha)
    shadow = shadow.filter(ImageFilter.GaussianBlur(blur))
    out = Image.new("RGBA", (layer.width+abs(offset[0])+blur*2, layer.height+abs(offset[1])+blur*2), (0,0,0,0))
    out.alpha_composite(shadow, (blur+offset[0], blur+offset[1]))
    out.alpha_composite(layer, (blur, blur))
    return out
