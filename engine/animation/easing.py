"""
VideoForge Animation Easing Functions

Comprehensive easing functions for smooth animations.
"""

from __future__ import annotations
from typing import Callable, Dict
import math


EasingFunction = Callable[[float], float]


# ============================================================
# BASIC EASING FUNCTIONS
# ============================================================

def linear(t: float) -> float:
    """Linear interpolation."""
    return t


def ease_in_quad(t: float) -> float:
    return t * t


def ease_out_quad(t: float) -> float:
    return 1 - (1 - t) * (1 - t)


def ease_in_out_quad(t: float) -> float:
    return 2 * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 2) / 2


def ease_in_cubic(t: float) -> float:
    return t * t * t


def ease_out_cubic(t: float) -> float:
    return 1 - pow(1 - t, 3)


def ease_in_out_cubic(t: float) -> float:
    return 4 * t * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 3) / 2


def ease_in_quart(t: float) -> float:
    return t * t * t * t


def ease_out_quart(t: float) -> float:
    return 1 - pow(1 - t, 4)


def ease_in_out_quart(t: float) -> float:
    return 8 * t * t * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 4) / 2


def ease_in_quint(t: float) -> float:
    return t * t * t * t * t


def ease_out_quint(t: float) -> float:
    return 1 - pow(1 - t, 5)


def ease_in_out_quint(t: float) -> float:
    return 16 * t * t * t * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 5) / 2


def ease_in_expo(t: float) -> float:
    return 0 if t == 0 else pow(2, 10 * (t - 1))


def ease_out_expo(t: float) -> float:
    return 1 if t == 1 else 1 - pow(2, -10 * t)


def ease_in_out_expo(t: float) -> float:
    if t == 0:
        return 0
    if t == 1:
        return 1
    if t < 0.5:
        return pow(2, 20 * t - 10) / 2
    return (2 - pow(2, -20 * t + 10)) / 2


def ease_in_circ(t: float) -> float:
    return 1 - math.sqrt(1 - t * t)


def ease_out_circ(t: float) -> float:
    return math.sqrt(1 - pow(t - 1, 2))


def ease_in_out_circ(t: float) -> float:
    if t < 0.5:
        return (1 - math.sqrt(1 - pow(2 * t, 2))) / 2
    return (math.sqrt(1 - pow(-2 * t + 2, 2)) + 1) / 2


def ease_in_back(t: float) -> float:
    c1 = 1.70158
    c3 = c1 + 1
    return c3 * t * t * t - c1 * t * t


def ease_out_back(t: float) -> float:
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * pow(t - 1, 3) + c1 * pow(t - 1, 2)


def ease_in_out_back(t: float) -> float:
    c1 = 1.70158
    c2 = c1 * 1.525
    if t < 0.5:
        return (pow(2 * t, 2) * ((c2 + 1) * 2 * t - c2)) / 2
    return (pow(2 * t - 2, 2) * ((c2 + 1) * (t * 2 - 2) + c2) + 2) / 2


def ease_in_elastic(t: float) -> float:
    c4 = (2 * math.pi) / 3
    if t == 0:
        return 0
    if t == 1:
        return 1
    return -pow(2, 10 * t - 10) * math.sin((t * 10 - 10.75) * c4)


def ease_out_elastic(t: float) -> float:
    c4 = (2 * math.pi) / 3
    if t == 0:
        return 0
    if t == 1:
        return 1
    return pow(2, -10 * t) * math.sin((t * 10 - 0.75) * c4) + 1


def ease_in_out_elastic(t: float) -> float:
    c5 = (2 * math.pi) / 4.5
    if t == 0:
        return 0
    if t == 1:
        return 1
    if t < 0.5:
        return -(pow(2, 20 * t - 10) * math.sin((20 * t - 11.125) * c5)) / 2
    return (pow(2, -20 * t + 10) * math.sin((20 * t - 11.125) * c5)) / 2 + 1


def ease_in_bounce(t: float) -> float:
    return 1 - ease_out_bounce(1 - t)


def ease_out_bounce(t: float) -> float:
    n1 = 7.5625
    d1 = 2.75
    if t < 1 / d1:
        return n1 * t * t
    elif t < 2 / d1:
        return n1 * (t - 1.5 / d1) ** 2 + 0.75
    elif t < 2.5 / d1:
        return n1 * (t - 2.25 / d1) ** 2 + 0.9375
    return n1 * (t - 2.625 / d1) ** 2 + 0.984375


