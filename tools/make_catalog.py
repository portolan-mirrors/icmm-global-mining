#!/usr/bin/env python3
"""Generate the STAC metadata, styles and READMEs under catalog/.

    python3 tools/make_catalog.py [--data-dir ../icmm-global-mining-work/publish]
                                  [--archive LABEL:PATH ...]

Inputs: tools/icmm.py (schema, styles, credit line), tools/build_report.json
(counts, extent, profiles; written by tools/build_data.py) and
tools/upstream.json (ICMM's page and file records and the sync times;
tools/sync.py).

Writes catalog/catalog.json, catalog/README.md, and
catalog/mining-facilities/collection.json, README.md and styles/*.json. The
AGENTS.md files are hand-written and never touched.

file:size and file:checksum of the GeoParquet, PMTiles and XLSX come from
--data-dir when it is given; otherwise the values already in collection.json
are kept, so the metadata can be regenerated without the data. --archive
records an earlier version (role archive), LABEL:PATH for each archived file;
earlier version assets already in collection.json are kept.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import icmm  # noqa: E402
from build_data import file_multihash  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog"
REPORT = ROOT / "tools" / "build_report.json"
UPSTREAM = ROOT / "tools" / "upstream.json"

EXTENSIONS = [
    "https://schemas.portolan-sdi.org/portolan/v0.3.0/schema.json",
    "https://stac-extensions.github.io/file/v2.1.0/schema.json",
    "https://stac-extensions.github.io/table/v1.2.0/schema.json",
    "https://stac-extensions.github.io/scientific/v1.0.0/schema.json",
    "https://stac-extensions.github.io/web-map-links/v1.3.0/schema.json",
]
ROOT_TITLE = "ICMM Global Mining Dataset"
TITLE = "Mining and metals facilities (ICMM Global Mining Dataset v2)"
TYPE_NAMES = {"VARCHAR": "string", "DOUBLE": "float64"}
DATA_URL = f"{icmm.PUBLIC}/{icmm.CID}/{icmm.CID}.parquet"
POLYGONS = "https://data.source.coop/portolan-mirrors/global-mining-polygons/catalog.json"
XLSX_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def multihash(data: bytes) -> str:
    return "1220" + hashlib.sha256(data).hexdigest()


def dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n")


def link(rel: str, href: str, typ: str, title: str, **extra) -> dict:
    return {"rel": rel, "href": href, "type": typ, "title": title, **extra}


def nav_links() -> list[dict]:
    return [
        link("vcs", icmm.REPO, "text/html", "Source repository"),
        link("issues", f"{icmm.REPO}/issues", "text/html", "Issue tracker"),
        link("about", icmm.HOSTING, "text/html", "Hosting page on Source Cooperative"),
    ]


def n(v: int) -> str:
    return f"{v:,}"


# ------------------------------------------------------------------ styles

def style_classes(st: dict) -> list[tuple[str, list[str], str]]:
    """(legend label, data values, colour) for a style."""
    if st["id"] == "primary-commodity":
        return list(icmm.COMMODITY_CLASSES)
    if st["id"] == "confidence":
        return [(v, [v], c) for v, c in icmm.CONFIDENCE_COLOURS]
    rep = json.loads(REPORT.read_text())
    out = []
    for group, colour in icmm.ASSET_GROUPS:
        values = sorted(v for v, g, _ in rep["profiles"]["asset_type"] if g == group)
        out.append((group, values, colour))
    return out


def fallback(st: dict) -> str:
    return icmm.COMMODITY_OTHER[1] if st["id"] == "primary-commodity" else icmm.NO_DATA


def color_expr(st: dict) -> list:
    """A match on the column; wrapped in `case` so a reader sees it is data-driven."""
    expr = ["match", ["get", st["column"]]]
    for _label, values, colour in style_classes(st):
        expr += [values if len(values) > 1 else values[0], colour]
    expr.append(fallback(st))
    return ["case", ["has", st["column"]], expr, icmm.NO_DATA]


def style_json(st: dict) -> dict:
    return {
        "version": 8,
        "name": f"Mining facilities: {st['title'].lower()}",
        "metadata": {"portolan:collection": icmm.CID, "description": st["description"],
                     "legend": [{"label": lb, "color": c} for lb, _v, c in style_classes(st)]
                     + ([{"label": icmm.COMMODITY_OTHER[0], "color": icmm.COMMODITY_OTHER[1]}]
                        if st["id"] == "primary-commodity" else [])},
        "sources": {icmm.CID: {"type": "vector", "url": f"pmtiles://../{icmm.CID}.pmtiles",
                               "attribution": "© ICMM 2026, CC BY 4.0"}},
        "layers": [
            {"id": st["id"], "type": "circle", "source": icmm.CID, "source-layer": icmm.CID,
             "paint": {"circle-color": color_expr(st), "circle-radius": icmm.ZOOM_RADIUS,
                       "circle-opacity": 0.85, "circle-stroke-color": "rgba(255,255,255,0.7)",
                       "circle-stroke-width": ["interpolate", ["linear"], ["zoom"], 2, 0.2, 8,
                                               0.8]}},
        ],
    }


def legend_text(st: dict) -> str:
    out = [f"{lb} {c}" for lb, _v, c in style_classes(st)]
    if st["id"] == "primary-commodity":
        out.append(f"{icmm.COMMODITY_OTHER[0]} {icmm.COMMODITY_OTHER[1]}")
    return ", ".join(out)


# ------------------------------------------------------------------ text

def describe(rep: dict) -> str:
    return (f"The public release of the [ICMM Global Mining Dataset]({icmm.PAGE}) version 2 "
            f"(November 2026): {n(rep['rows'])} large-scale, formal mines, smelters, refineries, "
            f"processing plants and steel plants in {rep['countries']} countries and regions, "
            "one point per facility with its name, merged names, asset type, primary, secondary "
            "and other commodities, region and ICMM's confidence factor. Published by the "
            f"[International Council on Mining and Metals]({icmm.PRODUCER_URL}) under CC BY 4.0, "
            "converted from its XLSX to GeoParquet with every column and value kept. Read the "
            "[agent guide](AGENTS.md) before you count or join.")


def processing_notes(rep: dict, up: dict) -> str:
    x = up["xlsx"]
    return (f"Downloaded from {icmm.XLSX_URL} (Last-Modified {x['last_modified']}, MD5 "
            f"{x['md5']}). `tools/build_data.py` reads the \"{icmm.DATA_SHEET}\" sheet with "
            "openpyxl, checks the header, the licence statement in the About sheet and the "
            "counts per country/region and per primary commodity against the workbook's own "
            "Supplemental Sheet, copies every cell unchanged (Latitude and Longitude as doubles), "
            "adds a WKB point geometry and a bbox covering column, and writes GeoParquet 1.1 in "
            "Hilbert order. PMTiles from tippecanoe, zoom 0 to "
            f"{rep['tile_maxzoom']}, every point at every zoom. The XLSX is copied unchanged "
            "beside them. The weekly sync watches the dataset page's file links and the XLSX's "
            f"ETag, Last-Modified and size. Last data change: {up['synced']}.")


def columns_meta() -> list[dict]:
    out = [{"name": c, "type": TYPE_NAMES[t], "description": d} for c, t, d in icmm.COLUMNS]
    out.append({"name": "geometry", "type": "binary",
                "description": "Point at `Longitude`, `Latitude`, WKB, OGC:CRS84 (longitude, "
                               "latitude in degrees). Added by this mirror."})
    out.append({"name": "bbox", "type": "struct",
                "description": "Bounding box of the point (GeoParquet 1.1 covering), for "
                               "bbox-filtered reads. Added by this mirror."})
    return out


def keep_or_hash(old: dict | None, key: str, path: Path | None) -> dict:
    if path is not None:
        return {"file:size": path.stat().st_size, "file:checksum": file_multihash(path)}
    if old and key in old.get("assets", {}):
        a = old["assets"][key]
        if "file:size" in a:
            return {"file:size": a["file:size"], "file:checksum": a["file:checksum"]}
    raise SystemExit(f"no size and checksum for {key}: pass --data-dir with the built files")


def collection(rep: dict, up: dict, data_dir: Path | None,
               archives: list[tuple[str, Path]]) -> dict:
    cid = icmm.CID
    cdir = CATALOG / cid
    old_path = cdir / "collection.json"
    old = json.loads(old_path.read_text()) if old_path.exists() else None
    use = data_dir / cid if data_dir else None
    w, s, e, nn = rep["bbox"]
    assets = {
        "data": {
            "href": f"./{cid}.parquet", "type": "application/vnd.apache.parquet",
            "title": "Mining and metals facilities, GeoParquet (points, every column)",
            "description": "Every row of the \"Dataset Version 2\" sheet with its twelve "
                           "columns under their published names, plus `geometry` and `bbox`. "
                           "Hilbert-ordered. See `table:columns`.",
            "roles": ["data"],
            **keep_or_hash(old, "data", use / f"{cid}.parquet" if use else None),
            "table:primary_geometry": "geometry",
            "table:row_count": rep["rows"],
        },
        "pmtiles": {
            "href": f"./{cid}.pmtiles", "type": "application/vnd.pmtiles",
            "title": f"Mining and metals facilities, PMTiles (layer: {cid})",
            "description": (f"Vector tiles, zoom 0 to {rep['tile_maxzoom']}, every facility at "
                            "every zoom, for the styles below. Carries every column except "
                            "Latitude and Longitude, which are the point."),
            "roles": ["visual"],
            **keep_or_hash(old, "pmtiles", use / f"{cid}.pmtiles" if use else None),
            "pmtiles:layers": [cid],
        },
        "source": {
            "href": f"./{icmm.XLSX_NAME}", "type": XLSX_TYPE,
            "title": "ICMM's v2 workbook, unchanged (XLSX)",
            "description": "A byte-for-byte copy of the file ICMM publishes at "
                           f"{icmm.XLSX_URL}, served here so a browser can read it (ICMM's "
                           "server sends no CORS header). Sheets: About (licence, column and "
                           "confidence definitions, sources), Dataset Version 2 (the "
                           "facilities) and Supplemental Sheet (counts by country/region and "
                           "commodity, public against complete, v1.5 against v2).",
            "roles": ["source"],
            **keep_or_hash(old, "source", use / icmm.XLSX_NAME if use else None),
        },
    }
    for st in icmm.STYLES:
        sj = style_json(st)
        path = cdir / "styles" / f"{st['id']}.json"
        dump(path, sj)
        data = path.read_bytes()
        assets[f"style-{st['id']}"] = {
            "href": f"./styles/{st['id']}.json", "type": "application/vnd.mapbox.style+json",
            "title": st["title"],
            "description": f"{st['description']} Classes: {legend_text(st)}.",
            "roles": ["style", "default"] if st.get("default") else ["style"],
            "file:size": len(data), "file:checksum": multihash(data),
        }
    thumb = cdir / "thumbnail.png"
    if thumb.exists():
        data = thumb.read_bytes()
        assets["thumbnail"] = {
            "href": "./thumbnail.png", "type": "image/png",
            "title": "Facilities by primary commodity",
            "description": "Render of the default style at the collection's extent over the "
                           "Esri World Light Gray Canvas basemap (Esri, HERE, Garmin, "
                           "OpenStreetMap contributors).",
            "roles": ["thumbnail"], "file:size": len(data), "file:checksum": multihash(data)}
    if old:
        for k, a in old["assets"].items():
            if k.startswith("version-"):
                assets[k] = a
    for label, path in archives:
        kind = "workbook (XLSX)" if path.suffix == ".xlsx" else "GeoParquet"
        assets[f"version-{label}{path.suffix.replace('.', '-')}"] = {
            "href": f"./versions/{label}{path.suffix}",
            "type": XLSX_TYPE if path.suffix == ".xlsx" else "application/vnd.apache.parquet",
            "title": f"Earlier version, synced {label}: {kind}",
            "description": f"The {kind} this collection served before the sync that replaced "
                           "it. Never overwritten.",
            "roles": ["archive"], "file:size": path.stat().st_size,
            "file:checksum": file_multihash(path)}

    links = [
        link("root", "../catalog.json", "application/json", ROOT_TITLE),
        link("parent", "../catalog.json", "application/json", ROOT_TITLE),
        link("self", f"{icmm.PUBLIC}/{cid}/collection.json", "application/json", TITLE),
        link("describedby", "./README.md", "text/markdown", "Collection README"),
        link("agents", "./AGENTS.md", "text/markdown", "Collection agent guide"),
        link("via", icmm.PAGE, "text/html", "ICMM dataset page (original source)"),
        link("license", icmm.LICENSE_URL, "text/html", "Creative Commons Attribution 4.0"),
        link("related", icmm.REPORT_URL, "application/pdf",
             "Global Mining Dataset v2 report: methods, confidence, licence and citation"),
        link("related", icmm.EXPLORER, "text/html", "ICMM Global Mining Dataset Explorer"),
        link("related", POLYGONS, "application/json",
             "Global mining polygons (Maus et al. v2): mining land-use footprints, a "
             "complementary Portolan catalog"),
        link("pmtiles", f"./{cid}.pmtiles", "application/vnd.pmtiles",
             f"Mining and metals facilities, PMTiles (layer: {cid})",
             **{"pmtiles:layers": [cid]}),
        link("alternate", f"{icmm.BROWSER}/{cid}/collection.json", "text/html",
             f"{TITLE} in the Portolan data browser"),
        *nav_links(),
    ]
    return {
        "type": "Collection", "stac_version": "1.1.0", "stac_extensions": EXTENSIONS,
        "id": cid, "title": TITLE, "description": describe(rep),
        "license": icmm.LICENSE_SPDX,
        "keywords": ["mining", "mines", "smelters", "refineries", "metals", "minerals",
                     "commodities", "extractive industries", "ICMM", "global"],
        "providers": [
            {"name": icmm.PRODUCER,
             "description": "Compiled, validated and published the Global Mining Dataset, "
                            "with data from WAPHA, Global Energy Monitor, the open database on "
                            "global coal and metal mine production, Skarn Associates and "
                            "member and association contributions.",
             "roles": ["producer", "licensor"], "url": icmm.PRODUCER_URL},
            {"name": "Portolan Mirrors",
             "description": "Converts the XLSX to GeoParquet and PMTiles with every column and "
                            "value kept, writes the documentation and styles, and hosts the "
                            "mirror on Source Cooperative.",
             "roles": ["processor", "host"], "url": icmm.REPO, "email": icmm.CONTACT},
        ],
        "attribution": icmm.ATTRIBUTION,
        "sci:citation": icmm.CREDIT,
        "extent": {"spatial": {"bbox": [[w, s, e, nn]]},
                   "temporal": {"interval": [[icmm.RELEASED, icmm.RELEASED]]}},
        "updated": up["synced"],
        "icmm:source_last_modified": up["xlsx"]["last_modified"],
        "icmm:source_md5": up["xlsx"]["md5"],
        "processing_notes": processing_notes(rep, up),
        "assets": assets,
        "links": links,
        "table:columns": columns_meta(),
        "table:row_count": rep["rows"],
    }


# ------------------------------------------------------------------ README

def commodity_result(rep: dict) -> str:
    rows = ["| Primary Commodity | facilities |", "|---|---|"]
    for k, v in rep["profiles"]["primary_commodity"]:
        rows.append(f"| {k} | {n(v)} |")
    return "\n".join(rows)


def asset_table(rep: dict) -> str:
    rows = ["| `Asset Type` | Group in the asset-type style | Facilities |", "|---|---|---|"]
    for v, g, c in rep["profiles"]["asset_type"]:
        rows.append(f"| {v} | {g} | {n(c)} |")
    return "\n".join(rows)


def counts_table(pairs, head: str) -> str:
    rows = [f"| {head} | Facilities |", "|---|---|"]
    rows += [f"| {k} | {n(v)} |" for k, v in pairs]
    return "\n".join(rows)


def token_text(pairs) -> str:
    return ", ".join(f"{k} ({v})" for k, v in pairs)


QUICKSTART = f"""-- Facilities by primary commodity, from the published GeoParquet
SELECT "Primary Commodity", count(*) AS facilities
FROM read_parquet('{DATA_URL}')
GROUP BY ALL
ORDER BY facilities DESC, "Primary Commodity";"""


def collection_readme(rep: dict, coll: dict) -> str:
    p = rep["profiles"]
    styles = "\n".join(f"| {st['title']}{' (default)' if st.get('default') else ''} | "
                       f"`{st['column']}` | {legend_text(st)} |" for st in icmm.STYLES)
    columns = "\n".join(f"| `{c}` | {t.lower()} | {d} |" for c, t, d in icmm.COLUMNS)
    untrimmed = ", ".join(f"`{k}` {v}" for k, v in p["untrimmed"].items()) or "none"
    return f"""# {coll['title']}

