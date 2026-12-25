#!/usr/bin/env python3
"""Probe and download ICMM's v2 XLSX.

    python3 tools/fetch.py --out ../icmm-global-mining-work/raw

The probe is one GET of the dataset page (which dataset files it links) and
one HEAD of the v2 XLSX (ETag, Last-Modified, Content-Length). ICMM
publishes no checksum, so `download` records the file's MD5 itself.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import icmm  # noqa: E402

DATASET_LINK = re.compile(r'href="(?:https://www\.icmm\.com)?'
                          r'(/website/data/\d{4}/global-mining-dataset[^"?]*\.xlsx)')


def request(url: str, method: str = "GET", timeout: int = 120, tries: int = 5):
    """urlopen with retries and a growing pause; a 4xx other than 429 is final."""
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, method=method,
                                         headers={"User-Agent": icmm.USER_AGENT})
            return urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as exc:
            if 400 <= exc.code < 500 and exc.code != 429 or attempt == tries - 1:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == tries - 1:
                raise
        time.sleep(2 ** attempt * 3)
    raise AssertionError("unreachable")


def dataset_links(html: str) -> list[str]:
    """The dataset XLSX paths the page links, without cache-busting queries."""
    return sorted(set(DATASET_LINK.findall(html)))


def page_record() -> dict:
    with request(icmm.PAGE) as r:
        html = r.read().decode("utf-8", "replace")
    return {"dataset_files": dataset_links(html)}


def xlsx_record() -> dict:
    """The HTTP validators of the v2 XLSX."""
    with request(icmm.XLSX_URL, method="HEAD") as r:
        h = r.headers
        return {"url": icmm.XLSX_URL, "etag": h.get("ETag"),
                "last_modified": h.get("Last-Modified"),
                "size": int(h["Content-Length"]) if h.get("Content-Length") else None}


def new_files(page: dict) -> list[str]:
    """Dataset files on the page that this mirror has not reviewed."""
    return [p for p in page["dataset_files"] if p not in icmm.KNOWN_DATASET_FILES]


def md5_of(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def download(out: Path) -> tuple[Path, str]:
    """Download the v2 XLSX to out/; its path and MD5."""
    out.mkdir(parents=True, exist_ok=True)
    dest = out / icmm.XLSX_NAME
    tmp = dest.with_suffix(".xlsx.part")
    with request(icmm.XLSX_URL, timeout=300) as r, tmp.open("wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    if tmp.read_bytes()[:2] != b"PK":
        tmp.unlink()
        raise SystemExit(f"{icmm.XLSX_URL} did not return an XLSX (zip) file")
    tmp.replace(dest)
    return dest, md5_of(dest)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    print(json.dumps({"page": page_record(), "xlsx": xlsx_record()}, indent=1))
    print(download(a.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
