"""Color utilities."""
from __future__ import annotations
import colorsys
from typing import Tuple, Union

Color = Union[str, Tuple[int, int, int], Tuple[int, int, int, int]]

PALETTE = {
    "bg_main": "#080A10",
    "bg_secondary": "#10131D",
    "card_bg": "#171B27",
    "primary_red": "#FF244F",
    "dark_red": "#A70F32",
    "white": "#FFFFFF",
    "secondary_text": "#A0A7B5",
    "muted_text": "#697386",
    "cyan": "#38D9FF",
    "purple": "#A78BFA",
    "yellow": "#FFC857",
    "green": "#39D98A",
}


def hex_to_rgb(hexcolor: str) -> Tuple[int, int, int]:
    h = hexcolor.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def to_rgb(color: Color) -> Tuple[int, int, int]:
    if isinstance(color, str):
        return hex_to_rgb(color)
    return tuple(color[:3])


def to_rgba(color: Color, alpha: int = 255) -> Tuple[int, int, int, int]:
    rgb = to_rgb(color)
    return (rgb[0], rgb[1], rgb[2], alpha)


def blend(c1: Color, c2: Color, t: float) -> Tuple[int, int, int]:
    r1 = to_rgb(c1); r2 = to_rgb(c2)
    return (int(r1[0] + (r2[0]-r1[0])*t),
            int(r1[1] + (r2[1]-r1[1])*t),
            int(r1[2] + (r2[2]-r1[2])*t))


def with_alpha(color: Color, alpha: int) -> Tuple[int, int, int, int]:
    return to_rgba(color, alpha)
