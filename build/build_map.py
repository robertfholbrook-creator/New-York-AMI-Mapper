"""Build the NY AMI map: pull HUD income limits, HUD FMR areas and Census county shapes.

Usage:  python build/build_map.py
Needs:  a HUD USER API token, in the HUD_TOKEN environment variable or in hud_token.txt in the project folder.
        The address the update feed is published at, in the DATA_URL environment variable or build/config.json
        (optional; without it, pages built here use only their saved copy).

Writes:
  docs/ny-ami-data.json  the update feed. Every copy of the map loads it, so publishing a new one updates them all.
  docs/index.html        the map, with a saved copy of the data built in as a fallback.

The GitHub Action in .github/workflows/update-data.yml runs this every week and publishes the result.
If HUD's data fails any check in validate(), the script stops without writing, so the last good data stays live.
"""
import collections
import json
import math
import os
import time
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "build" / "data"
CONFIG = ROOT / "build" / "config.json"
TEMPLATE = ROOT / "src" / "ny-ami-map.template.html"
SITE = ROOT / "docs"
FEED = SITE / "ny-ami-data.json"
PAGE = SITE / "index.html"
NY_COUNTY_COUNT = 62

HUD_API = "https://www.huduser.gov/hudapi/public/"
TIGER = "https://tigerweb.geo.census.gov/arcgis/rest/services/Generalized_ACS2024/State_County/MapServer/"
NYC_AREA = "New York, NY HUD Metro FMR Area"
NAME_SUFFIXES = [" HUD Metro FMR Area", " HUD Income Limit Area", " Statutory Exception Area", " MSA"]
NYC_BOROUGHS = ["36005", "36047", "36061", "36081", "36085"]  # Bronx, Kings, New York, Queens, Richmond
# The NYC area's limits are calculated over all 8 counties of HUD's FMR area. Federal law also has HUD
# publish limits for Westchester and Rockland as if each stood alone; the map keeps those as exceptions.
EXCEPTION_NOTE = ("HUD calculates this area's limits over all of its counties. Federal law also has HUD publish "
                  "limits for Westchester and Rockland as if each county stood alone (42 U.S.C. § 1437a(b)(2)(D)); "
                  "programs located there use those.")


def fetch_json(url, token=None):
    headers = {"User-Agent": "ny-ami-map-builder"}
    if token:
        headers["Authorization"] = "Bearer " + token
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
        return json.load(r)


def cached(name, url):
    """Boundaries rarely change, so keep a local copy."""
    path = CACHE / name
    if not path.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(fetch_json(url)))
    return json.loads(path.read_text())


def tiger_query(layer, where, offset):
    q = (f"query?where={urllib.request.quote(where)}&outFields=GEOID,NAME&returnGeometry=true"
         f"&outSR=4326&maxAllowableOffset={offset}&geometryPrecision=5&f=geojson")
    return TIGER + f"{layer}/" + q


def hud_limits(token):
    """Income limits for every NY county, with retries; HUD allows ~60 requests a minute."""
    counties = fetch_json(HUD_API + "fmr/listCounties/NY", token)
    limits = {}
    for c in counties:
        for attempt in range(4):
            try:
                limits[c["fips_code"]] = fetch_json(HUD_API + "il/data/" + c["fips_code"], token)["data"]
                break
            except Exception as e:  # noqa: BLE001
                print("  retrying", c["county_name"], e)
                time.sleep(10)
        else:
            raise SystemExit("Could not fetch " + c["county_name"])
        time.sleep(1.1)
    return limits


def fmr_areas(token):
    """FMR area name for each NY county (10-digit fips), plus the FMR year."""
    d = fetch_json(HUD_API + "fmr/statedata/NY", token)["data"]
    return {c["fips_code"]: c["metro_name"] for c in d["counties"]}, d["year"]


def rings(geom):
    return geom["coordinates"] if geom["type"] == "Polygon" else [r for p in geom["coordinates"] for r in p]


