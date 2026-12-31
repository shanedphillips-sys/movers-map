"""Reanalysis answering a critique of the blog post. Run after 11. Writes to output/critique/.

1. survey_timing   Before-and-after test with THREE survey periods, so there is a check for earlier trends: 2006-10 and 2009-13
                   (both before homes built in 2014 or later) and 2015-19 (after)
2. growth_groups   The same before-and-after comparison by housing growth, in tracts that built little in 2000-09
3. extra_movers    Where the ADDITIONAL movers came from: change in movers per home added, by origin
4. place_types     Built-up against spread-out neighborhoods; apartments against houses
5. exclusions      Without students, group quarters and military areas; other weights; without extreme growth
6. abroad          Counting people who arrived from other countries as outsiders
7. metros          Metro areas compared with each other, using the survey
8. controls        How much of the gap is the kind of neighborhood that builds
9. mirror_timing   MIGRATE and the survey run through exactly the same test
10. stress         Do the before-and-after and additional-mover results survive other samples, cutoffs and trims?
"""
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module

import numpy as np
import pandas as pd

from common import OUT, RAW, WORK, recode_tract

M = import_module("11_more_checks")
E8, fit, by_bin, X, LABELS = M.E8, M.fit, M.by_bin, M.X, M.LABELS
DEST = OUT / "critique"
PERIODS = {2010: "2006-10", 2013: "2009-13", 2019: "2015-19"}
ORIGINS = ("same_county", "other_county", "other_state", "abroad")
MAX_BUILT_2000S, MAX_BUILT_2010_13 = 5, 2       # "little built" thresholds, in % of 2015-19 homes
SPLIT = 1.0                                     # homes per acre in 2010; above this a tract counts as built-up
APARTMENTS = ["five_nine", "ten_19", "twenty_49", "fifty_plus"]
HOUSES = ["detached", "attached", "mobile"]
RNG_SEED, DRAWS = 1, 400


def load():
    d, _ = E8.load()
    d["g"] = d.dec_growth_pct_w
    for y in PERIODS:
        a = E8.read_raw(f"acs5_{y}_tract_moved.csv").reindex(d.tract)
        for o in ORIGINS:
            d[f"{o}_{y}"] = a[o].values
        d[f"us_{y}"] = d[[f"{o}_{y}" for o in ORIGINS[:3]]].sum(axis=1, min_count=3)
        d[f"state_{y}"] = 100 * d[f"other_state_{y}"] / d[f"us_{y}"].where(d[f"us_{y}"] > 0)
        d[f"county_{y}"] = 100 * (d[f"other_state_{y}"] + d[f"other_county_{y}"]) / d[f"us_{y}"].where(d[f"us_{y}"] > 0)
    gz = pd.read_csv(RAW / "gazetteer_2010_tracts.txt", sep="\t", dtype={"GEOID": str}).rename(columns=str.strip)
    gz["tract"] = recode_tract(gz.GEOID)
    d["acres"] = d.tract.map(gz.drop_duplicates("tract").set_index("tract").ALAND_SQMI) * 640
    d["density"] = d.units2010 / d.acres.where(d.acres > 0)
    s0, s1 = (E8.read_raw(f"acs5_{y}_tract_structure.csv").reindex(d.tract) for y in (2010, 2019))
    d["apts_added_pct"] = (100 * (s1[APARTMENTS].sum(axis=1) - s0[APARTMENTS].sum(axis=1)) / s0.units.where(s0.units > 0)).values
    d["houses_added_pct"] = (100 * (s1[HOUSES].sum(axis=1) - s0[HOUSES].sum(axis=1)) / s0.units.where(s0.units > 0)).values
    d["apt_share_2010"] = (100 * s0[APARTMENTS].sum(axis=1) / s0.units.where(s0.units > 0)).values
    for v in ("apts_added_pct", "houses_added_pct"):
        d[v + "_w"] = d[v].clip(d[v].quantile(.01), d[v].quantile(.99))
    for y in (2010, 2019):
        s, q = (E8.read_raw(f"acs5_{y}_tract_{n}.csv").reindex(d.tract) for n in ("school", "gq"))
        people = s.people3plus.where(s.people3plus > 0)
        d[f"college_{y}"] = (100 * (s.undergrad + s.grad) / people).values
        d[f"gq_{y}"] = (100 * q.gq / people).values
    m = E8.read_raw("acs5_2019_tract_military.csv").reindex(d.tract)
    d["military"] = (100 * m.armed_forces / m.people16plus.where(m.people16plus > 0)).values
    return d


