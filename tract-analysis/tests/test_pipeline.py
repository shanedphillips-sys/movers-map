"""End-to-end check on SYNTHETIC data: python tests/test_pipeline.py

Builds a toy country, plants a known within-metro effect plus a metro-level
confounder, runs scripts 02-04 on it, and checks the answers.
"""
import io
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
rng = np.random.default_rng(1)
tmp = Path(tempfile.mkdtemp())
raw = tmp / "data" / "raw"
(raw / "migrate").mkdir(parents=True)
(tmp / "data" / "work").mkdir()

# 20 metros (one county each, ~138 miles apart along a line) + a non-metro county.
# County 46113 also checks the county recode.
METROS, TRACTS, SLOPE, DRIFT = 20, 40, 0.5, 0.2
YEARS = (2011, 2012, 2013)
counties = [f"01{2 * i + 1:03d}" for i in range(METROS - 1)] + ["46113"]
bgs = [(c, f"{t:06d}", str(b), 32 + 2 * i, -90 + t * .002 + b * .0005)
       for i, c in enumerate(counties) for t in range(1, TRACTS + 1) for b in (1, 2)]
bgs.append(("56001", "000001", "1", 32.3, -90.0))      # non-metro, ~21 miles from metro 0
pd.DataFrame([(c[:2], c[2:], t, b, 1000, f"+{la}", lo) for c, t, b, la, lo in bgs],
             columns=["STATEFP", "COUNTYFP", "TRACTCE", "BLKGRPCE", "POPULATION", "LATITUDE", "LONGITUDE"]
             ).to_csv(raw / "cenpop2010_bg.txt", index=False, encoding="utf-8-sig")

recoded = counties[:-1] + ["46102"]
cb = pd.DataFrame({"CBSA Code": [str(10000 + i) for i in range(METROS)] + ["99999"],
                   "CBSA Title": [f"Metro {i}" for i in range(METROS)] + ["Micro"],
                   "Metropolitan/Micropolitan Statistical Area":
                       ["Metropolitan Statistical Area"] * METROS + ["Micropolitan Statistical Area"],
                   "FIPS State Code": [c[:2] for c in recoded] + ["56"],
                   "FIPS County Code": [c[2:] for c in recoded] + ["001"]})
buf = io.BytesIO()
cb.to_excel(buf, index=False, startrow=2)
(raw / "cbsa_2018.xls").write_bytes(buf.getvalue())

# Housing: metros differ in growth, and high-growth metros get a NEGATIVE metro-level
# shift, so the pooled slope is wrong and only the within-metro slope recovers SLOPE.
base10, end19, flows, dec10, blk20, xw = [], [], [], [], [], []
for i, c in enumerate(counties):
    metro_growth = i
    for t in range(1, TRACTS + 1):
        built = metro_growth + rng.uniform(0, 20)
        tr = f"{t:06d}"
        base10.append((1000 if i % 2 else 12000, 50, c[:2], c[2:], tr))
        late = rng.uniform(.2, .8)             # part of new units built 2014 or later
        units = 1000 / (1 - built / 100)      # so built2010_pct == built
        end19.append((units, 50, units, late * built * units / 100, 10, (1 - late) * built * units / 100, 10, recoded[i][:2], recoded[i][2:], tr))
        # Decennial growth == built. Block "9000" is split 50/50 with a neighbor's tract, so each
        # tract gets half its own and half the neighbor's: 100 units either way.
        nxt = c + f"{t % TRACTS + 1:06d}"
        dec10.append((c + tr, 2500, 1000))
        blk20 += [(c + tr + "1000", 2000, round(900 + 10 * built, 6)), (c + tr + "9000", 200, 100)]
        xw += [(c + tr + "1000", c + tr, 1), (c + tr + "9000", c + tr, .5), (c + tr + "9000", nxt, .5)]
        share = (30 - 1.0 * metro_growth + SLOPE * built) / 100
        here, sib = c + tr + "1", c + tr + "2"
        far = counties[(i + 1) % METROS] + "0000011"
        for y in YEARS:         # share also drifts up by DRIFT * built between first and last year
            s_y = share + DRIFT * built * (y - 2012) / 2 / 100 + rng.normal(0, .005)
            flows += [(y, here, here, 5000), (y, sib, here, 1000 * (1 - s_y)), (y, far, here, 1000 * s_y)]
