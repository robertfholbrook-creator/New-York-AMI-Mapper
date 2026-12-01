# New York AMI map

An embeddable map of HUD income limits (Area Median Income, or AMI) across New York State. It updates itself when HUD publishes new figures.

Viewers pick a household size and an income level (30%, 50%, 80% or 120% of AMI) and see every HUD area shaded by its limit. Selecting an area opens its full table. For the five boroughs of New York City, a toggle shows NYC HPD's extended range: 20% to 175% of AMI for households of 1 to 12.

Built by Build Upstream Solutions.

- **Live map:** https://robertfholbrook-creator.github.io/New-York-AMI-Mapper/
- **Update feed:** https://robertfholbrook-creator.github.io/New-York-AMI-Mapper/ny-ami-data.json

## How it stays current

A GitHub Action checks HUD every Monday. When HUD publishes new limits, usually in April or May, the Action publishes them to a small data file on GitHub Pages. Every copy of the map loads that file when a viewer opens it, including copies hosted on other websites. The title year, map shading, color key, tables and source notes all update from it. Nobody has to edit or re-upload the map on a client's site.

If the data file can't be reached, the map uses the copy of the data saved inside it and says so under the area table.

Your HUD token stays in a GitHub secret. It isn't in the map or the data file.

**To set it up, follow [SETUP.md](SETUP.md).** It covers creating the repository, adding the token, turning on GitHub Pages, the schedule, and what to do if a run fails.

## Putting the map on a website

Each copy is one self-contained HTML file. After setup, download it from your GitHub Pages address, upload it to a client's site, and embed it:

```html
<iframe src="https://CLIENT-SITE/ny-ami-map.html" title="New York AMI map" style="width:100%;height:1400px;border:0"></iframe>
```

Or embed your hosted copy directly, with `src="https://YOUR-NAME.github.io/ny-ami-map/"`. Add `?theme=dark` to either address for the dark version. [SETUP.md](SETUP.md#5-give-the-map-to-clients) has the details.

## What's in this repository

| Path | What it is |
| --- | --- |
| `src/ny-ami-map.template.html` | The map's source: layout, styles and code, without data. Edit this one. |
| `build/build_map.py` | Pulls HUD's figures, checks them, and writes the feed and the map. |
| `build/data/ny_counties_500k.json` | New York county shapes from the U.S. Census Bureau (saved once). |
| `build/config.json` | The feed's address, for builds on your own computer (optional). |
| `docs/index.html` | The finished map. GitHub Pages serves it; this is the file clients host. |
| `docs/ny-ami-data.json` | The update feed every copy of the map loads. |
| `.github/workflows/update-data.yml` | The weekly GitHub Action. |
| [SETUP.md](SETUP.md) | Setting up the automatic updates. |
| [HUD-API.md](HUD-API.md) | Data sources, the HUD USER API calls, how areas are drawn, and the feed format. |

The Action rewrites the two files in `docs`, so don't edit them by hand.

## How the figures work

- **Income limits** come from HUD's published 30%, 50% and 80% limits for households of 1 to 8.
- **The map draws HUD's Fair Market Rent areas.** In New York, the NYC area covers 8 counties: the five boroughs, Putnam, Rockland and Westchester. HUD also publishes separate limits for Westchester and Rockland, and the map offers those when you select either county.
- **120% of AMI** is 2.4 times HUD's 50% limit, the way HUD scales its limits to other percentages. It isn't a published HUD figure, and the map labels it as calculated.
- **NYC HPD's extended range** scales HUD's 50% limit to each percentage, using HPD's method. It matches HPD's published 2026 table.

[HUD-API.md](HUD-API.md) explains each of these in full, with sources.

## Sources

- Income limits and Fair Market Rent areas: U.S. Department of Housing and Urban Development, [HUD USER](https://www.huduser.gov/portal/datasets/il.html), through the [HUD USER API](https://www.huduser.gov/portal/dataset/fmr-api.html).
- NYC extended range: NYC Department of Housing Preservation and Development, [Area Median Income](https://www.nyc.gov/site/hpd/services-and-information/area-median-income.page).
- County boundaries: U.S. Census Bureau, [TIGERweb](https://tigerweb.geo.census.gov/).
- Map library: [Leaflet](https://leafletjs.com/).

Program rules vary. Confirm limits with the agency running a program.

## AI acknowledgment

This tool was built with help from AI tools. Its figures update automatically from HUD, and no person reviews each update before it appears. The bottom of the map says so and asks readers to check figures against HUD's published limits, using the source links on the page, before relying on them.
