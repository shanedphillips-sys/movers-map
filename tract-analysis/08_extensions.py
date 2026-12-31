"""Four checks on the main result. Run after 04. Writes to output/extensions/.

1. income        Are people arriving from elsewhere richer where more housing is built? (ACS B07010, 2015-19)
2. clean_timing  Before-and-after test in neighborhoods that built little from 2000 to 2013
3. places        The main result by region, metro size and metro growth
4. metros        The same questions between metro areas instead of within them
"""
import warnings
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
import pyfixest as pf

from common import INCOME_BRACKETS, MOVER_ORIGINS, OUT, RAW, WORK, recode_tract

warnings.filterwarnings("ignore", message="Dropped .* singleton")
DEST = OUT / "extensions"
X = "dec_growth_pct_w"
SHARES = ("other_metro", "far50", "far100")
CUTS = [-101, 0, 5, 10, 20, 50, np.inf]
LABELS = ["Shrank or flat", "+0-5%", "+5-10%", "+10-20%", "+20-50%", "+50% or more"]
REGIONS = {"Northeast": "09 23 25 33 34 36 42 44 50", "Midwest": "17 18 19 20 26 27 29 31 38 39 46 55",
           "South": "01 05 10 11 12 13 21 22 24 28 37 40 45 47 48 51 54",
           "West": "02 04 06 08 15 16 30 32 35 41 49 53 56"}
# Little building before 2014: at most this % of 2015-19 homes built in each earlier period.
MAX_BUILT_2000S, MAX_BUILT_2010_13 = 5, 2


def fit(formula, d, term, scale=10, weights="movers", cluster="cbsa"):
    # No answer from a single metro, or from metros with one tract each.
    if cluster and (d[cluster].value_counts() > 1).sum() < 2:
        return {k: np.nan for k in ("estimate", "ci_low", "ci_high", "p", "n")}
    m = pf.feols(formula, d, weights=weights, vcov={"CRV1": cluster} if cluster else "hetero")
    ci = m.confint().loc[term]
    return {"estimate": scale * m.coef()[term], "ci_low": scale * ci.iloc[0], "ci_high": scale * ci.iloc[1],
            "p": m.pvalue()[term], "n": int(m._N)}


def read_raw(name):
    t = pd.read_csv(RAW / name, dtype={"tract": str})
    t["tract"] = recode_tract(t.tract)
    return t.set_index("tract").apply(pd.to_numeric, errors="coerce")


def load():
    d = pd.read_csv(WORK / "tract_analysis_file.csv", dtype={"tract": str, "cbsa": str})
    b = read_raw("acs5_2019_tract_built2000s.csv")
    d["built2000s_pct"] = d.tract.map(100 * b.built2000_09 / b.units.where(b.units > 0))
    d["bin"] = pd.cut(d.dec_growth_pct, CUTS, labels=LABELS).astype(str)
    for v in ("built2010_13_pct", "built2014on_pct", "built2000s_pct"):
        d[v + "_w"] = d[v].clip(upper=d[v].quantile(.99))
    flows = pd.read_csv(WORK / "tract_inflows_by_year.csv", dtype={"tract": str})
    return d, flows


# ---------------------------------------------------------------- 1. income
def median_income(n):
    """Median among people with income, interpolated within its bracket; n = counts by bracket."""
    n = np.asarray(n, float)
    cum, half = n.cumsum(), n.sum() / 2
    i = int((cum >= half).argmax())
    if i == len(n) - 1:
        return np.nan                               # falls in the open-ended $75,000+ bracket
    lo, hi = INCOME_BRACKETS[i], INCOME_BRACKETS[i + 1]
    return lo + (half - cum[i] + n[i]) / n[i] * (hi - lo)


