"""Download the national MIGRATE files through the IPUMS API.

Downloading means accepting MIGRATE's terms (https://www.nhgis.org/migrate): academic,
government or journalistic use only, no re-identification, no sharing with people who
have not agreed, and citation of the dataset and paper. Needs an IPUMS API key in
IPUMS_API_KEY, unless the network adds it to requests for api.ipums.org.
"""
import os
import sys

import requests

from common import MIGRATE_DIR, MIGRATE_YEARS, URL_MIGRATE


def download(year):
    dest = MIGRATE_DIR / f"migrate_{year}.zip"
    if dest.exists():
        return
    key = os.environ.get("IPUMS_API_KEY")
    part = dest.with_suffix(".part")
    with requests.get(URL_MIGRATE.format(year=year), stream=True, timeout=120,
                      headers={"Authorization": key} if key else {}) as r:
        if r.status_code != 200:
            sys.exit(f"{year}: HTTP {r.status_code} {r.text[:200]}")
        with open(part, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    part.rename(dest)
    print("saved", dest.name, f"{dest.stat().st_size / 1e6:,.0f} MB", flush=True)


if __name__ == "__main__":
    MIGRATE_DIR.mkdir(parents=True, exist_ok=True)
    for y in [int(a) for a in sys.argv[1:]] or MIGRATE_YEARS:
        download(y)