def samples(d):
    quiet = d[(d.built2000s_pct < MAX_BUILT_2000S)]
    return {"all": d, "little built 2000-13": quiet[quiet.built2010_13_pct < MAX_BUILT_2010_13], "high renter share": d[d.renter_share == "high"],
            "high rent": d[d.tract_rent == "high"], "low rent": d[d.tract_rent == "low"],
            "built-up": d[d.density >= SPLIT], "spread-out": d[d.density < SPLIT],
            "mostly apartments added": d[(d.apts_added_pct > d.houses_added_pct) & (d.apts_added_pct > 0)]}


def survey_timing(d):
    """Share from elsewhere in each period against homes built in 2014 or later, holding earlier building constant."""
    rows = []
    for s, u in samples(d).items():
        for o in ("state", "county"):
            u = u.dropna(subset=[f"{o}_{y}" for y in PERIODS] + ["built2014on_pct_w", "built2010_13_pct_w", "built2000s_pct_w"]).copy()
            u["w"] = sum(u[f"us_{y}"] for y in PERIODS)
            u["trend_before"], u["change_after"] = u[f"{o}_2013"] - u[f"{o}_2010"], u[f"{o}_2019"] - u[f"{o}_2013"]
            u["change_total"] = u[f"{o}_2019"] - u[f"{o}_2010"]
            for when, y in [(PERIODS[y], f"{o}_{y}") for y in PERIODS] + [(c, c) for c in ("trend_before", "change_after", "change_total")]:
                rows.append({"sample": s, "from_another": o, "when": when,
                             **fit(f"{y} ~ built2014on_pct_w + built2010_13_pct_w + built2000s_pct_w | cbsa", u, "built2014on_pct_w", weights="w")})
    return pd.DataFrame(rows)


def growth_groups(d):
    """Levels by housing growth before and after, and the change relative to tracts that grew 0-5%."""
    levels, change = [], []
    for s, u in (("all", d), ("little built 2000-09", d[d.built2000s_pct < MAX_BUILT_2000S])):
        for o, cols in (("state", ["other_state"]), ("county", ["other_state", "other_county"])):
            u = u.dropna(subset=[f"{o}_2010", f"{o}_2019"]).copy()
            u["w"] = u.us_2010 + u.us_2019
            u["bigger"] = pd.cut(u.dec_growth_pct, [-101, 5, 20, np.inf], labels=["under5", "g5_20", "g20"]).astype(str)
            for y in (2010, 2019):
                u["num"] = u[[f"{c}_{y}" for c in cols]].sum(axis=1)
                adj, raw = by_bin(u, "num", f"us_{y}")
                adj3, raw3 = by_bin(u, "num", f"us_{y}", "bigger", ["under5", "g5_20", "g20"])
                for b in LABELS:
                    levels.append({"sample": s, "from_another": o, "period": PERIODS[y], "housing_growth": b, "tracts": int((u.bin == b).sum()), "metro_adj": adj[b], "pct": raw[b]})
                for b, lab in (("under5", "Under 5%"), ("g5_20", "+5-20%"), ("g20", "+20% or more")):
                    levels.append({"sample": s, "from_another": o, "period": PERIODS[y], "housing_growth": lab, "tracts": int((u.bigger == b).sum()), "metro_adj": adj3[b], "pct": raw3[b]})
            u["big"], u["mid"] = (u.bigger == "g20").astype(float), (u.bigger == "g5_20").astype(float)
            u["change"] = u[f"{o}_2019"] - u[f"{o}_2010"]
            for when, y in (("2006-10", f"{o}_2010"), ("2015-19", f"{o}_2019"), ("change", "change")):
                change.append({"sample": s, "from_another": o, "when": when, "group": "grew 20%+ minus grew under 5%", **fit(f"{y} ~ big + mid | cbsa", u, "big", 1, weights="w")})
    return pd.DataFrame(levels), pd.DataFrame(change)


