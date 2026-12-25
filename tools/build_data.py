#!/usr/bin/env python3
"""Build the GeoParquet and PMTiles from ICMM's v2 XLSX.

    python3 tools/build_data.py --work ../icmm-global-mining-work [--fetch]

Reads <work>/raw/global-mining-dataset-2.xlsx (--fetch downloads it first)
and:

1. Checks the workbook: its three sheets, the twelve-column header of
   tools/icmm.py, and that the About sheet still states CC BY 4.0 and the
   credit line tools/icmm.py quotes.
2. Copies every cell unchanged: text as published (surrounding spaces and
   empty strings included), Latitude and Longitude as doubles. Stops on a
   missing or duplicate ICMMID, a missing or out-of-range coordinate, or a
   Confidence Factor, Region or Asset Type part that tools/icmm.py does not
   know.
3. Checks the counts against the workbook's own Supplemental Sheet: the
   rows per Country/region (Supplemental Table 1, publicly available column),
   per Primary Commodity (Table 2) and the total.
4. Writes GeoParquet 1.1 (WKB points, bbox covering column, zstd) in Hilbert
   order and checks it with `gpio check all`; checks every style class occurs
   in the data; tiles the points to PMTiles with tippecanoe; and places a copy
   of the XLSX beside them, so the source asset is served with CORS.

Files are built in a private staging directory and moved into
<work>/publish/mining-facilities/ only when every step passed.
tools/build_report.json records the counts, hashes, extent and the value
profiles tools/make_catalog.py writes into the docs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
import warnings
from pathlib import Path

# openpyxl warns about an Excel extension in the workbook that it does not read.
warnings.filterwarnings("ignore", message="Unknown extension is not supported")

sys.path.insert(0, str(Path(__file__).resolve().parent))

import icmm  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "tools" / "build_report.json"
MARKER = ".promotion-incomplete"
TILE_MAXZOOM = 10
# -r1: no point is dropped at any zoom; 7,270 points fit easily.
TIPPECANOE_ARGS = ["-Z0", f"-z{TILE_MAXZOOM}", "-r1", "--no-feature-limit",
                   "--no-tile-size-limit"]
# One row group: the file is 7,270 rows, and rashid flags row groups under
# 2,048 rows, which a split into two would come close to.
ROW_GROUP_ROWS = 16384
# tippecanoe puts the PMTiles centre on its densest tile at the maximum zoom
# (zoom 10 in China); a browser opening the archive should see the world.
CENTER = (1, 15.0, 15.0)  # zoom, longitude, latitude


def check(cond: bool, msg: str) -> None:
    if not cond:
        raise SystemExit(f"guard failed: {msg}")


def lit(value) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def file_multihash(path: Path) -> str:
    """sha2-256 multihash of a file, as file:checksum holds it."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return "1220" + h.hexdigest()


def connect(memory: str = "4GB"):
    import duckdb
    con = duckdb.connect()
    con.execute(f"SET memory_limit={lit(memory)}")
    con.execute("INSTALL spatial; LOAD spatial")
    con.execute("SET geometry_always_xy = true")
    return con


def table_hash(con, path: Path) -> str:
    """Order-independent hash of a GeoParquet's rows, geometry normalized
    (automated-catalog-updates skill)."""
    return con.execute(f"""
        SELECT sum(hash(t)::HUGEINT)::VARCHAR || ':' || count(*)
        FROM (SELECT * EXCLUDE (bbox) REPLACE (ST_AsWKB(ST_Normalize(geometry)) AS geometry)
              FROM read_parquet({lit(path)})) t""").fetchall()[0][0]


def about_text(wb) -> str:
    return "\n".join(str(v) for row in wb["About"].iter_rows(values_only=True)
                     for v in row if v is not None)


def supplement(wb) -> dict:
    """Supplemental Tables 1 and 2, publicly available v2 columns."""
    rows = list(wb[icmm.SUPPLEMENT_SHEET].iter_rows(values_only=True))
    head = next(i for i, r in enumerate(rows) if "Country or region" in r)
    hdr = rows[head]
    c_name = hdr.index("Country or region")
    c_pub = hdr.index("v2 Country/Region-level Facility Count (publicly available)")
    m_name = hdr.index("Commodity")
    m_pub = hdr.index("v2 Commodity-level Facility Count (publicly available)")
    m_all = hdr.index("v2 Commodity-level Facility Count (complete)")
    countries, commodities, complete = {}, {}, {}
    for r in rows[head + 1:]:
        if r[c_name] is not None and r[c_pub] is not None:
            countries[r[c_name]] = r[c_pub]
        if r[m_name] is not None and r[m_pub] is not None:
            commodities[r[m_name]] = r[m_pub]
            complete[r[m_name]] = r[m_all]
    total = countries.pop("Total", None)
    commodities.pop("Total", None)
    complete.pop("Total", None)
    return {"total": total, "countries": countries, "commodities": commodities,
            "commodities_complete": complete}


