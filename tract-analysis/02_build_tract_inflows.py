"""Collapse MIGRATE block-group flows to in-movers per destination tract and year.

Only origin != destination block group counts as a move: MIGRATE's diagonal holds
people who stayed put. Moves within one block group are therefore not visible.
"""
import sys
import zipfile

import duckdb
import pandas as pd

from common import DISTANCES, MIGRATE_DIR, RAW, WORK, recode_tract


def load_geography(con):
    bg = pd.read_csv(RAW / "cenpop2010_bg.txt", dtype=str, encoding="utf-8-sig")
    bg.columns = [c.strip().upper() for c in bg.columns]
    bg["bg"] = bg.STATEFP + bg.COUNTYFP + bg.TRACTCE + bg.BLKGRPCE
    bg["tract"] = recode_tract(bg.bg.str[:11])
    bg["county"] = bg.tract.str[:5]
    bg["lat"], bg["lon"] = bg.LATITUDE.astype(float), bg.LONGITUDE.astype(float)

    cb = pd.read_excel(RAW / "cbsa_2018.xls", header=2, dtype=str).dropna(subset=["FIPS County Code"])
    cb["county"] = cb["FIPS State Code"].str.zfill(2) + cb["FIPS County Code"].str.zfill(3)
    # Metropolitan areas only; micropolitan counties count as non-metro.
    cb = cb[cb["Metropolitan/Micropolitan Statistical Area"].str.startswith("Metro")]
    cb = cb.rename(columns={"CBSA Code": "cbsa", "CBSA Title": "cbsa_name"})[["county", "cbsa", "cbsa_name"]]
    geo = bg[["bg", "tract", "county", "lat", "lon"]].merge(cb, on="county", how="left", validate="m:1")
    # None, not NaN: DuckDB must see SQL NULL for non-metro block groups.
    geo = geo.astype({"cbsa": object, "cbsa_name": object}).where(geo.notna(), None)
    con.register("geo_df", geo)
    con.execute("CREATE TABLE geo AS SELECT * FROM geo_df")
    return geo


def aggregate(con, path, year):
    """One pass over a national file (columns: Origin, Destination, Flow)."""
    miles = ("2*3958.7613*asin(least(1, sqrt(pow(sin(radians(d.lat-o.lat)/2),2)"
             "+cos(radians(o.lat))*cos(radians(d.lat))*pow(sin(radians(d.lon-o.lon)/2),2))))")
    other = "ocbsa IS NOT NULL AND ocbsa IS DISTINCT FROM dcbsa"
    far = ",".join(f"sum(n) FILTER (moved AND miles > {m}) AS far{m},"
                   f"sum(n) FILTER (moved AND miles > {m} AND {other}) AS other_metro_far{m}"
                   for m in DISTANCES)
    # LEFT JOINs: flows with an unknown block group are counted in "lost", not dropped silently.
    df = con.execute(f"""
        SELECT tract, sum(n) FILTER (moved) AS movers, sum(n) FILTER (NOT moved) AS stayers,
               sum(n) FILTER (moved AND {other}) AS other_metro,
               sum(n) FILTER (moved AND ocbsa IS DISTINCT FROM dcbsa) AS outside_metro,
               {far},
               sum(n) FILTER (moved AND known) AS known_movers
        FROM (SELECT d.tract, f.Flow AS n, f.Origin <> f.Destination AS moved,
                     o.bg IS NOT NULL AND d.bg IS NOT NULL AS known,
                     o.cbsa AS ocbsa, d.cbsa AS dcbsa, {miles} AS miles
              FROM read_csv(?, header=true, columns={{'Origin': 'VARCHAR', 'Destination': 'VARCHAR',
                                                      'Flow': 'DOUBLE'}}) f
              LEFT JOIN geo o ON f.Origin = o.bg LEFT JOIN geo d ON f.Destination = d.bg)
        GROUP BY tract""", [str(path)]).df().fillna({"movers": 0, "known_movers": 0})
    lost = 1 - df.known_movers.sum() / df.movers.sum()
    print(f"{year}: {df.movers.sum():,.0f} movers, {df.stayers.sum():,.0f} stayers, "
          f"{lost:.4%} of movers with an unknown block group", flush=True)
    if lost > 0.001:
        raise SystemExit("Too many unmatched block groups; check GEOID format and boundary year.")
    df = df[df.tract.notna()].drop(columns="known_movers").fillna(0)
    df.insert(1, "year", year)
    return df


if __name__ == "__main__":
    zips = sorted(MIGRATE_DIR.glob("migrate_20[0-9][0-9].zip"))     # national files only
    if not zips:
        sys.exit(f"No national MIGRATE zips in {MIGRATE_DIR}; run 01b_download_migrate.py")
    WORK.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute(f"SET temp_directory='{WORK / 'duckdb_tmp'}'")
    geo = load_geography(con)
    frames = []
    for z in zips:                      # year t = moves between t-1 and t
        year, cache = int(z.stem[-4:]), WORK / f"inflows_{z.stem[-4:]}.csv"
        if not cache.exists():          # each year is cached, so a rerun only does what is missing
            csv = zipfile.ZipFile(z).extract(f"{z.stem}.csv", WORK)
            aggregate(con, csv, year).to_csv(cache, index=False)
            (WORK / f"{z.stem}.csv").unlink()
        frames.append(pd.read_csv(cache, dtype={"tract": str}))
    pd.concat(frames).to_csv(WORK / "tract_inflows_by_year.csv", index=False)
    (geo.groupby("tract").agg(county=("county", "first"), cbsa=("cbsa", "first"),
                              cbsa_name=("cbsa_name", "first"))
        .to_csv(WORK / "tract_geography.csv"))
