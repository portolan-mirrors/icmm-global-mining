# icmm-global-mining

The git-backed [Portolan](https://www.portolan-sdi.org/) catalog of the public
[ICMM Global Mining Dataset](https://www.icmm.com/global-datasets/mining-metals-facilities)
version 2 (November 2026) from the International Council on Mining and Metals:
7,270 large-scale, formal mines, smelters, refineries, processing plants and
steel plants in 129 countries and regions, with commodities, asset types and
ICMM's confidence factor.

- Catalog: <https://data.source.coop/portolan-mirrors/icmm-global-mining/catalog.json>
- Data browser: <https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/icmm-global-mining/catalog.json>
- Source Cooperative: <https://source.coop/portolan-mirrors/icmm-global-mining>
- Upstream: ICMM's [v2 XLSX](https://www.icmm.com/website/data/2026/global-mining-dataset-2.xlsx)
  and [report](https://www.icmm.com/website/data/2026/research_global-mining-dataset-2.pdf) (CC BY 4.0)
- Related: [global-mining-polygons](https://github.com/portolan-mirrors/global-mining-polygons)
  (Maus et al. mining footprints)
- Request: [portolan-data#209](https://github.com/portolan-sdi/portolan-data/issues/209)
- Contact: nissim@radiant.earth

## What is published

One collection, `mining-facilities`: a GeoParquet 1.1 of points with every
column of ICMM's "Dataset Version 2" sheet under its published name, PMTiles,
three map styles (primary commodity, asset type, confidence factor), a
thumbnail, ICMM's workbook unchanged, and READMEs with the commodity, asset
type, region and country counts. Every asset carries `file:size` and
`file:checksum`.

Credit, as ICMM asks: "Source: ICMM Global Mining Dataset Version 2 (November
2026), © ICMM 2026, licensed under CC BY 4.0." This copy changes the format
(XLSX to GeoParquet and PMTiles, with a point geometry added); the data
values are unchanged.

Facilities by commodity:

```sql
SELECT "Primary Commodity", count(*) AS facilities
FROM read_parquet('https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet')
GROUP BY ALL
ORDER BY facilities DESC;
```

The top of the result (the full table is in the
[collection README](catalog/mining-facilities/README.md#quick-start)):

| Primary Commodity | facilities |
|---|---|
| coal | 3,632 |
| gold | 872 |
| copper | 697 |
| iron | 572 |
| nickel | 288 |
| zinc | 228 |
| tin | 112 |
| silver | 110 |
| lead | 103 |
| steel | 83 |

## How this mirror stays current

ICMM releases new versions months apart (September 2025, July 2026, November
2026) and the v2 file can change in place: its Last-Modified is 2026-12-09, after the
12 November release.
The weekly [sync workflow](.github/workflows/sync.yml) (Mondays 06:37 UTC)
makes one GET of the dataset page and one HEAD of the XLSX, and compares them
with [`tools/upstream.json`](tools/upstream.json):

- Nothing changed (the usual week): no download, no upload, no commit. The run
  only republishes `catalog/` if the bucket lags `main`.
- The XLSX's ETag, Last-Modified or size changed: it is downloaded. Same bytes
  (MD5) record the new headers only. New bytes are rebuilt by
  `tools/build_data.py`, whose guards stop on changed sheets, header or
  licence text, an unknown code value, or counts that disagree with the
  workbook's own Supplemental Sheet. If the rows changed, the old GeoParquet
  and XLSX are archived as `versions/<previous sync>.parquet` and `.xlsx`,
  then the archive, the new files and the metadata are uploaded in that order.
- The page links a dataset file the mirror has not reviewed (a version 3), or
  no longer links v2: the run fails and opens an issue, because a new version
  needs its licence and columns checked by a person first.

Uploads use the portolan-mirrors org OIDC role; no secrets are stored. A
separate job commits the regenerated metadata, and a failure opens one issue.
`.github/workflows/docs-check.yml` reruns every documented query against the
bucket weekly. Run `Sync` by hand with `dry_run` to see what would change, or
with `force` to rebuild.

## Working on it

See [AGENTS.md](AGENTS.md) for the generated files, the rebuild commands and
how publishing works.
