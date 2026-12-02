"""Background builders with premium look."""
from __future__ import annotations
from PIL import Image, ImageDraw, ImageFilter
import numpy as np
import random
from .gradients import linear_gradient, radial_gradient
from .color import to_rgb


def build_background(w, h, bg="#080A10", accent="#FF244F", grid=True, particles=True, glow=True, vignette=True):
    # base gradient
    img = linear_gradient(w, h, bg, "#10131D", "vertical").convert("RGBA")
    if glow:
        rg = radial_gradient(w, h, (int(w*0.78), int(h*0.32)), int(w*0.55), accent, bg)
        img = Image.blend(img, rg.convert("RGBA"), 0.28)
    # secondary cool glow
    rg2 = radial_gradient(w, h, (int(w*0.2), int(h*0.8)), int(w*0.4), "#1a1f3a", bg)
    img = Image.blend(img, rg2.convert("RGBA"), 0.35)
    if grid:
        grid_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        gd = ImageDraw.Draw(grid_layer)
        step = 80
        for x in range(0, w, step):
            gd.line([(x, 0), (x, h)], fill=(255, 255, 255, 6), width=1)
        for y in range(0, h, step):
            gd.line([(0, y), (w, y)], fill=(255, 255, 255, 6), width=1)
        img = Image.alpha_composite(img, grid_layer)
    if particles:
        part = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        pd = ImageDraw.Draw(part)
        random.seed(11)
        for _ in range(120):
            x = random.randint(0, w); y = random.randint(0, h); r = random.choice([1, 2])
            a = random.randint(15, 70)
            pd.ellipse((x, y, x + r, y + r), fill=(255, 90, 120, a))
        img = Image.alpha_composite(img, part)
    if vignette:
        # darken edges
        vig = Image.new("L", (w, h), 0)
        vd = ImageDraw.Draw(vig)
        # radial-ish via concentric rects
        for i in range(40):
            alpha = int(180 * (i / 40))
            vd.rectangle((i, i, w - i, h - i), outline=alpha)
        vig = vig.filter(ImageFilter.GaussianBlur(60))
        # apply as alpha darkening
        dark = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        dd = ImageDraw.Draw(dark)
        # convert vig to mask
        vig_rgb = Image.merge("RGB", (vig, vig, vig))
        # blend dark over
        img = Image.composite(Image.blend(img.convert("RGB"), Image.new("RGB", (w, h), (0, 0, 0)), 0.0), img.convert("RGB"), vig)
        img = img.convert("RGBA")
    return img
