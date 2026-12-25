"""What this catalog knows about the ICMM Global Mining Dataset, version 2.

Every URL, column meaning, guard value and style lives here, each with the
source it comes from, so tools/build_data.py, tools/make_catalog.py and
tools/sync.py agree. The sources are ICMM's dataset page
(https://www.icmm.com/global-datasets/mining-metals-facilities), the "About"
sheet of the v2 XLSX, and the v2 report "Global Mining Dataset v2: The Global
Distribution of Large-Scale, Formal Mining and Metals Facilities" (PDF,
November 2026).
"""
from __future__ import annotations

# ------------------------------------------------------------------ places

SLUG = "icmm-global-mining"
CID = "mining-facilities"
REPO = f"https://github.com/portolan-mirrors/{SLUG}"
PUBLIC = f"https://data.source.coop/portolan-mirrors/{SLUG}"
HOSTING = f"https://source.coop/portolan-mirrors/{SLUG}"
BROWSER = f"https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/{SLUG}"
CONTACT = "nissim@radiant.earth"
USER_AGENT = f"portolan-mirror-{SLUG}/1.0 (+{REPO})"
ISSUE = "https://github.com/portolan-sdi/portolan-data/issues/209"

PAGE = "https://www.icmm.com/global-datasets/mining-metals-facilities"
ORIGIN = "https://www.icmm.com"
XLSX_PATH = "/website/data/2026/global-mining-dataset-2.xlsx"
XLSX_URL = ORIGIN + XLSX_PATH
XLSX_NAME = "global-mining-dataset-2.xlsx"
REPORT_URL = "https://www.icmm.com/website/data/2026/research_global-mining-dataset-2.pdf"
EXPLORER = "https://map.icmm.com/"
# The dataset files the page linked on 2026-12-25: v1 (September 2025, no
# licence), v1.5 (July 2026) and v2 (November 2026). A link outside this set
# means ICMM published another version, which a person must review (licence,
# columns) before this mirror follows it, so the sync stops on it.
KNOWN_DATASET_FILES = [
    "/website/data/2025/global-mining-dataset.xlsx",
    "/website/data/2026/global-mining-dataset-1-5.xlsx",
    XLSX_PATH,
]
RELEASED = "2026-11-12T00:00:00Z"  # the dataset page's date, "12 November 2026"

# ------------------------------------------------------------------ licence

LICENSE_SPDX = "CC-BY-4.0"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
# "How to cite", quoted from the About sheet's licence paragraph and page 2 of
# the report. tools/build_data.py stops if the About sheet no longer says it.
CREDIT = ("Source: ICMM Global Mining Dataset Version 2 (November 2026), © ICMM 2026, "
          "licensed under CC BY 4.0.")
# The licence asks: "If you have modified the data, you must indicate this
# alongside the credit." This is what this mirror changed.
MODIFIED = ("Modified by Portolan Mirrors: converted from the XLSX sheet \"Dataset Version 2\" "
            "to GeoParquet and PMTiles, with a point geometry and its bbox added from Latitude "
            "and Longitude. Every published column and value is kept.")
ATTRIBUTION = f"{CREDIT} {MODIFIED}"
LICENSE_PHRASE = "Creative Commons Attribution 4.0 International Licence (CC BY 4.0)"
PRODUCER = "International Council on Mining and Metals (ICMM)"
PRODUCER_URL = "https://www.icmm.com/"

# ------------------------------------------------------------------ the workbook

SHEETS = ["About", "Dataset Version 2", "Supplemental Sheet"]
DATA_SHEET = "Dataset Version 2"
SUPPLEMENT_SHEET = "Supplemental Sheet"

