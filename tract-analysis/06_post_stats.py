"""Headline counts used in the blog post, by growth in the tract's housing units (2010 to 2020 Census).

Reads the tract file written by 04_analyze.py; writes output/post_stats.csv. These are simple totals, not
adjusted for metro area (the within-metro comparisons are in growth_bins.csv).
"""
import numpy as np
import pandas as pd

from common import OUT, WORK

YEARS = 9                               # MIGRATE 2011-2019

d = pd.read_csv(WORK / "tract_analysis_file.csv", dtype={"tract": str})
d["added"] = (d.units2020 - d.units2010).clip(lower=0)
groups = {"all": d}
for lab, lo, hi in (("shrank or flat", -101, 0), ("+0-5%", 0, 5), ("+5-10%", 5, 10), ("+10-20%", 10, 20),
                    ("+20-50%", 20, 50), ("+50% or more", 50, np.inf), ("+20% or more", 20, np.inf)):
    groups[lab] = d[(d.dec_growth_pct > lo) & (d.dec_growth_pct <= hi)]
rows = []
for lab, s in groups.items():
    units = (s.units2010.sum() + s.units2020.sum()) / 2
    rows.append({"housing_growth": lab, "tracts": len(s), "pct_of_tracts": 100 * len(s) / len(d),
                 "pct_of_units_2010": 100 * s.units2010.sum() / d.units2010.sum(),
                 "pct_of_units_added": 100 * s.added.sum() / d.added.sum(),
                 "movers_per_year": s.movers.sum() / YEARS,
                 "pct_of_other_metro_movers": 100 * s.other_metro.sum() / d.other_metro.sum(),
                 "other_metro_pct": 100 * s.other_metro.sum() / s.movers.sum(),
                 "far50_pct": 100 * s.far50.sum() / s.movers.sum(),
                 "far100_pct": 100 * s.far100.sum() / s.movers.sum(),
                 "movers_per_100_units_per_year": 100 * s.movers.sum() / YEARS / units,
                 "from_same_metro_per_100_units": 100 * (s.movers - s.outside_metro).sum() / YEARS / units,
                 "from_other_metro_per_100_units": 100 * s.other_metro.sum() / YEARS / units})
t = pd.DataFrame(rows)
t.to_csv(OUT / "post_stats.csv", index=False)
print(t.round(1).T.to_string(header=False))
