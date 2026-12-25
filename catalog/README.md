# ICMM Global Mining Dataset

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/icmm-global-mining/catalog.json) · [Source repository](https://github.com/portolan-mirrors/icmm-global-mining) · [Report a problem](https://github.com/portolan-mirrors/icmm-global-mining/issues) · [Hosting repository](https://source.coop/portolan-mirrors/icmm-global-mining)

A Portolan mirror of the public [ICMM Global Mining Dataset](https://www.icmm.com/global-datasets/mining-metals-facilities) version 2 (November 2026) from the International Council on Mining and Metals: 7,270 large-scale, formal mines, smelters, refineries, processing plants and steel plants in 129 countries and regions. One collection, [mining-facilities](mining-facilities/README.md): a GeoParquet of points with every published column, PMTiles, three map styles, and ICMM's workbook unchanged.

| Collection | Records | Source |
|---|---|---|
| [Mining and metals facilities (ICMM Global Mining Dataset v2)](mining-facilities/README.md) | 7,270 | [ICMM, XLSX](https://www.icmm.com/website/data/2026/global-mining-dataset-2.xlsx) |

Start with the [agent guide](AGENTS.md).

## License

CC BY 4.0. Credit ICMM as it asks: "Source: ICMM Global Mining Dataset Version 2 (November 2026), © ICMM 2026, licensed under CC BY 4.0." and say that this copy changed the format; the [collection README](mining-facilities/README.md#license-and-citation) has the full text, and `sci:citation` and `attribution` in the collection carry it.

## Related

The [global mining polygons](https://data.source.coop/portolan-mirrors/global-mining-polygons/catalog.json) catalog (Maus et al. v2) maps mining land-use footprints; this one locates facilities as points with commodities and asset types.

## How this mirror stays current

A [weekly workflow](https://github.com/portolan-mirrors/icmm-global-mining/blob/main/.github/workflows/sync.yml) reads ICMM's dataset page and the XLSX's HTTP headers, and rebuilds only when the file changes. See the [repository README](https://github.com/portolan-mirrors/icmm-global-mining#how-this-mirror-stays-current).
