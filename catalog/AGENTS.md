# AGENTS.md: ICMM Global Mining Dataset

Guidance for AI agents and automated clients working with this catalog.

**One rule survives every edit to this file.** Every claim here is either quoted
from a source or measured from the data, and each data claim sits next to a
query that returns the rows contradicting it. If you cannot point at where a
fact came from, it does not belong in this file.

## What this catalog holds

The root is <https://data.source.coop/portolan-mirrors/icmm-global-mining/catalog.json>.
It mirrors one dataset, the public release of the
[ICMM Global Mining Dataset](https://www.icmm.com/global-datasets/mining-metals-facilities)
version 2 (November 2026), published by the International Council on Mining and
Metals under CC BY 4.0:

| Collection | File | One row per |
|---|---|---|
| [mining-facilities](mining-facilities/AGENTS.md) | `mining-facilities/mining-facilities.parquet` | large-scale, formal mine, smelter, refinery, plant or steel plant |

Prefix the file with `https://data.source.coop/portolan-mirrors/icmm-global-mining/`.
The row count is `table:row_count` in `mining-facilities/collection.json`.
ICMM's unchanged workbook is beside it as `mining-facilities/global-mining-dataset-2.xlsx`.

## How to read it

DuckDB reads the GeoParquet over HTTPS with no setup. The columns keep ICMM's
names, spaces and slash included, so quote them. The geometry column is
`geometry` (points, OGC:CRS84: longitude, latitude in degrees), and `bbox` is
its GeoParquet 1.1 covering. Distances in degrees are meaningless; use
`ST_Distance_Sphere` (metres) as the collection guide's recipe does.

```sql
SELECT "Primary Commodity", count(*) AS facilities
FROM read_parquet('https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet')
GROUP BY ALL
ORDER BY facilities DESC
LIMIT 10;
```

## Join keys

There is one table, so nothing joins inside the catalog. `ICMMID` is the key:
it is unique and never null. `Mine Name` is not unique ("PT Atlas Resources
Tbk", for one, names several rows).
<!-- SELECT 'ICMMID not unique or null' WHERE (SELECT count(DISTINCT "ICMMID") FROM read_parquet('https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet')) <> (SELECT count(*) FROM read_parquet('https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet')) UNION ALL SELECT 'PT Atlas names one row or none' WHERE (SELECT count(*) FROM read_parquet('https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet') WHERE "Mine Name" = 'PT Atlas Resources Tbk') < 2 -->

To join other data by country, note that `Country/region` uses names such as
"United States of America", "Viet Nam" and "Taiwan, Province of China"; there is
no ISO code column. Each country/region belongs to exactly one `Region`.
<!-- SELECT "Country/region" FROM read_parquet('https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet') GROUP BY 1 HAVING count(DISTINCT "Region") > 1 -->

The [global mining polygons](https://data.source.coop/portolan-mirrors/global-mining-polygons/catalog.json)
catalog maps mining land-use footprints (Maus et al. v2); these points join to
it only spatially.

## Quirks that produce silently wrong answers

- This is the public subset. ICMM: "The public Global Mining Dataset excludes 4,402 facilities that exist in the complete Global Mining Dataset but are unable to be shared publicly due to S&P's licensing restrictions." The counts in ICMM's report (11,672 facilities) are of the complete dataset and will not match a count of this file.
- No row has Confidence Factor `Low`: Low means a single S&P source, and those are withheld.
  <!-- SELECT "ICMMID" FROM read_parquet('https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet') WHERE "Confidence Factor" NOT IN ('High', 'Moderate', 'Very Low') -->
- A commodity can be in three columns. Counting only `Primary Commodity` misses sites where it is secondary or listed in `Other Commodities`; the [collection guide](mining-facilities/AGENTS.md) has a query that searches all three.
- Values are kept as published, so an empty `Other Commodities` can be an empty string as well as null (the [collection README](mining-facilities/README.md#known-limitations) gives the count); test it with `coalesce("Other Commodities", '') <> ''`.
  <!-- SELECT 'no empty strings' WHERE NOT EXISTS (SELECT 1 FROM read_parquet('https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet') WHERE "Other Commodities" = '') -->

## Structure

The root has one child collection. Its single GeoParquet is a collection-level
`data` asset with no items, so there is no `items.parquet`. Assets and
structural links resolve relative to the object that carries them; the root
and the collection also carry absolute `self` links.