flows += [(y, "560010000011", counties[0] + "0000011", 500) for y in YEARS]   # near, non-metro origin
for name, rows, est in ((2010, base10, ["B25001_001E", "B25001_001M"]),
                        (2019, end19, ["B25001_001E", "B25001_001M", "B25034_001E", "B25034_002E",
                                       "B25034_002M", "B25034_003E", "B25034_003M"])):
    df = pd.DataFrame(rows, columns=est + ["state", "county", "tract"])
    df["tract"] = df.state + df.county + df.tract
    df.drop(columns=["state", "county"]).to_csv(raw / f"acs5_{name}_tract.csv", index=False)
pd.DataFrame(dec10, columns=["tract", "pop", "units"]).to_csv(raw / "decennial_2010_tract.csv", index=False)
pd.DataFrame(blk20, columns=["block", "pop", "units"]).to_csv(raw / "decennial_2020_block.csv", index=False)
with zipfile.ZipFile(raw / "nhgis_blk2020_tr2010.zip", "w") as z:
    z.writestr("nhgis_blk2020_tr2010.csv", pd.DataFrame(xw, columns=["blk2020ge", "tr2010ge", "weight"]).to_csv(index=False))
pd.DataFrame({"cbsa": [str(10000 + i) for i in range(METROS)], "median_rent": [500 + 10 * i for i in range(METROS)]}
             ).to_csv(raw / "acs5_2019_metro_rent.csv", index=False)
