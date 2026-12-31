"""Relate long-distance / other-metro in-mover shares to housing units added, by tract.

Three views, from weakest to strongest comparison:
  1. raw          - all metro tracts pooled
  2. within metro - metro fixed effects, so fast-growing metros do not drive the result
  3. change       - did the outside share rise more where more housing was built?

python 04_analyze.py                     all metro tracts            -> output/
python 04_analyze.py --sample precise    tracts with precise rents   -> output/precise_rents/
"""
import argparse

import numpy as np
import pandas as pd
import pyfixest as pf

from common import (BASE_ACS, DISTANCES, END_ACS, MAX_RENT_MOE_PCT, MIN_BASE_UNITS, MIN_MOVERS, RAW, RENT_GROUPS,
                    SAMPLES, SOURCES, WORK, recode_tract, sample_paths)

COUNTS = (["other_metro", "outside_metro"] + [f"far{m}" for m in DISTANCES]
          + [f"other_metro_far{m}" for m in DISTANCES])
MAIN = "dec_growth_pct"                 # 2010 to 2020 Census; the other two are ACS
TOP_CODE_2010 = 2001                    # B25064 shows 2001 for "$2,000 or more" in 2006-10
# grouping column -> the value it ranks
GROUPINGS = {"metro_rent": "median_metro_rent", "tract_rent": "median_tract_rent",
             "tract_rent_in_metro": "median_tract_rent", "metro_rent_growth": "metro_rent_growth_pct",
             "tract_rent_growth": "tract_rent_growth_pct", "tract_rent_growth_in_metro": "tract_rent_growth_pct",
             "renter_share": "renter_pct", "renter_share_in_metro": "renter_pct"}
CUTOFFS = (None, 20, 15, 10, 7.5)        # maximum margin of error in tract rent, % of the median
HOUSING = [MAIN, "built2010_pct", "net_growth_pct"]


def shares(flows):
    t = flows.groupby("tract")[["movers"] + COUNTS].sum()
    for c in COUNTS:
        t[c + "_pct"] = 100 * t[c] / t.movers.where(t.movers > 0)
    return t


def tercile(x):
    """Equal-count thirds; tied values stay together (tract rents are top-coded at $2,000+)."""
    return pd.cut(x.rank(pct=True), [0, 1 / 3, 2 / 3, 1], labels=RENT_GROUPS).astype(object)


def add_tract_terciles(d):
    """Tract-level thirds, nationally and within each metro (metros with 3+ such tracts)."""
    for v, name in (("median_tract_rent", "tract_rent"), ("tract_rent_growth_pct", "tract_rent_growth"),
                    ("renter_pct", "renter_share")):
        d[name] = tercile(d[v])
        by = d.groupby("cbsa")[v]
        d[name + "_in_metro"] = by.transform(tercile).where(by.transform("count") >= 3)
    return d


def read_tract_rent(year):
    t = pd.read_csv(RAW / f"acs5_{year}_tract_rent.csv", dtype={"tract": str})
    t["tract"] = recode_tract(t.tract)
    t = t.set_index("tract").apply(pd.to_numeric, errors="coerce")      # "." = too few renters
    return t.where(t > 0)


def metro_median_rent(year, metro_of_tract):
    """Median gross rent on constant (Sept 2018) metro boundaries.

    Published 2006-10 metro medians use 2009 boundaries. Instead, sum renters by rent bracket over
    each metro's tracts and interpolate within the middle bracket, as the Census Bureau does.
    """
    t = pd.read_csv(RAW / f"acs5_{year}_tract_rent_dist.csv", dtype={"tract": str})
    t["tract"] = recode_tract(t.tract)
    t = t.set_index("tract").groupby(metro_of_tract).sum()
    low = np.array([float(c[1:]) for c in t.columns])
    n, cum = t.to_numpy(float), t.to_numpy(float).cumsum(axis=1)
    half = cum[:, -1] / 2
    i, k = (cum >= half[:, None]).argmax(axis=1), np.arange(len(t))
    if (i == len(low) - 1).any():
        raise SystemExit("A metro median falls in the open-ended top rent bracket")
    return pd.Series(low[i] + (half - cum[k, i] + n[k, i]) / n[k, i] * (low[i + 1] - low[i]), index=t.index)


