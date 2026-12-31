"""Second pass over MIGRATE: how far movers came, and who LEFT each tract. Run after 02.

Writes data/work/flows_in.csv (by destination tract) and flows_out.csv (by origin tract), one row per tract and year.
Needs about 10 GB of free disk for one unzipped year at a time.
"""
import zipfile

import duckdb
import pandas as pd

from common import LOCAL_MILES, MIGRATE_DIR, RAW, WORK, recode_tract
from importlib import import_module

MILES = ("2*3958.7613*asin(least(1, sqrt(pow(sin(radians(d.lat-o.lat)/2),2)"
         "+cos(radians(o.lat))*cos(radians(d.lat))*pow(sin(radians(d.lon-o.lon)/2),2))))")
COLUMNS = {                                 # all count people who changed block group
    "movers": "true",
    "same_tract": "otract = dtract",
    "same_metro": "ocbsa IS NOT NULL AND ocbsa = dcbsa",
    "other_metro": "ocbsa IS NOT NULL AND dcbsa IS NOT NULL AND ocbsa <> dcbsa",
    "other_county": "ocounty <> dcounty",
    "other_state": "ostate <> dstate",
    "far50": "miles > 50",
    **{f"within{m}": f"miles <= {m}" for m in LOCAL_MILES},
    **{f"metro_within{m}": f"miles <= {m} AND ocbsa IS NOT NULL AND ocbsa = dcbsa" for m in LOCAL_MILES},
    "rent_known": "orent IS NOT NULL AND drent IS NOT NULL AND otract <> dtract",
    "to_lower_rent": "drent < orent AND otract <> dtract"}


def aggregate(con, path, year):
    sums = ", ".join(f"sum(n) FILTER (moved AND {cond}) AS {name}" for name, cond in COLUMNS.items())
    df = con.execute(f"""
        SELECT otract, dtract, grouping(otract) AS incoming, {sums}, sum(n) FILTER (NOT moved) AS stayers
        FROM (SELECT o.tract AS otract, d.tract AS dtract, f.Flow AS n, f.Origin <> f.Destination AS moved,
                     o.cbsa AS ocbsa, d.cbsa AS dcbsa, o.county AS ocounty, d.county AS dcounty,
                     o.county[1:2] AS ostate, d.county[1:2] AS dstate, o.rent AS orent, d.rent AS drent, {MILES} AS miles
              FROM read_csv(?, header=true, columns={{'Origin': 'VARCHAR', 'Destination': 'VARCHAR', 'Flow': 'DOUBLE'}}) f
              JOIN geo2 o ON f.Origin = o.bg JOIN geo2 d ON f.Destination = d.bg)
        GROUP BY GROUPING SETS ((otract), (dtract))""", [str(path)]).df()
    num = [*COLUMNS, "stayers"]
    df[num] = df[num].fillna(0)
    df["year"] = year
    cols = ["tract", "year", *num]
    return (df[df.incoming == 1].rename(columns={"dtract": "tract"})[cols],
            df[df.incoming == 0].rename(columns={"otract": "tract"})[cols])


if __name__ == "__main__":
    con = duckdb.connect()
    con.execute(f"SET temp_directory='{WORK / 'duckdb_tmp'}'")
    geo = import_module("02_build_tract_inflows").load_geography(con)
    rent = pd.read_csv(RAW / "acs5_2010_tract_rent.csv", dtype={"tract": str})
    rent["tract"] = recode_tract(rent.tract)
    rent["rent"] = pd.to_numeric(rent.B25064_001E, errors="coerce").where(lambda s: s > 0)
    con.register("rent_df", rent[["tract", "rent"]])
    con.execute("CREATE TABLE geo2 AS SELECT g.*, r.rent FROM geo g LEFT JOIN rent_df r USING (tract)")
    ins, outs = [], []
    for z in sorted(MIGRATE_DIR.glob("migrate_20[0-9][0-9].zip")):
        year = int(z.stem[-4:])
        cache = [WORK / f"extra_{d}_{year}.csv" for d in ("in", "out")]
        if not all(c.exists() for c in cache):
            csv = zipfile.ZipFile(z).extract(f"{z.stem}.csv", WORK)
            for df, c in zip(aggregate(con, csv, year), cache):
                df.to_csv(c, index=False)
            (WORK / f"{z.stem}.csv").unlink()
            print(year, "done", flush=True)
        for lst, c in zip((ins, outs), cache):
            lst.append(pd.read_csv(c, dtype={"tract": str}))
    ins, outs = pd.concat(ins), pd.concat(outs)
    # Same movers as script 02, tract by tract.
    old = pd.read_csv(WORK / "tract_inflows_by_year.csv", dtype={"tract": str}).merge(ins, on=["tract", "year"], suffixes=("", "_new"))
    for c in ("movers", "far50", "other_metro"):
        gap = (old[c] - old[c + "_new"]).abs().max()
        print(f"largest gap from script 02 in {c}: {gap:.6f}")
        # other_metro differs only for destinations outside metros, which later scripts drop
        assert c == "other_metro" or gap < .01 * max(1, old[c].max()) , c
    print(f"movers in {ins.movers.sum():,.0f}, out {outs.movers.sum():,.0f}")
    ins.to_csv(WORK / "flows_in.csv", index=False)
    outs.to_csv(WORK / "flows_out.csv", index=False)