[Open in data browser]({icmm.BROWSER}/{icmm.CID}/collection.json) · [Source repository]({icmm.REPO}) · [Report a problem]({icmm.REPO}/issues) · [Hosting repository]({icmm.HOSTING})

{coll['description']}

## What the data describes

ICMM calls the Global Mining Dataset "the most comprehensive single list of large-scale, formal mines, smelters, refineries and processing plants currently available" ([dataset page]({icmm.PAGE})). The complete version 2 holds 11,672 facilities; the public release mirrored here holds {n(rep['rows'])}. "The public Global Mining Dataset excludes 4,402 facilities that exist in the complete Global Mining Dataset but are unable to be shared publicly due to S&P's licensing restrictions." The figures in ICMM's report are computed on the complete dataset, so counts from this file are smaller.

By ICMM's account the dataset "includes large-scale, active mines, smelters, refineries and processing plants worldwide" (dataset page). It "excludes quarries, exploration sites that have not moved beyond the exploration and feasibility phases, and historical and closed sites with no remaining visible footprint"; "Small-scale and artisanal mining is largely absent because it is not well captured by the source datasets used" (About sheet). It "does not include data on capacity or production volume" (dataset page).

The sources of the public release, as the About sheet lists them: the WAPHA Global Metal Mines Database (Hudson-Edwards et al. 2023), the Global Energy Monitor Global Coal Mine Tracker and Iron Ore Mines Tracker, the open database on global coal and metal mine production (Jasansky et al.), the Skarn Associates Database, and records contributed by member companies, industry associations and government bodies. Version 1.5 was validated against satellite imagery, reference datasets and land cover by AUYAN Ltd; version 2 adds primary-source contributions (report, Appendix).

