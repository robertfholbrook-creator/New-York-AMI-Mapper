# Data sources and the HUD USER API

This page covers where the map's data comes from, how `build/build_map.py` uses it, and the format of the feed the map loads.

## HUD USER API

HUD publishes income limits and Fair Market Rents through the [HUD USER API](https://www.huduser.gov/portal/dataset/fmr-api.html).

- **Base address:** `https://www.huduser.gov/hudapi/public/`
- **Access token:** free. Register at HUD USER and create a token on the API page. Send it with each request as the header `Authorization: Bearer YOUR-TOKEN`.
- **Request limit:** about 60 requests a minute per token. The script waits 1.1 seconds between requests, so one full run takes about 75 seconds.
- **Year:** without a `year` parameter, each endpoint returns HUD's latest year. The script relies on this, so it switches to the new year as soon as HUD publishes it.

### Endpoints the script calls

Each run makes 64 requests: one county list, one income-limit request per county (62), and one Fair Market Rent request for the state.

**1. List of counties.** `GET fmr/listCounties/NY`

Returns New York's 62 counties. The script uses each county's `fips_code`: a 10-digit code made of the 5-digit county FIPS plus `99999`. For example, `3600199999` is Albany County.

**2. Income limits for each county.** `GET il/data/{fips_code}`, for example `il/data/3600199999`

The fields the script reads from `data`:

| Field | Meaning | Example (Albany County, FY2026) |
| --- | --- | --- |
| `year` | HUD fiscal year of the limits | `"2026"` |
| `area_name` | The HUD income-limit area the county belongs to | `"Albany-Schenectady-Troy, NY MSA"` |
| `county_name` | County | `"Albany County, NY"` |
| `metro_status` | `"1"` for metro areas, `"0"` for non-metro counties | `"1.0"` |
| `median_income` | HUD's median family income for the area (4 people) | `123100` |
| `extremely_low.il30_p1` … `il30_p8` | 30% limits for households of 1–8 | |
| `very_low.il50_p1` … `il50_p8` | 50% limits for households of 1–8 | |
| `low.il80_p1` … `il80_p8` | 80% limits for households of 1–8 | |

Counties that return the same `area_name` share one set of limits. The script groups them into one area.

**3. Fair Market Rent areas.** `GET fmr/statedata/NY`

Returns `counties[]`, each with `fips_code` and `metro_name` (the FMR area), plus `year`. The map draws HUD's FMR areas, which can be larger than the income-limit areas (see below). The script reads only the area names and the year; the rent amounts in the same response aren't used yet.

### Trying the API yourself

Replace `YOUR-TOKEN` with your token:

```bash
curl -H "Authorization: Bearer YOUR-TOKEN" https://www.huduser.gov/hudapi/public/il/data/3600199999
```

## HUD areas: rents vs. income limits

The map draws HUD's Fair Market Rent areas. In New York, only one FMR area holds more than one income-limit area: the **New York, NY HUD Metro FMR Area**. It has 8 counties: Bronx, Kings, New York, Queens, Richmond, Putnam, Rockland and Westchester. Westchester was added in FY2025.

- **The area's limits are calculated over all 8 counties.** Federal law (42 U.S.C. § 1437a(b)(2)(D)) has HUD figure the area's limits as if it includes Westchester and Rockland. The map shows the 8 counties as one area with those figures.
- **Westchester and Rockland also get their own published limits.** The same law has HUD publish limits for each county as if it stood alone, and programs located there use those. In FY2026, Rockland's matched the area's exactly. Westchester's matched at 30% and 50% but ran lower at 80% ($125,850 vs. $135,700 for 4 people). Selecting Westchester offers a switch to its own limits. The feed keeps these county limits under the area's `exceptions`.
- **NYC HPD's extended range** uses the same HUD area. The map offers it only for the five boroughs, where HPD projects are located.

The script reads HUD's groupings on every run. If HUD regroups counties, the map follows on the next run.

On the map, every area HUD builds from more than one county (10 in FY2026) has a solid outer edge. The lines between its counties are dotted. The script computes these edges from the county shapes.

## Figures the map calculates

HUD publishes limits at 30%, 50% and 80%. The map calculates two more sets from HUD's 50% limit:

- **120% of AMI:** 2.4 × the 50% limit, the way HUD scales its limits to other percentages. It matches NYC HPD's 120% column.
- **NYC HPD extended range (20%–175%, households of 1–12):** HUD's 50% limit × percentage ÷ 50. For households of 9–12, the 4-person 50% limit × (1 + 0.08 × (size − 4)), rounded up to the nearest $50. The FY2026 results match HPD's published 2026 table exactly. Source: [NYC HPD, Area Median Income](https://www.nyc.gov/site/hpd/services-and-information/area-median-income.page).

The page calculates these, so they aren't stored in the feed.

## County boundaries

County shapes come from the U.S. Census Bureau's [TIGERweb](https://tigerweb.geo.census.gov/) service (`Generalized_ACS2024/State_County`, layer 11, simplified for the web). The script downloads them once and saves them in `build/data/ny_counties_500k.json`, which is committed to the repository. County lines in New York rarely change. To refresh them, delete that file and run the script.

## The feed: `docs/ny-ami-data.json`

```json
{
  "year": "2026",
  "fmrYear": "2027",
  "updated": "2026-11-09",
  "checked": "2026-11-16",
  "source": "HUD USER API (huduser.gov/hudapi)",
  "areas": [
    {
      "id": "a0",
      "name": "Albany-Schenectady-Troy, NY MSA",
      "short": "Albany-Schenectady-Troy, NY",
      "kind": "Metro area",
      "hudId": "3600199999",
      "isNYC": false,
      "mfi": 123100,
      "il30": [25900, "... 8 values, households of 1 to 8"],
      "il50": ["..."],
      "il80": ["..."],
      "counties": [{ "fips": "36001", "name": "Albany County" }],
      "edge": { "type": "MultiLineString", "coordinates": ["..."] }
    }
  ]
}
```

| Field | Meaning |
| --- | --- |
| `year` | HUD fiscal year of the income limits |
| `fmrYear` | HUD fiscal year of the FMR areas |
| `updated` | Date HUD's figures last changed |
| `checked` | Date of the last successful check with HUD |
| `areas[].edge` | Outer edge of a multi-county area (map only) |
| `areas[].exceptions` | County limits HUD also publishes inside an area (Westchester, Rockland) |
| `areas[].note` | Explanation shown with the exceptions |
| `areas[].hpdCounties` | Counties where the NYC HPD range is offered (the five boroughs) |

The map checks the feed before using it. It needs complete 30%, 50% and 80% limits and every county on the map. If any check fails, it uses its saved copy.

## Building on your own computer

You only need this if you want to test changes before committing. The Action does the regular builds.

1. Install Python 3.10 or newer. The script uses only Python's standard library.
2. Put your token in `hud_token.txt` in the project folder. It's listed in `.gitignore` and is never committed.
3. Optional: put the feed's address in `build/config.json` so local builds know where updates are published:

```json
{ "data_url": "https://YOUR-NAME.github.io/ny-ami-map/ny-ami-data.json" }
```

4. Run:

```bash
python build/build_map.py
```

To preview, serve the folder (for example `python -m http.server`) and open `docs/index.html`.