def read_workbook(xlsx: Path) -> tuple[list[dict], dict]:
    import openpyxl
    wb = openpyxl.load_workbook(xlsx, read_only=True, data_only=True)
    check(wb.sheetnames == icmm.SHEETS, f"sheets {wb.sheetnames}, expected {icmm.SHEETS}")
    about = about_text(wb)
    check(icmm.LICENSE_PHRASE in about, "the About sheet no longer states CC BY 4.0")
    check(icmm.CREDIT in about, "the About sheet no longer gives the credit line in tools/icmm.py")
    rows = wb[icmm.DATA_SHEET].iter_rows(values_only=True)
    header = list(next(rows))
    check(header == icmm.HEADER, f"header {header}, expected {icmm.HEADER}")
    recs, seen = [], set()
    for i, r in enumerate(rows, start=2):
        if all(v is None for v in r):
            continue
        rec = dict(zip(header, r))
        rec["source_row"] = i
        for c in icmm.TEXT_COLUMNS:
            v = rec[c]
            check(v is None or isinstance(v, str), f"row {i}: {c} is not text: {v!r}")
        for c in ("Latitude", "Longitude"):
            v = rec[c]
            check(isinstance(v, (int, float)) and not isinstance(v, bool),
                  f"row {i}: {c} is not a number: {v!r}")
            rec[c] = float(v)
        check(-90 <= rec["Latitude"] <= 90 and -180 <= rec["Longitude"] <= 180,
              f"row {i}: coordinate out of range")
        check(bool(rec["ICMMID"]) and rec["ICMMID"] not in seen, f"row {i}: ICMMID missing or "
              f"repeated: {rec['ICMMID']!r}")
        seen.add(rec["ICMMID"])
        check(rec["Confidence Factor"] in icmm.CONFIDENCE,
              f"row {i}: Confidence Factor {rec['Confidence Factor']!r} is not in tools/icmm.py")
        check(rec["Region"] in icmm.REGIONS, f"row {i}: Region {rec['Region']!r} unknown")
        parts = [p.strip() for p in (rec["Asset Type"] or "").split(";")]
        check(all(p in icmm.ASSET_PARTS for p in parts),
              f"row {i}: Asset Type {rec['Asset Type']!r} has an unknown part")
        check(bool(rec["Primary Commodity"]), f"row {i}: no Primary Commodity")
        recs.append(rec)
    sup = supplement(wb)
    wb.close()
    return recs, sup


def check_supplement(recs: list[dict], sup: dict) -> None:
    check(sup["total"] == len(recs), f"{len(recs)} rows; the Supplemental Sheet says "
          f"{sup['total']}")
    for key, col in (("countries", "Country/region"), ("commodities", "Primary Commodity")):
        got = Counter(r[col] for r in recs)
        want = {k: v for k, v in sup[key].items() if v}
        diff = sorted(k for k in set(got) | set(want) if got.get(k, 0) != want.get(k, 0))
        check(not diff, f"{col} counts differ from the Supplemental Sheet for {diff[:10]}")


def tokens(values) -> Counter:
    out = Counter()
    for v in values:
        if v:
            for p in v.split(";"):
                if p.strip():
                    out[p.strip()] += 1
    return out