def add_rent_growth_groups(d, metro_of_tract):
    """Same three groupings, by nominal % growth in median gross rent, 2006-10 to 2015-19 ACS.

    One national inflation adjustment would not change any ranking. Tract growth is noisy: see
    the margin of error printed below. Tracts top-coded in 2006-10 have no measurable growth.
    """
    a, b = (metro_median_rent(y, metro_of_tract) for y in (BASE_ACS, END_ACS))
    gap = (b / d.groupby("cbsa").median_metro_rent.first() - 1).abs().max()
    print(f"rebuilt vs published 2015-19 metro medians: largest gap {gap:.2%}")
    if gap > .01:
        raise SystemExit("Rebuilt metro median rents do not match the published ones")
    growth = (100 * (b / a - 1)).reindex(d.cbsa.unique())
    d["metro_rent_growth_pct"], d["metro_rent_growth"] = d.cbsa.map(growth), d.cbsa.map(tercile(growth))

    a, b = (read_tract_rent(y).reindex(d.tract).set_axis(d.index) for y in (BASE_ACS, END_ACS))
    base = a.B25064_001E.where(a.B25064_001E < TOP_CODE_2010)
    d["tract_rent_growth_pct"] = 100 * (b.B25064_001E / base - 1)
    moe = np.hypot(a.B25064_001M, b.B25064_001M)
    known = d.tract_rent_growth_pct.notna() & moe.notna()
    print(f"tract rent growth: {d.tract_rent_growth_pct.isna().sum():,} tracts missing; median margin of error "
          f"+/-{(100 * moe / base)[known].median():.0f} points; change within margin of error in "
          f"{((b.B25064_001E - base).abs() < moe)[known].mean():.0%} of tracts")
    d["tract_rent_growth_moe"] = 100 * moe / base
    # Larger of the two surveys' margins of error, as % of that survey's median. Missing if either is.
    d["rent_moe_pct"] = np.maximum(100 * a.B25064_001M / base, 100 * b.B25064_001M / b.B25064_001E)
    return d


def add_rent_groups(d):
    """Three ways to split by median gross rent.

    metro_rent : metros in thirds, 2015-19 ACS (its metro definitions match ours)
    tract_rent : tracts in thirds nationally, 2006-10 ACS. The earlier survey is deliberate: new
                 buildings raise a tract's own median rent, so later rents would partly sort
                 tracts by how much they built.
    tract_rent_in_metro : tracts in thirds within their own metro, 2006-10 ACS
    """
    rent = pd.read_csv(RAW / "acs5_2019_metro_rent.csv", dtype={"cbsa": str}).set_index("cbsa").median_rent
    rent = rent.reindex(d.cbsa.unique())
    if rent.isna().any():
        raise SystemExit(f"No median rent for {list(rent[rent.isna()].index)}")
    d["median_metro_rent"], d["metro_rent"] = d.cbsa.map(rent), d.cbsa.map(tercile(rent))
    d["median_tract_rent"] = d.tract.map(read_tract_rent(BASE_ACS).B25064_001E)
    print(f"tracts with no 2006-10 median rent (few renters): {d.median_tract_rent.isna().sum():,}")
    return d