## Quick start

The facilities by primary commodity:

```sql
{QUICKSTART}
```

The result for this build ({n(rep['rows'])} rows):

{commodity_result(rep)}

## Columns

The twelve columns of the \"{icmm.DATA_SHEET}\" sheet keep their published names, so quote them in SQL (`"Primary Commodity"`). `geometry` and `bbox` are added. The quoted meanings are from the About sheet.

| Column | Type | Meaning |
|---|---|---|
{columns}

## Confidence factor

{counts_table(p['confidence'], '`Confidence Factor`')}

ICMM's definitions (About sheet): High is "facilities appearing across multiple primary datasets (Skarn Associates, S&P, Global Energy Monitor, WAPHA, and the Open database on global coal and metal mine production) or single-source entries originating from Skarn Associates (a very-high reliability provider) or from primary source data supplied through member and association contributions". Moderate is "single-source entries from high-reliability providers (Global Energy Monitor or the Open database on global coal and metal mine production)". Very Low is "single-source sites originating from the WAPHA database (due to higher validation issues during QA/QC)". Low means a single S&P source, and "no low confidence sites are listed within this dataset".

## Asset types

`Asset Type` names one or more of Mine, Smelter, Refinery, Plant and Steel Plant. The About sheet defines a smelter as a facility "that extracts metals from ores/concentrates", a refinery as one "that purifies raw metals ... into high-purity products (≥99%)", a plant as a "facility directly processing mined raw materials (e.g., by crushing, grinding, washing, leaching, flotation)", and a combination as "two or more co-located facilities ... within a 2.5km radius, or within a 15km radius with highly similar names". The asset-type style groups them as the report's Insight 1 does: mines, processing facilities, and mines with co-located processing.

