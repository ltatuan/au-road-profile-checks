"""Stopping sight distance and vertical curve K values.

Units: metres, km/h, seconds. Grades and grade changes are in percent.
K = L / A, the same definition Civil 3D uses.

Method: Austroads Guide to Road Design Part 3 (AGRD03). Results are tested
against K values published by Main Roads Western Australia in its supplement
to AGRD03 (D24#960516, Rev 4E, June 2026), Tables 8.7 and 8.9.1.
"""
from __future__ import annotations

import math

G = 9.81
EYE_HEIGHT = 1.1  # m, car driver
OBJECT_HEIGHT = 0.2  # m, stationary object on road
HEADLIGHT_HEIGHT = 0.65  # m
BEAM_ANGLE = 1.0  # degrees upward


def _positive(**kwargs: float) -> None:
    for name, value in kwargs.items():
        if not (math.isfinite(value) and value > 0):
            raise ValueError(f"{name} must be a positive number, got {value!r}")


def stopping_sight_distance(speed: float, rt: float = 2.0, d: float = 0.36, grade: float = 0.0) -> float:
    """Car SSD (m) = RT*V/3.6 + V^2 / (254*(d + 0.01*grade)). Downhill grade is negative."""
    _positive(speed=speed, rt=rt, d=d)
    net = d + 0.01 * grade
    if net <= 0:
        raise ValueError("Grade is too steep for this deceleration coefficient")
    return rt * speed / 3.6 + speed**2 / (254.0 * net)


def _crest_constant(h1: float, h2: float) -> float:
    if h1 <= 0 or h2 < 0:
        raise ValueError("h1 must be > 0 and h2 must be >= 0")
    return 200.0 * (math.sqrt(h1) + math.sqrt(h2)) ** 2


def _sag_constant(s: float) -> float:
    return 200.0 * (HEADLIGHT_HEIGHT + s * math.tan(math.radians(BEAM_ANGLE)))


def crest_k(s: float, h1: float = EYE_HEIGHT, h2: float = OBJECT_HEIGHT) -> float:
    """Crest K for sight distance s when s < L: s^2 / (200*(sqrt(h1) + sqrt(h2))^2)."""
    _positive(s=s)
    return s**2 / _crest_constant(h1, h2)


def sag_k_headlight(s: float) -> float:
    """Sag K for headlight sight distance s when s < L: s^2 / (200*(h + s*tan(q)))."""
    _positive(s=s)
    return s**2 / _sag_constant(s)


def sag_k_comfort(speed: float, a_g: float = 0.05) -> float:
    """Sag K for a vertical acceleration limit of a_g * g: V^2 / (1296*a)."""
    _positive(speed=speed, a_g=a_g)
    return speed**2 / (1296.0 * a_g * G)


def length_for_sight(change: float, s: float, kind: str) -> float:
    """Exact curve length (m) giving sight distance s. Covers both s < L and s > L."""
    _positive(change=change, s=s)
    if kind not in ("crest", "sag"):
        raise ValueError("kind must be 'crest' or 'sag'")
    c = _crest_constant(EYE_HEIGHT, OBJECT_HEIGHT) if kind == "crest" else _sag_constant(s)
    length = change * s**2 / c
    return length if length >= s else max(0.0, 2.0 * s - c / change)
