"""Four more checks. Run after 08 and 10. Writes to output/more_checks/.

1. leaving   Did more people move OUT where housing was built, and where did they go? (MIGRATE)
2. local     How far did "local" movers come?
3. covid     The same questions with the American Community Survey, before and after 2020
4. nearby    Does housing built nearby change who moves into a neighborhood?
"""
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from common import LOCAL_MILES, OUT, RAW, WORK, recode_tract

E8 = import_module("08_extensions")
fit, X, LABELS, CUTS = E8.fit, E8.X, E8.LABELS, E8.CUTS
DEST = OUT / "more_checks"
BUILT = "built2014on_pct_w"
CONTROL = "built2010_13_pct_w"
RADII = (1, 2)                          # miles between tract centers


def thirds(f):
    """First and last third of the years: 2011-13 and 2017-19."""
    ys = sorted(f.year.unique())
    k = max(1, len(ys) // 3)
    return ys[:k], ys[-k:]


def pooled(f, years, cols):
    f = f[f.year.isin(years)] if years else f
    return f.groupby("tract")[cols].sum()


def metro_adjust(t, num, den):
    """Average gap from the metro average plus the overall share, as in 04 and 08."""
    m = t.groupby("cbsa")[[num, den]].transform("sum")
    return t[num] - t[den] * m[num] / m[den]


def by_bin(t, num, den, group="bin", order=LABELS):
    gap, whole = metro_adjust(t, num, den), 100 * t[num].sum() / t[den].sum()
    g = t.assign(gap=gap).groupby(group)
    return (100 * g.gap.sum() / g[den].sum() + whole).reindex(order), (100 * g[num].sum() / g[den].sum()).reindex(order)


def samples(d):
    quiet = (d.built2000s_pct < E8.MAX_BUILT_2000S) & (d.built2010_13_pct < E8.MAX_BUILT_2010_13)
    return {"all": d, "high renter share": d[d.renter_share == "high"],
            "high renter share, low rent": d[(d.renter_share == "high") & (d.tract_rent == "low")], "quiet before 2014": d[quiet]}


# ---------------------------------------------------------------- 1. leaving
LEAVE = {"left": ("movers", "people"), "left_metro": ("other_metro", "movers"), "left_far50": ("far50", "movers"),
         "stayed_within5": ("within5", "movers"), "to_lower_rent": ("to_lower_rent", "rent_known")}


def leaving(d, out):
    """left = % of the people living in a tract who moved out in a year; the rest are % of those who left."""
    out = out.assign(people=out.movers + out.stayers)
    cols = ["movers", "stayers", "people", "other_metro", "far50", "within5", "to_lower_rent", "rent_known"]
    early, late = thirds(out)
    levels, slopes = [], []
    for s, base in samples(d).items():
        base = base.drop(columns=["movers", "other_metro", "far50"])
        for period, years in (("early", early), ("late", late), ("all years", None)):
            t = base.merge(pooled(out, years, cols), left_on="tract", right_index=True)
            for y, (num, den) in LEAVE.items():
                adj, raw = by_bin(t, num, den)
                levels += [{"sample": s, "period": period, "outcome": y, "housing_growth": b, "metro_adj": adj[b], "pct": raw[b]} for b in LABELS]
        a, b = (pooled(out, y, cols) for y in (early, late))
        for y, (num, den) in LEAVE.items():
            e, l = 100 * a[num] / a[den].where(a[den] > 0), 100 * b[num] / b[den].where(b[den] > 0)
            t = base.assign(before=base.tract.map(e), after=base.tract.map(l), w=base.tract.map(a[den] + b[den])).dropna(subset=["before", "after", BUILT])
            t["change"] = t.after - t.before
            for when in ("before", "after", "change"):
                slopes.append({"sample": s, "outcome": y, "when": when, **fit(f"{when} ~ {BUILT} + {CONTROL} | cbsa", t, BUILT, weights="w")})
    return pd.DataFrame(levels), pd.DataFrame(slopes)


# ---------------------------------------------------------------- 2. local
def local(d, ins):
    cols = ["movers", "same_metro", "other_metro", *[f"within{m}" for m in LOCAL_MILES], *[f"metro_within{m}" for m in LOCAL_MILES]]
    t = d.drop(columns=["movers", "other_metro"]).merge(pooled(ins, None, cols), left_on="tract", right_index=True)
    rows, slopes = [], []
    for m in LOCAL_MILES:
        for den in ("movers", "same_metro"):
            num = f"within{m}" if den == "movers" else f"metro_within{m}"
            adj, raw = by_bin(t, num, den)
            for b in LABELS:
                rows.append({"miles": m, "share_of": den, "housing_growth": b, "metro_adj": adj[b], "pct": raw[b]})
            rows.append({"miles": m, "share_of": den, "housing_growth": "All", "metro_adj": np.nan, "pct": 100 * t[num].sum() / t[den].sum()})
            t["y"] = 100 * t[num] / t[den].where(t[den] > 0)
            slopes.append({"miles": m, "share_of": den, **fit(f"y ~ {X} | cbsa", t.dropna(subset=["y"]), X, weights=den)})
    return pd.DataFrame(rows), pd.DataFrame(slopes)


# ---------------------------------------------------------------- 3. before and after COVID, ACS
RECENT_CUTS, RECENT_LABELS = [-1, 0, 2, 5, 10, 20, 101], ["No new homes", "0-2%", "2-5%", "5-10%", "10-20%", "20% or more"]


def acs(year):
    """Movers by origin and housing built since 2014 (2015-19 survey) or since 2020 (2020-24 survey)."""
    t = pd.read_csv(RAW / f"acs5_{year}_tract_b07201.csv", dtype={"tract": str})
    if year == 2019:
        t["tract"] = recode_tract(t.tract)
        h = pd.read_csv(RAW / "acs5_2019_tract.csv", dtype={"tract": str}).rename(columns={"B25034_001E": "units", "B25034_002E": "recent", "B25034_003E": "earlier"})
        h["tract"] = recode_tract(h.tract)
        geo = pd.read_csv(WORK / "tract_geography.csv", dtype=str)[["tract", "cbsa"]]
    else:
        h = pd.read_csv(RAW / "acs5_2024_tract_b25034.csv", dtype={"tract": str}).rename(columns={"built2020on": "recent", "built2010_19": "earlier"})
        cb = pd.read_excel(RAW / "cbsa_2023.xlsx", header=2, dtype=str).dropna(subset=["FIPS County Code"])
        cb = cb[cb["Metropolitan/Micropolitan Statistical Area"].str.startswith("Metro")]
        cb = pd.Series(cb["CBSA Code"].values, cb["FIPS State Code"].str.zfill(2) + cb["FIPS County Code"].str.zfill(3))
        geo = pd.DataFrame({"tract": t.tract, "cbsa": t.tract.str[:5].map(cb)})
    t = t.merge(h[["tract", "units", "recent", "earlier"]], on="tract").merge(geo, on="tract").dropna(subset=["cbsa"])
    num = ["movers", "same_metro", "other_metro", "micro", "rural", "units", "recent", "earlier"]
    t[num] = t[num].apply(pd.to_numeric, errors="coerce")
    t = t[(t.movers > 0) & (t.units >= 200) & (t[num] >= 0).all(axis=1)].copy()
    t["other_metro_pct"] = 100 * t.other_metro / t.movers
    t["recent_pct"] = 100 * t.recent / t.units
    t["earlier_pct"] = 100 * t.earlier / t.units
    for v in ("recent_pct", "earlier_pct"):
        t[v + "_w"] = t[v].clip(upper=t[v].quantile(.99))
    t["bin"] = pd.cut(t.recent_pct, RECENT_CUTS, labels=RECENT_LABELS).astype(str)
    return t


def covid(d):
    rows, slopes = [], []
    for year, lab in ((2019, "2015-19"), (2024, "2020-24")):
        t = acs(year)
        adj, raw = by_bin(t, "other_metro", "movers", order=RECENT_LABELS)
        same = (100 * t.groupby("bin").same_metro.sum() / t.groupby("bin").movers.sum()).reindex(RECENT_LABELS)
        for b in RECENT_LABELS:
            rows.append({"survey": lab, "recent_housing": b, "tracts": int((t.bin == b).sum()), "other_metro_adj": adj[b], "other_metro_pct": raw[b], "same_metro_pct": same[b]})
        rows.append({"survey": lab, "recent_housing": "All", "tracts": len(t), "other_metro_pct": 100 * t.other_metro.sum() / t.movers.sum(),
                     "same_metro_pct": 100 * t.same_metro.sum() / t.movers.sum()})
        slopes.append({"survey": lab, "test": "share vs recent housing", **fit("other_metro_pct ~ recent_pct_w | cbsa", t, "recent_pct_w")})
        slopes.append({"survey": lab, "test": "share vs recent housing, controls earlier building",
                       **fit("other_metro_pct ~ recent_pct_w + earlier_pct_w | cbsa", t, "recent_pct_w")})
        # From another STATE instead: not affected by the change in metro boundaries between the two surveys.
        s = pd.read_csv(RAW / f"acs5_{year}_tract_b07003.csv", dtype={"tract": str})
        s["tract"] = recode_tract(s.tract) if year == 2019 else s.tract
        s = s.set_index("tract").other_state
        t["state"] = pd.to_numeric(t.tract.map(s))
        t["state_pct"] = 100 * t.state / t.movers
        slopes.append({"survey": lab, "test": "share from another state vs recent housing", **fit("state_pct ~ recent_pct_w | cbsa", t, "recent_pct_w")})
        slopes.append({"survey": lab, "test": "share from another state vs recent housing, controls earlier building",
                       **fit("state_pct ~ recent_pct_w + earlier_pct_w | cbsa", t, "recent_pct_w")})
        adj, raw = by_bin(t, "state", "movers", order=RECENT_LABELS)
        for r in rows[-len(RECENT_LABELS) - 1:]:
            r["other_state_adj"] = adj.get(r["recent_housing"], np.nan)
    # Does the survey agree with MIGRATE? Same tracts, same housing measure, nearest years.
    a = acs(2019)[["tract", "movers", "other_metro", "other_metro_pct"]]
    t = d.merge(a, on="tract", suffixes=("", "_acs"))
    slopes.append({"survey": "2015-19", "test": "MIGRATE's housing measure, ACS shares", **fit(f"other_metro_pct_acs ~ {X} | cbsa", t, X, weights="movers_acs")})
    slopes.append({"survey": "2011-19", "test": "MIGRATE's housing measure, MIGRATE shares", **fit(f"other_metro_pct ~ {X} | cbsa", t, X)})
    adj, raw = by_bin(t.assign(o=t.other_metro_acs, m=t.movers_acs), "o", "m")
    adj2, raw2 = by_bin(t, "other_metro", "movers")
    check = pd.DataFrame({"housing_growth": LABELS, "acs_adj": adj.values, "acs_pct": raw.values, "migrate_adj": adj2.values, "migrate_pct": raw2.values})
    big = t[t.movers_acs >= 300]
    check["tract_rank_correlation"] = big.other_metro_late.corr(100 * big.other_metro_acs / big.movers_acs, method="spearman")
    return pd.DataFrame(rows), pd.DataFrame(slopes), check


def survey_totals(d):
    """The main results recomputed from the 2015-19 ACS instead of MIGRATE: simple totals, plus shares and slopes within metros."""
    a = acs(2019)[["tract", "movers", "same_metro", "other_metro"]]
    t = d.drop(columns=["movers", "same_metro", "other_metro"], errors="ignore").merge(a, on="tract")
    big = t.dec_growth_pct > 20
    groups = {("all", "All"): t, ("all", "+20% or more"): t[big]}
    for name, u in [("all", t)] + [(f"{g} {n}", t[t[c] == g]) for c, n in (("tract_rent", "rent"), ("renter_share", "renter share")) for g in ("low", "middle", "high")]:
        groups.update({(name, b): u[u.bin == b] for b in LABELS})
    # Regions as in 08_extensions.py: a metro in two regions counts in the one with more of its homes.
    region = {st: r for r, v in E8.REGIONS.items() for st in v.split()}
    home = d.assign(r=d.tract.str[:2].map(region)).groupby(["cbsa", "r"]).units2010.sum().reset_index()
    t["region"] = t.cbsa.map(home.sort_values("units2010").groupby("cbsa").r.last())
    homes_2010 = t.cbsa.map(d.groupby("cbsa").units2010.sum())
    groups.update({(r, "+20% or more"): t[big & (t.region == r)] for r in E8.REGIONS})
    groups[("metros under 100,000 homes", "+20% or more")] = t[big & (homes_2010 < 100_000)]
    rows = []
    for (name, b), u in groups.items():
        homes = u.units_end.sum()              # homes in the same survey as the movers
        rows.append({"tracts": name, "housing_growth": b, "n": len(u), "same_metro_pct": 100 * u.same_metro.sum() / u.movers.sum(),
                     "other_metro_pct": 100 * u.other_metro.sum() / u.movers.sum(),
                     "same_metro_per_100_homes": 100 * u.same_metro.sum() / homes, "other_metro_per_100_homes": 100 * u.other_metro.sum() / homes,
                     "pct_of_homes_2010": 100 * u.units2010.sum() / t.units2010.sum(),
                     "pct_of_other_metro_movers": 100 * u.other_metro.sum() / t.other_metro.sum()})
    rows = pd.DataFrame(rows)
    adj = {}
    slopes = []
    t["share"] = 100 * t.other_metro / t.movers
    for name, col, value in (("all", None, None), ("low rent", "tract_rent", "low"), ("middle rent", "tract_rent", "middle"), ("high rent", "tract_rent", "high"),
                             ("low renter share", "renter_share", "low"), ("middle renter share", "renter_share", "middle"), ("high renter share", "renter_share", "high")):
        if col:
            adj.update({(name, b): v for b, v in by_bin(t.assign(g=t[col].astype(str) + t.bin), "other_metro", "movers", "g", [value + b for b in LABELS])[0].rename(lambda k: k[len(value):]).items()})
        else:
            adj.update({(name, b): v for b, v in by_bin(t, "other_metro", "movers")[0].items()})
        slopes.append({"tracts": name, **fit(f"share ~ {X} | cbsa", t[t[col] == value] if col else t, X)})
    rows["other_metro_metro_adj"] = [adj.get(k) for k in zip(rows.tracts, rows.housing_growth)]
    return rows, pd.DataFrame(slopes)


def acs_timing(d):
    """Before-and-after test without MIGRATE: outsider share in 2006-10 and 2015-19 against housing built in the 2010s."""
    rows, levels = [], []
    t = d.copy()
    for year, when in ((2010, "before"), (2019, "after")):
        a = E8.read_raw(f"acs5_{year}_tract_b07003.csv")
        n = a.same_county + a.other_county + a.other_state
        t[f"n_{when}"] = t.tract.map(n)
        for o, v in (("state", a.other_state), ("county_or_state", a.other_county + a.other_state)):
            t[f"{o}_{when}_n"] = t.tract.map(v)
            t[f"{o}_{when}"] = t.tract.map(100 * v / n.where(n > 0))
    t = t.dropna(subset=["state_before", "state_after", "built2000s_pct_w", "built2010_pct"])
    t["built2010s"] = t.built2010_pct.clip(upper=t.built2010_pct.quantile(.99))
    t["w"] = t.n_before + t.n_after
    quiet = t[t.built2000s_pct < E8.MAX_BUILT_2000S]
    for s, u, controls in (("all", t, ""), ("all, control for 2000s", t, " + built2000s_pct_w"), ("little built 2000-09", quiet, ""),
                           ("high renter share", t[t.renter_share == "high"], "")):
        for o in ("state", "county_or_state"):
            u = u.assign(change=u[f"{o}_after"] - u[f"{o}_before"])
            for when, y in (("before", f"{o}_before"), ("after", f"{o}_after"), ("change", "change")):
                rows.append({"sample": s, "from_another": o, "when": when, **fit(f"{y} ~ built2010s{controls} | cbsa", u, "built2010s", weights="w")})
    for o in ("state", "county_or_state"):
        for when in ("before", "after"):
            adj, raw = by_bin(t, f"{o}_{when}_n", f"n_{when}")
            levels += [{"from_another": o, "when": when, "housing_growth": b, "metro_adj": adj[b], "pct": raw[b]} for b in LABELS]
    return pd.DataFrame(rows), pd.DataFrame(levels)


def migrate_timing(d, ins):
    """MIGRATE's before-and-after test with every definition of an outsider, to compare with acs_timing."""
    early, late = thirds(ins)
    rows = []
    cols = ["movers", "other_metro", "other_state", "other_county", "far50"]
    e, l = (pooled(ins, y, cols) for y in (early, late))
    for s, base in samples(d).items():
        for o in cols[1:]:
            t = base.assign(before=base.tract.map(100 * e[o] / e.movers), after=base.tract.map(100 * l[o] / l.movers),
                            w=base.tract.map(e.movers + l.movers)).dropna(subset=["before", "after", BUILT])
            t["change"] = t.after - t.before
            for when in ("before", "after", "change"):
                rows.append({"sample": s, "from_another": o, "when": when, **fit(f"{when} ~ {BUILT} + {CONTROL} | cbsa", t, BUILT, weights="w")})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- 4. nearby
def neighbors(d):
    """Housing growth and 2014+ housing in OTHER tracts whose center is within each radius."""
    bg = pd.read_csv(RAW / "cenpop2010_bg.txt", dtype=str, encoding="utf-8-sig").rename(columns=lambda c: c.strip().upper())
    bg["tract"] = recode_tract(bg.STATEFP + bg.COUNTYFP + bg.TRACTCE)
    p = bg.POPULATION.astype(float) + 1e-6
    c = pd.DataFrame({"tract": bg.tract, "p": p, "la": bg.LATITUDE.astype(float) * p, "lo": bg.LONGITUDE.astype(float) * p}).groupby("tract").sum()
    d = d.merge(pd.DataFrame({"la": np.radians(c.la / c.p), "lo": np.radians(c.lo / c.p)}), left_on="tract", right_index=True).reset_index(drop=True)
    xyz = 3958.7613 * np.c_[np.cos(d.la) * np.cos(d.lo), np.cos(d.la) * np.sin(d.lo), np.sin(d.la)]
    tree = cKDTree(xyz)
    new, mid, end = (np.nan_to_num(v) for v in (d.built2014on_pct * d.units_end / 100, d.built2010_13_pct * d.units_end / 100, d.units_end))
    u10, u20 = d.units2010.to_numpy(float), d.units2020.to_numpy(float)
    for r in RADII:
        near = tree.query_pairs(r, output_type="ndarray")
        i, j = np.r_[near[:, 0], near[:, 1]], np.r_[near[:, 1], near[:, 0]]
        s = {k: np.bincount(i, v[j], len(d)) for k, v in (("a", u10), ("b", u20), ("n", new), ("m", mid), ("e", end))}
        with np.errstate(all="ignore"):
            for k, v in ((f"near{r}_growth", s["b"] / s["a"] - 1), (f"near{r}_2014on", s["n"] / s["e"]), (f"near{r}_2010_13", s["m"] / s["e"])):
                d[k] = pd.Series(100 * v).replace([np.inf, -np.inf], np.nan)
                d[k] = d[k].clip(*d[k].quantile([.01, .99]))
    return d


def nearby(d, out):
    d = neighbors(d)
    out = out.assign(people=out.movers + out.stayers)
    a, b = (pooled(out, y, ["movers", "people"]) for y in thirds(out))
    d["left_chg"] = d.tract.map(100 * b.movers / b.people - 100 * a.movers / a.people)
    for year, when in ((2010, "before"), (2019, "after")):       # the survey, as a check on MIGRATE
        s = E8.read_raw(f"acs5_{year}_tract_b07003.csv")
        n = s.same_county + s.other_county + s.other_state
        d[f"acs_{when}"] = d.tract.map(100 * s.other_state / n.where(n > 0))
        d[f"acs_n_{when}"] = d.tract.map(n)
    d["acs_change"], d["acs_n"] = d.acs_after - d.acs_before, d.acs_n_before + d.acs_n_after
    d["built2010s"] = d.built2010_pct.clip(upper=d.built2010_pct.quantile(.99))
    rows, levels = [], []
    for r in RADII:
        d[f"near{r}_2010s"] = d[f"near{r}_2014on"] + d[f"near{r}_2010_13"]
        g, new, mid = f"near{r}_growth", f"near{r}_2014on", f"near{r}_2010_13"
        for s, t in (("all", d), ("little built here (own growth under 5%)", d[d.dec_growth_pct < 5]),
                     ("little built here, high renter share", d[(d.dec_growth_pct < 5) & (d.renter_share == "high")])):
            t = t.dropna(subset=[g, new, mid, BUILT])
            base = {"miles": r, "sample": s}
            for o in ("other_metro", "far50"):
                rows.append({**base, "outcome": o + " share", "housing": "nearby growth", **fit(f"{o}_pct ~ {g} + {X} | cbsa", t, g)})
                for w, y in (("before", "_early"), ("after", "_late"), ("change", "_chg")):
                    u = t.dropna(subset=[o + y])
                    rows.append({**base, "outcome": f"{o} share, {w}", "housing": "nearby 2014+",
                                 **fit(f"{o}{y} ~ {new} + {mid} + {BUILT} + {CONTROL} | cbsa", u, new)})
            u = t.dropna(subset=["left_chg"])
            rows.append({**base, "outcome": "left_chg", "housing": "nearby 2014+", **fit(f"left_chg ~ {new} + {mid} + {BUILT} + {CONTROL} | cbsa", u, new)})
            for when in ("before", "after", "change"):
                u = t.dropna(subset=[f"acs_{when}", "acs_change"])
                rows.append({**base, "outcome": f"ACS other_state share, {when}", "housing": "nearby 2010+",
                             **fit(f"acs_{when} ~ near{r}_2010s + built2010s | cbsa", u, f"near{r}_2010s", weights="acs_n")})
            t = t.assign(near_bin=pd.cut(t[g], CUTS, labels=LABELS).astype(str))
            adj, raw = by_bin(t, "other_metro", "movers", "near_bin")
            n = t.near_bin.value_counts()
            levels += [{**base, "nearby_growth": k, "tracts": n.get(k, 0), "other_metro_adj": adj[k], "other_metro_pct": raw[k]} for k in LABELS]
    return pd.DataFrame(rows), pd.DataFrame(levels)


if __name__ == "__main__":
    DEST.mkdir(parents=True, exist_ok=True)
    d, _ = E8.load()
    ins, out = (pd.read_csv(WORK / f"flows_{k}.csv", dtype={"tract": str}) for k in ("in", "out"))
    ins, out = (f[f.tract.isin(d.tract)] for f in (ins, out))
    with ProcessPoolExecutor(4) as pool:
        jobs = [pool.submit(leaving, d, out), pool.submit(local, d, ins), pool.submit(covid, d), pool.submit(nearby, d, out), pool.submit(acs_timing, d), pool.submit(migrate_timing, d, ins), pool.submit(survey_totals, d)]
        (ll, ls), (dl, ds), (cl, cs, cc), (nr, nl), (tr, tl), mg, (st, sl) = [j.result() for j in jobs]
    for df, name in ((ll, "leaving_levels"), (ls, "leaving_slopes"), (dl, "local_distance"), (ds, "local_distance_slopes"), (cl, "acs_levels"),
                     (cs, "acs_slopes"), (cc, "acs_vs_migrate"), (nr, "nearby_slopes"), (nl, "nearby_levels"),
                     (tr, "acs_timing_slopes"), (tl, "acs_timing_levels"), (mg, "migrate_timing_slopes"), (st, "survey_totals"), (sl, "survey_slopes")):
        df.to_csv(DEST / f"{name}.csv", index=False)
    pd.set_option("display.width", 220, "display.max_columns", 40, "display.max_rows", 400)
    print(ll[ll.outcome.isin(["left", "left_metro", "to_lower_rent", "stayed_within5"])].pivot(index=["sample", "outcome", "period"], columns="housing_growth", values="metro_adj")[LABELS].round(1))
    for df in (ls, ds, cs, tr, mg, nr):
        print(df.round(2).to_string(index=False))
    print(dl.pivot(index=["share_of", "miles"], columns="housing_growth", values="pct")[["All"] + LABELS].round(1))
    print(cl.round(1).to_string(index=False))
    print(tl.pivot(index=["from_another", "when"], columns="housing_growth", values="metro_adj")[LABELS].round(1))
    print(cc.round(2).to_string(index=False))
    print(nl.round(1).to_string(index=False))
    print(st.round(1).to_string(index=False))
    print(sl.round(2).to_string(index=False))