{asset_table(rep)}

## Commodities

`Primary Commodity` has {len(p['primary_commodity'])} values, all lower case except ICMM's group names PGE/PGM and REE. The report's commodity standardisation groups platinum-group elements as PGE/PGM, heavy mineral sands, rare earth elements as REE, and every coal type as coal. `Secondary Commodity` and `Other Commodities` are free text from the sources and are not standardised: `Other Commodities` lists several values separated by `;` or `; `, and the secondary and other values include iron ore next to iron, individual platinum-group and rare-earth elements, and a few misspellings kept as published (`cadmiuum`, `zicron`, `bopper`).

Secondary commodities, trimmed: {token_text(p['secondary_tokens'])}.

Other commodities, split on `;` and trimmed: {token_text(p['other_tokens'])}.

## Regions and countries

{counts_table(p['region'], '`Region`')}

`Country/region` has {rep['countries']} values; the complete dataset covers 151. The counts per country/region and per primary commodity equal the "publicly available" columns of the workbook's Supplemental Tables 1 and 2, which `tools/build_data.py` checks on every build.

{counts_table(p['countries'], '`Country/region`')}

## Map styles

| Style | Column | Classes |
|---|---|---|
{styles}

Each style is one circle layer over the PMTiles; its classes and colours are listed above and in the style's `metadata.legend`.

