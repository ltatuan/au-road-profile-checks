"""Check the vertical curves of a design profile given as a list of PVIs."""
from __future__ import annotations

import csv
import math
from collections.abc import Sequence

from . import curves, sight

PASS, REVIEW, FAIL, NO_CURVE = "PASS", "REVIEW", "FAIL", "NO_CURVE"


def read_pvis(path: str) -> list[tuple[float, float, float]]:
    """Read a CSV with columns chainage, level, length (all m). Blank length = no curve."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = {"chainage", "level", "length"} - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"CSV is missing columns: {', '.join(sorted(missing))}")
        rows = []
        for n, r in enumerate(reader, start=2):
            try:
                rows.append((float(r["chainage"]), float(r["level"]), float((r["length"] or "").strip() or 0)))
            except (TypeError, ValueError):
                raise ValueError(f"CSV line {n}: chainage, level and length must be numbers") from None
    return rows


def check_profile(
    pvis: Sequence[tuple[float, float, float]],
    speed: float,
    rt_crest: float = 2.0,
    rt_sag: float = 2.5,
    d: float = 0.36,
    sag: str = "headlight",
    min_length: float = 0.0,
    round_to: float = 5.0,
    k_crest: float | None = None,
    k_sag: float | None = None,
) -> dict:
    """Check every interior PVI.

    Status:
        PASS      K and minimum length are met.
        REVIEW    K is below the minimum, but the curve is shorter than the sight
                  distance and the exact equation still gives enough sight.
        FAIL      K (and sight distance) or minimum length is not met, or curves overlap.
        NO_CURVE  Grade change with no vertical curve.

    min_length comes from your governing standard; no default is assumed.

    k_crest and k_sag replace the calculated minimum, for example when the road
    authority approved a lower value. Affected curves get departure = true.

    K minimums assume level grade. The "sight" result then checks sight distance
    along the profile with grade correction, in both directions. A shortfall of
    5 m or more is FAIL, less is REVIEW: AGRD03 rounds corrected distances to 5 m.
    Zones that overlap a departure curve are listed but do not affect all_pass.
    """
    if len(pvis) < 3:
        raise ValueError("At least 3 PVIs are required")
    if any(not math.isfinite(v) for p in pvis for v in p):
        raise ValueError("PVI values must be finite numbers")
    if any(b[0] <= a[0] for a, b in zip(pvis, pvis[1:])):
        raise ValueError("Chainages must increase")
    if any(p[2] < 0 for p in pvis):
        raise ValueError("Curve lengths must be >= 0")
    if sag not in ("headlight", "comfort"):
        raise ValueError("sag must be 'headlight' or 'comfort'")
    if min_length < 0 or round_to <= 0:
        raise ValueError("min_length must be >= 0 and round_to > 0")
    if any(k is not None and not (math.isfinite(k) and k > 0) for k in (k_crest, k_sag)):
        raise ValueError("k_crest and k_sag must be positive numbers")

    s_crest = curves.stopping_sight_distance(speed, rt_crest, d)
    s_sag = curves.stopping_sight_distance(speed, rt_sag, d)
    # Rounded the same way as the published tables, so a design at the table value passes.
    calc_crest = round(curves.crest_k(s_crest), 1)
    calc_sag = float(round(curves.sag_k_headlight(s_sag) if sag == "headlight" else curves.sag_k_comfort(speed)))

    grades = [100.0 * (b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(pvis, pvis[1:])]
    rows = []
    for i in range(1, len(pvis) - 1):
        ch, _, length = pvis[i]
        g1, g2 = grades[i - 1], grades[i]
        change = abs(g2 - g1)
        if change < 1e-6:
            continue
        kind = "crest" if g2 < g1 else "sag"
        k_calc, k_set = (calc_crest, k_crest) if kind == "crest" else (calc_sag, k_sag)
        k_min = k_calc if k_set is None else k_set
        k = length / change
        notes = []
        if length == 0:
            status = NO_CURVE
            notes.append("grade change with no vertical curve")
        else:
            status = PASS
            if k < k_min - 1e-6:
                s = s_crest if kind == "crest" else s_sag
                sight_ok = (kind == "crest" or sag == "headlight") and length >= curves.length_for_sight(change, s, kind)
                status = REVIEW if sight_ok else FAIL
                notes.append("K below minimum" + ("; sight distance met because S > L" if sight_ok else ""))
            if length < min_length:
                status = FAIL
                notes.append("shorter than minimum length")
        required = max(change * k_min, min_length)
        rows.append({
            "chainage": round(ch, 3), "type": kind,
            "grade_in": round(g1, 3), "grade_out": round(g2, 3), "change": round(change, 3),
            "length": round(length, 3), "k": round(k, 2), "k_min": k_min,
            "k_calculated": k_calc, "departure": k_min < k_calc,
            "length_required": math.ceil(required / round_to - 1e-9) * round_to,
            "status": status, "notes": notes, "_i": i,
        })

    for row in rows:
        i = row.pop("_i")
        start, end = pvis[i][0] - pvis[i][2] / 2, pvis[i][0] + pvis[i][2] / 2
        prev_end = pvis[i - 1][0] + (pvis[i - 1][2] / 2 if i > 1 else 0)
        next_start = pvis[i + 1][0] - (pvis[i + 1][2] / 2 if i + 1 < len(pvis) - 1 else 0)
        if pvis[i][2] and (start < prev_end - 1e-6 or end > next_start + 1e-6):
            row["status"] = FAIL
            row["notes"].append("overlaps the adjacent curve or profile end")

    overlap = any("overlaps" in n for r in rows for n in r["notes"])
    zones, checked = [], {}
    if not overlap:
        departures = [(r["chainage"] - r["length"] / 2, r["chainage"] + r["length"] / 2) for r in rows if r["departure"]]
        kinds = [("stopping", rt_crest)] + ([("headlight", rt_sag)] if sag == "headlight" else [])
        for kind, rt in kinds:
            result = sight.check_sight(pvis, speed, rt, d, kind)
            checked[kind] = result["checked"]
            zones += result["zones"]
        for z in zones:
            ahead = z["required"] if z["direction"] == "increasing" else -z["required"]
            low, high = min(z["from"], z["to"], z["to"] + ahead), max(z["from"], z["to"], z["to"] + ahead)
            z["departure"] = any(low < b and high > a for a, b in departures)
            z["status"] = FAIL if z["shortfall"] >= 5 else REVIEW

    return {
        "speed": speed, "ssd_crest": round(s_crest, 1), "ssd_sag": round(s_sag, 1),
        "sag_criterion": sag, "all_pass": all(r["status"] == PASS for r in rows) and all(z["departure"] for z in zones),
        "curves": rows,
        "sight": {"checked": checked, "zones": zones},
    }
