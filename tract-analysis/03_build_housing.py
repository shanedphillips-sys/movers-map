"""Tract housing units added, measured two ways from 5-year ACS data.

built2010_pct : units in structures built 2010 or later, as % of 2015-19 units (gross additions)
net_growth_pct: change in total units, 2006-10 to 2015-19, as % of 2006-10 units (net of demolition)
"""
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
    out.to_csv(WORK / "tract_housing.csv", index=False)
    print(len(out), "tracts written")