def income(d):
    """People 15+ by where they lived a year earlier: % with income of $75,000+, and median income."""
    t = d.merge(read_raw("acs5_2019_tract_mover_income.csv"), on="tract")
    br = [f"i{lo}" for lo in INCOME_BRACKETS]
    # "far" = a different county or state. Counties are the finest origin this table gives.
    for part in ["total", "none"] + br:
        t[f"moved_in_{part}"] = t[f"other_county_{part}"] + t[f"other_state_{part}"]
    groups = [g for g in MOVER_ORIGINS] + ["moved_in"]
    levels, slopes = [], []
    for g in groups:
        hi, n = t[f"{g}_i75000"], t[f"{g}_total"]
        t["y"] = 100 * hi / n.where(n > 0)
        m = t.groupby("cbsa")[[f"{g}_i75000", f"{g}_total"]].transform("sum")
        t["gap"] = n * (t.y - 100 * m[f"{g}_i75000"] / m[f"{g}_total"])
        cuts = [("all", "All", t)] + [("all", b, s) for b, s in t.groupby("bin")]
        cuts += [(f"{r} renter share", b, s) for (r, b), s in t.groupby(["renter_share", "bin"])]
        for r, b, s in cuts:
            levels.append({"moved_from": g, "tracts": r, "housing_growth": b, "people": s[f"{g}_total"].sum(),
                           "pct_75k": 100 * s[f"{g}_i75000"].sum() / s[f"{g}_total"].sum(),
                           "pct_75k_metro_adj": s.gap.sum() / s[f"{g}_total"].sum() + 100 * hi.sum() / n.sum(),
                           "median_income": median_income(s[[f"{g}_{b_}" for b_ in br]].sum())})
        slopes.append({"moved_from": g, "outcome": "% with $75k+",
                       **fit(f"y ~ {X} | cbsa", t.dropna(subset=["y"]), X, weights=f"{g}_total")})
    # Gap between arrivals and others in the same neighborhood, and how it changes with housing growth.
    for new, other in (("moved_in", "same_county"), ("moved_in", "stayed"), ("other_state", "same_county"), ("other_state", "stayed")):
        a, b = t[f"{new}_total"], t[f"{other}_total"]
        s = t[(a > 0) & (b > 0)].copy()
        s["y"] = 100 * (s[f"{new}_i75000"] / s[f"{new}_total"] - s[f"{other}_i75000"] / s[f"{other}_total"])
        slopes.append({"moved_from": f"{new} minus {other}", "outcome": "gap in % with $75k+",
                       **fit(f"y ~ {X} | cbsa", s, X, weights=f"{new}_total")})
    return pd.DataFrame(levels), pd.DataFrame(slopes)


# ---------------------------------------------------------------- 2. clean timing
def yearly(d, flows, controls):
    rows = []
    for year, f in flows.groupby("year"):
        t = d.drop(columns=["movers", *SHARES]).merge(f[["tract", "movers", *SHARES]], on="tract")
        t = t[t.movers > 0].dropna(subset=["built2014on_pct_w", *controls])
        for c in SHARES:
            t["y"] = 100 * t[c] / t.movers
            rows.append({"year": year, "outcome": c, **fit(
                f"y ~ built2014on_pct_w{''.join(' + ' + v for v in controls)} | cbsa", t, "built2014on_pct_w")})
        t["y"] = 100 * np.log(t.movers)
        rows.append({"year": year, "outcome": "log_movers", **fit(
            f"y ~ built2014on_pct_w{''.join(' + ' + v for v in controls)} | cbsa", t, "built2014on_pct_w", weights=None)})
    return pd.DataFrame(rows)


def clean_timing(d, flows):
    """Slope of each year's outcome on housing built in 2014 or later (per 10 points of the 2015-19 stock)."""
    c1, c2 = ["built2010_13_pct_w"], ["built2010_13_pct_w", "built2000s_pct_w"]
    quiet = d[(d.built2000s_pct < MAX_BUILT_2000S) & (d.built2010_13_pct < MAX_BUILT_2010_13)]
    specs = {"all": (d, c1), "all, control for 2000s": (d, c2), "quiet before 2014": (quiet, c1)}
    by_year = pd.concat([yearly(s, flows, c).assign(sample=k) for k, (s, c) in specs.items()])
    change = []                     # last three years minus first three, same tracts
    for k, (s, c) in specs.items():
        for o in SHARES:
            t = s.dropna(subset=[o + "_chg", "built2014on_pct_w", *c])
            change.append({"sample": k, "outcome": o, "tracts_with_2014on": int((t.built2014on_pct > 0).sum()), **fit(
                f"{o}_chg ~ built2014on_pct_w + {' + '.join(c)} | cbsa", t, "built2014on_pct_w")})
    return by_year, pd.DataFrame(change)