# (column, duckdb type, description). The header of the data sheet, in order;
# the build stops when it differs. Descriptions quote "Understanding the
# metadata in this Global Mining Dataset" in the About sheet where it has one.
COLUMNS = [
    ("ICMMID", "VARCHAR",
     "\"A unique identifier for each site in the Dataset\" (About sheet, where it is spelled "
     "ICMM ID). Unique in this file."),
    ("Confidence Factor", "VARCHAR",
     "\"A confidence rating assigned based on source verification\": High, Moderate or Very "
     "Low. The public file has no Low rows, because Low means a single S&P source and every "
     "S&P record is withheld."),
    ("Mine Name", "VARCHAR",
     "\"The site name. Where possible, the mine name was sourced from high to very high "
     "confidence references.\" Not unique."),
    ("Group Names", "VARCHAR",
     "Semicolon-separated names of every site that was merged into this one: \"Sites within a "
     "2.5 km radius were clustered, and sites with high similarity or identical names within a "
     "15 km radius of each other were also clustered.\" Null for a site that was not merged."),
    ("Latitude", "DOUBLE",
     "Latitude in decimal degrees, WGS 84, as published. \"For clustered sites, the latitude "
     "and longitude are representative central coordinates ... derived from averaging the "
     "geocoordinates of all sites in the cluster.\""),
    ("Longitude", "DOUBLE", "Longitude in decimal degrees, WGS 84, as published."),
    ("Asset Type", "VARCHAR",
     "\"Classification of the site as a mine, smelter, refinery, plant, steel plant, or "
     "combination\": one or more of Mine, Smelter, Refinery, Plant and Steel Plant, separated "
     "by \"; \". A combination is a co-located operation."),
    ("Country/region", "VARCHAR",
     "Country or region name as published (for example \"United States of America\", "
     "\"Taiwan, Province of China\")."),
    ("Region", "VARCHAR",
     "One of ICMM's seven analysis regions (report Table A3): Africa and the Middle East, Asia, "
     "Central Eurasia, Europe, North America, Oceania, South and Central America."),
    ("Primary Commodity", "VARCHAR",
     "\"The principal commodity extracted at the site, as reported in source documents\", in "
     "lower case, with ICMM's groupings (coal, PGE/PGM, heavy mineral sands, REE). Never null."),
    ("Secondary Commodity", "VARCHAR",
     "\"The second-most significant commodity produced at the site, where applicable.\" Null "
     "for most rows."),
    ("Other Commodities", "VARCHAR",
     "\"Additional commodities mined or processed at the site; listed without ranking if "
     "sourced from multiple references.\" Separated by \";\" or \"; \". Null for most rows and "
     "an empty string for some, as published."),
]
HEADER = [c for c, _, _ in COLUMNS]
TEXT_COLUMNS = [c for c, t, _ in COLUMNS if t == "VARCHAR"]

CONFIDENCE = ["High", "Moderate", "Very Low"]
REGIONS = ["Africa and the Middle East", "Asia", "Central Eurasia", "Europe", "North America",
           "Oceania", "South and Central America"]
ASSET_PARTS = ["Mine", "Smelter", "Refinery", "Plant", "Steel Plant"]

# ------------------------------------------------------------------ styles

# Asset type groups, after the report's "Defining facility types": mines,
# processing facilities (metallurgical and mined raw material processing) and
# co-located facilities "where a mine is located with one or more
# metallurgical or processing facilities".
ASSET_GROUPS = [("Mine", "#8c510a"), ("Processing facility", "#2166ac"),
                ("Mine with co-located processing", "#b2182b")]


def asset_group(asset_type: str) -> str:
    parts = [p.strip() for p in asset_type.split(";")]
    if parts == ["Mine"]:
        return "Mine"
    return "Mine with co-located processing" if "Mine" in parts else "Processing facility"


# The ten most common primary commodities get a colour; the rest share one.
# The report notes coal, gold, copper and iron ore are the four most
# represented. Aluminium, alumina and bauxite share a class (one value chain).
COMMODITY_CLASSES = [
    ("coal", ["coal"], "#252525"),
    ("gold", ["gold"], "#e6ab02"),
    ("copper", ["copper"], "#d95f02"),
    ("iron", ["iron"], "#a50f15"),
    ("nickel", ["nickel"], "#1b9e77"),
    ("zinc", ["zinc"], "#3182bd"),
    ("aluminium, alumina, bauxite", ["aluminium", "alumina", "bauxite"], "#e7298a"),
    ("tin", ["tin"], "#7570b3"),
    ("silver", ["silver"], "#969696"),
    ("lead", ["lead"], "#66a61e"),
]
COMMODITY_OTHER = ("other commodities", "#a6761d")

CONFIDENCE_COLOURS = [("High", "#1a9850"), ("Moderate", "#fdae61"), ("Very Low", "#d73027")]

STYLES = [
    {"id": "primary-commodity", "title": "Primary commodity", "column": "Primary Commodity",
     "default": True,
     "description": "Facilities coloured by primary commodity: the ten most common, and one "
                    "colour for every other commodity."},
    {"id": "asset-type", "title": "Asset type", "column": "Asset Type",
     "description": "Facilities coloured as mines, processing facilities (smelters, refineries, "
                    "plants, steel plants) or mines with co-located processing."},
    {"id": "confidence", "title": "Confidence factor", "column": "Confidence Factor",
     "description": "Facilities coloured by ICMM's confidence factor."},
]
NO_DATA = "#bdbdbd"
# Every column but the coordinates (they are the geometry) is in the tiles.
TILE_COLUMNS = [c for c in HEADER if c not in ("Latitude", "Longitude")]
ZOOM_RADIUS = ["interpolate", ["linear"], ["zoom"], 1, 2.2, 5, 3.5, 10, 6]
