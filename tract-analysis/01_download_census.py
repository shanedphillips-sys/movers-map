"""Download the Census inputs (no API key needed). MIGRATE needs an IPUMS login; see README."""
import csv
import io
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

from common import INCOME_BRACKETS, MOVER_ORIGINS, RAW, RENT_BRACKETS, URL_ACS2010, URL_ACS2013, URL_ACS2019, URL_ACS2024, URL_CBSA, URL_CBSA2023, URL_CENPOP, URL_GAZ2010

STATE_DIRS = {
    "al": "Alabama", "ak": "Alaska", "az": "Arizona", "ar": "Arkansas", "ca": "California",
    "co": "Colorado", "ct": "Connecticut", "de": "Delaware", "dc": "DistrictOfColumbia",
    "fl": "Florida", "ga": "Georgia", "hi": "Hawaii", "id": "Idaho", "il": "Illinois",
    "in": "Indiana", "ia": "Iowa", "ks": "Kansas", "ky": "Kentucky", "la": "Louisiana",
    "me": "Maine", "md": "Maryland", "ma": "Massachusetts", "mi": "Michigan", "mn": "Minnesota",
    "ms": "Mississippi", "mo": "Missouri", "mt": "Montana", "ne": "Nebraska", "nv": "Nevada",
    "nh": "NewHampshire", "nj": "NewJersey", "nm": "NewMexico", "ny": "NewYork",
    "nc": "NorthCarolina", "nd": "NorthDakota", "oh": "Ohio", "ok": "Oklahoma", "or": "Oregon",
    "pa": "Pennsylvania", "ri": "RhodeIsland", "sc": "SouthCarolina", "sd": "SouthDakota",
    "tn": "Tennessee", "tx": "Texas", "ut": "Utah", "vt": "Vermont", "va": "Virginia",
    "wa": "Washington", "wv": "WestVirginia", "wi": "Wisconsin", "wy": "Wyoming"}


def get(url, tries=5):
    """Download, retrying: under load the Census server sometimes answers a file request with an HTML page."""
    for i in range(tries):
        r = requests.get(url, timeout=180)
        if r.ok and not r.content[:200].lstrip().lower().startswith((b"<!doctype", b"<html")):
            return r.content
        time.sleep(2 * (i + 1))
    r.raise_for_status()
    raise RuntimeError(f"Got a web page instead of a file: {url}")


def fetch_file(url, dest):
    if not dest.exists():
        dest.write_bytes(get(url))
        print("saved", dest.name)


def acs2010_state(st, seq, fields, year=2010):
    """Tract values from the 2006-10 (or 2009-13) summary file. fields: {output column: (e or m, field position)}."""
    base = f"{URL_ACS2010 if year == 2010 else URL_ACS2013}/{STATE_DIRS[st]}/Tracts_Block_Groups_Only"
    z = zipfile.ZipFile(io.BytesIO(get(f"{base}/{year}5{st}{seq:04d}000.zip")))
    data = {kind: {r[5]: r for r in csv.reader(io.TextIOWrapper(z.open(f"{kind}{year}5{st}{seq:04d}000.txt")))}
            for kind in ("e", "m")}
    geo = csv.reader(io.StringIO(get(f"{base}/g{year}5{st}.csv").decode("latin-1")))
    out = []
    for r in geo:
        geoid = next((v for v in r if v.startswith("14000US")), None)   # summary level 140 = tract
        if geoid:
            rows = {kind: data[kind].get(r[4]) for kind in data}
            out.append([geoid[7:]] + [rows[k][i - 1] if rows[k] else None for k, i in fields.values()])
    return pd.DataFrame(out, columns=["tract", *fields])


def fetch_acs2010(dest, seq, fields, year=2010, skip=()):
    if dest.exists():
        return
    with ThreadPoolExecutor(6) as ex:
        df = pd.concat(ex.map(lambda st: acs2010_state(st, seq, fields, year), [s for s in STATE_DIRS if s not in skip]))
    df.to_csv(dest, index=False)
    print("saved", dest.name, len(df), "tracts")


def fetch_acs2019(dest):
    """B25034: _002 = built 2014 or later, _003 = built 2010 to 2013."""
    if dest.exists():
        return
    want = {"b25001": ["B25001_E001", "B25001_M001"],
            "b25034": ["B25034_E001", "B25034_E002", "B25034_M002", "B25034_E003", "B25034_M003"]}
    parts = []
    for table, cols in want.items():
        df = pd.read_csv(io.BytesIO(get(f"{URL_ACS2019}/acsdt5y2019-{table}.dat")), sep="|", dtype=str)
        df = df[df.GEO_ID.str.startswith("1400000US") & ~df.GEO_ID.str.startswith("1400000US72")]
        df["tract"] = df.GEO_ID.str[9:]
        # B25001_E001 -> B25001_001E, the more familiar Census API spelling.
        parts.append(df.set_index("tract")[cols].rename(columns=lambda c: f"{c[:7]}{c[8:]}{c[7]}"))
    df = parts[0].join(parts[1], how="outer", validate="1:1")
    df.to_csv(dest)
    print("saved", dest.name, len(df), "tracts")