def extra_movers(d):
    """Change in yearly movers between 2006-10 and 2015-19 per 100 homes added, by origin, within metros.

    The split by origin is the point: it says who the additional people are, not just how a share moved. Confidence
    intervals resample whole metros.
    """
    rng = np.random.default_rng(RNG_SEED)
    rows = []
    d = d[d.dec_growth_pct.between(-20, 200)].copy()
    d["added"] = 100 * (d.units2020 - d.units2010) / d.units2010
    for s, u in samples(d).items():
        u = u.dropna(subset=["us_2010", "us_2019", "built2000s_pct_w", "abroad_2010", "abroad_2019"])
        if s == "little built 2000-13":        # housing growth over the whole decade is the measure here
            s, u = "little built 2000-09", d[d.built2000s_pct < MAX_BUILT_2000S].dropna(subset=["us_2010", "us_2019", "abroad_2010", "abroad_2019"])
        w = u.units2010
        Y = pd.DataFrame({o: 100 * (u[f"{o}_2019"] - u[f"{o}_2010"]) / u.units2010 for o in ORIGINS})
        def within(v):
            return v - (v * w).groupby(u.cbsa).transform("sum") / w.groupby(u.cbsa).transform("sum")
        for ctl in ("none", "homes built 2000-09"):
            x = within(u.added)
            if ctl != "none":
                z = within(u.built2000s_pct_w)
                x = x - z * (w * x * z).sum() / max((w * z * z).sum(), 1e-9)
            xx = (w * x * x).groupby(u.cbsa).sum()
            xy = pd.DataFrame({o: (w * x * within(Y[o])).groupby(u.cbsa).sum() for o in ORIGINS})
            draws = rng.multinomial(len(xx), np.full(len(xx), 1 / len(xx)), DRAWS)
            est, boot = xy.sum() / xx.sum(), (draws @ xy.values) / (draws @ xx.values)[:, None]
            base = u[[f"{o}_2019" for o in ORIGINS]].sum()
            for i, o in enumerate(ORIGINS):
                share = 100 * boot[:, i] / boot.sum(axis=1)
                rows.append({"sample": s, "control": ctl, "origin": o, "tracts": len(u), "extra_movers_per_100_homes": 100 * est[o],
                             "ci_low": 100 * np.quantile(boot[:, i], .025), "ci_high": 100 * np.quantile(boot[:, i], .975),
                             "share_of_extra_pct": 100 * est[o] / est.sum(), "share_ci_low": np.quantile(share, .025), "share_ci_high": np.quantile(share, .975),
                             "share_of_all_movers_2015_19_pct": 100 * base[f"{o}_2019"] / base.sum()})
    return pd.DataFrame(rows)


def with_metro_origins(d):
    """2015-19 survey movers by whether they came from another metro, plus people from abroad."""
    a = M.acs(2019).set_index("tract")
    b = E8.read_raw("acs5_2019_tract_abroad.csv")
    t = d.assign(m=d.tract.map(a.movers), om=d.tract.map(a.other_metro), sm=d.tract.map(a.same_metro), ab=d.tract.map(b.abroad))
    t = t[t.m > 0].copy()
    t["survey_other_metro"] = 100 * t.om / t.m
    t["with_abroad"] = t.m + t.ab
    t["survey_other_metro_or_abroad"] = 100 * (t.om + t.ab) / t.with_abroad
    return t


def place_types(d):
    t = with_metro_origins(d)
    rows, who = [], []
    kinds = {"all": t, "built-up (1+ homes per acre)": t[t.density >= SPLIT], "very built-up (5+ homes per acre)": t[t.density >= 5],
             "spread-out (under 1 home per acre)": t[t.density < SPLIT], "built-up, high renter share": t[(t.density >= SPLIT) & (t.renter_share == "high")]}
    for k, u in kinds.items():
        for src, y, w in (("MIGRATE", "other_metro_pct", "movers"), ("survey", "survey_other_metro", "m")):
            rows.append({"tracts": k, "source": src, "housing": "all, per 10% growth", **fit(f"{y} ~ {X} | cbsa", u, X, weights=w)})
        big = u[u.dec_growth_pct > 20]
        small = u[u.dec_growth_pct <= 5]
        who.append({"tracts": k, "n": len(u), "grew_20_plus": len(big), "pct_of_20_plus": 100 * len(big) / (t.dec_growth_pct > 20).sum(),
                    "homes_added_2010_20": (u.units2020 - u.units2010).clip(lower=0).sum(),
                    "same_metro_pct_survey_20_plus": 100 * big.sm.sum() / big.m.sum(), "other_metro_pct_survey_20_plus": 100 * big.om.sum() / big.m.sum(),
                    "same_metro_pct_survey_under_5": 100 * small.sm.sum() / small.m.sum(), "other_metro_pct_survey_under_5": 100 * small.om.sum() / small.m.sum()})
    for k in ("all", "built-up (1+ homes per acre)"):
        u = kinds[k].dropna(subset=["apts_added_pct_w", "houses_added_pct_w"])
        for v in ("apts_added_pct_w", "houses_added_pct_w"):
            for src, y, w in (("MIGRATE", "other_metro_pct", "movers"), ("survey", "survey_other_metro", "m")):
                rows.append({"tracts": k, "source": src, "housing": {"a": "apartments", "h": "houses"}[v[0]] + ", per 10% growth",
                             **fit(f"{y} ~ apts_added_pct_w + houses_added_pct_w | cbsa", u, v, weights=w)})
    return pd.DataFrame(rows), pd.DataFrame(who)