def profiles(recs: list[dict]) -> dict:
    def counts(col):
        return sorted(Counter(r[col] for r in recs).items(),
                      key=lambda kv: (-kv[1], str(kv[0])))

    untrimmed = {c: sum(1 for r in recs if isinstance(r[c], str) and r[c] != r[c].strip())
                 for c in icmm.TEXT_COLUMNS}
    empty = {c: sum(1 for r in recs if r[c] == "") for c in icmm.TEXT_COLUMNS}
    return {
        "confidence": counts("Confidence Factor"),
        "region": counts("Region"),
        "asset_type": [[k, icmm.asset_group(k), v] for k, v in counts("Asset Type")],
        "asset_group": sorted(Counter(icmm.asset_group(r["Asset Type"]) for r in recs).items(),
                              key=lambda kv: -kv[1]),
        "primary_commodity": counts("Primary Commodity"),
        "secondary_tokens": sorted(tokens(r["Secondary Commodity"] for r in recs).items(),
                                   key=lambda kv: (-kv[1], kv[0])),
        "other_tokens": sorted(tokens(r["Other Commodities"] for r in recs).items(),
                               key=lambda kv: (-kv[1], kv[0])),
        "countries": counts("Country/region"),
        "nulls": {c: sum(1 for r in recs if r[c] is None) for c in icmm.TEXT_COLUMNS},
        "untrimmed": {k: v for k, v in untrimmed.items() if v},
        "empty_strings": {k: v for k, v in empty.items() if v},
        "grouped": sum(1 for r in recs if r["Group Names"]),
        "group_single_name": sum(1 for r in recs if r["Group Names"] and ";" not in r["Group Names"]),
        "longest_group": max(([r["ICMMID"], r["Mine Name"], r["Country/region"],
                               len(r["Group Names"].split(";"))]
                              for r in recs if r["Group Names"]), key=lambda x: (x[3], x[0])),
        "repeated_names": sum(v for v in Counter(r["Mine Name"] for r in recs).values() if v > 1),
    }


def check_styles(prof: dict) -> None:
    """The legend rule: every class a style lists occurs in the data."""
    prim = {k for k, _ in prof["primary_commodity"]}
    for label, values, _ in icmm.COMMODITY_CLASSES:
        missing = [v for v in values if v not in prim]
        check(not missing, f"commodity class {label}: {missing} absent from the data")
    check(prim - {v for _, vs, _ in icmm.COMMODITY_CLASSES for v in vs},
          "no row falls in the 'other commodities' class")
    groups = {k for k, _ in prof["asset_group"]}
    check(groups == {g for g, _ in icmm.ASSET_GROUPS}, f"asset groups present: {groups}")
    conf = {k for k, _ in prof["confidence"]}
    check(conf == {c for c, _ in icmm.CONFIDENCE_COLOURS}, f"confidence values: {conf}")


def write_geoparquet(con, recs: list[dict], path: Path) -> list[float]:
    import pyarrow as pa
    import pyarrow.parquet as pq
    types = {"VARCHAR": pa.string(), "DOUBLE": pa.float64()}
    src = pa.table({**{c: pa.array([r[c] for r in recs], types[t]) for c, t, _ in icmm.COLUMNS},
                    "source_row": pa.array([r["source_row"] for r in recs], pa.int32())})
    con.register("src_arrow", src)
    con.execute("CREATE OR REPLACE TABLE src AS SELECT * FROM src_arrow")
    ext = con.execute('SELECT min("Longitude"), min("Latitude"), max("Longitude"), '
                      'max("Latitude") FROM src').fetchall()[0]
    cols = ", ".join(ident(c) for c in icmm.HEADER)
    table = con.sql(f"""
        SELECT {cols},
               ST_AsWKB(ST_Point("Longitude", "Latitude")) AS geometry,
               struct_pack(xmin := "Longitude", ymin := "Latitude",
                           xmax := "Longitude", ymax := "Latitude") AS bbox
        FROM src
        ORDER BY ST_Hilbert(ST_Point("Longitude", "Latitude"),
                            ST_Extent(ST_MakeEnvelope(-180, -90, 180, 90))), source_row
        """).to_arrow_table()
    geo = {"version": "1.1.0", "primary_column": "geometry",
           "columns": {"geometry": {
               "encoding": "WKB", "geometry_types": ["Point"],
               "bbox": [float(v) for v in ext],
               "covering": {"bbox": {k: ["bbox", k] for k in ("xmin", "ymin", "xmax", "ymax")}}}}}
    # No `crs` key: GeoParquet's default is OGC:CRS84, and null would mean unknown.
    table = table.replace_schema_metadata({b"geo": json.dumps(geo).encode()})
    pq.write_table(table, path, compression="zstd", compression_level=9,
                   row_group_size=ROW_GROUP_ROWS, write_statistics=True)
    return [round(float(v), 6) for v in ext]


