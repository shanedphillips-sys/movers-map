"""Third pass over MIGRATE: how moves of more than 50 miles overlap with metro and state borders. Run after 02.

Writes data/work/flows_border.csv, one row per destination tract and year. Needs about 10 GB of free disk for one
unzipped year at a time.
"""
import zipfile
from importlib import import_module

import duckdb
import pandas as pd

from common import MIGRATE_DIR, WORK

MILES = import_module("10_build_flow_extras").MILES
COLUMNS = {                                 # all count people who changed block group
    "movers": "true",
    "far50": "miles > 50",
    "far50_same_metro": "miles > 50 AND ocbsa IS NOT NULL AND ocbsa = dcbsa",
    "far50_other_metro": "miles > 50 AND ocbsa IS NOT NULL AND ocbsa IS DISTINCT FROM dcbsa",
    "far50_from_nonmetro": "miles > 50 AND ocbsa IS NULL",
    "far50_same_state": "miles > 50 AND ostate = dstate",
    "far50_same_county": "miles > 50 AND ocounty = dcounty",
    "far50_other_state": "miles > 50 AND ostate <> dstate",
    "other_state": "ostate <> dstate",
    "other_metro": "ocbsa IS NOT NULL AND ocbsa IS DISTINCT FROM dcbsa",
    "other_metro_within25": "miles <= 25 AND ocbsa IS NOT NULL AND ocbsa IS DISTINCT FROM dcbsa",
    "far250": "miles > 250"}


def aggregate(con, path, year):
    sums = ", ".join(f"sum(n) FILTER ({cond}) AS {name}" for name, cond in COLUMNS.items())
    df = con.execute(f"""
        SELECT tract, {sums}
        FROM (SELECT d.tract, f.Flow AS n, o.cbsa AS ocbsa, d.cbsa AS dcbsa, o.county[1:2] AS ostate, d.county[1:2] AS dstate,
                     o.county AS ocounty, d.county AS dcounty, {MILES} AS miles
              FROM read_csv(?, header=true, columns={{'Origin': 'VARCHAR', 'Destination': 'VARCHAR', 'Flow': 'DOUBLE'}}) f
              JOIN geo o ON f.Origin = o.bg JOIN geo d ON f.Destination = d.bg WHERE f.Origin <> f.Destination)
        GROUP BY tract""", [str(path)]).df().fillna(0)
    df.insert(1, "year", year)
    return df


if __name__ == "__main__":
    con = duckdb.connect()
    con.execute(f"SET temp_directory='{WORK / 'duckdb_tmp'}'")
    import_module("02_build_tract_inflows").load_geography(con)
    frames = []
    for z in sorted(MIGRATE_DIR.glob("migrate_20[0-9][0-9].zip")):
        year, cache = int(z.stem[-4:]), WORK / f"border_{z.stem[-4:]}.csv"
        if not cache.exists():
            csv = zipfile.ZipFile(z).extract(f"{z.stem}.csv", WORK)
            aggregate(con, csv, year).to_csv(cache, index=False)
            (WORK / f"{z.stem}.csv").unlink()
            print(year, "done", flush=True)
        frames.append(pd.read_csv(cache, dtype={"tract": str}))
    t = pd.concat(frames)
    # Same movers as script 02, tract by tract.
    old = pd.read_csv(WORK / "tract_inflows_by_year.csv", dtype={"tract": str}).merge(t, on=["tract", "year"], suffixes=("", "_new"))
    for c in ("movers", "far50", "other_metro"):
        gap = (old[c] - old[c + "_new"]).abs().max()
        print(f"largest gap from script 02 in {c}: {gap:.6f}")
        assert gap < .01 * max(1, old[c].max()), c
    t.to_csv(WORK / "flows_border.csv", index=False)