def is_campus(t):
    """Many students, people in dorms, prisons or other group quarters, or armed forces."""
    return (t[["college_2010", "college_2019"]].max(axis=1) >= 20) | (t[["gq_2010", "gq_2019"]].max(axis=1) >= 10) | (t.military >= 5)


def exclusions(d):
    t = with_metro_origins(d)
    ok, rows = t[~is_campus(t)], []
    for k, u, wm, ws in (("main", t, "movers", "m"), ("without student, group-quarters and military tracts", ok, "movers", "m"),
                         ("every tract counts the same", t.assign(one=1), "one", "one"), ("weighted by 2010 homes", t, "units2010", "units2010"),
                         ("without tracts that grew 50%+", t[t.dec_growth_pct <= 50], "movers", "m"),
                         ("without tracts that lost homes", t[t.dec_growth_pct >= 0], "movers", "m")):
        for src, y, w in (("MIGRATE", "other_metro_pct", wm), ("survey", "survey_other_metro", ws)):
            rows.append({"version": k, "source": src, **fit(f"{y} ~ {X} | cbsa", u, X, weights=w)})
    # The before-and-after result without those tracts, too.
    u = ok.dropna(subset=["state_2010", "state_2019", "built2010_pct", "built2000s_pct_w"]).copy()
    u["b"], u["chg"], u["w"] = u.built2010_pct.clip(upper=u.built2010_pct.quantile(.99)), u.state_2019 - u.state_2010, u.us_2010 + u.us_2019
    for nm, v in (("all", u), ("little built 2000-09", u[u.built2000s_pct < MAX_BUILT_2000S])):
        for when, y in (("before", "state_2010"), ("after", "state_2019"), ("change", "chg")):
            rows.append({"version": f"no student/GQ/military, another state, {nm}, {when}", "source": "survey", **fit(f"{y} ~ b | cbsa", v, "b", weights="w")})
    return pd.DataFrame(rows)


def abroad(d):
    t = with_metro_origins(d)
    a1, _ = by_bin(t, "om", "m")
    a2, _ = by_bin(t.assign(o=t.om + t.ab), "o", "with_abroad")
    a3, _ = by_bin(t, "ab", "with_abroad")
    a4, _ = by_bin(t, "sm", "with_abroad")
    lv = pd.DataFrame({"housing_growth": LABELS, "other_metro_domestic_only": a1.values, "other_metro_or_abroad": a2.values, "abroad": a3.values, "same_metro_incl_abroad_in_total": a4.values})
    sl = pd.DataFrame([{"outcome": y, **fit(f"{y} ~ {X} | cbsa", t, X, weights=w)} for y, w in (("survey_other_metro", "m"), ("survey_other_metro_or_abroad", "with_abroad"))])
    return lv, sl


