#!/usr/bin/env python3
"""Unit gates for the change detection in tools/sync.py, with no network.

1. The first run, a changed ETag, Last-Modified or size, and --force
   download; a page change alone is recorded; an unchanged record does
   nothing.
2. archive_current stages a matching live file, accepts an earlier archive
   when the live file moved, and stops otherwise; a changed-rows run
   archives, stages the new files and outputs changed=true.
3. A dataset file the mirror has not reviewed, or a page without the v2 link,
   stops for review. The page parser finds links with and without the host
   and drops cache-busting queries.
4. A changed header whose bytes are unchanged publishes metadata only and
   keeps the data sync time.
5. tools/upstream.json holds what the probe compares, so a quiet week stays
   quiet. The version label is sortable and colon-free.

    python3 tests/test_sync.py
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import fetch  # noqa: E402
import icmm  # noqa: E402
import sync  # noqa: E402

failures = []


def fail(msg: str) -> None:
    failures.append(msg)
    print(f"FAIL  {msg}")


PAGE = {"dataset_files": list(icmm.KNOWN_DATASET_FILES)}
XLSX = {"url": icmm.XLSX_URL, "etag": '"bb70b-1"', "last_modified": "Wed, 09 Dec 2026 14:38:24 GMT",
        "size": 767755}
OLD = {"page": PAGE, "xlsx": {**XLSX, "md5": "f" * 32}, "synced": "2026-12-25T00:00:00Z"}
NONE = {"download": False, "record": False, "rebuild": False}


def case(name, old, page, xlsx, want, force=False):
    got = sync.decide(old, page, xlsx, force)
    if got != want:
        fail(f"{name}: {got} != {want}")
    else:
        print(f"ok    {name}")


case("unchanged", OLD, PAGE, XLSX, NONE)
case("first run", {}, PAGE, XLSX, {**NONE, "download": True, "record": True})
case("forced", OLD, PAGE, XLSX, {**NONE, "download": True, "rebuild": True}, force=True)
for key, value in (("etag", '"bb70b-2"'), ("last_modified", "Thu, 10 Dec 2026 00:00:00 GMT"),
                   ("size", 1)):
    case(f"changed {key}", OLD, PAGE, {**XLSX, key: value},
         {**NONE, "download": True, "record": True})
case("page change only", OLD, {"dataset_files": PAGE["dataset_files"][1:]}, XLSX,
     {**NONE, "record": True})

if sync.review_needed(PAGE):
    fail(f"the known page needs review: {sync.review_needed(PAGE)}")
v3 = {"dataset_files": PAGE["dataset_files"] + ["/website/data/2027/global-mining-dataset-3.xlsx"]}
if not sync.review_needed(v3):
    fail("a new dataset file does not stop for review")
if not sync.review_needed({"dataset_files": PAGE["dataset_files"][:2]}):
    fail("a page without the v2 link does not stop for review")
html = ('<a href="/website/data/2026/global-mining-dataset-2.xlsx?cb=155137">x</a>'
        '<a href="https://www.icmm.com/website/data/2026/global-mining-dataset-2.xlsx">v2</a>'
        '<a href="/website/data/2026/research_global-mining-dataset-2.pdf?cb=1">pdf</a>'
        '<a href="/website/data/2025/global-mining-dataset.xlsx?cb=2">v1</a>')
if fetch.dataset_links(html) != ["/website/data/2025/global-mining-dataset.xlsx",
                                 icmm.XLSX_PATH]:
    fail(f"dataset_links: {fetch.dataset_links(html)}")
print("ok    review stops and page parsing")


def same_bytes_run() -> None:
    """New headers, same MD5: no rebuild, changed=metadata, synced kept."""
    calls, outputs = [], {}
    saved = (fetch.download, subprocess.run, sync.output, sync.UPSTREAM)
    tmp = Path(tempfile.mkdtemp())
    fetch.download = lambda out: (out / "x.xlsx", OLD["xlsx"]["md5"])
    subprocess.run = lambda cmd, **kw: calls.append(Path(cmd[1]).name)
    sync.output = lambda **kv: outputs.update(kv)
    sync.UPSTREAM = tmp / "upstream.json"
    try:
        sync.run(tmp / "work", OLD, PAGE, {**XLSX, "etag": '"new"'},
                 {"download": True, "record": True, "rebuild": False}, "2027-01-01T00:00:00Z")
        up = json.loads((tmp / "upstream.json").read_text())
    finally:
        fetch.download, subprocess.run, sync.output, sync.UPSTREAM = saved
    if calls != ["make_catalog.py"] or outputs.get("changed") != "metadata":
        fail(f"same-bytes run: calls {calls}, outputs {outputs}")
    elif up["synced"] != OLD["synced"] or up["xlsx"]["etag"] != '"new"':
        fail(f"same-bytes run state: {up}")
    else:
        print("ok    a new header with the same bytes publishes metadata only")


same_bytes_run()

def archive_cases() -> None:
    """archive_current: a live file matching collection.json is staged; a
    live file that differs is accepted only when the bucket's archive for the
    label matches; otherwise the sync stops."""
    tmp = Path(tempfile.mkdtemp())
    cdir = tmp / "catalog" / icmm.CID
    cdir.mkdir(parents=True)
    good = {"data": b"old parquet", "source": b"old xlsx"}
    sums = {k: "1220" + hashlib.sha256(v).hexdigest() for k, v in good.items()}
    (cdir / "collection.json").write_text(json.dumps(
        {"assets": {k: {"file:checksum": v} for k, v in sums.items()}}))
    served: dict[str, bytes] = {}

    def fake_download(url, dest):
        dest.parent.mkdir(parents=True, exist_ok=True)
        key = url.rsplit(f"/{icmm.CID}/", 1)[1]
        if key not in served:
            return None
        dest.write_bytes(served[key])
        return "1220" + hashlib.sha256(served[key]).hexdigest()

    saved = (sync.download, sync.CATALOG)
    sync.download, sync.CATALOG = fake_download, tmp / "catalog"
    label = "2026-12-25T000000Z"
    try:
        served.update({f"{icmm.CID}.parquet": good["data"], icmm.XLSX_NAME: good["source"]})
        paths = sync.archive_current(label, tmp / "stage")
        if [p.name for p in paths] != [f"{label}.parquet", f"{label}.xlsx"]:
            fail(f"archive_current staged {paths}")
        served.update({f"{icmm.CID}.parquet": b"new", icmm.XLSX_NAME: b"new",
                       f"versions/{label}.parquet": good["data"],
                       f"versions/{label}.xlsx": good["source"]})
        sync.archive_current(label, tmp / "stage2")
        served.pop(f"versions/{label}.parquet")
        try:
            sync.archive_current(label, tmp / "stage3")
            fail("archive_current accepted a live file and an archive that both differ")
        except SystemExit:
            pass
    finally:
        sync.download, sync.CATALOG = saved
    print("ok    archive_current: match, earlier archive, and stop")


def changed_rows_run() -> None:
    """New bytes with new rows: build, archive, --archive reaches the first
    make_catalog call, and changed=true."""
    calls, outputs = [], {}
    tmp = Path(tempfile.mkdtemp())
    work = tmp / "work"
    pub = work / "publish" / icmm.CID
    pub.mkdir(parents=True)
    for name in (f"{icmm.CID}.parquet", f"{icmm.CID}.pmtiles", icmm.XLSX_NAME):
        (pub / name).write_bytes(b"x")
    report = tmp / "build_report.json"
    report.write_text(json.dumps({"row_hash": "old"}))

    def fake_run(cmd, **kw):
        calls.append([Path(cmd[1]).name] + cmd[2:])
        if Path(cmd[1]).name == "build_data.py":
            report.write_text(json.dumps({"row_hash": "new"}))
        return types.SimpleNamespace(returncode=0)

    saved = (fetch.download, subprocess.run, sync.output, sync.UPSTREAM, sync.REPORT,
             sync.archive_current)
    fetch.download = lambda out: (out / "x.xlsx", "0" * 32)
    subprocess.run = fake_run
    sync.output = lambda **kv: outputs.update(kv)
    sync.UPSTREAM, sync.REPORT = tmp / "upstream.json", report
    sync.archive_current = lambda label, stage: [stage / f"{label}.parquet"]
    try:
        sync.run(work, OLD, PAGE, {**XLSX, "etag": '"new"'},
                 {"download": True, "record": True, "rebuild": False}, "2027-01-01T00:00:00Z")
    finally:
        (fetch.download, subprocess.run, sync.output, sync.UPSTREAM, sync.REPORT,
         sync.archive_current) = saved
    names = [c[0] for c in calls]
    first_catalog = next((c for c in calls if c[0] == "make_catalog.py"), [])
    if names[:1] != ["build_data.py"] or "--archive" not in first_catalog:
        fail(f"changed-rows run calls: {calls}")
    elif outputs.get("changed") != "true" or not (work / "stage-data" / icmm.CID /
                                                    icmm.XLSX_NAME).exists():
        fail(f"changed-rows run outputs {outputs} or staged files missing")
    else:
        print("ok    a changed-rows run archives, stages the files and outputs changed=true")


archive_cases()
changed_rows_run()

up = json.loads((ROOT / "tools" / "upstream.json").read_text())
for key in ("page", "xlsx", "synced", "checked"):
    if key not in up:
        fail(f"tools/upstream.json has no {key!r}")
for key in (*sync.VALIDATORS, "md5", "url"):
    if key not in up.get("xlsx", {}):
        fail(f"tools/upstream.json xlsx has no {key!r}")
probe = {k: v for k, v in up["xlsx"].items() if k != "md5"}
if sync.decide(up, up["page"], probe) != NONE:
    fail("tools/upstream.json does not compare equal to itself")
if sync.review_needed(up["page"]):
    fail("tools/upstream.json records a page that needs review")
if sync.version_label("2026-12-25T03:04:05Z") != "2026-12-25T030405Z":
    fail("version_label")
print("ok    state file and version label")
raise SystemExit(1 if failures else 0)
