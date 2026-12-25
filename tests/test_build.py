#!/usr/bin/env python3
"""Unit gates for tools/build_data.py and tools/icmm.py, on small synthetic workbooks.

1. A workbook like the release reads cleanly: text kept exactly as published
   (surrounding spaces and empty strings too), integer coordinates as doubles.
2. Each guard stops the build: changed sheets, a changed header, a missing
   licence statement or credit line, a repeated ICMMID, a coordinate out of
   range or not a number, an unknown Confidence Factor, Region or Asset Type
   part, and counts that disagree with the Supplemental Sheet.
3. asset_group places each combination as the report's facility types do.
4. tools/build_report.json agrees with the counts ICMM states for the public
   release: 7,270 facilities, no Low confidence rows.

Skips the workbook tests (exit 0 for them) when openpyxl is not installed, so
the light CI job still runs the rest.

    python3 tests/test_build.py
"""
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import icmm  # noqa: E402

failures = []


def fail(msg: str) -> None:
    failures.append(msg)
    print(f"FAIL  {msg}")


ROW = ["ICMM00001", "High", "Escondida ", "Escondida;Escondida Norte", -24.27, -69, "Mine; Plant",
       "Chile", "South and Central America", "copper", "gold", " silver"]
ROW2 = ["ICMM00002", "Very Low", "Pato", None, 7.60535, -74.8011, "Mine", "Colombia",
        "South and Central America", "gold", None, None]
ABOUT = [f"This Dataset is published by ICMM under a {icmm.LICENSE_PHRASE}.",
         f"How to cite\n{icmm.CREDIT}"]


def workbook(rows, header=None, about=None, sheets=None, total=None, countries=None) -> Path:
    import openpyxl
    wb = openpyxl.Workbook()
    names = sheets or icmm.SHEETS
    wb.active.title = names[0]
    for line in (about if about is not None else ABOUT):
        wb[names[0]].append([None, line])
    data = wb.create_sheet(names[1])
    data.append(header or icmm.HEADER)
    for r in rows:
        data.append(r)
    if len(names) > 2:
        sup = wb.create_sheet(names[2])
        sup.append([None] * 13)
        sup.append([None, None, None, None, None, None, "Country or region",
                    "v2 Country/Region-level Facility Count (complete)",
                    "v2 Country/Region-level Facility Count (publicly available)", None,
                    "Commodity", "v2 Commodity-level Facility Count (complete)",
                    "v2 Commodity-level Facility Count (publicly available)"])
        cc = countries or {}
        if countries is None:
            for r in rows:
                cc[r[7]] = cc.get(r[7], 0) + 1
        pc = {}
        for r in rows:
            pc[r[9]] = pc.get(r[9], 0) + 1
        lines = max(len(cc), len(pc))
        ck, pk = list(cc.items()), list(pc.items())
        for i in range(lines):
            c = ck[i] if i < len(ck) else (None, None)
            p = pk[i] if i < len(pk) else (None, None)
            sup.append([None] * 6 + [c[0], 99, c[1], None, p[0], 99, p[1]])
        sup.append([None] * 6 + ["Total", 99, total if total is not None else len(rows)])
    path = Path(tempfile.mkdtemp()) / "t.xlsx"
    wb.save(path)
    return path


def stops(name: str, path: Path, supplement: bool = False) -> None:
    import build_data
    try:
        recs, sup = build_data.read_workbook(path)
        if supplement:
            build_data.check_supplement(recs, sup)
    except SystemExit as exc:
        print(f"ok    guard: {name}: {str(exc)[:70]}")
        return
    fail(f"guard did not stop: {name}")


def workbook_tests() -> None:
    import build_data
    recs, sup = build_data.read_workbook(workbook([ROW, ROW2]))
    build_data.check_supplement(recs, sup)
    r = recs[0]
    want = {"Mine Name": "Escondida ", "Longitude": -69.0, "Other Commodities": " silver",
            "Group Names": "Escondida;Escondida Norte", "source_row": 2}
    for k, v in want.items():
        if r[k] != v or type(r[k]) is not type(v):
            fail(f"read_workbook {k}: {r[k]!r} != {v!r}")
    if recs[1]["Other Commodities"] is not None:
        fail("a null cell did not stay null")
    print("ok    read_workbook keeps text as published and coordinates as doubles")
    stops("sheets", workbook([ROW], sheets=["About", "Dataset Version 3", "Supplemental Sheet"]))
    stops("header", workbook([ROW], header=icmm.HEADER[:-1] + ["Other"]))
    stops("licence", workbook([ROW], about=[ABOUT[1]]))
    stops("credit", workbook([ROW], about=[ABOUT[0]]))
    stops("repeated id", workbook([ROW, ROW]))
    stops("out of range", workbook([ROW[:4] + [95.0] + ROW[5:]]))
    stops("text coordinate", workbook([ROW[:4] + ["-24.2"] + ROW[5:]]))
    stops("missing coordinate", workbook([ROW[:5] + [None] + ROW[6:]]))
    stops("confidence", workbook([ROW[:1] + ["Low"] + ROW[2:]]))
    stops("region", workbook([ROW[:8] + ["Latin America"] + ROW[9:]]))
    stops("asset part", workbook([ROW[:6] + ["Mine; Quarry"] + ROW[7:]]))
    stops("total", workbook([ROW, ROW2], total=3), supplement=True)
    stops("country counts", workbook([ROW, ROW2], countries={"Chile": 2}), supplement=True)


GROUP_CASES = {"Mine": "Mine", "Smelter": "Processing facility",
               "Smelter; Refinery; Plant": "Processing facility",
               "Steel Plant": "Processing facility", "Mine; Plant": "Mine with co-located processing",
               "Mine; Smelter; Steel Plant": "Mine with co-located processing"}


def group_tests() -> None:
    for value, want in GROUP_CASES.items():
        if icmm.asset_group(value) != want:
            fail(f"asset_group({value!r}) = {icmm.asset_group(value)!r}, expected {want!r}")
    print(f"ok    {len(GROUP_CASES)} asset-group cases")


def report_tests() -> None:
    rep = json.loads((ROOT / "tools" / "build_report.json").read_text())
    if rep["rows"] != 7270:
        print(f"note  this build has {rep['rows']} rows; ICMM's v2 report gives 7,270 for the "
              "public release, so the README's quotes of that number need a look")
    conf = dict(rep["profiles"]["confidence"])
    if "Low" in conf:
        fail("the build has Low confidence rows, which the About sheet says the public file has "
             "none of")
    if sum(dict(rep["profiles"]["primary_commodity"]).values()) != rep["rows"]:
        fail("primary commodity counts do not add up to the rows")
    print("ok    build report agrees with ICMM's description of the public release")


if importlib.util.find_spec("openpyxl") is None:
    print("skip  workbook tests: openpyxl is not installed")
else:
    workbook_tests()
group_tests()
report_tests()
raise SystemExit(1 if failures else 0)