## Known limitations

- This is the public subset. ICMM: "The public Global Mining Dataset excludes 4,402 facilities that exist in the complete Global Mining Dataset but are unable to be shared publicly due to S&P's licensing restrictions." Compare the complete and publicly available columns of the Supplemental Sheet, by country/region and by commodity, before reading a gap as an absence.
- ICMM: "The Dataset remains likely to be an underestimate of the total number of such facilities globally" (report, page 2).
- Coordinates of merged sites are averages: "For clustered sites, the latitude and longitude are representative central coordinates" (About sheet). They mark a site, not an outline. ICMM publishes no positional accuracy for them; the confidence factor rates the sources of a record, not its coordinates. `Group Names` is null in {n(p['nulls']['Group Names'])} rows and holds a single name in {n(p['group_single_name'])}; the longest merges {n(p['longest_group'][3])} names (`{p['longest_group'][0]}`, "{p['longest_group'][1]}", {p['longest_group'][2]}). For mine footprints see the [global mining polygons]({POLYGONS}) catalog.
- Text is as published: {untrimmed} values carry surrounding spaces, and `Other Commodities` is an empty string, not null, in {n(p['empty_strings'].get('Other Commodities', 0))} rows. `Mine Name` repeats ({n(p['repeated_names'])} rows share a name with another row); use `ICMMID` as the key.

