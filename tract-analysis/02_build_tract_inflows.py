"""Collapse MIGRATE block-group flows to in-movers per destination tract and year.

Only origin != destination block group counts as a move: MIGRATE's diagonal holds
people who stayed put. Moves within one block group are therefore not visible.
"""
import re
import sys

import duckdb
import pandas as pd

from common import DISTANCES, MIGRATE_DIR, RAW, WORK, recode_tract

# Column names are matched, not assumed. An ambiguous header stops the script.
PATTERNS = {"origin": r"orig|from|source|geoid_?o|_o$|_i$",
            "dest": r"dest|_to$|^to|target|geoid_?d|_d$|_j$",
            "flow": r"flow|count|estimate|movers|migrants|people|value|weight"}


def detect_columns(con, path):
    cols = [r[0] for r in con.execute(
        "DESCRIBE SELECT * FROM read_csv(?, all_varchar=true)", [str(path)]).fetchall()]
    found = {}
    for role, pat in PATTERNS.items():
        hits = [c for c in cols if re.search(pat, c, re.I)]
        if len(hits) != 1:
            raise SystemExit(f"{path.name}: expected one '{role}' column, matched {hits} in {cols}. "
                             "Edit PATTERNS using the MIGRATE codebook.")
        found[role] = hits[0]
    if len(set(found.values())) != 3:
        raise SystemExit(f"{path.name}: one column matched two roles: {found}")
    return found


def file_year(path):
    """MIGRATE reference year t (moves between t-1 and t), e.g. migrate_2011.csv -> 2011."""
    years = [int(y) for y in re.findall(r"(?<!\d)20[12]\d(?!\d)", path.name)]
    if not years:
        raise SystemExit(f"No year in file name {path.name}")
    return max(years)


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


def aggregate(con, path):
    c = detect_columns(con, path)
    dist = ("2*3958.7613*asin(least(1, sqrt(pow(sin(radians(d.lat-o.lat)/2),2)"
            "+cos(radians(o.lat))*cos(radians(d.lat))*pow(sin(radians(d.lon-o.lon)/2),2))))")
    far = ",\n".join(
        f"sum(n) FILTER (miles > {m}) AS far{m},"
        f"sum(n) FILTER (miles > {m} AND ocbsa IS NOT NULL AND ocbsa IS DISTINCT FROM dcbsa) AS other_metro_far{m}"
        for m in DISTANCES)
    # Total and matched flow, so unmatched block groups cannot vanish silently.
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE flows AS
        SELECT lpad("{c['origin']}", 12, '0') AS obg, lpad("{c['dest']}", 12, '0') AS dbg,
               CAST("{c['flow']}" AS DOUBLE) AS n
        FROM read_csv(?, all_varchar=true)
        WHERE lpad("{c['origin']}", 12, '0') <> lpad("{c['dest']}", 12, '0')
          AND CAST("{c['flow']}" AS DOUBLE) > 0""", [str(path)])
    total = con.execute("SELECT coalesce(sum(n), 0) FROM flows").fetchone()[0]
    df = con.execute(f"""
        SELECT tract, sum(n) AS movers,
               sum(n) FILTER (ocbsa IS NOT NULL AND ocbsa IS DISTINCT FROM dcbsa) AS other_metro,
               sum(n) FILTER (ocbsa IS DISTINCT FROM dcbsa) AS outside_metro,
               {far}
        FROM (SELECT d.tract, n, o.cbsa AS ocbsa, d.cbsa AS dcbsa, {dist} AS miles
              FROM flows JOIN geo o ON obg = o.bg JOIN geo d ON dbg = d.bg)
        GROUP BY tract""").df().fillna(0)
    lost = 1 - df.movers.sum() / total if total else 0
    print(f"{path.name}: {total:,.0f} movers, {lost:.3%} dropped (block group not in 2010 geography)")
    if lost > 0.01:
        raise SystemExit("More than 1% of movers did not match; check GEOID format and boundary year.")
    df.insert(1, "year", file_year(path))
    return df


if __name__ == "__main__":
    files = sorted(p for p in MIGRATE_DIR.rglob("*") if re.search(r"\.csv(\.gz)?$", p.name))
    if not files:
        sys.exit(f"No MIGRATE CSVs in {MIGRATE_DIR}; see README.")
    years = [file_year(p) for p in files]
    if len(set(years)) != len(years):
        sys.exit("Several files share a year. Use the national files only: state files overlap "
                 "(an interstate move is in both states' files) and would double count.")
    WORK.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute(f"SET temp_directory='{WORK / 'duckdb_tmp'}'")
    geo = load_geography(con)
    out = pd.concat([aggregate(con, p) for p in files])
    out.to_csv(WORK / "tract_inflows_by_year.csv", index=False)
    (geo.groupby("tract").agg(county=("county", "first"), cbsa=("cbsa", "first"),
                              cbsa_name=("cbsa_name", "first"))
        .to_csv(WORK / "tract_geography.csv"))
