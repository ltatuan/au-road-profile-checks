import json

import pytest

from road_profile_au.cli import main
from road_profile_au.landxml import read_pvis

DESIGN = '<ProfAlign name="{n}"><PVI>0. 100.</PVI><ParaCurve length="45.">200. 106.</ParaCurve>{x}<PVI>400. 100.</PVI></ProfAlign>'


def write(tmp_path, body, unit='<Metric linearUnit="meter"/>', head=""):
    f = tmp_path / "a.xml"
    f.write_text(
        f'<?xml version="1.0"?>{head}<LandXML xmlns="http://www.landxml.org/schema/LandXML-1.2"><Units>{unit}</Units>'
        f'<Alignments><Alignment name="A"><Profile><ProfSurf name="EG"><PntList2D>0 1 2 3</PntList2D></ProfSurf>'
        f"{body}</Profile></Alignment></Alignments></LandXML>",
        encoding="utf-8",
    )
    return str(f)


def design(n="FG", x=""):
    return DESIGN.format(n=n, x=x)


def test_read_and_check(tmp_path, capsys):
    f = write(tmp_path, design())
    assert read_pvis(f) == [(0, 100, 0), (200, 106, 45), (400, 100, 0)]
    assert main(["check", f, "--speed", "50"]) == 0
    assert json.loads(capsys.readouterr().out)["curves"][0]["k"] == 7.5


def test_profile_name(tmp_path):
    f = write(tmp_path, design("One") + design("Two"))
    assert read_pvis(f, "Two") == read_pvis(f, "A/One")
    for name in (None, "Three"):
        with pytest.raises(ValueError, match="'A/One', 'A/Two'"):
            read_pvis(f, name)


@pytest.mark.parametrize("kw,text", [
    ({"unit": '<Imperial linearUnit="foot"/>'}, "meter"),
    ({"body": design(x='<CircCurve length="10" radius="500">300. 103.</CircCurve>')}, "CircCurve"),
    ({"body": design(x="<PVI>300.</PVI>")}, "Cannot read"),
    ({"head": "<!DOCTYPE LandXML>"}, "DTD"),
])
def test_rejected(tmp_path, kw, text):
    with pytest.raises(ValueError, match=text):
        read_pvis(write(tmp_path, **{"body": design(), **kw}))