def add_renter_share(d):
    """Renters as % of occupied homes, 2006-10 ACS: before most of the building measured here."""
    t = pd.read_csv(RAW / f"acs5_{BASE_ACS}_tract_tenure.csv", dtype={"tract": str})
    t["tract"] = recode_tract(t.tract)
    t = t.set_index("tract").apply(pd.to_numeric, errors="coerce")
    occ = t.B25003_001E.where(t.B25003_001E > 0)
    p = t.B25003_003E / occ
    # Census Bureau formula for the margin of error of a proportion; "+" where the root is undefined.
    v = t.B25003_003M ** 2 - (p * t.B25003_001M) ** 2
    moe = np.sqrt(v.where(v >= 0, t.B25003_003M ** 2 + (p * t.B25003_001M) ** 2)) / occ
    d["renter_pct"], d["renter_pct_moe"] = d.tract.map(100 * p), d.tract.map(100 * moe)
    print(f"renter share: {d.renter_pct.isna().sum():,} tracts missing; median margin of error "
          f"+/-{d.renter_pct_moe.median():.0f} points; rank correlation with 2006-10 rent "
          f"{d.renter_pct.corr(d.median_tract_rent, method='spearman'):.2f}")
    return d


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
    d = d[d.cbsa.notna() & (d.units2010 >= MIN_BASE_UNITS) & (d.movers >= MIN_MOVERS)].copy()
    print(f"analysis sample: {len(d):,} metro tracts of {n0:,} matched tracts")
    d.attrs["years"] = len(yrs)

    d = add_renter_share(add_rent_growth_groups(add_rent_groups(d), geo.set_index("tract").cbsa))
    for h in HOUSING:       # winsorize: a handful of greenfield tracts grow by 1,000%+
        d[h + "_w"] = d[h].clip(*d[h].quantile([.01, .99]))
    return add_tract_terciles(d)


def precise(d, max_moe=MAX_RENT_MOE_PCT):
    """Keep tracts with precise rents in both surveys and redraw the tract thirds among them.

    Metro groups are not redrawn: metro medians rest on thousands of renters and are already precise.
    """
    s = add_tract_terciles(d[d.rent_moe_pct <= max_moe].copy())
    s.attrs = d.attrs
    return s


def sample_profile(d):
    """Who is kept at each margin-of-error cutoff?"""
    r = pd.read_csv(RAW / f"acs5_{BASE_ACS}_tract_rent_dist.csv", dtype={"tract": str})
    d = d.assign(renters=d.tract.map(r.assign(tract=recode_tract(r.tract)).set_index("tract").sum(axis=1)))
    rows = []
    for m in CUTOFFS:
        s = d if m is None else d[d.rent_moe_pct <= m]
        ch = s.tract_rent_growth_pct.where(s.tract_rent_growth_moe.notna()).dropna()
        cut = ch.quantile([1 / 3, 2 / 3])
        rows.append({"max_moe_pct": m or "none", "tracts": len(s), "metros": s.cbsa.nunique(),
                     "median_units2010": s.units2010.median(), "median_renters_2006_10": s.renters.median(),
                     "median_renter_pct": 100 * (s.renters / s.units2010).median(),
                     "median_rent_2006_10": s.median_tract_rent.median(),
                     "median_growth_moe": s.tract_rent_growth_moe.median(),
                     "growth_within_moe_pct": 100 * (ch.abs() < s.tract_rent_growth_moe[ch.index]).mean(),
                     "low_third_below": cut.iloc[0], "high_third_above": cut.iloc[1],
                     "housing_growth_pct": 100 * (s.units2020.sum() / s.units2010.sum() - 1),
                     "other_metro_pct": 100 * s.other_metro.sum() / s.movers.sum()})
    return pd.DataFrame(rows)


def group_slopes(s, groupings):
    """Within-metro slope in each third, and a direct test of high minus low."""
    x, rows = MAIN + "_w", []
    for k in groupings:
        t = s[s[k].notna()].copy()
        # Own slope and own metro effects for each group = the separate regressions, stacked.
        t["fe"] = t.cbsa + t[k]
        for g in RENT_GROUPS:
            t["x_" + g] = t[x] * (t[k] == g)
        for c in ("other_metro", "far50", "far100"):
            f = pf.feols(f"{c}_pct ~ x_low + x_middle + x_high | fe", t, weights="movers", vcov={"CRV1": "cbsa"})
            ci = f.confint()
            base = {"grouping": k, "outcome": c}
            rows += [{**base, "rent_group": g, "pp_per_10pp_housing": 10 * f.coef()["x_" + g],
                      "ci_low": 10 * ci.loc["x_" + g].iloc[0], "ci_high": 10 * ci.loc["x_" + g].iloc[1],
                      "n_tracts": int((t[k] == g).sum())} for g in RENT_GROUPS]
            # Same model with x and x_high: the x_high slope is then high minus low.
            f = pf.feols(f"{c}_pct ~ {x} + x_middle + x_high | fe", t, weights="movers", vcov={"CRV1": "cbsa"})
            ci = f.confint().loc["x_high"]
            rows.append({**base, "rent_group": "high minus low", "pp_per_10pp_housing": 10 * f.coef()["x_high"],
                         "ci_low": 10 * ci.iloc[0], "ci_high": 10 * ci.iloc[1], "p": f.pvalue()["x_high"],
                         "n_tracts": len(t)})
    return pd.DataFrame(rows)