def build(xlsx: Path, out_dir: Path, tiles: bool = True) -> dict:
    recs, sup = read_workbook(xlsx)
    check_supplement(recs, sup)
    prof = profiles(recs)
    prof["commodities_complete"] = sorted(sup["commodities_complete"].items(),
                                          key=lambda kv: (-kv[1], kv[0]))
    check_styles(prof)
    con = connect()
    coll = out_dir / icmm.CID
    coll.mkdir(parents=True, exist_ok=True)
    final = coll / f"{icmm.CID}.parquet"
    bbox = write_geoparquet(con, recs, final)
    t = f"read_parquet({lit(final)})"
    n = con.execute(f"SELECT count(*) FROM {t}").fetchall()[0][0]
    check(n == len(recs), f"wrote {n} rows of {len(recs)}")
    off = con.execute(f'SELECT count(*) FROM {t} WHERE ST_X(geometry) <> '
                      '"Longitude" OR ST_Y(geometry) <> "Latitude"').fetchall()[0][0]
    check(off == 0, f"{off} geometries differ from Latitude/Longitude")
    groups = con.execute(f"SELECT count(DISTINCT row_group_id) FROM parquet_metadata("
                         f"{lit(final)})").fetchall()[0][0]
    if tiles:
        res = subprocess.run(["gpio", "check", "all", str(final)], capture_output=True, text=True)
        check(res.returncode == 0, f"gpio check failed:\n{res.stdout}{res.stderr}")
    md5 = hashlib.md5(xlsx.read_bytes()).hexdigest()
    report = {
        "rows": n,
        "countries": len(prof["countries"]),
        "row_groups": groups,
        "row_hash": table_hash(con, final),
        "source_md5": md5,
        "source_size": xlsx.stat().st_size,
        "bbox": bbox,
        "columns": [[r[0], r[1]] for r in con.execute(f"DESCRIBE SELECT * FROM {t}").fetchall()],
        "profiles": prof,
        "tile_columns": icmm.TILE_COLUMNS,
        "tile_maxzoom": TILE_MAXZOOM,
        "tippecanoe_args": TIPPECANOE_ARGS,
    }
    print(f"{n} rows in {report['countries']} countries/regions, hash {report['row_hash']}",
          flush=True)
    shutil.copyfile(xlsx, coll / icmm.XLSX_NAME)
    if not tiles:
        return report
    fgb = coll / f"{icmm.CID}.fgb"
    con.execute(f"""
        COPY (SELECT {', '.join(ident(c) for c in icmm.TILE_COLUMNS)},
                     geometry AS geometry FROM {t})
        TO {lit(fgb)} (FORMAT gdal, DRIVER 'FlatGeobuf', SRS 'EPSG:4326')""")
    subprocess.run(["tippecanoe", "-o", str(coll / f"{icmm.CID}.pmtiles"), "--force", "-q",
                    "-l", icmm.CID, "-n", "ICMM Global Mining Dataset v2",
                    "-A", icmm.CREDIT, *TIPPECANOE_ARGS, str(fgb)], check=True)
    fgb.unlink()
    set_center(coll / f"{icmm.CID}.pmtiles", *CENTER)
    report["pmtiles_center"] = list(CENTER)
    return report


def set_center(path: Path, zoom: int, lon: float, lat: float) -> None:
    """Rewrite the centre fields of a PMTiles v3 header (bytes 118-126)."""
    import struct
    with path.open("r+b") as f:
        head = f.read(127)
        check(head[:7] == b"PMTiles" and head[7] == 3, f"{path} is not PMTiles v3")
        check(head[100] <= zoom <= head[101], "centre zoom outside the archive's zooms")
        f.seek(118)
        f.write(struct.pack("<Bii", zoom, round(lon * 1e7), round(lat * 1e7)))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--fetch", action="store_true", help="download the XLSX first")
    args = ap.parse_args()
    work = args.work.resolve()
    raw = work / "raw"
    if args.fetch:
        import fetch
        fetch.download(raw)
    xlsx = raw / icmm.XLSX_NAME
    staging = Path(tempfile.mkdtemp(prefix=".build-", dir=work))
    publish = work / "publish"
    try:
        report = build(xlsx, staging)
        publish.mkdir(parents=True, exist_ok=True)
        # The marker stays if the move stops part-way; tools/upload_data.py
        # refuses a publish dir that carries it, because it may mix builds.
        marker = publish / MARKER
        marker.write_text("[]\n")
        dest = publish / icmm.CID
        dest.mkdir(parents=True, exist_ok=True)
        for f in (staging / icmm.CID).iterdir():
            f.replace(dest / f.name)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    REPORT.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n")
    marker.unlink()
    print(f"wrote {REPORT}")


if __name__ == "__main__":
    main()
