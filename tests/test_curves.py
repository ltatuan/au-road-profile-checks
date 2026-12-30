"""Checks against K values published by Main Roads WA (supplement to AGRD03, Rev 4E, June 2026)."""
import pytest

from road_profile_au import curves as c

SPEEDS = [40, 50, 60, 70, 80, 90, 100, 110]
# Table 8.7, d = 0.36, h1 = 1.1 m
CREST = {
    (2.0, 0.2): [3.5, 6.8, 11.8, 19.1, 29.3, 42.9, 60.8, 83.6],
    (2.5, 0.2): [4.6, 8.6, 14.7, 23.3, 35.2, 51.0, 71.4, 97.3],
    (2.0, 0.0): [7.2, 13.8, 24.0, 38.9, 59.5, 87.3, 123.6, 170.0],
    (2.5, 0.0): [9.3, 17.5, 29.8, 47.5, 71.6, 103.8, 145.3, 198.0],
}
# Table 8.9.1, headlight criterion
SAG = {
    (2.0, 0.46): [5, 8, 12, 16, 21, 26, 32, 38],
    (2.5, 0.36): [7, 11, 16, 21, 28, 35, 42, 51],
}
COMFORT = {0.05: [3, 4, 6, 8]}  # 40 to 70 km/h


@pytest.mark.parametrize("rt,h2,v,k", [(rt, h2, v, k) for (rt, h2), ks in CREST.items() for v, k in zip(SPEEDS, ks)])
def test_crest_k(rt, h2, v, k):
    assert c.crest_k(c.stopping_sight_distance(v, rt, 0.36), h2=h2) == pytest.approx(k, abs=0.1)


@pytest.mark.parametrize("rt,d,v,k", [(rt, d, v, k) for (rt, d), ks in SAG.items() for v, k in zip(SPEEDS, ks)])
def test_sag_k_headlight(rt, d, v, k):
    assert c.sag_k_headlight(c.stopping_sight_distance(v, rt, d)) == pytest.approx(k, abs=0.55)


@pytest.mark.parametrize("a,v,k", [(a, v, k) for a, ks in COMFORT.items() for v, k in zip(SPEEDS, ks)])
def test_sag_k_comfort(a, v, k):
    assert c.sag_k_comfort(v, a) == pytest.approx(k, abs=0.5)


def test_ssd_mrwa_rural_guideline():
    # Main Roads WA rural road assessment guideline, Table 1: 100 km/h, RT 2.5 s, d 0.36 -> 179 m
    assert c.stopping_sight_distance(100, 2.5, 0.36) == pytest.approx(179, abs=0.5)


def test_downhill_needs_more_distance():
    assert c.stopping_sight_distance(80, grade=-6) > c.stopping_sight_distance(80)


@pytest.mark.parametrize("kind", ["crest", "sag"])
def test_length_is_continuous_where_s_equals_l(kind):
    s = 100.0
    k = c.crest_k(s) if kind == "crest" else c.sag_k_headlight(s)
    change = s / k  # L = s exactly
    assert c.length_for_sight(change * 0.9999, s, kind) == pytest.approx(c.length_for_sight(change * 1.0001, s, kind), rel=1e-3)


def test_bad_input():
    with pytest.raises(ValueError):
        c.stopping_sight_distance(0)
    with pytest.raises(ValueError):
        c.stopping_sight_distance(80, d=0.05, grade=-6)