def ease_in_out_bounce(t: float) -> float:
    if t < 0.5:
        return (1 - ease_out_bounce(1 - 2 * t)) / 2
    return (1 + ease_out_bounce(2 * t - 1)) / 2


# ============================================================
# SINE EASING
# ============================================================

def ease_in_sine(t: float) -> float:
    return 1 - math.cos(t * math.pi / 2)


def ease_out_sine(t: float) -> float:
    return math.sin(t * math.pi / 2)


def ease_in_out_sine(t: float) -> float:
    return -(math.cos(math.pi * t) - 1) / 2


# ============================================================
# SPRING EASING (custom)
# ============================================================

def spring(t: float, stiffness: float = 170, damping: float = 26) -> float:
    """Spring physics easing."""
    # Based on spring physics
    # x'' + 2*zeta*omega*x' + omega^2*x = 0
    # Solution for underdamped: x(t) = e^(-zeta*omega*t) * (A*cos(omega_d*t) + B*sin(omega_d*t))
    omega = math.sqrt(stiffness)
    zeta = damping / (2 * math.sqrt(stiffness))
    omega_d = omega * math.sqrt(max(0, 1 - zeta * zeta))

    if zeta >= 1:
        # Overdamped
        return 1 - math.exp(-omega * t)
    else:
        # Underdamped
        return 1 - math.exp(-zeta * omega * t) * (math.cos(omega_d * t) + (zeta / math.sqrt(1 - zeta * zeta)) * math.sin(omega_d * t))


def spring_custom(t: float, tension: float = 170, friction: float = 26) -> float:
    """Custom spring with tension and friction (like react-spring)."""
    # Simplified spring simulation
    x = 1.0
    v = 0.0
    dt = 1.0 / 60.0
    steps = int(t / dt) if t > 0 else 1

    for _ in range(steps):
        a = (-tension * x - friction * v)  # F = -kx - cv
        v += a * dt
        x += v * dt

    return 1 - abs(x)


# ============================================================
# STEP EASING
# ============================================================

def step_start(t: float) -> float:
    return 1 if t > 0 else 0


def step_end(t: float) -> float:
    return 1 if t >= 1 else 0


def steps(n: int, start: bool = True) -> EasingFunction:
    """Step easing with n steps."""
    def fn(t: float) -> float:
        if t >= 1:
            return 1
        if t <= 0:
            return 0
        if start:
            return math.floor(t * n) / n
        return math.ceil(t * n) / n
    return fn


# ============================================================
# BEZIER EASING
# ============================================================

def cubic_bezier(x1: float, y1: float, x2: float, y2: float) -> EasingFunction:
    """Cubic bezier easing function."""
    # Solve cubic bezier for y given x
    # Using Newton-Raphson method
    def solve(x: float) -> float:
        if x <= 0:
            return 0
        if x >= 1:
            return 1

        # Initial guess
        t = x
        for _ in range(8):  # Usually converges in 4-5 iterations
            # x(t) = 3(1-t)^2*t*x1 + 3(1-t)*t^2*x2 + t^3
            # dx/dt = 3(1-t)^2*x1 + 6(1-t)*t*(x2-x1) + 3t^2*x2
            omt = 1 - t
            x_t = 3 * omt * omt * t * x1 + 3 * omt * t * t * x2 + t * t * t
            dx_dt = 3 * omt * omt * x1 + 6 * omt * t * (x2 - x1) + 3 * t * t * x2

            if abs(dx_dt) < 1e-6:
                break

            t -= (x_t - x) / dx_dt
            t = max(0, min(1, t))

        # y(t) = 3(1-t)^2*t*y1 + 3(1-t)*t^2*y2 + t^3
        omt = 1 - t
        return 3 * omt * omt * t * y1 + 3 * omt * t * t * y2 + t * t * t

    return solve


# Common bezier presets
EASE = cubic_bezier(0.25, 0.1, 0.25, 1.0)
EASE_IN = cubic_bezier(0.42, 0.0, 1.0, 1.0)
EASE_OUT = cubic_bezier(0.0, 0.0, 0.58, 1.0)
EASE_IN_OUT = cubic_bezier(0.42, 0.0, 0.58, 1.0)