def seg_distance(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = 0 if dx == dy == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def outer_edge(geoms, tol=0.0008):
    """Outer edge of a set of counties, joined into lines. A border segment is inside the set if another
    county uses it too, or runs along it within tol degrees (generalized shapes don't always match exactly)."""
    segs = [[(tuple(p), tuple(q)) for r in rings(g) for p, q in zip(r, r[1:]) if p != q] for g in geoms]
    used_by = collections.Counter(frozenset(s) for county in segs for s in county)
    edges = []
    for i, county in enumerate(segs):
        others = [s for j, other in enumerate(segs) if j != i for s in other]
        for p, q in county:
            if used_by[frozenset((p, q))] > 1:
                continue
            mid = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
            if min(seg_distance(mid, *o) for o in others) >= tol:
                edges.append((p, q))
    ends = collections.defaultdict(list)
    for i, (a, b) in enumerate(edges):
        ends[a].append(i)
        ends[b].append(i)
    used, lines = set(), []
    for i, (a, b) in enumerate(edges):
        if i in used:
            continue
        used.add(i)
        line = [a, b]
        for forward in (True, False):
            while True:
                p = line[-1] if forward else line[0]
                j = next((j for j in ends[p] if j not in used), None)
                if j is None:
                    break
                used.add(j)
                q = edges[j][1] if edges[j][0] == p else edges[j][0]
                line.append(q) if forward else line.insert(0, q)
        lines.append([list(p) for p in line])
    return {"type": "MultiLineString", "coordinates": lines}


def merge_fmr_areas(areas, fmr):
    """Draw each HUD FMR area as one map area. Where HUD also publishes separate income limits for part
    of one (Westchester and Rockland, by statute), keep those inside it as exceptions."""
    members = collections.defaultdict(list)
    for a in areas:
        members[fmr[a["hudId"]]].append(a)
    merged = []
    for a in areas:
        group = members[fmr[a["hudId"]]]
        if len(group) == 1:
            merged.append(a)
            continue
        if a["name"] != fmr[a["hudId"]]:
            continue  # an exception; folded into the area that carries the FMR area's name
        others = [o for o in group if o is not a]
        a["exceptions"] = [{k: o[k] for k in ("name", "short", "hudId", "mfi", "il30", "il50", "il80", "counties")}
                           for o in others]
        a["counties"] = sorted([c for o in group for c in o["counties"]], key=lambda c: c["name"])
        a["note"] = EXCEPTION_NOTE
        merged.append(a)
    for i, a in enumerate(merged):
        a["id"] = "a" + str(i)
        if a["isNYC"]:
            a["hpdCounties"] = NYC_BOROUGHS
    return merged


def short_name(area_name):
    for s in NAME_SUFFIXES:
        if area_name.endswith(s):
            return area_name[: -len(s)]
    return area_name


def build_areas(limits):
    areas = {}
    for fips10, d in sorted(limits.items()):
        name = d["area_name"]
        a = areas.get(name)
        if a is None:
            a = areas[name] = {
                "id": "a" + str(len(areas)),
                "name": name,
                "short": short_name(name),
                "kind": "Metro area" if d["metro_status"].startswith("1") else "Non-metro county",
                "hudId": fips10,
                "isNYC": name == NYC_AREA,
                "mfi": d["median_income"],
                "il30": [d["extremely_low"][f"il30_p{i}"] for i in range(1, 9)],
                "il50": [d["very_low"][f"il50_p{i}"] for i in range(1, 9)],
                "il80": [d["low"][f"il80_p{i}"] for i in range(1, 9)],
                "counties": [],
            }
        a["counties"].append({"fips": fips10[:5], "name": d["county_name"].replace(", NY", "")})
    return list(areas.values()), next(iter(limits.values()))["year"]


def validate(data, previous):
    """Stop before publishing anything that looks wrong. A failed run keeps last week's data live."""
    problems = []
    fips = [c["fips"] for a in data["areas"] for c in a["counties"]]
    if len(fips) != NY_COUNTY_COUNT or len(set(fips)) != NY_COUNTY_COUNT:
        problems.append(f"expected {NY_COUNTY_COUNT} counties, each in one area; got {len(set(fips))} in {len(fips)} entries")
    for a in data["areas"]:
        for x in [a] + a.get("exceptions", []):
            rows = [x.get(k) for k in ("il30", "il50", "il80")]
            if not all(isinstance(r, list) and len(r) == 8 and all(isinstance(v, (int, float)) and v > 0 for v in r) for r in rows):
                problems.append(f"{x['name']}: a limit is missing or not a positive number")
            elif any(not (rows[0][i] <= rows[1][i] <= rows[2][i]) for i in range(8)):
                problems.append(f"{x['name']}: limits don't rise from 30% to 50% to 80%")
            elif any(rows[1][i] >= rows[1][i + 1] for i in range(7)):
                problems.append(f"{x['name']}: 50% limits don't rise with household size")
            if not 20000 < x["mfi"] < 500000:
                problems.append(f"{x['name']}: median income {x['mfi']} is out of range")
    if previous and int(data["year"]) < int(previous["year"]):
        problems.append(f"HUD year went backward: FY{data['year']} after FY{previous['year']}")
    if problems:
        raise SystemExit("HUD data failed checks; nothing written:\n  " + "\n  ".join(problems))


def settings():
    # strip(): a token pasted into the GitHub secret can pick up a trailing space or line break.
    token_file = ROOT / "hud_token.txt"
    token = (os.environ.get("HUD_TOKEN") or "").strip() or (token_file.read_text().strip() if token_file.exists() else "")
    if not token:
        raise SystemExit("No HUD token. On GitHub, add the HUD_TOKEN repository secret (SETUP.md, step 2); "
                         "on your own computer, put the token in hud_token.txt.")
    config = json.loads(CONFIG.read_text()) if CONFIG.exists() else {}
    return token, os.environ.get("DATA_URL") or config.get("data_url", "")


def main():
    token, data_url = settings()
    print("Fetching HUD income limits for NY counties (about 75 seconds)...")
    limits = hud_limits(token)
    areas, year = build_areas(limits)
    print(f"  FY{year}: {len(limits)} counties in {len(areas)} HUD income limit areas")
    fmr, fmr_year = fmr_areas(token)
    areas = merge_fmr_areas(areas, fmr)
    for a in areas:
        if a.get("exceptions"):
            print(f"  {a['short']}: {len(a['counties'])} counties; separate HUD limits kept for",
                  ", ".join(e["short"] for e in a["exceptions"]))
    print(f"  {len(areas)} map areas (HUD FMR areas)")

    counties = cached("ny_counties_500k.json", tiger_query(11, "STATE='36'", 0.0004))
    county_area = {c["fips"]: a["id"] for a in areas for c in a["counties"]}
    missing = [f["properties"]["GEOID"] for f in counties["features"] if f["properties"]["GEOID"] not in county_area]
    if missing:
        raise SystemExit("Counties on the map with no HUD area: " + ", ".join(missing))
    # The page matches counties to areas by FIPS code, so a regrouped feed still lines up with the shapes saved in old copies.
    for f in counties["features"]:
        f["properties"] = {"fips": f["properties"]["GEOID"]}
    # Areas HUD builds from several counties get a solid outer edge on the map.
    geom = {f["properties"]["fips"]: f["geometry"] for f in counties["features"]}
    for a in areas:
        if len(a["counties"]) > 1:
            a["edge"] = outer_edge([geom[c["fips"]] for c in a["counties"]])
    print(f"  {sum('edge' in a for a in areas)} areas combine several counties")

    previous = json.loads(FEED.read_text(encoding="utf-8")) if FEED.exists() else None
    data = {"year": year, "fmrYear": fmr_year, "areas": areas}
    validate(data, previous)
    # "updated" moves only when HUD's figures change; "checked" records every successful run.
    same = previous and {k: previous.get(k) for k in data} == json.loads(json.dumps(data))
    today = date.today().isoformat()
    data = {"year": year, "fmrYear": fmr_year, "updated": previous["updated"] if same else today,
            "checked": today, "source": "HUD USER API (huduser.gov/hudapi)", "areas": areas}
    print("  HUD figures unchanged since " + data["updated"] if same else "  HUD figures changed; feed updated")

    SITE.mkdir(exist_ok=True)
    FEED.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    # The page's saved copy leaves out "checked", so the page file changes only when HUD's figures do.
    saved = {k: v for k, v in data.items() if k != "checked"}
    page = (TEMPLATE.read_text(encoding="utf-8")
            .replace("/*__AMI_DATA__*/null", json.dumps(saved, separators=(",", ":")))
            .replace("/*__COUNTIES__*/null", json.dumps(counties, separators=(",", ":")))
            .replace("__DATA_URL__", data_url))
    PAGE.write_text(page, encoding="utf-8")
    print(f"Wrote {FEED.relative_to(ROOT)} ({FEED.stat().st_size // 1024} KB) and {PAGE.relative_to(ROOT)} "
          f"({PAGE.stat().st_size // 1024} KB); feed address: {data_url or '(none set; page uses its saved copy)'}")


if __name__ == "__main__":
    main()
