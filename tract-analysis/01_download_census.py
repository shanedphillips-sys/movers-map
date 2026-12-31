"""Download the Census inputs. MIGRATE itself needs an IPUMS login; see README."""
import json
import os

import pandas as pd
import requests

from common import BASE_ACS, END_ACS, RAW, STATES, URL_ACS, URL_CBSA, URL_CENPOP

# B25034 in the 2015-19 ACS: _002 = built 2014 or later, _003 = built 2010 to 2013.
ACS_VARS = {BASE_ACS: ["B25001_001E", "B25001_001M"],
            END_ACS: ["B25001_001E", "B25001_001M", "B25034_001E",
                      "B25034_002E", "B25034_002M", "B25034_003E", "B25034_003M"]}


def fetch_file(url, dest):
    if dest.exists():
        return
    r = requests.get(url, timeout=120)
    r.raise_for_status()
    dest.write_bytes(r.content)
    print("saved", dest.name, len(r.content))


def fetch_acs(year, variables):
    dest = RAW / f"acs5_{year}_tract.csv"
    if dest.exists():
        return
    frames = []
    for st in STATES:
        params = {"get": ",".join(variables), "for": "tract:*", "in": f"state:{st} county:*"}
        if os.environ.get("CENSUS_API_KEY"):
            params["key"] = os.environ["CENSUS_API_KEY"]
        r = requests.get(URL_ACS.format(year=year), params=params, timeout=120)
        try:
            r.raise_for_status()
            rows = r.json()
        except (requests.HTTPError, json.JSONDecodeError):
            # Do not print the URL: it can contain the API key.
            raise SystemExit(f"Census API failed for {year}, state {st}: HTTP {r.status_code}. "
                             "If it asks for a key, set CENSUS_API_KEY.") from None
        frames.append(pd.DataFrame(rows[1:], columns=rows[0]))
    df = pd.concat(frames)
    df.insert(0, "tract", df.state + df.county + df.tract)
    df = df.loc[:, ~df.columns.duplicated()].drop(columns=["state", "county"])
    df.to_csv(dest, index=False)
    print("saved", dest.name, len(df), "tracts")


if __name__ == "__main__":
    RAW.mkdir(parents=True, exist_ok=True)
    fetch_file(URL_CENPOP, RAW / "cenpop2010_bg.txt")
    fetch_file(URL_CBSA, RAW / "cbsa_2018.xls")
    for yr, v in ACS_VARS.items():
        fetch_acs(yr, v)
