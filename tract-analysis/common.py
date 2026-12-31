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
RENT_GROUPS = ("low", "middle", "high")
# Table B07010: first cell of each "where they lived a year ago" block, and lower bounds of its income brackets.
MOVER_ORIGINS = {"stayed": 12, "same_county": 23, "other_county": 34, "other_state": 45, "abroad": 56}
INCOME_BRACKETS = (0, 10000, 15000, 25000, 35000, 50000, 65000, 75000)
# "precise" sample: tracts whose median rent has a 90% margin of error of at most this share of the
# median in BOTH the 2006-10 and 2015-19 ACS.
MAX_RENT_MOE_PCT = 10
SAMPLES = ("all", "precise")


def sample_paths(sample):
    """(output folder, tract file) for a sample."""
    if sample == "all":
        return OUT, WORK / "tract_analysis_file.csv"
    return OUT / "precise_rents", WORK / "tract_analysis_file_precise.csv"

# Lower bounds of the B25063 gross-rent brackets. The 2006-10 table stops at "$2,000 or more".
RENT_BRACKETS = (0, *range(100, 800, 50), 800, 900, 1000, 1250, 1500, 2000, 2500, 3000, 3500)
DISTANCES = (50, 100)                   # miles
LOCAL_MILES = (1, 3, 5, 10, 25)          # for "how local is local"
MIN_BASE_UNITS = 200                    # drop tracts with almost no housing at baseline
MIN_MOVERS = 100                        # drop tracts with almost no in-movers, all years pooled

# Counties renamed or merged between the 2010 Census and the 2015-19 ACS.
COUNTY_RECODE = {"46113": "46102",      # Shannon -> Oglala Lakota, SD
                 "02270": "02158",      # Wade Hampton -> Kusilvak, AK
                 "51515": "51019"}      # Bedford city -> Bedford County, VA

URL_MIGRATE = "https://api.ipums.org/supplemental-data/nhgis/migrate/{year}/migrate_{year}.zip"
MIGRATE_YEARS = range(2011, 2020)       # file for year t = moves between t-1 and t
URL_XWALK = "https://api.ipums.org/supplemental-data/nhgis/crosswalks/nhgis_blk2020_tr2010.zip"
URL_PL2010 = "https://www2.census.gov/census_2010/01-Redistricting_File--PL_94-171"
URL_PL2020 = ("https://www2.census.gov/programs-surveys/decennial/2020/data/"
              "01-Redistricting_File--PL_94-171")
URL_CENPOP = "https://www2.census.gov/geo/docs/reference/cenpop2010/blkgrp/CenPop2010_Mean_BG.txt"
URL_CBSA = ("https://www2.census.gov/programs-surveys/metro-micro/geographies/"
            "reference-files/2018/delineation-files/list1_Sep_2018.xls")
_SF = "https://www2.census.gov/programs-surveys/acs/summary_file"
URL_ACS2010 = f"{_SF}/2010/data/5_year_seq_by_state"
URL_ACS2013 = f"{_SF}/2013/data/5_year_seq_by_state"
URL_GAZ2010 = "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/Gaz_tracts_national.zip"
URL_ACS2019 = f"{_SF}/2019/prototype/5YRData"
URL_ACS2024 = f"{_SF}/2024/table-based-SF/data/5YRData"
URL_CBSA2023 = ("https://www2.census.gov/programs-surveys/metro-micro/geographies/"
                "reference-files/2023/delineation-files/list1_2023.xlsx")