def moe_sensitivity(d):
    """group_slopes() at each margin-of-error cutoff."""
    ks = ("metro_rent_growth", "tract_rent_growth", "tract_rent_growth_in_metro", "tract_rent")
    return pd.concat([group_slopes(d if m is None else precise(d, m), ks).assign(max_moe_pct=m or "none")
                      for m in CUTOFFS])


def renter_vs_rent(d):
    """Does the housing-growth slope vary with renter share, with rent, or both?

    Interacts growth with each tract's national percentile, alone and together, on the same tracts.
    Each estimate is the change in slope from the middle of the low third to the middle of the high third.
    """
    x = MAIN + "_w"
    d = d.dropna(subset=["renter_pct", "median_tract_rent"]).copy()
    for v, src in (("renters", "renter_pct"), ("rent", "median_tract_rent")):
        d[v] = d[src].rank(pct=True) - .5
        d["x_" + v] = d[x] * d[v]
    rows = []
    for model, vs in (("renter share alone", ["renters"]), ("rent alone", ["rent"]), ("together", ["renters", "rent"])):
        for c in ("other_metro", "far50", "far100"):
            f = pf.feols(f"{c}_pct ~ {x} + {' + '.join(vs)} + {' + '.join('x_' + v for v in vs)} | cbsa", d,
                         weights="movers", vcov={"CRV1": "cbsa"})
            ci = f.confint()
            rows += [{"model": model, "slope_varies_with": v, "outcome": c, "low_to_high_change": 20 / 3 * f.coef()["x_" + v],
                      "ci_low": 20 / 3 * ci.loc["x_" + v].iloc[0], "ci_high": 20 / 3 * ci.loc["x_" + v].iloc[1],
                      "p": f.pvalue()["x_" + v], "n_tracts": len(d)} for v in vs]
    return pd.DataFrame(rows)