def metros(d):
    """Between metros: does the share, and the NUMBER, of movers from other states rise more where more was built?"""
    import pyfixest as pf
    cols = [f"{o}_{y}" for o in ORIGINS for y in PERIODS] + [f"us_{y}" for y in PERIODS] + ["units2010", "units2020"]
    g = d.assign(b2000=d.built2000s_pct * d.units_end / 100, end=d.units_end).groupby("cbsa")[cols + ["b2000", "end"]].sum()
    g["growth"], g["b2000s"] = 100 * (g.units2020 / g.units2010 - 1), 100 * g.b2000 / g.end
    for y in PERIODS:
        g[f"share_{y}"], g[f"rate_{y}"] = 100 * g[f"other_state_{y}"] / g[f"us_{y}"], 100 * g[f"other_state_{y}"] / g.units2010
        g[f"local_rate_{y}"] = 100 * (g[f"same_county_{y}"] + g[f"other_county_{y}"]) / g.units2010
    g["share_change"], g["rate_change"], g["local_rate_change"] = g.share_2019 - g.share_2010, g.rate_2019 - g.rate_2010, g.local_rate_2019 - g.local_rate_2010
    rows = []
    for y in ("share_2010", "share_2019", "share_change", "rate_change", "local_rate_change"):
        for ctl in ("", " + b2000s"):
            for wt in ("units2010", None):
                m = pf.feols(f"{y} ~ growth{ctl}", g.reset_index(), weights=wt, vcov="hetero")
                ci = m.confint().loc["growth"]
                rows.append({"outcome": y, "control": "homes built 2000-09" if ctl else "none", "weights": wt or "none", "per_10pct_growth": 10 * m.coef()["growth"],
                             "ci_low": 10 * ci.iloc[0], "ci_high": 10 * ci.iloc[1], "metros": len(g)})
    g["third"] = pd.qcut(g.growth, 3, labels=["slow", "middle", "fast"]).astype(str)
    s = g.groupby("third")[cols].sum()
    th = pd.DataFrame({f"other_state_share_{PERIODS[y]}": 100 * s[f"other_state_{y}"] / s[f"us_{y}"] for y in PERIODS}).reset_index()
    return pd.DataFrame(rows), th


def controls(d):
    """The gap after comparing neighborhoods that were alike to begin with."""
    t = with_metro_origins(d).dropna(subset=["density", "renter_pct", "median_tract_rent", "college_2010", "built2000s_pct_w", "apt_share_2010", "state_2010", "county_2010"]).copy()
    t = t[t.density > 0]
    t["ld"], t["lr"] = np.log(t.density), np.log(t.median_tract_rent)
    t["ld2"] = t.ld ** 2
    base = " + ld + ld2 + renter_pct + lr + apt_share_2010 + college_2010"
    rows = []
    for src, y, w in (("MIGRATE", "other_metro_pct", "movers"), ("survey", "survey_other_metro", "m")):
        for k, c in (("metro only", ""), ("+ density, rent, renters, apartments, students in 2006-10", base), ("+ homes built 2000-09", base + " + built2000s_pct_w"),
                     ("+ movers from another county and state in 2006-10", base + " + built2000s_pct_w + state_2010 + county_2010")):
            rows.append({"source": src, "compared_with": k, **fit(f"{y} ~ {X}{c} | cbsa", t, X, weights=w)})
    return pd.DataFrame(rows)


