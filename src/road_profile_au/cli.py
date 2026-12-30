"""Command line interface. Prints JSON.

Exit codes: 0 = all curves pass, 1 = input error, 2 = at least one curve needs attention.
"""
from __future__ import annotations

import argparse
import json
import sys

from . import curves, landxml, profile


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="rpau", description="Australian road profile checks. JSON output.")
    sub = p.add_subparsers(dest="cmd", required=True)

    k = sub.add_parser("k", help="SSD and minimum K values for a design speed")
    k.add_argument("--speed", type=float, required=True, help="design speed (km/h)")
    k.add_argument("--rt", type=float, default=2.0, help="reaction time (s)")
    k.add_argument("--d", type=float, default=0.36, help="deceleration coefficient")

    c = sub.add_parser("check", help="check a profile from CSV or LandXML")
    c.add_argument("file", help="CSV (chainage, level, length) or LandXML (.xml)")
    c.add_argument("--profile", help="LandXML profile name, needed if the file has more than one")
    c.add_argument("--speed", type=float, required=True, help="design speed (km/h)")
    c.add_argument("--rt-crest", type=float, default=2.0)
    c.add_argument("--rt-sag", type=float, default=2.5)
    c.add_argument("--d", type=float, default=0.36)
    c.add_argument("--sag", choices=["headlight", "comfort"], default="headlight")
    c.add_argument("--min-length", type=float, default=0.0, help="minimum curve length from your standard (m)")

    c.add_argument("--k-crest", type=float, help="approved crest K, replaces the calculated minimum")
    c.add_argument("--k-sag", type=float, help="approved sag K, replaces the calculated minimum")

    a = p.parse_args(argv)
    try:
        if a.cmd == "k":
            s = curves.stopping_sight_distance(a.speed, a.rt, a.d)
            out = {
                "speed": a.speed, "rt": a.rt, "d": a.d, "ssd": round(s, 1),
                "crest_k": round(curves.crest_k(s), 1),
                "sag_k_headlight": round(curves.sag_k_headlight(s), 1),
                "sag_k_comfort": round(curves.sag_k_comfort(a.speed), 1),
            }
            code = 0
        else:
            if a.file.lower().endswith(".xml"):
                pvis = landxml.read_pvis(a.file, a.profile)
            else:
                pvis = profile.read_pvis(a.file)
            out = profile.check_profile(
                pvis, a.speed, a.rt_crest, a.rt_sag, a.d, a.sag, a.min_length,
                k_crest=a.k_crest, k_sag=a.k_sag,
            )
            code = 0 if out["all_pass"] else 2
    except (ValueError, OSError) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 1
    print(json.dumps(out, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