## Uses

ICMM writes that "each facility in the Dataset carries a location, allowing it to be joined to any other spatially referenced information, whether hydrological, ecological, demographic or infrastructural", and that it has used earlier versions "to examine physical water risk exposure and intersections with areas of biodiversity importance" (report, page 8).

What it does not support, by ICMM's own statements:

- Production or capacity estimates: the dataset "does not include data on capacity or production volume", so a count of sites is not a measure of output.
- Artisanal and small-scale mining: it is "largely absent because it is not well captured by the source datasets used", which ICMM says leaves the dataset incomplete "particularly for commodities such as gold and cobalt" (report, page 8).
- Totals by country, region or commodity from this file alone: the 4,402 withheld facilities are not spread evenly (the Supplemental Sheet shows, for example, gold {n(dict(p['commodities_complete'])['gold'])} complete against {n(dict(p['primary_commodity'])['gold'])} public).
- Exploration, quarries and old workings: ICMM excludes "quarries, exploration sites that have not moved beyond the exploration and feasibility phases, and historical and closed sites with no remaining visible footprint" (About sheet). A closed site whose footprint is still visible may remain.

## License and citation

ICMM publishes the dataset under [CC BY 4.0]({icmm.LICENSE_URL}). Its "How to cite":

> {icmm.CREDIT}

"If you have modified the data, you must indicate this alongside the credit." This mirror changed the format, as `attribution` in [collection.json](collection.json) states: {icmm.MODIFIED}

