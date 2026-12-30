"""Station-by-station sight distance along a profile, corrected for grade.

At each station, in both travel directions, the required stopping sight distance
uses the average grade over the braking length, as AGRD03 specifies for grade
corrections. It is compared with the sight distance the profile actually gives:

    stopping   1.1 m eye height to a 0.2 m object
    headlight  0.65 m lamp height, beam 1 degree above the local grade

Only the vertical profile is considered.
"""
from __future__ import annotations

import math
from collections.abc import Callable, Sequence

from . import curves

Pvis = Sequence[tuple[float, float, float]]


def surface(pvis: Pvis) -> tuple[Callable[[float], float], Callable[[float], float]]:
    """Return level(x) in m and grade(x) in m/m for tangents and symmetrical parabolas."""
    grades = [(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(pvis, pvis[1:])]

    def locate(x: float) -> tuple[float, float]:
        for i in range(1, len(pvis) - 1):
            ch, z, length = pvis[i]
            if length and abs(x - ch) <= length / 2:
                g1, g2, t = grades[i - 1], grades[i], x - (ch - length / 2)
                return z - g1 * length / 2 + g1 * t + (g2 - g1) * t * t / (2 * length), g1 + (g2 - g1) * t / length
        i = next((n for n in range(len(grades)) if x <= pvis[n + 1][0]), len(grades) - 1)
        return pvis[i][1] + grades[i] * (x - pvis[i][0]), grades[i]

    return (lambda x: locate(x)[0]), (lambda x: locate(x)[1])


def required_distance(level: Callable[[float], float], x: float, speed: float, rt: float, d: float) -> tuple[float, float]:
    """SSD (m) from station x towards increasing x, and the average braking grade (%)."""
    start = x + rt * speed / 3.6
    grade = 0.0
    for _ in range(100):
        total = curves.stopping_sight_distance(speed, rt, d, grade)
        braking = total - rt * speed / 3.6
        new = 100.0 * (level(start + braking) - level(start)) / braking
        if abs(new - grade) < 1e-6:
            break
        grade = (grade + new) / 2
    return total, grade


def _available(z: list[float], i: int, slope: float, limit: float, kind: str) -> float:
    """Sight distance from grid point i (1 m grid), or inf if not blocked before limit."""
    eye = z[i] + (curves.EYE_HEIGHT if kind == "stopping" else curves.HEADLIGHT_HEIGHT)
    beam = slope + math.tan(math.radians(curves.BEAM_ANGLE))
    highest, last = -math.inf, None
    for s in range(1, min(math.ceil(limit) + 1, len(z) - i)):
        ground = z[i + s]
        if kind == "stopping":
            highest = max(highest, (ground - eye) / s)
            clear = ground + curves.OBJECT_HEIGHT - eye - highest * s
        else:
            clear = eye + beam * s - ground
        if clear < 0:
            return s - 1 + (last / (last - clear) if last is not None else 0.0)
        last = clear
    return math.inf


def _one_way(pvis: Pvis, speed: float, rt: float, d: float, kind: str, tolerance: float, step: int) -> tuple[list[dict], float]:
    level, grade_at = surface(pvis)
    origin, end = pvis[0][0], pvis[-1][0]
    z = [level(origin + n) for n in range(int(end - origin) + 1)]
    short, checked_to = [], origin
    for i in range(0, len(z), step):
        x = origin + i
        need, avg = required_distance(level, x, speed, rt, d)
        if x + need > end:
            break
        checked_to = x
        have = _available(z, i, grade_at(x), need, kind)
        if have < need * (1 - tolerance):
            short.append({"x": x, "need": need, "have": have, "grade": avg})
    return short, checked_to


def check_sight(pvis: Pvis, speed: float, rt: float, d: float = 0.36, kind: str = "stopping",
                tolerance: float = 0.01, step: int = 5) -> dict:
    """Find zones where sight distance is short, for both travel directions.

    Returns {"checked": {direction: [from, to] or None}, "zones": [...]}. The end of
    the profile, where a full stopping distance does not fit, is not checked.
    """
    if kind not in ("stopping", "headlight"):
        raise ValueError("kind must be 'stopping' or 'headlight'")
    if not 0 <= tolerance < 1 or step < 1:
        raise ValueError("tolerance must be within [0, 1) and step >= 1")
    checked, zones = {}, []
    for name, sign in (("increasing", 1), ("decreasing", -1)):
        way = list(pvis) if sign == 1 else [(-c, z, length) for c, z, length in reversed(pvis)]
        short, to = _one_way(way, speed, rt, d, kind, tolerance, step)
        checked[name] = [round(way[0][0] * sign, 3), round(to * sign, 3)] if to > way[0][0] else None
        groups: list[list[dict]] = []
        for p in short:
            if groups and p["x"] - groups[-1][-1]["x"] <= step + 1e-6:
                groups[-1].append(p)
            else:
                groups.append([p])
        for g in groups:
            w = max(g, key=lambda p: p["need"] - p["have"])
            zones.append({
                "kind": kind, "direction": name,
                "from": round(g[0]["x"] * sign, 1) + 0.0, "to": round(g[-1]["x"] * sign, 1) + 0.0,
                "worst_at": round(w["x"] * sign, 1) + 0.0,
                "required": round(w["need"], 1), "available": round(w["have"], 1),
                "shortfall": round(w["need"] - w["have"], 1), "braking_grade": round(w["grade"], 2),
            })
    return {"checked": checked, "zones": zones}
