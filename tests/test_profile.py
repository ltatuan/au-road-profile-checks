import json

import pytest

from road_profile_au.cli import main
from road_profile_au.profile import check_profile


def one(length, g1=3.0, g2=-3.0, **kw):
    """Single PVI at Ch 200 between two 200 m grades."""
    pvis = [(0, 100, 0), (200, 100 + 2 * g1, length), (400, 100 + 2 * g1 + 2 * g2, 0)]
    return check_profile(pvis, 50, **kw)["curves"][0]


def test_crest_pass_at_table_value():
    r = one(6.8 * 6)
    assert (r["type"], r["k_min"], r["status"], r["length_required"]) == ("crest", 6.8, "PASS", 45)


def test_crest_fail():
    assert one(10)["status"] == "FAIL"


def test_crest_review_when_sight_exceeds_length():
    # A = 6 %, SSD = 55.1 m: 2S - C/A = 110.25 - 447.6/6 = 35.6 m < L = 38 m < 6.8 * 6 = 40.8 m
    assert one(38)["status"] == "REVIEW"


def test_sag_uses_headlight_or_comfort():
    assert one(66, -3, 3)["k_min"] == 11 and one(66, -3, 3)["status"] == "PASS"
    assert one(24, -3, 3, sag="comfort")["status"] == "PASS"


def test_min_length():
    assert one(45, min_length=50)["status"] == "FAIL"


def test_no_curve():
    assert one(0)["status"] == "NO_CURVE"


def test_overlap():
    pvis = [(0, 100, 0), (100, 103, 120), (150, 102, 80), (300, 103, 0)]
    assert all("overlap" in " ".join(r["notes"]) for r in check_profile(pvis, 40)["curves"])


def test_straight_grade_is_skipped():
    assert check_profile([(0, 100, 0), (100, 101, 0), (200, 102, 0)], 50)["curves"] == []


def test_chainage_order():
    with pytest.raises(ValueError):
        check_profile([(0, 1, 0), (50, 1, 0), (50, 2, 0)], 50)


def test_cli_exit_codes(tmp_path, capsys):
    f = tmp_path / "p.csv"
    f.write_text("chainage,level,length\n0,100,0\n200,106,45\n400,100,\n")
    assert main(["check", str(f), "--speed", "50"]) == 0
    assert json.loads(capsys.readouterr().out)["all_pass"] is True
    assert main(["check", str(f), "--speed", "80"]) == 2
    f.write_text("station,level\n0,1\n")
    assert main(["check", str(f), "--speed", "50"]) == 1


def test_approved_k_is_marked_as_departure():
    r = one(30, k_crest=5)
    assert (r["status"], r["departure"], r["k_calculated"], r["length_required"]) == ("PASS", True, 6.8, 30)
    assert one(45)["departure"] is False


def test_bad_approved_k():
    with pytest.raises(ValueError):
        one(30, k_crest=0)
