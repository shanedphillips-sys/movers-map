"""Tract housing units added, measured three ways.

dec_growth_pct : change in total units, 2010 Census to 2020 Census, as % of 2010 units (MAIN; full counts)
built2010_pct  : units in structures built 2010 or later, as % of 2015-19 ACS units (gross additions)
net_growth_pct : change in total units, 2006-10 ACS to 2015-19 ACS, as % of 2006-10 units
"""
import zipfile

import duckdb
import numpy as np
import pandas as pd

from common import BASE_ACS, END_ACS, RAW, WORK, recode_tract


def load(year):
    df = pd.read_csv(RAW / f"acs5_{year}_tract.csv", dtype={"tract": str})
    df["tract"] = recode_tract(df.tract)
    num = df.columns.drop("tract")
    # Large negative codes are ACS annotations (e.g. -555555555 = controlled, no sampling error).
    df[num] = df[num].apply(pd.to_numeric)
    moe = [c for c in num if c.endswith("M")]
    df[moe] = df[moe].mask(df[moe] < 0, 0)
    est = [c for c in num if c.endswith("E")]
    df[est] = df[est].mask(df[est] < 0)
    if df.tract.duplicated().any():
        raise SystemExit(f"Duplicate tracts in {year} ACS after recoding")
    return df


def decennial():
    """2010 and 2020 Census housing units, both on 2010 tract boundaries."""
    csv = zipfile.ZipFile(RAW / "nhgis_blk2020_tr2010.zip").extract("nhgis_blk2020_tr2010.csv", WORK)
    text = "{'blk2020ge': 'VARCHAR', 'tr2010ge': 'VARCHAR'}"
    con = duckdb.connect()
    # LEFT JOIN so units in blocks missing from the crosswalk are counted, not lost silently.
    d20 = con.execute(f"""
        SELECT x.tr2010ge AS tract, sum(b.units * coalesce(x.weight, 1)) AS units2020,
               sum(b.units * x.weight) FILTER (x.weight < 1) AS units_split
        FROM read_csv(?, types={{'block': 'VARCHAR'}}) b
        LEFT JOIN (SELECT blk2020ge, tr2010ge, weight FROM read_csv(?, types={text}) WHERE weight > 0) x
          ON b.block = x.blk2020ge
        GROUP BY 1""", [str(RAW / "decennial_2020_block.csv"), csv]).df()
    (WORK / "nhgis_blk2020_tr2010.csv").unlink()
    total = d20.units2020.sum()
    lost = d20.loc[d20.tract.isna(), "units2020"].sum()
    print(f"2020 units {total:,.0f}; not in crosswalk {lost:,.0f}; in blocks split between tracts "
          f"{d20.units_split.sum() / total:.2%}")
    if lost > .001 * total:
        raise SystemExit("Too many 2020 housing units missing from the crosswalk")
    d10 = pd.read_csv(RAW / "decennial_2010_tract.csv", dtype={"tract": str})
    d = d10[["tract", "units"]].rename(columns={"units": "units2010"}).merge(
        d20.dropna(subset=["tract"])[["tract", "units2020"]], on="tract", how="outer", indicator=True)
    print("Census tract match:", d._merge.value_counts().to_dict(),
          "| units in unmatched tracts:", d[d._merge != "both"][["units2010", "units2020"]].sum().to_dict())
    d = d[d._merge == "both"].drop(columns="_merge")
    d["tract"] = recode_tract(d.tract)
    d["dec_growth_pct"] = 100 * (d.units2020 - d.units2010) / d.units2010.where(d.units2010 > 0)
    return d


if __name__ == "__main__":
    a, b = load(BASE_ACS), load(END_ACS)
    h = a.merge(b, on="tract", how="outer", suffixes=("_base", "_end"), indicator=True)
    print("ACS tract match:", h._merge.value_counts().to_dict())
    h[h._merge != "both"][["tract", "_merge"]].to_csv(WORK / "acs_unmatched_tracts.csv", index=False)
    h = h[h._merge == "both"]
    base, end = h.B25001_001E_base, h.B25001_001E_end
    built = h.B25034_002E + h.B25034_003E
    out = pd.DataFrame({
        "tract": h.tract, "units_base": base, "units_end": end,
        "units_added_net": end - base,
        "units_added_net_moe": np.hypot(h.B25001_001M_base, h.B25001_001M_end),
        "units_built2010": built,
        "units_built2010_moe": np.hypot(h.B25034_002M, h.B25034_003M),
        "built2010_13_pct": 100 * h.B25034_003E / h.B25034_001E.where(h.B25034_001E > 0),
        "built2014on_pct": 100 * h.B25034_002E / h.B25034_001E.where(h.B25034_001E > 0),
        "net_growth_pct": 100 * (end - base) / base.where(base > 0),
        "built2010_pct": 100 * built / h.B25034_001E.where(h.B25034_001E > 0)})
    # Outer: a tract missing from the ACS match can still be used for the main measure.
    out = decennial().merge(out, on="tract", how="outer", validate="1:1")
    out.to_csv(WORK / "tract_housing.csv", index=False)
    print(len(out), "tracts written")
