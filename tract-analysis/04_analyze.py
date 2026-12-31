"""Relate long-distance / other-metro in-mover shares to housing units added, by tract.

Three views, from weakest to strongest comparison:
  1. raw          - all metro tracts pooled
  2. within metro - metro fixed effects, so fast-growing metros do not drive the result
  3. change       - did the outside share rise more where more housing was built?
"""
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
        d[c + "_chg"] = d.tract.map(late[c + "_pct"] - early[c + "_pct"])
    print(f"change = {yrs[-k:]} minus {yrs[:k]}")

    n0 = len(d)
    d = d[d.cbsa.notna() & (d.units_base >= MIN_BASE_UNITS) & (d.movers >= MIN_MOVERS)].copy()
    print(f"analysis sample: {len(d):,} metro tracts of {n0:,} matched tracts")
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


def deciles(d):
    """Mover-weighted shares by decile of housing added, nationally and ranked within metro."""
    out = []
    for h in HOUSING:
        for kind, rank in (("national", d[h].rank(pct=True, method="first")),
                           ("within metro", d.groupby("cbsa")[h].rank(pct=True, method="first"))):
            g = d.assign(decile=(rank * 10).clip(upper=9.999).astype(int) + 1).groupby("decile")
            t = 100 * g[COUNTS].sum().div(g.movers.sum(), axis=0)
            t.insert(0, "median_housing_pct", g[h].median())
            t.insert(0, "tracts", g.size())
            out.append(t.reset_index().assign(housing_measure=h, ranking=kind))
    return pd.concat(out)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    d = build()
    d.to_csv(WORK / "tract_analysis_file.csv", index=False)
    r, q = regressions(d), deciles(d)
    r.to_csv(OUT / "regressions.csv", index=False)
    q.to_csv(OUT / "deciles.csv", index=False)
    pd.DataFrame(SOURCES, columns=["organization", "dataset", "detail", "link"]).to_csv(
        OUT / "sources.csv", index=False)
    print(r.round(3).to_string(index=False))
