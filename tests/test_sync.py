#!/usr/bin/env python3
"""Unit gates for the change detection in tools/sync.py, with no network.

1. The first run, a changed ETag, Last-Modified or size, and --force
   download; a page change alone is recorded; an unchanged record does
   nothing.
2. A dataset file the mirror has not reviewed, or a page without the v2 link,
   stops for review. The page parser finds links with and without the host
   and drops cache-busting queries.
3. A changed header whose bytes are unchanged publishes metadata only and
   keeps the data sync time.
4. tools/upstream.json holds what the probe compares, so a quiet week stays
   quiet. The version label is sortable and colon-free.

    python3 tests/test_sync.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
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