# Tract rents alternate low/middle/high within each metro; one tract has none.
tr = pd.DataFrame(dec10, columns=["tract", "pop", "units"])[["tract"]]
tr["B25064_001E"] = [None if i == 0 else 500 + 300 * (i % 3) for i in range(len(tr))]
tr["B25064_001M"] = [400 if i == 1 else 30 for i in range(len(tr))]          # imprecise in 2006-10 only
tr.to_csv(raw / "acs5_2010_tract_rent.csv", index=False)
pd.DataFrame({"tract": tr.tract, "B25003_001E": 1000, "B25003_001M": 50, "B25003_003M": 50,
              "B25003_003E": [200 + 300 * (i // 9 % 3) for i in range(len(tr))]}     # 20, 50 or 80% renters
             ).to_csv(raw / "acs5_2010_tract_tenure.csv", index=False)
tr["B25064_001E"] *= [1 + .1 * (1 + i // 3 % 3) for i in range(len(tr))]     # growth of 10, 20 or 30%
tr["B25064_001M"] = [400 if i == 2 else 30 for i in range(len(tr))]          # imprecise in 2015-19 only
tr["tract"] = tr.tract.str.replace("^46113", "46102", regex=True)
tr.to_csv(raw / "acs5_2019_tract_rent.csv", index=False)
# Metro medians: all renters in one bracket. 2010 median = 525; 2019 = 500 + 10 * metro, built by
# splitting renters between the brackets below, at and above it.
from common import INCOME_BRACKETS, MOVER_ORIGINS, RENT_BRACKETS
for yr, k in ((2010, 21), (2019, len(RENT_BRACKETS))):
    dist = pd.DataFrame(0.0, index=tr.tract, columns=[f"r{b}" for b in RENT_BRACKETS[:k]])
    for i, c in enumerate(recoded):
        med = 525 if yr == 2010 else 500 + 10 * i
        lo = med // 50 * 50
        rows = dist.index.str.startswith(c)
        f = (med - lo) / 50                         # share of the way through the median bracket
        dist.loc[rows, f"r{lo}"] = 100
        dist.loc[rows, "r1500"], dist.loc[rows, f"r{lo - 50}"] = 100 * f, 100 * (1 - f)
    dist.to_csv(raw / f"acs5_{yr}_tract_rent_dist.csv")
# Income by origin: arrivals and local movers both get richer by .3 points per point of housing built;
# people from other states by .5. Nobody else changes. No housing from the 2000s.
built = np.array([r[0] / 1000 for r in end19])
built = 100 * (1 - 1 / built)
inc = {}
for o in MOVER_ORIGINS:
    pct = 10 + {"same_county": .3, "other_county": .3, "other_state": .5}.get(o, 0) * built
    inc.update({f"{o}_total": 1000 + 0 * built, f"{o}_none": 0 * built, f"{o}_i75000": 10 * pct})
    inc.update({f"{o}_i{lo}": (1000 - 10 * pct) * (lo == 25000) for lo in INCOME_BRACKETS[:-1]})
geo = pd.Series([r[7] + r[8] + r[9] for r in end19], name="tract")
pd.DataFrame(inc).set_index(geo).to_csv(raw / "acs5_2019_tract_mover_income.csv")
pd.DataFrame({"units": 1000, "built2000_09": 0}, index=geo).to_csv(raw / "acs5_2019_tract_built2000s.csv")
# ACS movers: share from another metro rises .4 points per point of recent housing before 2020, .7 after.
recent = np.arange(len(geo)) % 21
for yr, slope in ((2019, .4), (2024, .7)):
    share_acs = 10 + slope * (recent if yr == 2024 else np.array([100 * r[3] / r[2] for r in end19]))
    pd.DataFrame({"tract": geo, "movers": 1000, "same_metro": 1000 - 10 * share_acs, "other_metro": 10 * share_acs,
                  "micro": 0, "rural": 0}).to_csv(raw / f"acs5_{yr}_tract_b07201.csv", index=False)
pd.DataFrame({"tract": geo, "units": 1000, "built2020on": 10 * recent, "built2010_19": 0}
             ).to_csv(raw / "acs5_2024_tract_b25034.csv", index=False)
# Share from another state: .2 points per point of new housing in 2006-10, .3 in 2015-19.
for yr, slope in ((2010, .2), (2019, .3), (2024, .3)):
    st = 10 * (5 + slope * built)
    pd.DataFrame({"tract": geo, "same_county": 800 - st, "other_county": 200, "other_state": st}
                 ).to_csv(raw / f"acs5_{yr}_tract_b07003.csv", index=False)
cb.to_excel(raw / "cbsa_2023.xlsx", index=False, startrow=2)
# For script 13: 30 extra movers a year per 100 homes added, split 60/10/25/5 by origin like everyone else, so no share changes.
for yr in (2010, 2013, 2019):
    add = .3 * 10 * built * (yr == 2019)
    pd.DataFrame({"tract": geo, "stayed": 5000, "same_county": .6 * (1000 + add), "other_county": .1 * (1000 + add),
                  "other_state": .25 * (1000 + add), "abroad": .05 * (1000 + add)}).to_csv(raw / f"acs5_{yr}_tract_moved.csv", index=False)
    if yr != 2013:
        mix = np.arange(len(geo)) % 11             # apartments per 10 homes added, so the two types can be told apart
        apts = 400 + mix * built * (yr == 2019)
        houses = 600 + (10 - mix) * built * (yr == 2019)
        pd.DataFrame({"tract": geo, "units": apts + houses, "detached": houses, "attached": 0, "two": 0, "three_four": 0, "five_nine": apts,
                      "ten_19": 0, "twenty_49": 0, "fifty_plus": 0, "mobile": 0}).to_csv(raw / f"acs5_{yr}_tract_structure.csv", index=False)
        pd.DataFrame({"tract": geo, "people3plus": 5000, "undergrad": np.arange(len(geo)) % 400, "grad": 0}).to_csv(raw / f"acs5_{yr}_tract_school.csv", index=False)
        pd.DataFrame({"tract": geo, "gq": 10}).to_csv(raw / f"acs5_{yr}_tract_gq.csv", index=False)
pd.DataFrame({"tract": geo, "people16plus": 4000, "armed_forces": 0}).to_csv(raw / "acs5_2019_tract_military.csv", index=False)
pd.DataFrame({"tract": geo, "everyone": 6000, "same_house": 5000, "moved_in_us": 1000, "abroad": 50}).to_csv(raw / "acs5_2019_tract_abroad.csv", index=False)
pd.DataFrame({"GEOID": geo, "ALAND_SQMI": [.5 + (i * 7 % 11) for i in range(len(geo))]}).to_csv(raw / "gazetteer_2010_tracts.txt", sep="\t", index=False)
fl = pd.DataFrame(flows, columns=["year", "Origin", "Destination", "Flow"])
for y in YEARS:
    with zipfile.ZipFile(raw / "migrate" / f"migrate_{y}.zip", "w") as z:
        z.writestr(f"migrate_{y}.csv", fl[fl.year == y].drop(columns="year").to_csv(index=False))
        z.writestr(f"migrate_omitted_{y}.csv", "GEOID\n")

env = {**os.environ, "TRACT_DATA_DIR": str(tmp / "data"), "TRACT_OUT_DIR": str(tmp / "out")}
for s in ("02_build_tract_inflows.py", "03_build_housing.py", "04_analyze.py", "08_extensions.py", "10_build_flow_extras.py", "11_more_checks.py", "13_critique_checks.py",
          "15_build_border_overlap.py", "16_fifty_miles.py"):
    subprocess.run([sys.executable, str(ROOT / s)], env=env, check=True)

subprocess.run([sys.executable, str(ROOT / "04_analyze.py"), "--sample", "precise"], env=env, check=True)

p = pd.read_csv(tmp / "out/precise_rents/regressions.csv").set_index(["grouping", "rent_group", "outcome", "model"])
p = p[p.housing_measure == "dec_growth_pct"].loc[("all", "all", "far100", "within metro")]
assert p.n_tracts == METROS * TRACTS - 3        # no rent; imprecise early; imprecise late
assert abs(p.pp_per_10pp_housing - 10 * SLOPE) < 0.4
sens = pd.read_csv(tmp / "out/precise_rents/cutoff_slopes.csv", dtype={"max_moe_pct": str})
sens = sens[(sens.outcome == "far100") & (sens.grouping == "tract_rent") & (sens.max_moe_pct == "10")].set_index("rent_group")
assert abs(sens.pp_per_10pp_housing["high"] - sens.pp_per_10pp_housing["low"]
           - sens.pp_per_10pp_housing["high minus low"]) < 1e-3

w = pd.read_csv(tmp / "data/work/tract_inflows_by_year.csv", dtype={"tract": str})
first = w[(w.tract == counties[0] + "000001") & (w.year == 2011)].iloc[0]
assert abs(first.movers - 1500) < 1e-6                              # diagonal excluded
assert abs(first.outside_metro - first.other_metro - 500) < 1e-6    # non-metro origin split out
assert abs(first.far50 - first.other_metro) < 1e-6                  # 21-mile move is not >50
assert w.tract.str.startswith("46102").any() and not w.tract.str.startswith("46113").any()

r = pd.read_csv(tmp / "out/regressions.csv")
low = r[(r.grouping == "metro_rent") & (r.rent_group == "low") & (r.outcome == "far100") & (r.model == "within metro")].iloc[0]
assert abs(low.pp_per_10pp_housing - 10 * SLOPE) < 0.4 and low.n_tracts == 6 * TRACTS
low = pd.read_csv(tmp / "out/rent_groups.csv").set_index(["grouping", "rent_group"])
assert low.max_value["tract_rent", "low"] == 500 and low.min_value["tract_rent", "high"] == 1100
assert abs(low.max_value["metro_rent_growth", "low"] - 100 * (550 / 525 - 1)) < .01     # metros 0-5
assert abs(low.max_value["tract_rent_growth", "high"] - 30) < .01
assert low.max_value["renter_share", "low"] == 20 and low.min_value["renter_share", "high"] == 80
dif = pd.read_csv(tmp / "out/group_differences.csv").set_index(["grouping", "outcome", "rent_group"]).pp_per_10pp_housing
assert abs(dif["renter_share", "far100", "low"] - 10 * SLOPE) < .4 and abs(dif["renter_share", "far100", "high minus low"]) < .4
assert low.loc["tract_rent"].tracts.sum() == METROS * TRACTS - 1
r = r[r.rent_group == "all"].set_index(["housing_measure", "outcome", "model"])
within = r.loc[("built2010_pct", "far100", "within metro"), "pp_per_10pp_housing"]
raw_est = r.loc[("built2010_pct", "far100", "raw"), "pp_per_10pp_housing"]
assert abs(within - 10 * SLOPE) < 0.4, within
assert raw_est < within - 1, raw_est
change = r.loc[("built2010_pct", "far100", "change, within metro"), "pp_per_10pp_housing"]
assert abs(change - 10 * DRIFT) < 0.2, change
tm = pd.read_csv(tmp / "out/timing.csv").query("rent_group == 'all'").set_index(["outcome", "built", "year"]).per_10pp
assert abs(tm["far100_pct", "2014on", 2012] - 10 * SLOPE) < 0.5
assert abs(tm["far100_pct", "2014on", 2013] - tm["far100_pct", "2014on", 2011] - 10 * DRIFT) < 0.5
dec = r.loc[("dec_growth_pct", "far100", "within metro"), "pp_per_10pp_housing"]
assert abs(dec - 10 * SLOPE) < 0.4, dec
h = pd.read_csv(tmp / "data/work/tract_housing.csv")
assert abs(h.units2020.sum() - sum(b[2] for b in blk20)) < 1e-3     # crosswalk loses no units
x = tmp / "out/extensions"
s = pd.read_csv(x / "income_slopes.csv").set_index("moved_from").estimate
# Capping the top and bottom 1% of growth moves these slightly.
assert abs(s["same_county"] - 3) < .05 and abs(s["other_state"] - 5) < .05 and abs(s["stayed"]) < .05
assert abs(s["moved_in"] - 4) < .05 and abs(s["other_state minus same_county"] - 2) < .05
v = pd.read_csv(x / "income_levels.csv").query("moved_from == 'stayed' and housing_growth == 'All'").iloc[0]
assert abs(v.pct_75k - 10) < 1e-6 and abs(v.median_income - (25000 + 10000 * 500 / 900)) < 1    # 100 of 1,000 are at $75k+
ct = pd.read_csv(x / "clean_timing.csv").set_index(["sample", "outcome", "year"]).estimate
assert abs(ct["all", "far100", 2012] - tm["far100_pct", "2014on", 2012]) < .3
pl = pd.read_csv(x / "places.csv").set_index(["group", "outcome"])
assert abs(pl.estimate["Fast-growing", "far100"] - 10 * SLOPE) < .5
mt = pd.read_csv(x / "metro_tests.csv").query("outcome == 'far100' and test == 'share vs growth' and weights == 'movers'").iloc[0]
assert abs(mt.estimate - 10 * (SLOPE - 1)) < .5, mt.estimate           # between metros the planted link is negative
fo = pd.read_csv(tmp / "data/work/flows_out.csv", dtype={"tract": str})
fi = pd.read_csv(tmp / "data/work/flows_in.csv", dtype={"tract": str})
assert abs(fo.movers.sum() - fi.movers.sum()) < 1e-3 and abs(fi.movers.sum() - w.movers.sum()) < 1e-3
o = fo[(fo.tract == counties[0] + "000002") & (fo.year == 2011)].iloc[0]       # only its own second block group leaves
i = fi[(fi.tract == counties[0] + "000002") & (fi.year == 2011)].iloc[0]
assert o.stayers == 5000 and abs(o.within1 - o.movers) < 1e-6 and o.other_metro == 0
assert abs(o.movers - i.same_tract) < 1e-6 and abs(i.movers - i.same_tract - i.far50) < 1e-6
m = tmp / "out/more_checks"
s = pd.read_csv(m / "acs_slopes.csv").query("test == 'share vs recent housing'").set_index("survey").estimate
assert abs(s["2015-19"] - 4) < .1 and abs(s["2020-24"] - 7) < .1, s
s = pd.read_csv(m / "acs_timing_slopes.csv").query("sample == 'all' and from_another == 'state'").set_index("when").estimate
assert abs(s.before - 2) < .1 and abs(s.after - 3) < .1 and abs(s.change - 1) < .1, s
s = pd.read_csv(m / "nearby_slopes.csv").query("outcome == 'other_metro share' and miles == 1 and sample == 'all'").iloc[0]
assert s.ci_low - .3 < 0 < s.ci_high + .3, s                                    # no planted effect of nearby housing
c = tmp / "out/critique"
x = pd.read_csv(c / "extra_movers.csv").query("sample == 'all' and control == 'none'").set_index("origin")
assert abs(x.extra_movers_per_100_homes.sum() - 30) < .5, x
assert (abs(x.share_of_extra_pct - pd.Series({"same_county": 60, "other_county": 10, "other_state": 25, "abroad": 5})) < .5).all(), x
s = pd.read_csv(c / "survey_timing.csv").query("sample == 'all' and when.str.contains('change|trend')", engine="python")
assert (s.estimate.abs() < .05).all(), s                                       # nobody's mix changed, so no share should move
s = pd.read_csv(c / "place_type_totals.csv").set_index("tracts").n
assert s["built-up (1+ homes per acre)"] + s["spread-out (under 1 home per acre)"] == s["all"]
b = pd.read_csv(tmp / "data/work/flows_border.csv", dtype={"tract": str})
assert abs(b.far50.sum() - b.far50_other_metro.sum()) < 1e-3 and b.other_metro_within25.sum() == 0 and b.far50_from_nonmetro.sum() == 0
f5 = tmp / "out/fifty_miles"
s = pd.read_csv(f5 / "slopes.csv").query("outcome == 'far50'").set_index("tracts").estimate
assert abs(s["all"].iloc[0] - 10 * SLOPE) < .4, s
x = pd.read_csv(f5 / "extra_movers_by_distance.csv").query("sample == 'all'").set_index("came_from").extra_movers_per_100_homes
assert abs(x["more than 50 miles"] - 100 * DRIFT) < 1 and abs(x["within 5 miles"] + 100 * DRIFT) < 1, x        # planted drift swaps neighbors for people from afar
s = pd.read_csv(f5 / "timing_gaps.csv").query("sample == 'all' and outcome == 'far50' and gap == 'grew 20%+ minus under 5%'").set_index("when").estimate
assert abs(s.after - s.before - s.change) < 1e-6 and (s.isna().all() or s.change > 0), s
print(f"\nOK: planted 5.0, within-metro {within:.2f}, raw (confounded) {raw_est:.2f}; "
      f"planted change 2.0, got {change:.2f}")