def mirror_timing(d):
    """Another STATE, homes built 2014+ holding 2010-13 constant, as close in time as the two sources allow."""
    ins = pd.read_csv(WORK / "flows_in.csv", dtype={"tract": str}, usecols=["tract", "year", "movers", "other_state"])
    years = sorted(ins.year.unique())
    k = max(1, len(years) // 3)
    e, l = (M.pooled(ins, y, ["movers", "other_state"]) for y in (years[:k], years[-k:]))
    rows = []
    for s, base in samples(d).items():
        a = base.assign(b=base.tract.map(100 * e.other_state / e.movers), a=base.tract.map(100 * l.other_state / l.movers), w=base.tract.map(e.movers + l.movers))
        c = base.assign(b=base.state_2013, a=base.state_2019, w=base.us_2013 + base.us_2019)
        for src, t in (("MIGRATE, 2011-13 to 2017-19", a), ("survey, 2009-13 to 2015-19", c)):
            t = t.dropna(subset=["a", "b", "built2014on_pct_w", "built2010_13_pct_w"])
            t = t.assign(chg=t.a - t.b)
            for when, y in (("before", "b"), ("after", "a"), ("change", "chg")):
                rows.append({"sample": s, "source": src, "when": when, **fit(f"{y} ~ built2014on_pct_w + built2010_13_pct_w | cbsa", t, "built2014on_pct_w", weights="w")})
    # Totals by year show the break in MIGRATE's 2015 file.
    y = pd.read_csv(WORK / "flows_in.csv", dtype={"tract": str}, usecols=["tract", "year", "movers", "stayers"]).merge(d[["tract", "bin"]], on="tract")
    p = y.assign(people=y.movers + y.stayers).groupby(["bin", "year"]).people.sum().unstack().reindex(LABELS)
    return pd.DataFrame(rows), (100 * p.pct_change(axis=1)).round(2).reset_index()


def stress(d):
    """The results the write-up leans on, under other choices."""
    ok, rows = d[~is_campus(d)], []
    # Grew 20%+ against under 5%, before and after.
    for v, u in (("main", d), ("without student, group-quarters and military tracts", ok)):
        g = growth_groups(u)[1]
        rows.append(g.assign(test="grew 20%+ minus under 5%, " + g.from_another + ", " + g["sample"], version=v))
    q = d.built2000s_pct
    for th in (2, 3, 8, 10):
        u = d[q < th].dropna(subset=["state_2010", "state_2019"])
        u = u.assign(big=(u.dec_growth_pct > 20) * 1., mid=u.dec_growth_pct.between(5, 20, inclusive="right") * 1., w=u.us_2010 + u.us_2019, change=u.state_2019 - u.state_2010)
        rows.append(pd.DataFrame([{"test": "grew 20%+ minus under 5%, state, little built 2000-09", "version": f"under {th}% built 2000-09", "when": w,
                                   **fit(f"{y} ~ big + mid | cbsa", u, "big", 1, weights="w")} for w, y in (("2006-10", "state_2010"), ("2015-19", "state_2019"), ("change", "change"))]))
    # Homes built 2014+, three periods: other density cutoffs. "beyond_trend" is the later change less twice the earlier one,
    # because the later gap between surveys (6 years) is twice the earlier gap (3 years).
    for v, u in [(f"{k}+ homes per acre", d[d.density >= k]) for k in (1, 2, 3, 5)] + [("1+ homes per acre, without student, group-quarters and military tracts", ok[ok.density >= 1])]:
        u = u.dropna(subset=[f"state_{y}" for y in PERIODS] + ["built2014on_pct_w", "built2010_13_pct_w", "built2000s_pct_w"]).copy()
        u["w"] = sum(u[f"us_{y}"] for y in PERIODS)
        u["trend_before"], u["change_after"] = u.state_2013 - u.state_2010, u.state_2019 - u.state_2013
        u["beyond_trend"] = u.change_after - 2 * u.trend_before
        rows.append(pd.DataFrame([{"test": "homes built 2014+, state", "version": v, "when": w,
                                   **fit(f"{w} ~ built2014on_pct_w + built2010_13_pct_w + built2000s_pct_w | cbsa", u, "built2014on_pct_w", weights="w")}
                                  for w in ("trend_before", "change_after", "beyond_trend")]))
    a = pd.concat(rows)[["test", "version", "when", "estimate", "ci_low", "ci_high", "p", "n"]]
    out = []
    for v, u in (("main", d), ("without student, group-quarters and military tracts", ok), ("grew 0-100% only", d[d.dec_growth_pct.between(0, 100)])):
        e = extra_movers(u)
        out.append(e[(e.control == "none") & e["sample"].isin(["all", "little built 2000-09"])].assign(version=v))
    return a, pd.concat(out)[["version", "sample", "origin", "tracts", "extra_movers_per_100_homes", "share_of_extra_pct", "share_ci_low", "share_ci_high"]]


if __name__ == "__main__":
    DEST.mkdir(parents=True, exist_ok=True)
    d = load()
    with ProcessPoolExecutor(4) as pool:
        jobs = {f.__name__: pool.submit(f, d) for f in (survey_timing, growth_groups, extra_movers, place_types, exclusions, abroad, metros, controls, mirror_timing, stress)}
        done = {k: j.result() for k, j in jobs.items()}
    names = {"survey_timing": ["survey_timing"], "growth_groups": ["growth_group_levels", "growth_group_change"], "extra_movers": ["extra_movers"],
             "place_types": ["place_type_slopes", "place_type_totals"], "exclusions": ["exclusions"], "abroad": ["abroad_levels", "abroad_slopes"],
             "metros": ["metro_tests", "metro_thirds"], "controls": ["controls"], "mirror_timing": ["mirror_timing", "migrate_people_by_year"],
             "stress": ["stress_tests", "stress_extra_movers"]}
    pd.set_option("display.width", 230, "display.max_columns", 40, "display.max_rows", 400, "display.max_colwidth", 70)
    for k, out in done.items():
        for name, df in zip(names[k], out if isinstance(out, tuple) else (out,)):
            df.to_csv(DEST / f"{name}.csv", index=False)
            print(f"\n== {name}\n{df.round(2).to_string(index=False)}")
