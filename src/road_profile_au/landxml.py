"""Read design profiles from a LandXML 1.x file, for example a Civil 3D export."""
from __future__ import annotations

import xml.etree.ElementTree as ET


def _tag(element: ET.Element) -> str:
    return element.tag.split("}")[-1]


def read_profiles(path: str) -> list[dict]:
    """Return every design profile as {"name": "alignment/profile", "nodes": [...]}.

    Only metric files are accepted. Values are never converted.
    """
    with open(path, "rb") as f:
        raw = f.read()
    if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
        raise ValueError("LandXML files with a DTD are not supported")
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as e:
        raise ValueError(f"Not a valid XML file: {e}") from None
    if _tag(root) != "LandXML":
        raise ValueError("Not a LandXML file")
    unit = next((u.get("linearUnit") for e in root if _tag(e) == "Units" for u in e), None)
    if unit != "meter":
        raise ValueError(f"LandXML linear unit must be meter, got {unit}")
    return [
        {"name": f"{a.get('name', '')}/{p.get('name', '')}", "nodes": list(p)}
        for a in root.iter() if _tag(a) == "Alignment"
        for p in a.iter() if _tag(p) == "ProfAlign"
    ]


def read_pvis(path: str, name: str | None = None) -> list[tuple[float, float, float]]:
    """Read one design profile as (chainage, level, curve length) tuples.

    name is "alignment/profile", or the profile name alone if it is unique.
    Station equations are ignored: chainages are used as stored in the file.
    """
    found = read_profiles(path)
    if name is not None:
        matches = [p for p in found if p["name"] == name] or [p for p in found if p["name"].endswith("/" + name)]
    else:
        matches = found
    if len(matches) != 1:
        listed = ", ".join(repr(p["name"]) for p in found) or "none"
        raise ValueError(f"Choose one design profile by name. Profiles in this file: {listed}")

    pvis = []
    for node in matches[0]["nodes"]:
        tag = _tag(node)
        if tag == "Feature":
            continue
        if tag not in ("PVI", "ParaCurve"):
            raise ValueError(f"Unsupported vertical element {tag}; only PVI and symmetrical ParaCurve are supported")
        try:
            chainage, level = (float(v) for v in (node.text or "").split())
            length = float(node.get("length", "")) if tag == "ParaCurve" else 0.0
        except ValueError:
            raise ValueError(f"Cannot read {tag} number {len(pvis) + 1} in {matches[0]['name']!r}") from None
        pvis.append((chainage, level, length))
    return pvis
