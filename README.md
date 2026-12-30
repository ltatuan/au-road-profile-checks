# au-road-profile-checks

Checks vertical curves and stopping sight distance on Australian road profiles. Use it from Python, the command line, or an AI coding agent.

It reads a LandXML file exported from Civil 3D or a CSV of PVIs, works out A and K for every curve, and reports which curves fall short and how long they need to be. K is L / A, the same definition Civil 3D uses.

## Quick start

```bash
git clone https://github.com/ltatuan/au-road-profile-checks.git
cd au-road-profile-checks
pip install -e ".[dev]"

rpau k --speed 60
rpau check examples/profile.csv --speed 60
```

### LandXML from Civil 3D

In Civil 3D, use Output > Export to LandXML and select the alignment with its design profile. Then run:

```bash
rpau check alignment.xml --speed 60
rpau check alignment.xml --speed 60 --profile "Main Road/Design"
```

`--profile` is only needed when the file holds more than one design profile. The file must be metric. Asymmetrical and circular vertical curves are rejected, and station equations are ignored.

### CSV

The CSV needs three columns, in metres. A zero or blank `length` means no vertical curve.

```csv
chainage,level,length
0,100.00,0
120,103.60,60
260,100.80,60
400,102.20,0
520,102.80,0
```

The sample file has one grade change with no curve at Ch 400, so the check exits with code 2.

| Status | Meaning |
|---|---|
| `PASS` | K and minimum length are met |
| `REVIEW` | K is below the minimum, but the curve is shorter than the sight distance and the exact equation still gives enough sight |
| `FAIL` | K or minimum length is not met, or curves overlap |
| `NO_CURVE` | Grade change with no vertical curve |

### Sight distance on grades

K minimums assume level grade. A curve can meet the K table and still be short of sight distance on a downgrade, because braking takes longer. For example, a crest at the 80 km/h minimum (K = 29.3) between -2% and -8% needs 131.6 m but gives 114.6 m.

`check` therefore also tests every 5 m along the profile, in both travel directions. The required distance uses the average grade over the braking length, the approach AGRD Part 3 specifies for grade corrections. Results are under `sight`:

- `zones`: where sight distance is short, with the required and available distance. A shortfall of 5 m or more is `FAIL`, less is `REVIEW`. Differences within 1% are ignored.
- `checked`: the chainages covered in each direction. Near the end of the profile a full stopping distance does not fit, so extend the profile past your limit of works.

This is stricter than the usual hand method, which applies one average grade to the whole crest. Expect small `REVIEW` zones on curves designed exactly at the table minimum.

Exit codes: 0 = all pass, 1 = input error, 2 = something needs attention.

## Defaults

| Input | Default | Option |
|---|---|---|
| Deceleration coefficient | 0.36 | `--d` |
| Reaction time, crest | 2.0 s | `--rt-crest` |
| Reaction time, sag | 2.5 s | `--rt-sag` |
| Sag criterion | headlight | `--sag comfort` |
| Minimum curve length | none | `--min-length` |
| Minimum K | calculated from the inputs above | `--k-crest`, `--k-sag` |

Use `--k-crest` and `--k-sag` when the road authority has approved a different K. Curves checked against a K below the calculated minimum are marked `"departure": true`.

**Reaction time differs between states.** Main Roads WA, for example, sets 2.5 s as desirable and treats 2.0 s on rural roads as a departure. Set the values your road authority requires.

## Verification

Equations follow the method in Austroads *Guide to Road Design Part 3*. The tests compare results with K values published by Main Roads Western Australia (supplement to AGRD Part 3, D24#960516, Rev 4E, June 2026).

| Check | Points | Speeds |
|---|---|---|
| Crest K, stopping and approach sight distance (Table 8.7) | 32 | 40-110 km/h |
| Sag K, headlight (Table 8.9.1) | 16 | 40-110 km/h |
| Sag K, comfort at 0.05g (Table 8.9.1) | 4 | 40-70 km/h |

Station-by-station sight distance is tested against the closed-form equations and hand calculations.

Run them with `pytest`.

## Limitations

- Cars on sealed roads only. Trucks need a separate check.
- Sight distance is checked on the vertical profile only. Horizontal curves, cut batters, barriers and vegetation can reduce it further.
- Horizontal curve radius, overtaking and intersection sight distance are not covered.
- This project is not affiliated with or endorsed by Austroads. Austroads tables are not reproduced here; check the current guide and your road authority's supplement.
- This is a calculation aid, not a substitute for engineering judgment or review by a qualified engineer.

## License

[MIT](LICENSE)