def tracts2019(table, url=None):
    df = pd.read_csv(io.BytesIO(get(url or f"{URL_ACS2019}/acsdt5y2019-{table}.dat")), sep="|", dtype=str)
    df = df[df.GEO_ID.str.startswith("1400000US") & ~df.GEO_ID.str.startswith("1400000US72")]
    return df.assign(tract=df.GEO_ID.str[9:]).set_index("tract")


def fetch_rent2019():
    """Tract median gross rent (B25064) and counts of renters by gross-rent bracket (B25063)."""
    dest = RAW / "acs5_2019_tract_rent.csv"
    if not dest.exists():
        df = tracts2019("b25064")
        df.rename(columns={"B25064_E001": "B25064_001E", "B25064_M001": "B25064_001M"})[
            ["B25064_001E", "B25064_001M"]].to_csv(dest)
        print("saved", dest.name, len(df), "tracts")
    dest = RAW / "acs5_2019_tract_rent_dist.csv"
    if not dest.exists():
        df = tracts2019("b25063")
        cells = {f"B25063_E{i + 3:03d}": f"r{lo}" for i, lo in enumerate(RENT_BRACKETS)}
        df[list(cells)].rename(columns=cells).to_csv(dest)
        print("saved", dest.name, len(df), "tracts")


def fetch_acs2019_extras():
    """Income by where people lived a year ago (B07010) and housing built 2000-09 (B25034)."""
    dest = RAW / "acs5_2019_tract_mover_income.csv"
    if not dest.exists():
        df = tracts2019("b07010")
        # Each origin block has 11 cells: total, no income, with income, then 8 income brackets.
        cells = {f"B07010_E{start + i:03d}": f"{origin}_{name}" for origin, start in MOVER_ORIGINS.items()
                 for i, name in [(0, "total"), (1, "none")] + [(3 + j, f"i{lo}") for j, lo in enumerate(INCOME_BRACKETS)]}
        df[list(cells)].rename(columns=cells).to_csv(dest)
        print("saved", dest.name, len(df), "tracts")
    dest = RAW / "acs5_2019_tract_built2000s.csv"
    if not dest.exists():
        df = tracts2019("b25034")
        df.rename(columns={"B25034_E001": "units", "B25034_E004": "built2000_09"})[["units", "built2000_09"]].to_csv(dest)
        print("saved", dest.name, len(df), "tracts")


def fetch_acs_origins():
    """B07201, movers by whether they came from another metro, for 2015-19 and 2020-24; B25034 for 2020-24."""
    cells = {"B07201_E003": "movers", "B07201_E004": "same_metro", "B07201_E007": "other_metro",
             "B07201_E010": "micro", "B07201_E013": "rural"}
    built = {"B25034_E001": "units", "B25034_E002": "built2020on", "B25034_E003": "built2010_19"}
    for year, url, table, cols in ((2019, URL_ACS2019, "b07201", cells), (2024, URL_ACS2024, "b07201", cells),
                                   (2024, URL_ACS2024, "b25034", built)):
        dest = RAW / f"acs5_{year}_tract_{table}.csv"
        if dest.exists():
            continue
        df = pd.read_csv(io.BytesIO(get(f"{url}/acsdt5y{year}-{table}.dat")), sep="|", dtype=str)
        df = df[df.GEO_ID.str.startswith("1400000US") & ~df.GEO_ID.str.startswith("1400000US72")]
        df["tract"] = df.GEO_ID.str[9:]
        df[["tract", *cols]].rename(columns=cols).to_csv(dest, index=False)
        print("saved", dest.name, len(df), "tracts")


def fetch_acs_county_origins():
    """B07003, movers by whether they came from another county or state, for 2006-10, 2015-19 and 2020-24."""
    fetch_acs2010(RAW / "acs5_2010_tract_b07003.csv", 22,          # B07003 starts at field 109
                  {"same_county": ("e", 115), "other_county": ("e", 118), "other_state": ("e", 121)})
    cols = {"B07003_E007": "same_county", "B07003_E010": "other_county", "B07003_E013": "other_state"}
    for year, url in ((2019, URL_ACS2019), (2024, URL_ACS2024)):
        dest = RAW / f"acs5_{year}_tract_b07003.csv"
        if dest.exists():
            continue
        df = tracts2019("b07003", f"{url}/acsdt5y{year}-b07003.dat")
        df[list(cols)].rename(columns=cols).to_csv(dest)
        print("saved", dest.name, len(df), "tracts")