# ---------------------------------------------------------------- 3. places
def add_place_types(d):
    region = {s: r for r, v in REGIONS.items() for s in v.split()}
    # A metro in two regions counts in the one with more of its homes.
    home = d.assign(r=d.tract.str[:2].map(region)).groupby(["cbsa", "r"]).units2010.sum().reset_index()
    d["region"] = d.cbsa.map(home.sort_values("units2010").groupby("cbsa").r.last())
    m = d.groupby("cbsa")[["units2010", "units2020"]].sum()
    d["metro_size"] = d.cbsa.map(pd.cut(m.units2010, [0, 1e5, 4e5, 1e6, np.inf],
                                        labels=["Under 100k homes", "100k-400k homes", "400k-1M homes", "1M+ homes"]).astype(str))
    d["metro_growth_pct"] = d.cbsa.map(100 * (m.units2020 / m.units2010 - 1))
    g = d.groupby("cbsa").metro_growth_pct.first()
    d["metro_growth"] = d.cbsa.map(pd.qcut(g, 3, labels=["Slow-growing", "Middle", "Fast-growing"]).astype(str))
    return d


def places(d):
    rows = []
    for kind, col in (("All", None), ("Region", "region"), ("Metro size", "metro_size"), ("Metro housing growth", "metro_growth")):
        for g, s in ([("All metros", d)] if col is None else d.groupby(col)):
            big = s[s.dec_growth_pct >= 20]
            base = {"kind": kind, "group": g, "metros": s.cbsa.nunique(), "tracts": len(s),
                    "metro_growth_min": s.metro_growth_pct.min(), "metro_growth_max": s.metro_growth_pct.max(),
                    "same_metro_pct": 100 - 100 * s.outside_metro.sum() / s.movers.sum(),
                    "same_metro_pct_in_20pct_growth": 100 - 100 * big.outside_metro.sum() / big.movers.sum()}
            for o in SHARES:
                t = s.dropna(subset=[o + "_chg"])
                early = fit(f"{o}_early ~ built2014on_pct_w + built2010_13_pct_w | cbsa",
                            s.dropna(subset=[o + "_early", "built2014on_pct_w"]), "built2014on_pct_w")
                late = fit(f"{o}_late ~ built2014on_pct_w + built2010_13_pct_w | cbsa",
                           s.dropna(subset=[o + "_late", "built2014on_pct_w"]), "built2014on_pct_w")
                rows.append({**base, "outcome": o, **fit(f"{o}_pct ~ {X} | cbsa", s, X),
                             "change_estimate": fit(f"{o}_chg ~ {X} | cbsa", t, X)["estimate"],
                             "gap_before": early["estimate"], "gap_after": late["estimate"]})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- 4. metros