ICMM also writes: "The Global Mining Dataset incorporates data from the source datasets listed in Dataset Sources. Users redistributing or adapting the Dataset should refer to those sources for any terms attaching to the underlying data", and "Use of this Dataset under the licence does not imply that ICMM endorses, has reviewed, or has verified any product, analysis or service derived from it." Version 1 (September 2025) is not mirrored: its About sheet gives a "Recommended Citation" and refers to the disclaimer of the CC BY 4.0 licence but states no licence grant, and the request for this mirror ([portolan-data#209]({icmm.ISSUE})) asks for v2 only.

## Provenance

Converted from ICMM's XLSX as `processing_notes` in [collection.json](collection.json) describes. Last data change: {coll['updated']}. Source Last-Modified {coll['icmm:source_last_modified']}, MD5 {coll['icmm:source_md5']}.
"""


def root_readme(rep: dict) -> str:
    return f"""# {ROOT_TITLE}

[Open in data browser]({icmm.BROWSER}/catalog.json) · [Source repository]({icmm.REPO}) · [Report a problem]({icmm.REPO}/issues) · [Hosting repository]({icmm.HOSTING})

A Portolan mirror of the public [ICMM Global Mining Dataset]({icmm.PAGE}) version 2 (November 2026) from the International Council on Mining and Metals: {n(rep['rows'])} large-scale, formal mines, smelters, refineries, processing plants and steel plants in {rep['countries']} countries and regions. One collection, [mining-facilities]({icmm.CID}/README.md): a GeoParquet of points with every published column, PMTiles, three map styles, and ICMM's workbook unchanged.

| Collection | Records | Source |
|---|---|---|
| [{TITLE}]({icmm.CID}/README.md) | {n(rep['rows'])} | [ICMM, XLSX]({icmm.XLSX_URL}) |

Start with the [agent guide](AGENTS.md).

## License

CC BY 4.0. Credit ICMM as it asks: "{icmm.CREDIT}" and say that this copy changed the format; the [collection README]({icmm.CID}/README.md#license-and-citation) has the full text, and `sci:citation` and `attribution` in the collection carry it.

## Related

The [global mining polygons]({POLYGONS}) catalog (Maus et al. v2) maps mining land-use footprints; this one locates facilities as points with commodities and asset types.

## How this mirror stays current

A [weekly workflow]({icmm.REPO}/blob/main/.github/workflows/sync.yml) reads ICMM's dataset page and the XLSX's HTTP headers, and rebuilds only when the file changes. See the [repository README]({icmm.REPO}#how-this-mirror-stays-current).
"""


# ------------------------------------------------------------------ main

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--data-dir", type=Path)
    ap.add_argument("--archive", action="append", default=[], help="LABEL:PATH")
    args = ap.parse_args()
    rep = json.loads(REPORT.read_text())
    up = json.loads(UPSTREAM.read_text())
    archives = []
    for a in args.archive:
        label, path = a.split(":", 1)
        archives.append((label, Path(path)))
    coll = collection(rep, up, args.data_dir, archives)
    dump(CATALOG / icmm.CID / "collection.json", coll)
    (CATALOG / icmm.CID / "README.md").write_text(collection_readme(rep, coll))
    root = {
        "type": "Catalog", "stac_version": "1.1.0",
        "stac_extensions": ["https://schemas.portolan-sdi.org/portolan/v0.3.0/schema.json"],
        "id": icmm.SLUG, "title": ROOT_TITLE,
        "description": (f"Mirror of the public ICMM Global Mining Dataset version 2 (November "
                        f"2026): {n(rep['rows'])} large-scale, formal mines, smelters, refineries "
                        "and processing plants as one GeoParquet of points with every published "
                        "column, with PMTiles and map styles by commodity, asset type and "
                        "confidence. Converted from the XLSX of the International Council on "
                        "Mining and Metals (CC BY 4.0). Start with the [agent guide](AGENTS.md)."),
        "updated": max(up["synced"], up.get("checked") or up["synced"]),
        "links": [
            link("root", "./catalog.json", "application/json", ROOT_TITLE),
            link("self", f"{icmm.PUBLIC}/catalog.json", "application/json", ROOT_TITLE),
            link("describedby", "./README.md", "text/markdown", "Catalog README"),
            link("agents", "./AGENTS.md", "text/markdown", "Catalog agent guide"),
            link("icon", "./_assets/icon.png", "image/png",
                 "Pickaxe over a map pin (drawn for this mirror, not an ICMM logo)"),
            link("via", icmm.PAGE, "text/html", "ICMM dataset page (original source)"),
            link("license", icmm.LICENSE_URL, "text/html", "Creative Commons Attribution 4.0"),
            link("child", f"./{icmm.CID}/collection.json", "application/json", TITLE),
            link("related", POLYGONS, "application/json",
                 "Global mining polygons (Maus et al. v2), a complementary Portolan catalog"),
            link("alternate", f"{icmm.BROWSER}/catalog.json", "text/html",
                 f"{ROOT_TITLE} in the Portolan data browser"),
            *nav_links(),
        ],
    }
    dump(CATALOG / "catalog.json", root)
    (CATALOG / "README.md").write_text(root_readme(rep))
    print("catalog written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
