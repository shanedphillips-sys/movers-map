"""Shared paths, settings and source list for the tract-level movers analysis."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# TRACT_DATA_DIR / TRACT_OUT_DIR let the tests run without touching real files.
DATA = Path(os.environ.get("TRACT_DATA_DIR", ROOT / "data"))
RAW, WORK = DATA / "raw", DATA / "work"
MIGRATE_DIR = RAW / "migrate"
OUT = Path(os.environ.get("TRACT_OUT_DIR", ROOT / "output"))

BASE_ACS, END_ACS = 2010, 2019          # end years of the 5-year ACS files
DISTANCES = (50, 100)                   # miles
MIN_BASE_UNITS = 200                    # drop tracts with almost no housing at baseline
MIN_MOVERS = 100                        # drop tracts with almost no in-movers, all years pooled

STATES = [f"{i:02d}" for i in range(1, 57) if i not in (3, 7, 14, 43, 52)]  # 50 states + DC

# Counties renamed or merged between the 2010 Census and the 2015-19 ACS.
COUNTY_RECODE = {"46113": "46102",      # Shannon -> Oglala Lakota, SD
                 "02270": "02158",      # Wade Hampton -> Kusilvak, AK
                 "51515": "51019"}      # Bedford city -> Bedford County, VA

URL_CENPOP = "https://www2.census.gov/geo/docs/reference/cenpop2010/blkgrp/CenPop2010_Mean_BG.txt"
URL_CBSA = ("https://www2.census.gov/programs-surveys/metro-micro/geographies/"
            "reference-files/2018/delineation-files/list1_Sep_2018.xls")
URL_ACS = "https://api.census.gov/data/{year}/acs/acs5"

# (organization, dataset, detail, link)
SOURCES = [
    ("IPUMS NHGIS / Cornell Tech", "MIGRATE: Fine-Grained Migration Flows, 2010-2019",
     "Annual person flows between 2010 census block groups", "https://www.nhgis.org/migrate"),
    ("U.S. Census Bureau", "2006-2010 American Community Survey 5-year estimates",
     "Table B25001 - Housing Units (tract)", "https://api.census.gov/data/2010/acs/acs5/groups/B25001.html"),
    ("U.S. Census Bureau", "2015-2019 American Community Survey 5-year estimates",
     "Table B25001 - Housing Units (tract)", "https://api.census.gov/data/2019/acs/acs5/groups/B25001.html"),
    ("U.S. Census Bureau", "2015-2019 American Community Survey 5-year estimates",
     "Table B25034 - Year Structure Built (tract)", "https://api.census.gov/data/2019/acs/acs5/groups/B25034.html"),
    ("U.S. Census Bureau", "2010 Census Centers of Population",
     "Mean center of population by block group", URL_CENPOP),
    ("U.S. Census Bureau / OMB", "Core Based Statistical Area delineations, September 2018",
     "List 1 - CBSAs, metropolitan divisions and CSAs by county", URL_CBSA),
]


def recode_county(geoid):
    """Apply COUNTY_RECODE to a pandas Series of GEOIDs of any length >= 5."""
    county = geoid.str[:5]
    return county.replace(COUNTY_RECODE) + geoid.str[5:]
