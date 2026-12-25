#!/usr/bin/env python3
"""Layout, item-mirror, credit and style gates.

1. The root links exactly the one collection in tools/icmm.py.
2. The collection holds one GeoParquet file, so it exposes it as a
   collection-level `data` asset with no items (PORTO-CORE-017, rashid
   PTL-COL-001) and is exempt from the items.parquet rule. A collection that
   gains item links MUST also publish an `items.parquet` stac-geoparquet
   mirror with role `collection-mirror` (PORTO-FMT-040, PORTO-FMT-041); the
   test fails if one is missing.
3. It has one PMTiles link with layers and a PMTiles asset with role
   `visual` (the browser draws only assets), exactly one default style, a
   thumbnail, and the workbook as a `source` asset served beside the data.
   Every asset has file:size and file:checksum.
4. ICMM's credit line is in `sci:citation` and `attribution`, with the
   statement of what this mirror changed, and the licence is CC-BY-4.0.
5. The table columns are the twelve published columns under their published
   names, then geometry and bbox.
6. The style assets are exactly the styles in tools/icmm.py. Every value a
   style lists occurs in its column, as tools/build_data.py measured it
   (tools/build_report.json); the asset-type and confidence styles classify
   every value present; every styled column is in the PMTiles.

    python3 tests/test_layout.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import icmm  # noqa: E402

failures = []


def fail(msg: str) -> None:
    failures.append(msg)
    print(f"FAIL  {msg}")


report = json.loads((ROOT / "tools" / "build_report.json").read_text())
root = json.loads((ROOT / "catalog" / "catalog.json").read_text())
children = [(ROOT / "catalog" / link["href"]).resolve()
            for link in root["links"] if link["rel"] == "child"]
expected = (ROOT / "catalog" / icmm.CID / "collection.json").resolve()
if children != [expected]:
    fail(f"root child links {children} are not exactly [{expected}]")
if not expected.exists():
    fail("no collection.json")
    raise SystemExit(1)
coll = json.loads(expected.read_text())
cid = icmm.CID
if coll.get("id") != cid:
    fail(f"collection id {coll.get('id')!r}, expected {cid!r}")
assets = coll["assets"]
items = [link for link in coll["links"] if link["rel"] == "item"]
data = [k for k, a in assets.items() if "data" in a.get("roles", [])]
if items:
    mirror = [a for a in assets.values() if "collection-mirror" in a.get("roles", [])
              and a["href"].endswith("items.parquet")]
    if not mirror:
        fail(f"{cid}: has {len(items)} items but no items.parquet collection-mirror asset")
elif data != ["data"]:
    fail(f"{cid}: a single-file collection needs exactly one collection-level data asset, "
         f"has {data}")
for sub in (ROOT / "catalog" / cid).iterdir():
    if sub.is_dir() and sub.name != "styles":
        fail(f"{cid}: unexpected directory {sub.name} (an item directory needs items.parquet)")

pm = [link for link in coll["links"] if link["rel"] == "pmtiles"]
if len(pm) != 1 or pm[0].get("pmtiles:layers") != [cid]:
    fail(f"{cid}: needs one pmtiles link with pmtiles:layers [{cid!r}]")
pm_asset = assets.get("pmtiles", {})
if pm_asset.get("type") != "application/vnd.pmtiles" or "visual" not in pm_asset.get("roles", []):
    fail(f"{cid}: the PMTiles must be an asset with role visual")
defaults = [k for k, a in assets.items() if {"style", "default"} <= set(a.get("roles", []))]
if len(defaults) != 1:
    fail(f"{cid}: {len(defaults)} default styles")
for key in ("thumbnail", "pmtiles", "source"):
    if key not in assets:
        fail(f"{cid}: no {key} asset")
if assets.get("source", {}).get("href") != f"./{icmm.XLSX_NAME}":
    fail(f"{cid}: the source workbook must be served beside the data (CORS), not linked "
         "on icmm.com")
for key, a in assets.items():
    if "file:checksum" not in a or "file:size" not in a:
        fail(f"{cid}: asset {key} has no file:size or file:checksum (PTL-AST-003)")
if assets["data"].get("table:row_count") != report["rows"]:
    fail(f"table:row_count {assets['data'].get('table:row_count')} != build {report['rows']}")

if coll.get("license") != "CC-BY-4.0":
    fail(f"license {coll.get('license')!r}")
if coll.get("sci:citation") != icmm.CREDIT:
    fail("sci:citation is not ICMM's credit line")
if not coll.get("attribution", "").startswith(icmm.CREDIT) or icmm.MODIFIED not in coll.get(
        "attribution", ""):
    fail("attribution must give ICMM's credit line and say what this mirror changed")

names = [c["name"] for c in coll["table:columns"]]
if names != icmm.HEADER + ["geometry", "bbox"]:
    fail(f"table:columns {names}")
if [c for c, _t in report["columns"]] != names:
    fail(f"the built GeoParquet's columns {report['columns']} differ from table:columns")

styles = {k: a for k, a in assets.items() if "style" in a.get("roles", [])}
want = {f"style-{st['id']}" for st in icmm.STYLES}
if set(styles) != want:
    fail(f"style assets {sorted(styles)}, expected {sorted(want)}")
prof = report["profiles"]
present = {"Primary Commodity": {v for v, _n in prof["primary_commodity"]},
           "Asset Type": {v for v, _g, _n in prof["asset_type"]},
           "Confidence Factor": {v for v, _n in prof["confidence"]}}
for st in icmm.STYLES:
    asset = styles.get(f"style-{st['id']}")
    if asset is None:
        continue
    if ("default" in asset["roles"]) != bool(st.get("default")):
        fail(f"{st['id']}: default role does not match tools/icmm.py")
    style = json.loads((expected.parent / asset["href"]).read_text())
    if style["sources"][cid]["url"] != f"pmtiles://../{cid}.pmtiles":
        fail(f"{st['id']}: source url {style['sources'][cid]['url']}")
    main = [layer for layer in style["layers"] if layer["id"] == st["id"]]
    if len(main) != 1 or main[0]["type"] != "circle":
        fail(f"{st['id']}: needs one circle layer named {st['id']}")
        continue
    expr = main[0]["paint"]["circle-color"]
    if expr[0] != "case" or expr[2][0] != "match" or expr[2][1] != ["get", st["column"]]:
        fail(f"{st['id']}: circle-color is not a case around a match on {st['column']}")
        continue
    if st["column"] not in report["tile_columns"]:
        fail(f"{st['id']}: {st['column']} is not in the PMTiles")
    listed = set()
    for v in expr[2][2:-1:2]:
        listed |= set(v) if isinstance(v, list) else {v}
    have = present[st["column"]]
    for v in sorted(listed - have):
        fail(f"{st['id']}: legend lists {v!r}, which the data does not have")
    if st["id"] != "primary-commodity":
        for v in sorted(have - listed):
            fail(f"{st['id']}: value {v!r} has no class and would paint as no-data")
    elif not have - listed:
        fail(f"{st['id']}: no value falls in the 'other commodities' class it lists")
if not failures:
    print(f"ok    {cid}")
    print("layout, item-mirror, credit and style gates passed")
raise SystemExit(1 if failures else 0)