def regressions(d, housing=(MAIN,)):
    rows = []
    for h in housing:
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
    """Within-metro slope on the main measure under other reasonable choices, main outcomes only."""
    big = d.groupby("cbsa").units2010.transform("sum") >= 400_000
    d = d.assign(log_units=np.log(d.units2010))
    x = MAIN + "_w"
    specs = {"main": (d, x, "", "movers"),
             "unweighted": (d, x, "", None),
             "not winsorized": (d, MAIN, "", "movers"),
             "county fixed effects": (d, x, "county", "movers"),
             "control: log 2010 units": (d, x + " + log_units", "", "movers"),
             "control: outside share in early years": (d, x + " + EARLY", "", "movers"),
             "metros with 400k+ units": (d[big], x, "", "movers"),
             "smaller metros": (d[~big], x, "", "movers"),
             "growing tracts only": (d[d[MAIN] > 0], x, "", "movers"),
             "shrinking tracts only": (d[d[MAIN] < 0], x, "", "movers")}
    rows = []
    for name, (s, rhs, fe, w) in specs.items():
        if s.empty:
            continue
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
    This needs the ACS: the Census gives no date within the decade.
    log_movers is a check that MIGRATE registers new construction at all.
    """
    x = ["built2010_13_pct", "built2014on_pct"]
    d = d.assign(**{v: d[v].clip(upper=d[v].quantile(.99)) for v in x})
    rows = []
    for year, f in flows.groupby("year"):
        t = d[["tract", "cbsa"] + x].merge(shares(f).reset_index(), on="tract")
        t = t[t.movers > 0].dropna(subset=x).assign(log_movers=lambda v: 100 * np.log(v.movers))
        for y in ("other_metro_pct", "far50_pct", "far100_pct", "log_movers"):
            m = pf.feols(f"{y} ~ {' + '.join(x)} | cbsa", t, vcov={"CRV1": "cbsa"},
                         weights=None if y == "log_movers" else "movers")
            ci = m.confint()
            rows += [{"year": year, "outcome": y, "built": v[5:-4], "per_10pp": 10 * m.coef()[v],
                      "ci_low": 10 * ci.loc[v].iloc[0], "ci_high": 10 * ci.loc[v].iloc[1]} for v in x]
    return pd.DataFrame(rows)


def bins(d):
    """Shares by growth in housing units, 2010 to 2020 Census.

    pct     : share of all movers into the bin's tracts
    metro_adj: average gap from the tract's own metro, added back to the overall share, so
               bins are compared as if they had the same mix of metros
    """
    cuts = [-101, -5, 0, 5, 10, 20, 50, np.inf]
    labels = ["Lost 5%+", "Lost 0-5%", "+0-5%", "+5-10%", "+10-20%", "+20-50%", "+50% or more"]
    d = d.assign(bin=pd.cut(d[MAIN], cuts, labels=labels))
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
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", choices=SAMPLES, default="all")
    sample = ap.parse_args().sample
    out, tract_file = sample_paths(sample)
    out.mkdir(parents=True, exist_ok=True)
    d = build()
    if sample == "precise":
        profile, sens = sample_profile(d), moe_sensitivity(d)
        profile.to_csv(out / "cutoff_samples.csv", index=False)
        sens.to_csv(out / "cutoff_slopes.csv", index=False)
        print(profile.round(1).T.to_string())
        print(sens.pivot(index=["grouping", "outcome", "max_moe_pct"], columns="rent_group",
                         values="pp_per_10pp_housing").round(2).to_string())
        d = precise(d)
        print(f"precise sample: {len(d):,} tracts")
    d.to_csv(tract_file, index=False)
    flows = pd.read_csv(WORK / "tract_inflows_by_year.csv", dtype={"tract": str})
    groups = {("all", "all"): d}
    # Rent precision depends on the number of renters, so that sample is not split by renter share.
    used = [k for k in GROUPINGS if sample == "all" or not k.startswith("renter")]
    if sample == "all":
        diff, joint = group_slopes(d, used), renter_vs_rent(d)
        diff.to_csv(out / "group_differences.csv", index=False)
        joint.to_csv(out / "renter_share_vs_rent.csv", index=False)
        print(diff[diff.rent_group == "high minus low"].round(3).to_string(index=False))
        print(joint.round(3).to_string(index=False))
    for k in used:
        groups |= {(k, g): d[d[k] == g] for g in RENT_GROUPS}
    for s in groups.values():
        s.attrs = d.attrs

    def by_group(fn, *args):
        return pd.concat([fn(s, *args).assign(grouping=k, rent_group=g) for (k, g), s in groups.items()])

    summary = pd.DataFrame([{
        "grouping": k, "rent_group": g, "metros": s.cbsa.nunique(), "tracts": len(s),
        "min_value": s[v].min(), "max_value": s[v].max(), "units2010": s.units2010.sum(),
        "growth_pct": 100 * (s.units2020.sum() / s.units2010.sum() - 1),
        **{c + "_pct": 100 * s[c].sum() / s.movers.sum() for c in ("other_metro", "far50", "far100")}}
        for (k, g), s in groups.items()
        for v in [GROUPINGS.get(k, "median_tract_rent")]])
    r = pd.concat([by_group(regressions),       # ACS housing measures: all metros only
                   regressions(d, HOUSING[1:]).assign(grouping="all", rent_group="all")])
    q, tm, rb = by_group(bins), by_group(timing, flows), robustness(d)
    for df, name in ((summary, "rent_groups"), (r, "regressions"), (q, "growth_bins"),
                     (tm, "timing"), (rb, "robustness")):
        df.to_csv(out / f"{name}.csv", index=False)
    pd.DataFrame(SOURCES, columns=["organization", "dataset", "detail", "link"]).to_csv(
        out / "sources.csv", index=False)

    main = ["other_metro", "far50", "far100"]
    print(summary.round(1).to_string(index=False))
    print(r[r.outcome.isin(main) & (r.housing_measure == MAIN)].pivot(
        index=["outcome", "model"], columns=["grouping", "rent_group"],
        values="pp_per_10pp_housing").round(2).T.to_string())
