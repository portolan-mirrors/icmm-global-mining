#!/usr/bin/env python3
"""Keep the mirror in step with ICMM's v2 XLSX.

ICMM can change the v2 file in place (its Last-Modified is 2026-12-09, after
the 12 November 2026 release), and a new version arrives as a new file on the
dataset page. The probe is one GET of the page and one HEAD of the XLSX a
week, and almost every run stops there:

    python3 tools/sync.py --work ../icmm-global-mining-work [--force] [--dry-run]

1. Read the dataset files the page links and the XLSX's ETag,
   Last-Modified and Content-Length. Compare them with tools/upstream.json.
2. A dataset file this mirror has not reviewed (tools/icmm.py
   KNOWN_DATASET_FILES), or a v2 file the page no longer links: stop with an
   error, so the failure issue asks a person to check the licence and the
   columns before the mirror follows.
3. Changed HTTP validators (or --force): download the XLSX. If its MD5 equals
   the recorded one, only the record changes (changed=metadata). Otherwise
   rebuild (tools/build_data.py, whose guards stop on a changed header,
   licence statement, unknown code value or a count that disagrees with the
   Supplemental Sheet). If the rows changed, archive the GeoParquet and XLSX
   the bucket serves as versions/<previous sync>.parquet and .xlsx after
   checking them against collection.json, and re-render the thumbnail. A new
   file whose rows hash the same publishes the new XLSX without an archive of
   the rows.

Then regenerate the metadata (tools/make_catalog.py) and stage the files the
workflow uploads: <work>/stage-archive first, <work>/stage-data next, then
the metadata. A failure anywhere restores every generated file and the state
files, so a retry sees the same change.

In GitHub Actions it writes `changed=` to $GITHUB_OUTPUT: `false`,
`metadata` (publish and commit metadata only) or `true` (archive, data and
metadata). --dry-run also writes `due=true` when a real run would act, so the
workflow installs the build tools only then.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_data  # noqa: E402
import fetch  # noqa: E402
import icmm  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = ROOT / "tools" / "upstream.json"
REPORT = ROOT / "tools" / "build_report.json"
STATE = (UPSTREAM, REPORT)
CATALOG = ROOT / "catalog"
VALIDATORS = ("etag", "last_modified", "size")


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def output(**kv) -> None:
    gh = os.environ.get("GITHUB_OUTPUT")
    for k, v in kv.items():
        print(f"{k}={v}")
        if gh:
            with open(gh, "a") as f:
                f.write(f"{k}={v}\n")


def version_label(stamp: str) -> str:
    """2026-12-25T03:00:00Z -> 2026-12-25T030000Z: a sortable, colon-free key."""
    return stamp.replace(":", "")


def generated_files() -> list[Path]:
    """The exact files tools/make_catalog.py and tools/thumbnail.py write."""
    d = CATALOG / icmm.CID
    return ([CATALOG / "catalog.json", CATALOG / "README.md", d / "collection.json",
             d / "README.md", d / "thumbnail.png"]
            + [d / "styles" / f"{st['id']}.json" for st in icmm.STYLES])


def tile_settings(report: dict) -> list:
    """What shapes the PMTiles besides the rows."""
    return [report.get(k) for k in ("tile_columns", "tile_maxzoom", "tippecanoe_args",
                                    "pmtiles_center")]


def review_needed(page: dict) -> list[str]:
    """Reasons a person must look before the mirror follows ICMM."""
    out = [f"the dataset page links a file this mirror has not reviewed: {p}"
           for p in fetch.new_files(page)]
    if icmm.XLSX_PATH not in page["dataset_files"]:
        out.append(f"the dataset page no longer links {icmm.XLSX_PATH}")
    return out


def decide(old: dict, page: dict, xlsx: dict, force: bool = False) -> dict:
    """What changed upstream since tools/upstream.json."""
    first = "xlsx" not in old
    file_changed = first or any(old["xlsx"].get(k) != xlsx.get(k) for k in VALIDATORS)
    return {"download": force or file_changed,
            "record": first or file_changed or old.get("page") != page,
            "rebuild": force}


def download(url: str, dest: Path) -> str | None:
    """Download url to dest; its multihash, or None on 404."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": icmm.USER_AGENT})
        with urllib.request.urlopen(req, timeout=300) as r, dest.open("wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise
    return build_data.file_multihash(dest)


def archive_current(label: str, stage: Path) -> list[Path]:
    """Stage the GeoParquet and XLSX the bucket serves as versions/<label>.*,
    each checked against the file:checksum in collection.json. When the live
    file no longer matches, an earlier run may have uploaded its archive and
    new data and then failed before its metadata: if versions/<label>.* in the
    bucket matches collection.json, that archive is used. Otherwise something
    else wrote to the bucket, and the sync stops."""
    coll = json.loads((CATALOG / icmm.CID / "collection.json").read_text())
    out = []
    for key, name, suffix in (("data", f"{icmm.CID}.parquet", ".parquet"),
                              ("source", icmm.XLSX_NAME, ".xlsx")):
        want = coll["assets"][key]["file:checksum"]
        dest = stage / icmm.CID / "versions" / f"{label}{suffix}"
        got = download(f"{icmm.PUBLIC}/{icmm.CID}/{name}", dest)
        if got != want:
            got = download(f"{icmm.PUBLIC}/{icmm.CID}/versions/{label}{suffix}", dest)
            if got == want:
                print(f"the live {name} differs from collection.json, but "
                      f"versions/{label}{suffix} matches it; using that archive")
        if got != want:
            raise SystemExit(f"the published {name} does not match collection.json ({got} != "
                             f"{want}). Something else wrote to the bucket; stop.")
        out.append(dest)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", type=Path, default=ROOT.parent / f"{icmm.SLUG}-work")
    ap.add_argument("--force", action="store_true", help="download and rebuild regardless")
    ap.add_argument("--dry-run", action="store_true", help="report what changed and stop")
    args = ap.parse_args()
    work = args.work.resolve()
    old = json.loads(UPSTREAM.read_text()) if UPSTREAM.exists() else {}
    page, xlsx = fetch.page_record(), fetch.xlsx_record()
    what = decide(old, page, xlsx, args.force)
    print(json.dumps({"page": page, "xlsx": xlsx, "changed": what}, indent=1))
    review = review_needed(page)
    if review:
        raise SystemExit("stop for review: " + "; ".join(review) + ". Check the licence and the "
                         "columns, then update tools/icmm.py.")
    if not any(what.values()):
        print("upstream unchanged; nothing to do")
        output(changed="false", due="false")
        return 0
    if args.dry_run:
        print(f"dry run: would act on {[k for k, v in what.items() if v]}")
        output(changed="false", due="true")
        return 0
    saved = {p: p.read_bytes() for p in STATE if p.exists()}
    snapshot = {p: p.read_bytes() for p in generated_files() if p.exists()}
    try:
        return run(work, old, page, xlsx, what, now())
    except BaseException:
        for path in STATE:
            if path in saved:
                path.write_bytes(saved[path])
            else:
                path.unlink(missing_ok=True)
        for path in generated_files():
            if path not in snapshot:
                path.unlink(missing_ok=True)
        for path, data in snapshot.items():
            if not path.exists() or path.read_bytes() != data:
                path.write_bytes(data)
        print("sync failed: the generated catalog files and the state files restored",
              file=sys.stderr)
        raise


def run(work: Path, old: dict, page: dict, xlsx: dict, what: dict, stamp: str) -> int:
    stage, data_stage = work / "stage-archive", work / "stage-data"
    for d in (stage, data_stage):
        shutil.rmtree(d, ignore_errors=True)
    new_rows = new_files = False
    md5 = old.get("xlsx", {}).get("md5")
    if what["download"]:
        _path, md5 = fetch.download(work / "raw")
        prev = json.loads(REPORT.read_text()) if REPORT.exists() else {}
        if what["rebuild"] or md5 != old.get("xlsx", {}).get("md5"):
            subprocess.run([sys.executable, str(ROOT / "tools" / "build_data.py"), "--work",
                            str(work)], check=True)
            rep = json.loads(REPORT.read_text())
            new_rows = rep["row_hash"] != prev.get("row_hash")
            new_files = (new_rows or md5 != old.get("xlsx", {}).get("md5")
                         or tile_settings(rep) != tile_settings(prev))
            if not new_files:
                print("the rebuild equals the published files; publishing metadata only")
        else:
            print("the XLSX bytes are unchanged (same MD5); recording the new headers only")
    archive_args = []
    if new_rows and old.get("synced"):
        label = version_label(old["synced"])
        for path in archive_current(label, stage):
            archive_args += ["--archive", f"{label}:{path}"]
    up = {"page": page, "xlsx": {**xlsx, "md5": md5},
          "synced": stamp if new_files or not old.get("synced") else old["synced"],
          "checked": stamp}
    UPSTREAM.write_text(json.dumps(up, indent=1, ensure_ascii=False) + "\n")
    catalog = [sys.executable, str(ROOT / "tools" / "make_catalog.py")]
    if new_files:
        catalog += ["--data-dir", str(work / "publish")]
    subprocess.run(catalog + archive_args, check=True)
    if not new_files:
        output(changed="metadata")
        return 0
    thumb = subprocess.run([sys.executable, str(ROOT / "tools" / "thumbnail.py"),
                            "--data-dir", str(work / "publish")])
    if thumb.returncode != 0:
        print("thumbnail render failed or no server; the previous thumbnail stays")
    # Again, so the thumbnail's checksum is current; the archive recorded
    # above is kept from collection.json.
    subprocess.run(catalog, check=True)
    for name in (f"{icmm.CID}.parquet", f"{icmm.CID}.pmtiles", icmm.XLSX_NAME):
        dest = data_stage / icmm.CID / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        os.link(work / "publish" / icmm.CID / name, dest)
    print(f"staged: archive in {stage}, new files in {data_stage}")
    output(changed="true")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
