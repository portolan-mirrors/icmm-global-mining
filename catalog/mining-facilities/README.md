# Mining and metals facilities (ICMM Global Mining Dataset v2)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/collection.json) · [Source repository](https://github.com/portolan-mirrors/icmm-global-mining) · [Report a problem](https://github.com/portolan-mirrors/icmm-global-mining/issues) · [Hosting repository](https://source.coop/portolan-mirrors/icmm-global-mining)

The public release of the [ICMM Global Mining Dataset](https://www.icmm.com/global-datasets/mining-metals-facilities) version 2 (November 2026): 7,270 large-scale, formal mines, smelters, refineries, processing plants and steel plants in 129 countries and regions, one point per facility with its name, merged names, asset type, primary, secondary and other commodities, region and ICMM's confidence factor. Published by the [International Council on Mining and Metals](https://www.icmm.com/) under CC BY 4.0, converted from its XLSX to GeoParquet with every column and value kept. Read the [agent guide](AGENTS.md) before you count or join.

## What the data describes

ICMM calls the Global Mining Dataset "the most comprehensive single list of large-scale, formal mines, smelters, refineries and processing plants currently available" ([dataset page](https://www.icmm.com/global-datasets/mining-metals-facilities)). The complete version 2 holds 11,672 facilities; the public release mirrored here holds 7,270. "The public Global Mining Dataset excludes 4,402 facilities that exist in the complete Global Mining Dataset but are unable to be shared publicly due to S&P's licensing restrictions." The figures in ICMM's report are computed on the complete dataset, so counts from this file are smaller.

By ICMM's account the dataset "includes large-scale, active mines, smelters, refineries and processing plants worldwide" (dataset page). It "excludes quarries, exploration sites that have not moved beyond the exploration and feasibility phases, and historical and closed sites with no remaining visible footprint"; "Small-scale and artisanal mining is largely absent because it is not well captured by the source datasets used" (About sheet). It "does not include data on capacity or production volume" (dataset page).

The sources of the public release, as the About sheet lists them: the WAPHA Global Metal Mines Database (Hudson-Edwards et al. 2023), the Global Energy Monitor Global Coal Mine Tracker and Iron Ore Mines Tracker, the open database on global coal and metal mine production (Jasansky et al.), the Skarn Associates Database, and records contributed by member companies, industry associations and government bodies. Version 1.5 was validated against satellite imagery, reference datasets and land cover by AUYAN Ltd; version 2 adds primary-source contributions (report, Appendix).

## Quick start

The facilities by primary commodity:

```sql
-- Facilities by primary commodity, from the published GeoParquet
SELECT "Primary Commodity", count(*) AS facilities
FROM read_parquet('https://data.source.coop/portolan-mirrors/icmm-global-mining/mining-facilities/mining-facilities.parquet')
GROUP BY ALL
ORDER BY facilities DESC, "Primary Commodity";
```

The result for this build (7,270 rows):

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
| aluminium | 73 |
| barium | 64 |
| chromite | 64 |
| alumina | 49 |
| bauxite | 47 |
| tungsten | 46 |
| PGE/PGM | 41 |
| lithium | 40 |
| heavy mineral sands | 21 |
| phosphate | 21 |
| manganese | 15 |
| cobalt | 10 |
| uranium | 10 |
| ferronickel | 9 |
| diamond | 8 |
| ferromanganese | 6 |
| molybdenum | 6 |
| REE | 5 |
| antimony | 5 |
| ferrochrome | 5 |
| graphite | 4 |
| magnesium | 3 |
| niobium | 3 |
| borates | 2 |
| boron | 2 |
| ferrovanadium | 2 |
| mercury | 2 |
| potash | 2 |
| titanium | 2 |
| vanadium | 2 |
| cadmium | 1 |
| ferrosilicon manganese | 1 |
| fluorspar | 1 |
| tantalum | 1 |

## Columns

The twelve columns of the "Dataset Version 2" sheet keep their published names, so quote them in SQL (`"Primary Commodity"`). `geometry` and `bbox` are added. The quoted meanings are from the About sheet.

| Column | Type | Meaning |
|---|---|---|
| `ICMMID` | varchar | "A unique identifier for each site in the Dataset" (About sheet, where it is spelled ICMM ID). Unique in this file. |
| `Confidence Factor` | varchar | "A confidence rating assigned based on source verification": High, Moderate or Very Low. The public file has no Low rows, because Low means a single S&P source and every S&P record is withheld. |
| `Mine Name` | varchar | "The site name. Where possible, the mine name was sourced from high to very high confidence references." Not unique. |
| `Group Names` | varchar | Semicolon-separated names of every site that was merged into this one: "Sites within a 2.5 km radius were clustered, and sites with high similarity or identical names within a 15 km radius of each other were also clustered." Null for a site that was not merged. |
| `Latitude` | double | Latitude in decimal degrees, WGS 84, as published. "For clustered sites, the latitude and longitude are representative central coordinates ... derived from averaging the geocoordinates of all sites in the cluster." |
| `Longitude` | double | Longitude in decimal degrees, WGS 84, as published. |
| `Asset Type` | varchar | "Classification of the site as a mine, smelter, refinery, plant, steel plant, or combination": one or more of Mine, Smelter, Refinery, Plant and Steel Plant, separated by "; ". A combination is a co-located operation. |
| `Country/region` | varchar | Country or region name as published (for example "United States of America", "Taiwan, Province of China"). |
| `Region` | varchar | One of ICMM's seven analysis regions (report Table A3): Africa and the Middle East, Asia, Central Eurasia, Europe, North America, Oceania, South and Central America. |
| `Primary Commodity` | varchar | "The principal commodity extracted at the site, as reported in source documents", in lower case, with ICMM's groupings (coal, PGE/PGM, heavy mineral sands, REE). Never null. |
| `Secondary Commodity` | varchar | "The second-most significant commodity produced at the site, where applicable." Null for most rows. |
| `Other Commodities` | varchar | "Additional commodities mined or processed at the site; listed without ranking if sourced from multiple references." Separated by ";" or "; ". Null for most rows and an empty string for some, as published. |

## Confidence factor

| `Confidence Factor` | Facilities |
|---|---|
| High | 3,609 |
| Moderate | 2,935 |
| Very Low | 726 |

ICMM's definitions (About sheet): High is "facilities appearing across multiple primary datasets (Skarn Associates, S&P, Global Energy Monitor, WAPHA, and the Open database on global coal and metal mine production) or single-source entries originating from Skarn Associates (a very-high reliability provider) or from primary source data supplied through member and association contributions". Moderate is "single-source entries from high-reliability providers (Global Energy Monitor or the Open database on global coal and metal mine production)". Very Low is "single-source sites originating from the WAPHA database (due to higher validation issues during QA/QC)". Low means a single S&P source, and "no low confidence sites are listed within this dataset".

## Asset types

`Asset Type` names one or more of Mine, Smelter, Refinery, Plant and Steel Plant. The About sheet defines a smelter as a facility "that extracts metals from ores/concentrates", a refinery as one "that purifies raw metals ... into high-purity products (≥99%)", a plant as a "facility directly processing mined raw materials (e.g., by crushing, grinding, washing, leaching, flotation)", and a combination as "two or more co-located facilities ... within a 2.5km radius, or within a 15km radius with highly similar names". The asset-type style groups them as the report's Insight 1 does: mines, processing facilities, and mines with co-located processing.

| `Asset Type` | Group in the asset-type style | Facilities |
|---|---|---|
| Mine | Mine | 6,486 |
| Smelter | Processing facility | 200 |
| Mine; Plant | Mine with co-located processing | 140 |
| Smelter; Refinery | Processing facility | 107 |
| Plant | Processing facility | 85 |
| Refinery | Processing facility | 70 |
| Mine; Smelter | Mine with co-located processing | 50 |
| Mine; Smelter; Refinery | Mine with co-located processing | 34 |
| Mine; Refinery | Mine with co-located processing | 21 |
| Steel Plant | Processing facility | 21 |
| Smelter; Plant | Processing facility | 13 |
| Smelter; Refinery; Plant | Processing facility | 12 |
| Mine; Smelter; Plant | Mine with co-located processing | 9 |
| Refinery; Plant | Processing facility | 9 |
| Mine; Smelter; Refinery; Plant | Mine with co-located processing | 6 |
| Mine; Refinery; Plant | Mine with co-located processing | 2 |
| Refinery; Steel Plant | Processing facility | 2 |
| Smelter; Steel Plant | Processing facility | 2 |
| Mine; Smelter; Steel Plant | Mine with co-located processing | 1 |

## Commodities

`Primary Commodity` has 44 values, all lower case except ICMM's group names PGE/PGM and REE. The report's commodity standardisation groups platinum-group elements as PGE/PGM, heavy mineral sands, rare earth elements as REE, and every coal type as coal. `Secondary Commodity` and `Other Commodities` are free text from the sources and are not standardised: `Other Commodities` lists several values separated by `;` or `; `, and the secondary and other values include iron ore next to iron, individual platinum-group and rare-earth elements, and a few misspellings kept as published (`cadmiuum`, `zicron`, `bopper`).

Secondary commodities, trimmed: silver (506), gold (356), lead (191), copper (115), zinc (90), cobalt (89), molybdenum (46), PGE/PGM (41), nickel (28), iron ore (24), chromium (23), manganese (21), aluminium (17), tungsten (13), antimony (12), tantalum (12), tin (12), uranium (12), iron (10), arsenic (9), coal (7), bauxite (6), barium (5), magnesium (5), phosphate (5), REE (4), alumina (4), cadmium (4), ferronickel (4), potash (4), lithium (3), vanadium (3), chromite (2), ferrochrome (2), ferromolybdenum (2), heavy mineral sands (2), iridium (2), kaolin (2), mercury (2), niobium (2), caesium (1), calcined soda (1), ferromanganese (1), ferrosilicon (1), gallium (1), graphite (1), indium (1), phosphoric acid (1), potassium oxide (1), potassium sulfate (1), strontium (1), sulphuric acid (1).

Other commodities, split on `;` and trimmed: copper (67), silver (46), gold (44), nickel (26), rhodium (26), iridium (18), ruthenium (18), cadmium (17), zinc (17), cobalt (12), zircon (12), chromite (11), titanium (11), PGE/PGM (9), leucoxene (9), rutile (8), antimony (7), iron ore (7), lanthanides (7), lead (6), manganese (6), palladium (6), arsenic (5), chromium (5), platinum group metals (5), tin (5), barium (4), ilmenite (4), lanthanum (4), platinum (4), praseodymium (4), tungsten (4), uranium (4), ferrochrome (3), indium (3), niobium (3), tantalum (3), yttrium (3), alumina (2), bismuth (2), erbium (2), europium (2), ferromanganese (2), gadolinium (2), holmium (2), lutetium (2), molybdenum (2), neodymium (2), phosphate (2), samarium (2), silicomanganese (2), terbium (2), thulium (2), vanadium (2), ytterbium (2), aluminium (1), ammonium sulfate (1), beryllium (1), bopper (1), cadmiuum (1), coal (1), diamond (1), dysprosium (1), ferromolybdenum (1), ferronickel (1), ferrosilicon (1), ferrotungsten (1), ferrovanadium (1), gallium (1), germanium (1), hafnium (1), iron (1), magnesium (1), mercury (1), monazite (1), osmium (1), potash (1), rubidium (1), scandium (1), selenium (1), sulphuric acid (1), tellurium (1), zicron (1).

## Regions and countries

| `Region` | Facilities |
|---|---|
| Asia | 2,888 |
| North America | 1,456 |
| Oceania | 698 |
| South and Central America | 670 |
| Africa and the Middle East | 613 |
| Europe | 556 |
| Central Eurasia | 389 |

`Country/region` has 129 values; the complete dataset covers 151. The counts per country/region and per primary commodity equal the "publicly available" columns of the workbook's Supplemental Tables 1 and 2, which `tools/build_data.py` checks on every build.

| `Country/region` | Facilities |
|---|---|
| China | 1,841 |
| United States of America | 1,179 |
| Australia | 653 |
| Indonesia | 392 |
| India | 366 |
| Russian Federation | 285 |
| Brazil | 256 |
| South Africa | 251 |
| Canada | 169 |
| Peru | 136 |
| Mexico | 108 |
| Chile | 100 |
| Turkey | 74 |
| Ukraine | 73 |
| Kazakhstan | 72 |
| Zimbabwe | 66 |
| Philippines | 53 |
| Bolivia (Plurinational State of) | 46 |
| Poland | 46 |
| Spain | 42 |
| Japan | 41 |
| Iran (Islamic Republic of) | 39 |
| Argentina | 38 |
| Malaysia | 38 |
| Democratic Republic of the Congo | 35 |
| Germany | 34 |
| United Kingdom of Great Britain and Northern Ireland | 29 |
| Mongolia | 28 |
| Viet Nam | 26 |
| Colombia | 25 |
| Zambia | 25 |
| Algeria | 22 |
| New Zealand | 22 |
| Bosnia and Herzegovina | 21 |
| Democratic People's Republic of Korea | 21 |
| Romania | 21 |
| Serbia | 20 |
| Venezuela (Bolivarian Republic of) | 19 |
| Albania | 18 |
| Myanmar | 18 |
| Republic of Korea | 18 |
| Norway | 17 |
| Sweden | 17 |
| Finland | 16 |
| France | 16 |
| Greece | 16 |
| Czechia | 15 |
| Ghana | 15 |
| Thailand | 15 |
| Saudi Arabia | 14 |
| Burkina Faso | 13 |
| Mali | 13 |
| Bulgaria | 12 |
| New Caledonia | 12 |
| Guinea | 10 |
| Italy | 10 |
| Lao People's Democratic Republic | 10 |
| Morocco | 10 |
| Namibia | 10 |
| Botswana | 9 |
| Côte d'Ivoire | 9 |
| Papua New Guinea | 9 |
| Uzbekistan | 9 |
| Cuba | 8 |
| Nigeria | 8 |
| Pakistan | 8 |
| Portugal | 8 |
| Tajikistan | 8 |
| United Republic of Tanzania | 8 |
| Slovakia | 7 |
| Ecuador | 6 |
| Guatemala | 6 |
| Hungary | 6 |
| Kyrgyzstan | 6 |
| Liberia | 6 |
| Mozambique | 6 |
| North Macedonia | 6 |
| Tunisia | 6 |
| Armenia | 5 |
| Austria | 5 |
| Cyprus | 5 |
| Mauritania | 5 |
| Suriname | 5 |
| Belgium | 4 |
| French Guiana | 4 |
| Guyana | 4 |
| Honduras | 4 |
| Ireland | 4 |
| Jamaica | 4 |
| Kosovo | 4 |
| Sierra Leone | 4 |
| Afghanistan | 3 |
| Cambodia | 3 |
| Dominican Republic | 3 |
| Egypt | 3 |
| Nicaragua | 3 |
| Slovenia | 3 |
| United Arab Emirates | 3 |
| Azerbaijan | 2 |
| Bhutan | 2 |
| Congo | 2 |
| Eritrea | 2 |
| Ethiopia | 2 |
| Georgia | 2 |
| Iceland | 2 |
| Madagascar | 2 |
| Malawi | 2 |
| Montenegro | 2 |
| Netherlands | 2 |
| Oman | 2 |
| Panama | 2 |
| Senegal | 2 |
| Taiwan, Province of China | 2 |
| Bahrain | 1 |
| Bangladesh | 1 |
| Cameroon | 1 |
| Eswatini | 1 |
| Fiji | 1 |
| Gabon | 1 |
| Luxembourg | 1 |
| Nepal | 1 |
| Niger | 1 |
| Qatar | 1 |
| Rwanda | 1 |
| Solomon Islands | 1 |
| Sudan | 1 |
| Timor-Leste | 1 |
| Trinidad and Tobago | 1 |
| Uganda | 1 |

## Map styles

| Style | Column | Classes |
|---|---|---|
| Primary commodity (default) | `Primary Commodity` | coal #252525, gold #e6ab02, copper #d95f02, iron #a50f15, nickel #1b9e77, zinc #3182bd, aluminium, alumina, bauxite #e7298a, tin #7570b3, silver #969696, lead #66a61e, other commodities #a6761d |
| Asset type | `Asset Type` | Mine #8c510a, Processing facility #2166ac, Mine with co-located processing #b2182b |
| Confidence factor | `Confidence Factor` | High #1a9850, Moderate #fdae61, Very Low #d73027 |

Each style is one circle layer over the PMTiles; its classes and colours are listed above and in the style's `metadata.legend`.

## Known limitations

- This is the public subset. ICMM: "The public Global Mining Dataset excludes 4,402 facilities that exist in the complete Global Mining Dataset but are unable to be shared publicly due to S&P's licensing restrictions." Compare the complete and publicly available columns of the Supplemental Sheet, by country/region and by commodity, before reading a gap as an absence.
- ICMM: "The Dataset remains likely to be an underestimate of the total number of such facilities globally" (report, page 2).
- Coordinates of merged sites are averages: "For clustered sites, the latitude and longitude are representative central coordinates" (About sheet). They mark a site, not an outline. ICMM publishes no positional accuracy for them; the confidence factor rates the sources of a record, not its coordinates. `Group Names` is null in 3,024 rows and holds a single name in 308; the longest merges 759 names (`ICMM06456`, "Ballarat (East) Gold Project", Australia). For mine footprints see the [global mining polygons](https://data.source.coop/portolan-mirrors/global-mining-polygons/catalog.json) catalog.
- Text is as published: `Mine Name` 3, `Secondary Commodity` 3 values carry surrounding spaces, and `Other Commodities` is an empty string, not null, in 417 rows. `Mine Name` repeats (93 rows share a name with another row); use `ICMMID` as the key.

## Uses

ICMM writes that "each facility in the Dataset carries a location, allowing it to be joined to any other spatially referenced information, whether hydrological, ecological, demographic or infrastructural", and that it has used earlier versions "to examine physical water risk exposure and intersections with areas of biodiversity importance" (report, page 8).

What it does not support, by ICMM's own statements:

- Production or capacity estimates: the dataset "does not include data on capacity or production volume", so a count of sites is not a measure of output.
- Artisanal and small-scale mining: it is "largely absent because it is not well captured by the source datasets used", which ICMM says leaves the dataset incomplete "particularly for commodities such as gold and cobalt" (report, page 8).
- Totals by country, region or commodity from this file alone: the 4,402 withheld facilities are not spread evenly (the Supplemental Sheet shows, for example, gold 1,824 complete against 872 public).
- Exploration, quarries and old workings: ICMM excludes "quarries, exploration sites that have not moved beyond the exploration and feasibility phases, and historical and closed sites with no remaining visible footprint" (About sheet). A closed site whose footprint is still visible may remain.

## License and citation

ICMM publishes the dataset under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Its "How to cite":

> Source: ICMM Global Mining Dataset Version 2 (November 2026), © ICMM 2026, licensed under CC BY 4.0.

"If you have modified the data, you must indicate this alongside the credit." This mirror changed the format, as `attribution` in [collection.json](collection.json) states: Modified by Portolan Mirrors: converted from the XLSX sheet "Dataset Version 2" to GeoParquet and PMTiles, with a point geometry and its bbox added from Latitude and Longitude. Every published column and value is kept.

ICMM also writes: "The Global Mining Dataset incorporates data from the source datasets listed in Dataset Sources. Users redistributing or adapting the Dataset should refer to those sources for any terms attaching to the underlying data", and "Use of this Dataset under the licence does not imply that ICMM endorses, has reviewed, or has verified any product, analysis or service derived from it." Version 1 (September 2025) is not mirrored: its About sheet gives a "Recommended Citation" and refers to the disclaimer of the CC BY 4.0 licence but states no licence grant, and the request for this mirror ([portolan-data#209](https://github.com/portolan-sdi/portolan-data/issues/209)) asks for v2 only.

## Provenance

Converted from ICMM's XLSX as `processing_notes` in [collection.json](collection.json) describes. Last data change: 2026-12-25T14:13:04Z. Source Last-Modified Wed, 09 Dec 2026 14:38:24 GMT, MD5 f5d5c71c58648bf6ede3acb7443051d7.
