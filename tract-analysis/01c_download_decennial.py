"""Download 2010 and 2020 Census housing counts and put 2020 on 2010 tract boundaries.

2010: tract totals as published. 2020: block totals, assigned to 2010 tracts with the NHGIS
crosswalk's weights. Most blocks fall in one tract, so few are split.
Total housing units are exact in both censuses (2020 privacy noise was not applied to them).
The crosswalk needs an IPUMS API key, as in 01b.
"""
import io
import os
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

from common import RAW, URL_PL2010, URL_PL2020, URL_XWALK

STATES = dict(line.split() for line in """al Alabama
ak Alaska
az Arizona
ar Arkansas
ca California
co Colorado
ct Connecticut
de Delaware
dc District_of_Columbia
fl Florida
ga Georgia
hi Hawaii
id Idaho
il Illinois
in Indiana
ia Iowa
ks Kansas
ky Kentucky
la Louisiana
me Maine
md Maryland
ma Massachusetts
mi Michigan
mn Minnesota
ms Mississippi
mo Missouri
mt Montana
ne Nebraska
nv Nevada
nh New_Hampshire
nj New_Jersey
nm New_Mexico
ny New_York
nc North_Carolina
nd North_Dakota
oh Ohio
ok Oklahoma
or Oregon
pa Pennsylvania
ri Rhode_Island
sc South_Carolina
sd South_Dakota
tn Tennessee
tx Texas
ut Utah
vt Vermont
va Virginia
wa Washington
wv West_Virginia
wi Wisconsin
wy Wyoming""".splitlines())


def geo_lines(base, st, year):
    """Yield the lines of one state's geographic header file."""
    with tempfile.TemporaryFile() as tmp:
        with requests.get(f"{base}/{STATES[st]}/{st}{year}.pl.zip", stream=True, timeout=180) as r:
            r.raise_for_status()
            for chunk in r.iter_content(1 << 20):
                tmp.write(chunk)
        with zipfile.ZipFile(tmp) as z, z.open(f"{st}geo{year}.pl") as f:
            yield from io.TextIOWrapper(f, encoding="latin-1")


def tracts2010(st):
    """Fixed-width header: summary level 140 = tract."""
    return [(g[27:32] + g[54:60], int(g[318:327]), int(g[327:336]))
            for g in geo_lines(URL_PL2010, st, 2010) if g[8:11] == "140" and g[11:13] == "00"]


def blocks2020(st):
    """Pipe-delimited header: summary level 750 = block."""
    out = []
    for line in geo_lines(URL_PL2020, st, 2020):
        g = line.split("|")
        if g[2] == "750":
            out.append((g[9], int(g[90]), int(g[91])))
    return out


def fetch(name, reader, columns):
    dest = RAW / name
    if not dest.exists():
        with ThreadPoolExecutor(4) as ex:
            rows = [r for part in ex.map(reader, STATES) for r in part]
        df = pd.DataFrame(rows, columns=columns)
        df.to_csv(dest, index=False)
        print("saved", name, f"{len(df):,} rows, {df.units.sum():,} housing units, {df['pop'].sum():,} people",
              flush=True)


def fetch_crosswalk():
    dest = RAW / "nhgis_blk2020_tr2010.zip"
    if not dest.exists():
        key = os.environ.get("IPUMS_API_KEY")
        r = requests.get(URL_XWALK, timeout=300, headers={"Authorization": key} if key else {})
        if r.status_code != 200:
            raise SystemExit(f"Crosswalk: HTTP {r.status_code} {r.text[:200]}")
        dest.write_bytes(r.content)
        print("saved", dest.name, flush=True)


if __name__ == "__main__":
    fetch_crosswalk()
    fetch("decennial_2010_tract.csv", tracts2010, ["tract", "pop", "units"])
    fetch("decennial_2020_block.csv", blocks2020, ["block", "pop", "units"])
