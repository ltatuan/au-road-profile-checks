import math

import pytest

from road_profile_au import curves
from road_profile_au.profile import check_profile
from road_profile_au.sight import check_sight, required_distance, surface


def pvis(g1, g2, length, tangent=800):
    z = 100 + g1 * tangent / 100
    return [(0, 100, 0), (tangent, z, length), (2 * tangent, z + g2 * tangent / 100, 0)]


def test_surface_matches_parabola():
    level, grade = surface(pvis(3, -3, 200))
    # Mid-ordinate of the parabola: A*L/800 = 6*200/800 = 1.5 m below the PVI
    assert level(800) == pytest.approx(124 - 1.5)
    assert grade(800) == pytest.approx(0)
    assert level(700) == pytest.approx(121) and level(900) == pytest.approx(121)


def test_required_distance_on_constant_grade():
    # 80 km/h, RT 2.0, d 0.36, -6 %: 44.44 + 6400 / (254*0.30) = 128.4 m (level: 114.4 m)
    level, _ = surface([(0, 100, 0), (1000, 40, 0)])
    need, grade = required_distance(level, 100, 80, 2.0, 0.36)
    assert need == pytest.approx(128.43, abs=0.01) and grade == pytest.approx(-6)


def test_available_crest_sight_matches_formula():
    # S < L on a constant-K crest: S = sqrt(K * 200*(sqrt(1.1)+sqrt(0.2))^2)
    z = check_sight(pvis(4, -4, 160), 80, 2.0)["zones"][0]  # K = 20
    assert z["available"] == pytest.approx(math.sqrt(20 / curves.crest_k(1.0)), abs=0.5)


def test_available_headlight_sight_matches_formula():
    # K = 15: S^2 = K*200*(0.65 + S*tan 1deg)
    b = 15 * 200 * math.tan(math.radians(1))
    s = (b + math.sqrt(b * b + 4 * 15 * 200 * 0.65)) / 2
    z = check_sight(pvis(-5, 5, 150), 80, 2.5, kind="headlight")["zones"][0]
    assert z["available"] == pytest.approx(s, abs=0.5)


def test_downgrade_crest_passes_k_but_fails_sight():
    r = check_profile(pvis(-2, -8, 29.3 * 6), 80)
    z = r["sight"]["zones"]
    assert r["curves"][0]["status"] == "PASS" and r["all_pass"] is False
    assert len(z) == 1 and z[0]["direction"] == "increasing" and z[0]["status"] == "FAIL"
    assert z[0]["shortfall"] == pytest.approx(17, abs=0.5)


def test_directions_mirror():
    a = check_profile(pvis(-2, -8, 176), 80)["sight"]["zones"][0]
    b = check_profile([(1600 - c, z, n) for c, z, n in reversed(pvis(-2, -8, 176))], 80)["sight"]["zones"][0]
    assert b["direction"] == "decreasing"
    assert (a["required"], a["available"]) == (b["required"], b["available"])
    assert b["from"] == pytest.approx(1600 - a["from"])


def test_longer_curve_clears_the_shortfall():
    # K for S = 131.6 m is 131.6^2 / 447.6 = 38.7
    assert check_profile(pvis(-2, -8, 40 * 6), 80)["all_pass"] is True


def test_departure_zone_does_not_affect_all_pass():
    r = check_profile(pvis(3, -3, 30), 50, k_crest=5)
    assert r["all_pass"] is True and r["sight"]["zones"][0]["departure"] is True


def test_grade_break_is_checked():
    assert check_profile(pvis(6, -6, 0), 60)["sight"]["zones"]


def test_short_profile_is_reported_as_unchecked():
    assert check_sight([(0, 1, 0), (20, 1, 0), (40, 1, 0)], 60, 2.0)["checked"] == {"increasing": None, "decreasing": None}


def test_bad_input():
    with pytest.raises(ValueError):
        check_sight(pvis(1, -1, 50), 60, 2.0, kind="overtaking")