# Material Design
MATERIAL_STANDARD = cubic_bezier(0.4, 0.0, 0.2, 1.0)
MATERIAL_ACCELERATE = cubic_bezier(0.4, 0.0, 1.0, 1.0)
MATERIAL_DECELERATE = cubic_bezier(0.0, 0.0, 0.2, 1.0)

# iOS
IOS_DEFAULT = cubic_bezier(0.42, 0.0, 0.58, 1.0)
IOS_SPRING = cubic_bezier(0.175, 0.885, 0.32, 1.275)


# ============================================================
# EASING REGISTRY
# ============================================================

EASING_FUNCTIONS: Dict[str, EasingFunction] = {
    "linear": linear,
    "ease_in": EASE_IN,
    "ease_out": EASE_OUT,
    "ease_in_out": EASE_IN_OUT,
    "ease_in_quad": ease_in_quad,
    "ease_out_quad": ease_out_quad,
    "ease_in_out_quad": ease_in_out_quad,
    "ease_in_cubic": ease_in_cubic,
    "ease_out_cubic": ease_out_cubic,
    "ease_in_out_cubic": ease_in_out_cubic,
    "ease_in_quart": ease_in_quart,
    "ease_out_quart": ease_out_quart,
    "ease_in_out_quart": ease_in_out_quart,
    "ease_in_quint": ease_in_quint,
    "ease_out_quint": ease_out_quint,
    "ease_in_out_quint": ease_in_out_quint,
    "ease_in_expo": ease_in_expo,
    "ease_out_expo": ease_out_expo,
    "ease_in_out_expo": ease_in_out_expo,
    "ease_in_circ": ease_in_circ,
    "ease_out_circ": ease_out_circ,
    "ease_in_out_circ": ease_in_out_circ,
    "ease_in_back": ease_in_back,
    "ease_out_back": ease_out_back,
    "ease_in_out_back": ease_in_out_back,
    "ease_in_elastic": ease_in_elastic,
    "ease_out_elastic": ease_out_elastic,
    "ease_in_out_elastic": ease_in_out_elastic,
    "ease_in_bounce": ease_in_bounce,
    "ease_out_bounce": ease_out_bounce,
    "ease_in_out_bounce": ease_in_out_bounce,
    "ease_in_sine": ease_in_sine,
    "ease_out_sine": ease_out_sine,
    "ease_in_out_sine": ease_in_out_sine,
    "spring": spring,
    "spring_custom": spring_custom,
    "step_start": step_start,
    "step_end": step_end,
    "ease": EASE,
    "material_standard": MATERIAL_STANDARD,
    "material_accelerate": MATERIAL_ACCELERATE,
    "material_decelerate": MATERIAL_DECELERATE,
    "ios_default": IOS_DEFAULT,
    "ios_spring": IOS_SPRING,
}


def get_easing(name: str) -> EasingFunction:
    """Get easing function by name."""
    return EASING_FUNCTIONS.get(name, linear)


def list_easings() -> list[str]:
    """List all available easing functions."""
    return list(EASING_FUNCTIONS.keys())


__all__ = [
    "EasingFunction", "linear",
    "ease_in_quad", "ease_out_quad", "ease_in_out_quad",
    "ease_in_cubic", "ease_out_cubic", "ease_in_out_cubic",
    "ease_in_quart", "ease_out_quart", "ease_in_out_quart",
    "ease_in_quint", "ease_out_quint", "ease_in_out_quint",
    "ease_in_expo", "ease_out_expo", "ease_in_out_expo",
    "ease_in_circ", "ease_out_circ", "ease_in_out_circ",
    "ease_in_back", "ease_out_back", "ease_in_out_back",
    "ease_in_elastic", "ease_out_elastic", "ease_in_out_elastic",
    "ease_in_bounce", "ease_out_bounce", "ease_in_out_bounce",
    "ease_in_sine", "ease_out_sine", "ease_in_out_sine",
    "spring", "spring_custom",
    "step_start", "step_end", "steps",
    "cubic_bezier",
    "EASE", "EASE_IN", "EASE_OUT", "EASE_IN_OUT",
    "MATERIAL_STANDARD", "MATERIAL_ACCELERATE", "MATERIAL_DECELERATE",
    "IOS_DEFAULT", "IOS_SPRING",
    "EASING_FUNCTIONS", "get_easing", "list_easings",
]
