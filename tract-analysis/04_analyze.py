"""Relate long-distance / other-metro in-mover shares to housing units added, by tract.

Three views, from weakest to strongest comparison:
  1. raw          - all metro tracts pooled
  2. within metro - metro fixed effects, so fast-growing metros do not drive the result
  3. change       - did the outside share rise more where more housing was built?
"""
import numpy as np
import pandas as pd
import pyfixest as pf

from common import DISTANCES, MIN_BASE_UNITS, MIN_MOVERS, OUT, SOURCES, WORK

COUNTS = (["other_metro", "outside_metro"] + [f"far{m}" for m in DISTANCES]
          + [f"other_metro_far{m}" for m in DISTANCES])
HOUSING = ["built2010_pct", "net_growth_pct"]


def shares(flows):
    t = flows.groupby("tract")[["movers"] + COUNTS].sum()
    for c in COUNTS:
        t[c + "_pct"] = 100 * t[c] / t.movers.where(t.movers > 0)
    return t


def build():
    flows = pd.read_csv(WORK / "tract_inflows_by_year.csv", dtype={"tract": str})
    geo = pd.read_csv(WORK / "tract_geography.csv", dtype=str)
    hous = pd.read_csv(WORK / "tract_housing.csv", dtype={"tract": str})
    d = shares(flows).reset_index().merge(hous, on="tract", how="inner").merge(geo, on="tract", how="left")

    # Early and late thirds of the available years, for the change comparison.
    yrs = sorted(flows.year.unique())
    k = max(1, len(yrs) // 3)
    early, late = (shares(flows[flows.year.isin(y)]) for y in (yrs[:k], yrs[-k:]))
    for c in COUNTS:
        d[c + "_early"], d[c + "_late"] = d.tract.map(early[c + "_pct"]), d.tract.map(late[c + "_pct"])
        d[c + "_chg"] = d.tract.map(late[c + "_pct"] - early[c + "_pct"])
    print(f"change = {yrs[-k:]} minus {yrs[:k]}")

    n0 = len(d)
    d = d[d.cbsa.notna() & (d.units_base >= MIN_BASE_UNITS) & (d.movers >= MIN_MOVERS)
          & (d.units_end > 0)].copy()
    print(f"analysis sample: {len(d):,} metro tracts of {n0:,} matched tracts")
    d.attrs["years"] = len(yrs)
    for h in HOUSING:       # winsorize: a handful of greenfield tracts grow by 1,000%+
        d[h + "_w"] = d[h].clip(*d[h].quantile([.01, .99]))
    return d


def regressions(d):
    rows = []
    for h in HOUSING:
        for c in COUNTS:
            for model, y, fe in (("raw", c + "_pct", ""), ("within metro", c + "_pct", " | cbsa"),
                                 ("change, within metro", c + "_chg", " | cbsa")):
                s = d.dropna(subset=[y, h + "_w"])
                f = pf.feols(f"{y} ~ {h}_w{fe}", s, weights="movers", vcov={"CRV1": "cbsa"})
                ci = f.confint().loc[h + "_w"]
                rows.append({"housing_measure": h, "outcome": c, "model": model,
                             "pp_per_10pp_housing": 10 * f.coef()[h + "_w"],
                             "ci_low": 10 * ci.iloc[0], "ci_high": 10 * ci.iloc[1],
                             "p": f.pvalue()[h + "_w"], "n_tracts": len(s)})
    return pd.DataFrame(rows)


def robustness(d):
    """Within-metro slope on built2010_pct under other reasonable choices, main outcomes only."""
    big = d.groupby("cbsa").units_base.transform("sum") >= 400_000
    precise = d.units_built2010_moe < .5 * d.units_built2010
    d = d.assign(log_units=np.log(d.units_base), any_built=(d.units_built2010 > 0).astype(int))
    specs = {"main": (d, "built2010_pct_w", "", "movers"),
             "unweighted": (d, "built2010_pct_w", "", None),
             "not winsorized": (d, "built2010_pct", "", "movers"),
             "county fixed effects": (d, "built2010_pct_w", "county", "movers"),
             "control: log baseline units": (d, "built2010_pct_w + log_units", "", "movers"),
             "control: outside share in early years": (d, "built2010_pct_w + EARLY", "", "movers"),
             "metros with 400k+ units": (d[big], "built2010_pct_w", "", "movers"),
             "smaller metros": (d[~big], "built2010_pct_w", "", "movers"),
             "tracts with zero or precisely measured new units":
                 (d[precise | (d.units_built2010 == 0)], "built2010_pct_w", "", "movers")}
    rows = []
    for name, (s, rhs, fe, w) in specs.items():
        for c in ("other_metro", "far50", "far100"):
            late = "EARLY" in rhs       # late-years share, holding the early-years share fixed
            y = f"{c}_late" if late else f"{c}_pct"
            t = s.dropna(subset=[y, f"{c}_early"])
            f = pf.feols(f"{y} ~ {rhs.replace('EARLY', c + '_early')} | {fe or 'cbsa'}", t,
                         weights=w, vcov={"CRV1": "cbsa"})
            x = rhs.split(" + ")[0]
            ci = f.confint().loc[x]
            rows.append({"spec": name, "outcome": c, "pp_per_10pp_housing": 10 * f.coef()[x],
                         "ci_low": 10 * ci.iloc[0], "ci_high": 10 * ci.iloc[1], "n_tracts": len(t)})
    return pd.DataFrame(rows)


def timing(d, flows):
    """Did new housing come before the outsiders, or after?

    For each year, regress that year's outcome on units built 2010-13 and 2014 or later
    together. A slope on 2014-or-later housing in 2011-13 cannot be an effect of that housing.
    log_movers is a check that MIGRATE registers new construction at all.
    """
    x = ["built2010_13_pct", "built2014on_pct"]
    d = d.assign(**{v: d[v].clip(upper=d[v].quantile(.99)) for v in x})
    rows = []
    for year, f in flows.groupby("year"):
        t = d[["tract", "cbsa"] + x].merge(shares(f).reset_index(), on="tract")
        t = t[t.movers > 0].assign(log_movers=lambda v: 100 * np.log(v.movers))
        for y in ("other_metro_pct", "far50_pct", "far100_pct", "log_movers"):
            m = pf.feols(f"{y} ~ {' + '.join(x)} | cbsa", t, vcov={"CRV1": "cbsa"},
                         weights=None if y == "log_movers" else "movers")
            ci = m.confint()
            rows += [{"year": year, "outcome": y, "built": v[5:-4], "per_10pp": 10 * m.coef()[v],
                      "ci_low": 10 * ci.loc[v].iloc[0], "ci_high": 10 * ci.loc[v].iloc[1]} for v in x]
    return pd.DataFrame(rows)


def bins(d):
    """Shares by % of units built since 2010.

    pct     : share of all movers into the bin's tracts
    metro_adj: average gap from the tract's own metro, added back to the overall share, so
               bins are compared as if they had the same mix of metros
    """
    cuts = [-1, 0, 2, 5, 10, 20, 35, 100]
    labels = ["0%", "0-2%", "2-5%", "5-10%", "10-20%", "20-35%", "35%+"]
    d = d.assign(bin=pd.cut(d.built2010_pct, cuts, labels=labels))
    rows = []
    for c in COUNTS:
        m = d.groupby("cbsa")[[c, "movers"]].transform("sum")
        gap = d.movers * (d[c + "_pct"] - 100 * m[c] / m.movers)
        g = d.assign(gap=gap).groupby("bin", observed=True)
        t = pd.DataFrame({"tracts": g.size(), "movers_per_year": g.movers.sum() / d.attrs["years"],
                          "pct": 100 * g[c].sum() / g.movers.sum(),
                          "metro_adj": g.gap.sum() / g.movers.sum() + 100 * d[c].sum() / d.movers.sum()})
        rows.append(t.reset_index().assign(outcome=c))
    return pd.concat(rows)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    d = build()
    d.to_csv(WORK / "tract_analysis_file.csv", index=False)
    r, q = regressions(d), bins(d)
    r.to_csv(OUT / "regressions.csv", index=False)
    q.to_csv(OUT / "new_housing_bins.csv", index=False)
    pd.DataFrame(SOURCES, columns=["organization", "dataset", "detail", "link"]).to_csv(
        OUT / "sources.csv", index=False)
    rb = robustness(d)
    rb.to_csv(OUT / "robustness.csv", index=False)
    flows = pd.read_csv(WORK / "tract_inflows_by_year.csv", dtype={"tract": str})
    tm = timing(d, flows)
    tm.to_csv(OUT / "timing.csv", index=False)
    print(tm.pivot(index="year", columns=["outcome", "built"], values="per_10pp").round(2).to_string())
    print(r.round(3).to_string(index=False))
    print(q[q.outcome.isin(["other_metro", "far50", "far100"])].round(1).to_string(index=False))
    print(rb.round(3).to_string(index=False))