def metros(d, flows):
    """One row per metro. Here there are no metro fixed effects, so differences in demand are not removed."""
    d = d.assign(new=d.built2014on_pct * d.units_end / 100, mid=d.built2010_13_pct * d.units_end / 100,
                 old=d.built2000s_pct * d.units_end / 100)
    m = d.groupby("cbsa").agg(name=("cbsa_name", "first"), region=("region", "first"), units2010=("units2010", "sum"),
                              units2020=("units2020", "sum"), units_end=("units_end", "sum"), new=("new", "sum"),
                              mid=("mid", "sum"), old=("old", "sum"), movers=("movers", "sum"),
                              outside_metro=("outside_metro", "sum"), **{o: (o, "sum") for o in SHARES})
    m["growth_pct"] = 100 * (m.units2020 / m.units2010 - 1)
    for v in ("new", "mid", "old"):
        m[v + "_pct"] = 100 * m[v] / m.units_end
    m["log_units"] = np.log(m.units2010)
    for o in SHARES:
        m[o + "_pct"] = 100 * m[o] / m.movers
    m["same_metro_pct"] = 100 - 100 * m.outside_metro / m.movers
    m = m.reset_index()

    rows = []
    for o in SHARES:
        for w in ("movers", None):
            rows += [{"outcome": o, "test": "share vs growth", "weights": w or "none",
                      **fit(f"{o}_pct ~ growth_pct + log_units", m, "growth_pct", weights=w, cluster=None)},
                     {"outcome": o, "test": "share vs growth, within region", "weights": w or "none",
                      **fit(f"{o}_pct ~ growth_pct + log_units | region", m, "growth_pct", weights=w, cluster=None)}]
    f = flows.assign(cbsa=flows.tract.map(d.set_index("tract").cbsa)).dropna(subset=["cbsa"])
    yr = f.groupby(["year", "cbsa"])[["movers", *SHARES]].sum().reset_index()
    timing = []
    for controls, lab in ((["mid_pct"], "2010-13"), (["mid_pct", "old_pct"], "2000-13")):
        rhs = " + ".join(["new_pct", *controls, "log_units"])
        for y, s in yr.groupby("year"):
            t = s.merge(m[["cbsa", "new_pct", "mid_pct", "old_pct", "log_units"]], on="cbsa")
            for o in SHARES:
                t["y"] = 100 * t[o] / t.movers
                timing.append({"year": y, "outcome": o, "controls": lab, **fit(f"y ~ {rhs}", t, "new_pct", cluster=None)})
        ys = sorted(yr.year.unique())
        k = max(1, len(ys) // 3)
        e, l = (yr[yr.year.isin(q)].groupby("cbsa")[["movers", *SHARES]].sum() for q in (ys[:k], ys[-k:]))
        t = m.set_index("cbsa")
        for o in SHARES:
            t["y"] = 100 * l[o] / l.movers - 100 * e[o] / e.movers
            for w in ("movers", None):
                rows.append({"outcome": o, "test": f"change in share vs 2014+ housing, controls {lab}", "weights": w or "none",
                             **fit(f"y ~ {rhs}", t.reset_index(), "new_pct", weights=w, cluster=None)})
    # The simple version: thirds of metros by housing growth, share of movers from elsewhere each year.
    m["third"] = pd.qcut(m.growth_pct, 3, labels=["Slow-growing", "Middle", "Fast-growing"]).astype(str)
    big = m[m.units2010 >= 4e5].cbsa
    simple = []
    for sample, q in (("all metros", yr), ("400k+ homes", yr[yr.cbsa.isin(big)])):
        g = q.merge(m[["cbsa", "third"]], on="cbsa").groupby(["third", "year"])[["movers", *SHARES]].sum()
        simple.append((100 * g[list(SHARES)].div(g.movers, axis=0)).reset_index().assign(sample=sample))
    return m, pd.DataFrame(rows), pd.DataFrame(timing), pd.concat(simple)


if __name__ == "__main__":
    DEST.mkdir(parents=True, exist_ok=True)
    d, flows = load()
    d = add_place_types(d)
    pd.set_option("display.width", 220, "display.max_columns", 40, "display.max_rows", 400)
    with ProcessPoolExecutor(4) as pool:
        jobs = [pool.submit(income, d), pool.submit(clean_timing, d, flows), pool.submit(places, d), pool.submit(metros, d, flows)]
        (lev, slo), (by_year, change), pl, (m, mt, my, ms) = [j.result() for j in jobs]
    m.to_csv(WORK / "metros.csv", index=False)          # MIGRATE totals by metro: kept out of git, like all of data/
    for df, name in ((lev, "income_levels"), (slo, "income_slopes"), (by_year, "clean_timing"), (change, "clean_timing_change"),
                     (pl, "places"), (mt, "metro_tests"), (my, "metro_timing"), (ms, "metro_thirds")):
        df.to_csv(DEST / f"{name}.csv", index=False)
    lv = lev[lev.tracts == "all"]
    print(lv.pivot(index="housing_growth", columns="moved_from", values="pct_75k_metro_adj").reindex(["All"] + LABELS).round(1))
    print(lv.pivot(index="housing_growth", columns="moved_from", values="median_income").reindex(["All"] + LABELS).round(0))
    print(slo.round(2).to_string(index=False))
    print(by_year[by_year.outcome.isin(["other_metro", "far50"])].pivot(index=["sample", "outcome"], columns="year", values="estimate").round(2))
    q = by_year[(by_year["sample"] == "quiet before 2014") & (by_year.outcome == "other_metro")]
    print(q.round(2).to_string(index=False))
    print(change.round(2).to_string(index=False))
    print(pl[pl.outcome != "far100"].round(2).to_string(index=False))
    print(mt.round(2).to_string(index=False))
    print(ms.pivot(index=["sample", "third"], columns="year", values="other_metro").round(1))
    print(my[my.outcome != "far100"].pivot(index=["controls", "outcome"], columns="year", values="estimate").round(2))