def fetch_critique_tables():
    """Inputs for 13_critique_checks.py. Cell n of a table that starts at field s is field s + n - 1."""
    moved = {"stayed": 4, "same_county": 7, "other_county": 10, "other_state": 13, "abroad": 16}
    structure = {"units": 1, "detached": 2, "attached": 3, "two": 4, "three_four": 5, "five_nine": 6, "ten_19": 7, "twenty_49": 8,
                 "fifty_plus": 9, "mobile": 10}
    school = {"people3plus": 1, "undergrad": 8, "grad": 9}
    for year, seq, start, name, cells in ((2010, 22, 109, "moved", moved), (2013, 16, 211, "moved", moved),
                                          (2010, 96, 73, "structure", structure), (2010, 38, 7, "school", school), (2010, 105, 7, "gq", {"gq": 1})):
        fetch_acs2010(RAW / f"acs5_{year}_tract_{name}.csv", seq, {c: ("e", start + i - 1) for c, i in cells.items()}, year,
                      skip=("de",) if year == 2013 else ())          # the Census site refuses Delaware's 2009-13 file
    for table, name, cells in (("b07003", "moved", moved), ("b25024", "structure", structure), ("b14001", "school", school), ("b26001", "gq", {"gq": 1}),
                               ("b23025", "military", {"people16plus": 1, "armed_forces": 6}),
                               ("b07201", "abroad", {"everyone": 1, "same_house": 2, "moved_in_us": 3, "abroad": 14})):
        dest = RAW / f"acs5_2019_tract_{name}.csv"
        if not dest.exists():
            tracts2019(table).rename(columns={f"{table.upper()}_E{i:03d}": c for c, i in cells.items()})[list(cells)].to_csv(dest)
            print("saved", dest.name)
    dest = RAW / "gazetteer_2010_tracts.txt"
    if not dest.exists():
        z = zipfile.ZipFile(io.BytesIO(get(URL_GAZ2010)))
        dest.write_bytes(z.read(z.namelist()[0]))
        print("saved", dest.name)


def fetch_rent(dest):
    """B25064 median gross rent for metro/micro areas; 2015-19 ACS uses the Sept 2018 CBSA codes."""
    if dest.exists():
        return
    df = pd.read_csv(io.BytesIO(get(f"{URL_ACS2019}/acsdt5y2019-b25064.dat")), sep="|", dtype=str)
    df = df[df.GEO_ID.str.startswith("310M")]
    df = pd.DataFrame({"cbsa": df.GEO_ID.str[-5:], "median_rent": df.B25064_E001})
    df.to_csv(dest, index=False)
    print("saved", dest.name, len(df), "areas")


if __name__ == "__main__":
    RAW.mkdir(parents=True, exist_ok=True)
    fetch_file(URL_CENPOP, RAW / "cenpop2010_bg.txt")
    fetch_file(URL_CBSA, RAW / "cbsa_2018.xls")
    fetch_acs2010(RAW / "acs5_2010_tract.csv", 95, {"B25001_001E": ("e", 7), "B25001_001M": ("m", 7)})
    fetch_acs2010(RAW / "acs5_2010_tract_tenure.csv", 95,          # B25003 starts at field 11
                  {"B25003_001E": ("e", 11), "B25003_001M": ("m", 11), "B25003_003E": ("e", 13), "B25003_003M": ("m", 13)})
    fetch_acs2010(RAW / "acs5_2010_tract_rent.csv", 98, {"B25064_001E": ("e", 54), "B25064_001M": ("m", 54)})
    # B25063 starts at field 30; its cells 3-23 are the cash-rent brackets.
    fetch_acs2010(RAW / "acs5_2010_tract_rent_dist.csv", 98,
                  {f"r{lo}": ("e", 32 + i) for i, lo in enumerate(RENT_BRACKETS[:21])})
    fetch_acs2019(RAW / "acs5_2019_tract.csv")
    fetch_rent2019()
    fetch_acs2019_extras()
    fetch_acs_origins()
    fetch_acs_county_origins()
    fetch_critique_tables()
    fetch_file(URL_CBSA2023, RAW / "cbsa_2023.xlsx")
    fetch_rent(RAW / "acs5_2019_metro_rent.csv")
