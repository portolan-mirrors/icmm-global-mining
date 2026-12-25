# AGENTS.md: mining-facilities

Guidance for agents querying this collection. Read the [catalog agent guide](../AGENTS.md)
first. Every claim below is quoted from ICMM (the About sheet of the workbook,
the [dataset page](https://www.icmm.com/global-datasets/mining-metals-facilities)
or the [v2 report](https://www.icmm.com/website/data/2026/research_global-mining-dataset-2.pdf))
or measured from the data, with a query beside it that returns contradicting rows.

## The file

`https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet`:
GeoParquet 1.1, one row per facility, point `geometry` in OGC:CRS84
(longitude, latitude in degrees) with a `bbox` covering column. Measure
distances with `ST_Distance_Sphere`, which returns metres, as the recipe below
does; `ST_Distance` on these points returns degrees. The twelve columns of ICMM's "Dataset Version 2" sheet
keep their names and values: `ICMMID`, `Confidence Factor`, `Mine Name`,
`Group Names`, `Latitude`, `Longitude`, `Asset Type`, `Country/region`,
`Region`, `Primary Commodity`, `Secondary Commodity`, `Other Commodities`.
Meanings are in `table:columns` of [collection.json](collection.json).

The geometry is the point at `Longitude`, `Latitude`, so the two agree exactly.
<!-- SELECT "ICMMID" FROM read_parquet('https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet') WHERE bbox.xmin <> "Longitude" OR bbox.ymin <> "Latitude" OR bbox.xmax <> "Longitude" OR bbox.ymax <> "Latitude" -->

## Recipes

Facilities by primary commodity (the count the request for this mirror asked for):

```sql
SELECT "Primary Commodity", count(*) AS facilities
FROM read_parquet('https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet')
GROUP BY ALL
ORDER BY facilities DESC;
```

Sites that produce lithium in any of the three commodity columns, split on `;`
and trimmed:

```sql
SELECT "ICMMID", "Mine Name", "Country/region", "Asset Type", "Primary Commodity"
FROM read_parquet('https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet')
WHERE list_contains(list_transform(string_split(concat_ws(';', "Primary Commodity",
        "Secondary Commodity", "Other Commodities"), ';'), lambda x: trim(x)), 'lithium')
ORDER BY "Country/region", "Mine Name";
```

Mines with co-located processing, by region (`Asset Type` names several
facility types separated by `; `):

```sql
SELECT "Region", count(*) AS sites
FROM read_parquet('https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet')
WHERE "Asset Type" LIKE 'Mine; %'
GROUP BY ALL
ORDER BY sites DESC;
```

Copper facilities within 100 km of a point (Antofagasta), by great-circle distance:

```sql
INSTALL spatial; LOAD spatial; SET geometry_always_xy = true;
SELECT "Mine Name", "Asset Type",
       round(ST_Distance_Sphere(geometry, ST_Point(-70.40, -23.65)) / 1000, 1) AS km
FROM read_parquet('https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet')
WHERE "Primary Commodity" = 'copper'
  AND ST_Distance_Sphere(geometry, ST_Point(-70.40, -23.65)) < 100000
ORDER BY km;
```

## Quirks

- `Asset Type` always separates its parts with `; `, so `LIKE 'Mine; %'` and `split` on `'; '` are safe there.
  <!-- SELECT "Asset Type" FROM read_parquet('https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet') WHERE "Asset Type" LIKE '%;%' AND "Asset Type" NOT LIKE '%; %' -->
- `Other Commodities` mixes `;` and `; ` as separators: trim after splitting.
  <!-- SELECT 'not both separators' WHERE NOT EXISTS (SELECT 1 FROM read_parquet('https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet') WHERE "Other Commodities" LIKE '%; %') OR NOT EXISTS (SELECT 1 FROM read_parquet('https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet') WHERE regexp_matches("Other Commodities", ';[^ ]')) -->
- `Primary Commodity` is lower case except ICMM's group names `PGE/PGM` and `REE`, and says `iron`, never `iron ore`; `Secondary Commodity` has both `iron` and `iron ore`. Normalize before comparing the columns.
  <!-- SELECT "Primary Commodity" FROM read_parquet('https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet') WHERE ("Primary Commodity" <> lower("Primary Commodity") AND "Primary Commodity" NOT IN ('PGE/PGM', 'REE')) OR "Primary Commodity" = 'iron ore' UNION ALL SELECT 'secondary lacks iron or iron ore' WHERE (SELECT count(DISTINCT "Secondary Commodity") FROM read_parquet('https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet') WHERE "Secondary Commodity" IN ('iron', 'iron ore')) <> 2 -->
- Some text values keep surrounding spaces as published, in `Mine Name` and `Secondary Commodity`; trim before grouping. The [README](README.md#known-limitations) gives the current counts.
  <!-- SELECT 'no untrimmed Mine Name' WHERE NOT EXISTS (SELECT 1 FROM read_parquet('https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet') WHERE "Mine Name" <> trim("Mine Name")) UNION ALL SELECT 'no untrimmed Secondary Commodity' WHERE NOT EXISTS (SELECT 1 FROM read_parquet('https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet') WHERE "Secondary Commodity" <> trim("Secondary Commodity")) -->
- `Group Names` can be very long (hundreds of names for one site), can be null, and can hold a single name with no `;`; do not read a non-null value as proof that sites were merged. The README names the longest. A merged site's point is an average: "For clustered sites, the latitude and longitude are representative central coordinates" (About sheet), so it may not sit on any one pit.
  <!-- SELECT 'no group of 100 or more names' WHERE NOT EXISTS (SELECT 1 FROM read_parquet('https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet') WHERE len(string_split("Group Names", ';')) >= 100) UNION ALL SELECT 'no null Group Names' WHERE NOT EXISTS (SELECT 1 FROM read_parquet('https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet') WHERE "Group Names" IS NULL) UNION ALL SELECT 'no single-name Group Names' WHERE NOT EXISTS (SELECT 1 FROM read_parquet('https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet') WHERE "Group Names" NOT LIKE '%;%') -->
- The dataset "does not include data on capacity or production volume" (dataset page): a count of sites is not a measure of output.

## How it was built

See `processing_notes` in [collection.json](collection.json) and
`tools/build_data.py` in the [repository](https://github.com/portolan-mirrors/icmm-global-mining).
The build checks the counts per country/region and per primary commodity
against the workbook's own Supplemental Sheet.