# (organization, dataset, detail, link)
SOURCES = [
    ("IPUMS NHGIS / Cornell Tech", "MIGRATE: Fine-Grained Migration Flows, 2010-2019",
     "Annual person flows between 2010 census block groups", "https://www.nhgis.org/migrate"),
    ("U.S. Census Bureau", "2010 Census Redistricting Data (P.L. 94-171)",
     "Table H1 - Occupancy Status, total housing units (tract; read from the geographic header, HU100)",
     URL_PL2010),
    ("U.S. Census Bureau", "2020 Census Redistricting Data (P.L. 94-171)",
     "Table H1 - Occupancy Status, total housing units (block; read from the geographic header, HU100)",
     URL_PL2020),
    ("IPUMS NHGIS", "Geographic Crosswalks",
     "2020 blocks to 2010 census tracts, interpolation weights", "https://www.nhgis.org/geographic-crosswalks"),
    ("U.S. Census Bureau", "2006-2010 American Community Survey 5-year estimates",
     "Table B25001 - Housing Units (tract)", URL_ACS2010),
    ("U.S. Census Bureau", "2015-2019 American Community Survey 5-year estimates",
     "Table B25001 - Housing Units (tract)", f"{URL_ACS2019}/acsdt5y2019-b25001.dat"),
    ("U.S. Census Bureau", "2015-2019 American Community Survey 5-year estimates",
     "Table B25034 - Year Structure Built (tract)", f"{URL_ACS2019}/acsdt5y2019-b25034.dat"),
    ("U.S. Census Bureau", "2015-2019 American Community Survey 5-year estimates",
     "Table B25064 - Median Gross Rent (metropolitan area)", f"{URL_ACS2019}/acsdt5y2019-b25064.dat"),
    ("U.S. Census Bureau", "2006-2010 American Community Survey 5-year estimates",
     "Table B25064 - Median Gross Rent (tract)", URL_ACS2010),
    ("U.S. Census Bureau", "2006-2010 American Community Survey 5-year estimates",
     "Table B25003 - Tenure (tract)", URL_ACS2010),
    ("U.S. Census Bureau", "2015-2019 American Community Survey 5-year estimates",
     "Table B25064 - Median Gross Rent (tract)", f"{URL_ACS2019}/acsdt5y2019-b25064.dat"),
    ("U.S. Census Bureau", "2006-2010 American Community Survey 5-year estimates",
     "Table B25063 - Gross Rent (tract, summed to metropolitan areas)", URL_ACS2010),
    ("U.S. Census Bureau", "2015-2019 American Community Survey 5-year estimates",
     "Table B25063 - Gross Rent (tract, summed to metropolitan areas)",
     f"{URL_ACS2019}/acsdt5y2019-b25063.dat"),
    ("U.S. Census Bureau", "2015-2019 American Community Survey 5-year estimates",
     "Table B07010 - Geographical Mobility in the Past Year by Individual Income (tract)",
     f"{URL_ACS2019}/acsdt5y2019-b07010.dat"),
    ("U.S. Census Bureau", "2015-2019 American Community Survey 5-year estimates",
     "Table B07201 - Geographical Mobility in the Past Year, Metropolitan Statistical Area Level (tract)",
     f"{URL_ACS2019}/acsdt5y2019-b07201.dat"),
    ("U.S. Census Bureau", "2006-2010 American Community Survey 5-year estimates",
     "Table B07003 - Geographical Mobility in the Past Year by Sex, all movers by origin (tract)", URL_ACS2010),
    ("U.S. Census Bureau", "2015-2019 American Community Survey 5-year estimates",
     "Table B07003 - Geographical Mobility in the Past Year by Sex, all movers by origin (tract)",
     f"{URL_ACS2019}/acsdt5y2019-b07003.dat"),
    ("U.S. Census Bureau", "2020-2024 American Community Survey 5-year estimates",
     "Table B07003 - Geographical Mobility in the Past Year by Sex, all movers by origin (tract)",
     f"{URL_ACS2024}/acsdt5y2024-b07003.dat"),
    ("U.S. Census Bureau", "2020-2024 American Community Survey 5-year estimates",
     "Table B07201 - Geographical Mobility in the Past Year, Metropolitan Statistical Area Level (tract)",
     f"{URL_ACS2024}/acsdt5y2024-b07201.dat"),
    ("U.S. Census Bureau", "2020-2024 American Community Survey 5-year estimates",
     "Table B25034 - Year Structure Built (tract)", f"{URL_ACS2024}/acsdt5y2024-b25034.dat"),
    ("U.S. Census Bureau", "2009-2013 American Community Survey 5-year estimates",
     "Table B07003 - Geographical Mobility in the Past Year by Sex, all movers by origin (tract; Delaware not available)", URL_ACS2013),
    *(("U.S. Census Bureau", f"{y} American Community Survey 5-year estimates", f"Table {t} (tract)",
       URL_ACS2010 if y == "2006-2010" else f"{URL_ACS2019}/acsdt5y2019-{t[:6].lower()}.dat")
      for t in ("B25024 - Units in Structure", "B14001 - School Enrollment by Level of School", "B26001 - Group Quarters Population")
      for y in ("2006-2010", "2015-2019")),
    ("U.S. Census Bureau", "2015-2019 American Community Survey 5-year estimates",
     "Table B23025 - Employment Status, armed forces (tract)", f"{URL_ACS2019}/acsdt5y2019-b23025.dat"),
    ("U.S. Census Bureau", "2010 Gazetteer Files", "Census tract land area", URL_GAZ2010),
    ("U.S. Census Bureau / OMB", "Core Based Statistical Area delineations, July 2023",
     "List 1 - used only with the 2020-24 ACS, which uses these boundaries", URL_CBSA2023),
    ("U.S. Census Bureau", "2010 Census Centers of Population",
     "Mean center of population by block group", URL_CENPOP),
    ("U.S. Census Bureau / OMB", "Core Based Statistical Area delineations, September 2018",
     "List 1 - CBSAs, metropolitan divisions and CSAs by county", URL_CBSA),
]


# Tracts renumbered without a boundary change after the 2010 Census (AZ Pima; NY Madison, Oneida).
# 06037930401 -> 06037137000 is left out on purpose: its housing count nearly doubled, which
# points to a boundary change. 36085008900 has no 2015-19 counterpart.
TRACT_RECODE = {
    "04019002701": "04019002704", "04019002903": "04019002906", "04019410501": "04019004118",
    "04019410502": "04019004121", "04019410503": "04019004125", "04019470400": "04019005200",
    "04019470500": "04019005300", "36053940101": "36053030101", "36053940102": "36053030102",
    "36053940103": "36053030103", "36053940200": "36053030200", "36053940300": "36053030300",
    "36053940401": "36053030401", "36053940403": "36053030403", "36053940600": "36053030600",
    "36053940700": "36053030402", "36065940000": "36065024800", "36065940100": "36065024700",
    "36065940200": "36065024900"}


def recode_tract(geoid):
    """Move a pandas Series of 2010 tract GEOIDs onto the 2015-19 ACS numbering."""
    return (geoid.str[:5].replace(COUNTY_RECODE) + geoid.str[5:]).replace(TRACT_RECODE)
