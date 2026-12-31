"""Download the Census inputs (no API key needed). MIGRATE needs an IPUMS login; see README."""
import csv
import io
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

from common import RAW, URL_ACS2010, URL_ACS2019, URL_CBSA, URL_CENPOP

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


def get(url):
    r = requests.get(url, timeout=180)
    r.raise_for_status()
    return r.content


def fetch_file(url, dest):
    if not dest.exists():
        dest.write_bytes(get(url))
        print("saved", dest.name)


def acs2010_state(st):
    """B25001 is the first table (field 7) of sequence 95 in the 2006-10 summary file."""
    base = f"{URL_ACS2010}/{STATE_DIRS[st]}/Tracts_Block_Groups_Only"
    z = zipfile.ZipFile(io.BytesIO(get(f"{base}/20105{st}0095000.zip")))
    cols = {}
    for kind, name in (("e", "B25001_001E"), ("m", "B25001_001M")):
        rows = csv.reader(io.TextIOWrapper(z.open(f"{kind}20105{st}0095000.txt")))
        cols[name] = {r[5]: r[6] for r in rows}
    geo = csv.reader(io.StringIO(get(f"{base}/g20105{st}.csv").decode("latin-1")))
    out = []
    for r in geo:
        geoid = next((v for v in r if v.startswith("14000US")), None)   # summary level 140 = tract
        if geoid:
            out.append((geoid[7:], cols["B25001_001E"].get(r[4]), cols["B25001_001M"].get(r[4])))
    return pd.DataFrame(out, columns=["tract", "B25001_001E", "B25001_001M"])


def fetch_acs2010(dest):
    if dest.exists():
        return
    with ThreadPoolExecutor(6) as ex:
        df = pd.concat(ex.map(acs2010_state, STATE_DIRS))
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


if __name__ == "__main__":
    RAW.mkdir(parents=True, exist_ok=True)
    fetch_file(URL_CENPOP, RAW / "cenpop2010_bg.txt")
    fetch_file(URL_CBSA, RAW / "cbsa_2018.xls")
    fetch_acs2010(RAW / "acs5_2010_tract.csv")
    fetch_acs2019(RAW / "acs5_2019_tract.csv")
