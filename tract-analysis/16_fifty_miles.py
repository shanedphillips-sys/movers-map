"""The main results again with "outsider" meaning someone who moved more than 50 miles. Run after 13 and 15.

Writes to output/fifty_miles/. Distance comes only from MIGRATE: the survey records county, metro area and state, not miles.
1. overlap      How 50-mile moves and metro or state borders overlap
2. levels       Share from 50+ and 100+ miles by housing growth: all tracts, and by rent and renter share
3. slopes       The same relationship for other kinds of tracts, with controls and with exclusions
4. extra        Where the additional movers came from: MIGRATE by distance, and the survey's origins converted to distance
5. totals       Who gets the 50-mile movers; how far movers came; tract counts behind the scatterplot
6. places       By region, metro size and metro growth
7. timing       Before and after homes were built in 2014 or later
8. versus_survey  MIGRATE and the survey on the one long-distance measure they share, moves from another state
"""
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module

import numpy as np
import pandas as pd

from common import OUT, WORK

C = import_module("13_critique_checks")
M, E8, fit, by_bin, X, LABELS = C.M, C.E8, C.fit, C.by_bin, C.X, C.LABELS
DEST = OUT / "fifty_miles"
OVERLAP = ["movers", "far50", "far50_same_metro", "far50_other_metro", "far50_from_nonmetro", "far50_same_county", "far50_same_state",
           "far50_other_state", "other_state", "other_metro", "other_metro_within25", "far250"]
BANDS = {"within 5 miles": ("within5", None), "5-10 miles": ("within10", "within5"), "10-50 miles": ("movers", "within10+far50"), "more than 50 miles": ("far50", None)}
BUILT_CUTS, BUILT_LABELS = [-1, 0, 5, 10, 101], ["No homes", "Under 5%", "5-10%", "10% or more"]     # homes built 2014+, % of 2015-19 homes


def gap_fit(formula, u, term):
    """fit(), or blanks when a sample has too few tracts in a group to estimate it."""
    try:
        return fit(formula, u, term, 1, weights="w")
    except KeyError:                        # pyfixest dropped the term
        return {k: np.nan for k in ("estimate", "ci_low", "ci_high", "p", "n")}


def flows(name, d):
    f = pd.read_csv(WORK / name, dtype={"tract": str})
    return f[f.tract.isin(d.tract)]


def overlap(d):
    f = flows("flows_border.csv", d)
    cbsa = d.set_index("tract")
    t = f[OVERLAP].sum()
    pc = lambda a, b: 100 * a / b
    other50 = t.other_metro - t.far50_other_metro
    rows = [("movers from another metro who came 50 miles or less", pc(other50, t.other_metro)),
            ("movers from another metro who came 25 miles or less", pc(t.other_metro_within25, t.other_metro)),
            ("50+ mile movers who stayed in the same metro", pc(t.far50_same_metro, t.far50)),
            ("50+ mile movers from another metro", pc(t.far50_other_metro, t.far50)),
            ("50+ mile movers from outside any metro", pc(t.far50_from_nonmetro, t.far50)),
            ("50+ mile movers from another state", pc(t.far50_other_state, t.far50)),
            ("50+ mile movers who came more than 250 miles", pc(t.far250, t.far50)),
            ("movers from another state who came 50+ miles", pc(t.far50_other_state, t.other_state)),
            ("all movers who came 50+ miles", pc(t.far50, t.movers)), ("all movers from another metro", pc(t.other_metro, t.movers))]
    out = pd.DataFrame(rows, columns=["share_of", "pct"])
    m = f.groupby(f.tract.map(cbsa.cbsa))[OVERLAP].sum()
    m["name"] = m.index.map(cbsa.groupby("cbsa").cbsa_name.first())
    m["short_pct"] = 100 * (m.other_metro - m.far50_other_metro) / m.other_metro
    # By metro: kept in data/, out of git, like the rest of MIGRATE at that level.
    m.sort_values("short_pct", ascending=False).to_csv(WORK / "metros_short_moves.csv")
    print(m[m.movers > m.movers.quantile(.87)].sort_values("short_pct", ascending=False)[["name", "short_pct"]].head(12).round(0).to_string(index=False))
    out.loc[len(out)] = ("metros where at least half of movers from another metro came 50 miles or less, count", (m.short_pct >= 50).sum())
    return out


def levels(d):
    rows = []
    groups = [("all", d)] + [(f"{g} {n}", d[d[c] == g]) for c, n in (("tract_rent", "rent"), ("renter_share", "renter share")) for g in ("low", "middle", "high")]
    groups += [("built-up", d[d.density >= C.SPLIT]), ("spread-out", d[d.density < C.SPLIT]), ("without student, group-quarters and military tracts", d[~C.is_campus(d)])]
    for s, u in groups:
        for o in ("far50", "far100", "other_metro"):
            # Gaps from the metro average of ALL tracts, so groups can be compared with each other.
            gap = M.metro_adjust(d, o, "movers").loc[u.index]
            g = u.assign(gap=gap).groupby("bin")
            adj = (100 * g.gap.sum() / g.movers.sum() + 100 * d[o].sum() / d.movers.sum()).reindex(LABELS)
            raw = (100 * g[o].sum() / g.movers.sum()).reindex(LABELS)
            own, _ = by_bin(u, o, "movers")
            for b in LABELS:
                rows.append({"tracts": s, "outcome": o, "housing_growth": b, "n": int((u.bin == b).sum()), "metro_adj": adj[b], "metro_adj_own_group": own[b], "pct": raw[b]})
    return pd.DataFrame(rows)


def slopes(d):
    ok = ~C.is_campus(d)
    rows = []
    for k, u, w in (("all", d, "movers"), ("built-up (1+ homes per acre)", d[d.density >= C.SPLIT], "movers"), ("spread-out", d[d.density < C.SPLIT], "movers"),
                    ("without student, group-quarters and military tracts", d[ok], "movers"), ("every tract counts the same", d.assign(one=1), "one"),
                    ("weighted by 2010 homes", d, "units2010"), ("without tracts that grew 50%+", d[d.dec_growth_pct <= 50], "movers"),
                    ("without tracts that lost homes", d[d.dec_growth_pct >= 0], "movers"),
                    *((f"{g} {n}", d[d[c] == g], "movers") for c, n in (("tract_rent", "rent"), ("renter_share", "renter share")) for g in ("low", "middle", "high"))):
        for o in ("far50", "far100"):
            rows.append({"tracts": k, "housing": "all, per 10% growth", "outcome": o, **fit(f"{o}_pct ~ {X} | cbsa", u, X, weights=w)})
    u = d.dropna(subset=["apts_added_pct_w", "houses_added_pct_w"])
    for v, lab in (("apts_added_pct_w", "apartments"), ("houses_added_pct_w", "houses")):
        rows.append({"tracts": "all", "housing": lab + ", per 10% growth", "outcome": "far50", **fit("far50_pct ~ apts_added_pct_w + houses_added_pct_w | cbsa", u, v)})
    t = d.dropna(subset=["density", "renter_pct", "median_tract_rent", "college_2010", "built2000s_pct_w", "apt_share_2010"])
    t = t[t.density > 0].copy()
    t["ld"], t["lr"] = np.log(t.density), np.log(t.median_tract_rent)
    t["ld2"] = t.ld ** 2
    base = " + ld + ld2 + renter_pct + lr + apt_share_2010 + college_2010"
    for k, c in (("same tracts as below, metro only", ""), ("+ density, rent, renters, apartments, students in 2006-10", base), ("+ homes built 2000-09", base + " + built2000s_pct_w")):
        rows.append({"tracts": k, "housing": "all, per 10% growth", "outcome": "far50", **fit(f"far50_pct ~ {X}{c} | cbsa", t, X)})
    return pd.DataFrame(rows)


def bands(f):
    f = f.copy()
    for k, (a, minus) in BANDS.items():
        f[k] = f[a] - (sum(f[c] for c in minus.split("+")) if minus else 0)
    return f


def extra(d):
    """Additional movers per 100 homes added, within metros, as in 13 (same trims, weights and resampling of whole metros)."""
    rng = np.random.default_rng(C.RNG_SEED)
    f = bands(flows("flows_in.csv", d))
    early, late = M.thirds(f)
    e, l = (M.pooled(f, y, list(BANDS)) / len(y) for y in (early, late))
    t = d[d.dec_growth_pct.between(-20, 200)].copy()
    t["added"] = 100 * (t.units2020 - t.units2010) / t.units2010
    rows = []
    for s, u in (("all", t), ("little built 2000-09", t[t.built2000s_pct < C.MAX_BUILT_2000S]), ("high renter share", t[t.renter_share == "high"]), ("built-up", t[t.density >= C.SPLIT]),
                 ("without student, group-quarters and military tracts", t[~C.is_campus(t)]), ("grew 0-100% only", t[t.dec_growth_pct.between(0, 100)])):
        w = u.units2010
        within = lambda v: v - (v * w).groupby(u.cbsa).transform("sum") / w.groupby(u.cbsa).transform("sum")
        x = within(u.added)
        xx = (w * x * x).groupby(u.cbsa).sum()
        xy = pd.DataFrame({b: (w * x * within(100 * (u.tract.map(l[b]) - u.tract.map(e[b])) / u.units2010)).groupby(u.cbsa).sum() for b in BANDS})
        draws = rng.multinomial(len(xx), np.full(len(xx), 1 / len(xx)), C.DRAWS)
        est, boot = xy.sum() / xx.sum(), (draws @ xy.values) / (draws @ xx.values)[:, None]
        now = pd.Series({b: u.tract.map(l[b]).sum() for b in BANDS})
        for i, b in enumerate(BANDS):
            share = 100 * boot[:, i] / boot.sum(axis=1)
            rows.append({"sample": s, "came_from": b, "tracts": len(u), "extra_movers_per_100_homes": 100 * est[b], "ci_low": 100 * np.quantile(boot[:, i], .025),
                         "ci_high": 100 * np.quantile(boot[:, i], .975), "share_of_extra_pct": 100 * est[b] / est.sum(), "share_ci_low": np.quantile(share, .025),
                         "share_ci_high": np.quantile(share, .975), "share_of_all_movers_2017_19_pct": 100 * now[b] / now.sum()})
    return pd.DataFrame(rows)


def survey_in_miles(d):
    """The survey's additional movers by origin, times the share of each origin's movers who came 50+ miles in MIGRATE.

    Assumes additional movers from a given origin come from as far away as MIGRATE's movers from that origin do. The share is taken
    in all tracts and in tracts that grew 20%+, to see whether that matters. People from abroad count as 50+ miles.
    """
    f = flows("flows_border.csv", d).merge(flows("flows_in.csv", d)[["tract", "year", "other_county"]], on=["tract", "year"])
    f = f[f.year.isin(M.thirds(f)[1])]
    x = pd.read_csv(OUT / "critique" / "extra_movers.csv").query("control == 'none'")
    rows = []
    for g, q in (("all tracts", d), ("tracts that grew 20%+", d[d.dec_growth_pct > 20])):
        t = f[f.tract.isin(q.tract)].sum(numeric_only=True)
        p = {"same_county": t.far50_same_county / (t.movers - t.other_county), "other_county": (t.far50_same_state - t.far50_same_county) / (t.other_county - t.other_state),
             "other_state": t.far50_other_state / t.other_state, "abroad": 1.}
        for s, u in x.groupby("sample"):
            u = u.set_index("origin")
            n, b, k = u.extra_movers_per_100_homes, u.share_of_all_movers_2015_19_pct, pd.Series(p)
            us = [o for o in p if o != "abroad"]
            rows.append({"distances_from": g, "sample": s, **{f"pct_50_plus_{o}": 100 * p[o] for o in p}, "extra_per_100_homes": n.sum(), "extra_50_plus_per_100_homes": (n * k).sum(),
                         "extra_50_plus_pct": 100 * (n * k).sum() / n.sum(), "all_movers_50_plus_pct": (b * k).sum(),
                         "extra_50_plus_pct_domestic": 100 * (n * k)[us].sum() / n[us].sum(), "all_movers_50_plus_pct_domestic": 100 * (b * k)[us].sum() / b[us].sum()})
    return pd.DataFrame(rows)


def totals(d):
    f = M.pooled(flows("flows_in.csv", d), None, ["movers", "within5", "within10", "within25", "far50"])
    t = d.drop(columns=["movers", "far50"]).merge(f, left_on="tract", right_index=True)
    rows = []
    for k, u in (("All", t), ("Under 5%, or lost homes", t[t.dec_growth_pct <= 5]), ("+20% or more", t[t.dec_growth_pct > 20]), ("+50% or more", t[t.dec_growth_pct > 50])):
        rows.append({"housing_growth": k, "tracts": len(u), "pct_of_tracts": 100 * len(u) / len(t), "pct_of_homes_2010": 100 * u.units2010.sum() / t.units2010.sum(),
                     "pct_of_homes_2020": 100 * u.units2020.sum() / t.units2020.sum(), "pct_of_50_mile_movers": 100 * u.far50.sum() / t.far50.sum(),
                     **{f"pct_from_{c}": 100 * u[c].sum() / u.movers.sum() for c in ("within5", "within10", "within25", "far50")}, "pct_from_50_or_less": 100 - 100 * u.far50.sum() / u.movers.sum()})
    flat = t[t.dec_growth_pct.between(-1, 1)]
    fast = t[t.dec_growth_pct > 50]
    sh = lambda u: 100 * u.far50 / u.movers
    counts = [("grew or shrank by 1% or less", len(flat)), ("... and got more than half of movers from 50+ miles", (sh(flat) > 50).sum()), ("... and got more than 40%", (sh(flat) > 40).sum()),
              ("grew by 50% or more", len(fast)), ("... and got under 20% of movers from 50+ miles", (sh(fast) < 20).sum()), ("... and got under 15%", (sh(fast) < 15).sum())]
    return pd.DataFrame(rows), pd.DataFrame(counts, columns=["tracts_that", "count"])


def places(d):
    d = E8.add_place_types(d.copy())
    rows = []
    for kind, col in (("All", None), ("Region", "region"), ("Metro size", "metro_size"), ("Metro housing growth", "metro_growth")):
        for g, s in ([("All metros", d)] if col is None else d.groupby(col)):
            big = s[s.dec_growth_pct > 20]
            rows.append({"kind": kind, "group": g, "metros": s.cbsa.nunique(), "tracts": len(s), "within50_pct": 100 - 100 * s.far50.sum() / s.movers.sum(),
                         "within50_pct_in_20pct_growth": 100 - 100 * big.far50.sum() / big.movers.sum(), **fit(f"far50_pct ~ {X} | cbsa", s, X)})
    return pd.DataFrame(rows)


def timing(d):
    """2011-13, before homes built in 2014 or later existed, and 2017-19."""
    quiet = d[(d.built2000s_pct < C.MAX_BUILT_2000S) & (d.built2010_13_pct < C.MAX_BUILT_2010_13)]
    f = flows("flows_in.csv", d)
    early, late = M.thirds(f)
    lev, chg = [], []
    for s, base in (("all", d), ("little built 2000-13", quiet), ("little built 2000-09", d[d.built2000s_pct < C.MAX_BUILT_2000S]), ("high renter share", d[d.renter_share == "high"]),
                    ("built-up", d[d.density >= C.SPLIT]), ("without student, group-quarters and military tracts", d[~C.is_campus(d)])):
        for o in ("far50", "other_state"):
            u = base.drop(columns=["movers", "far50", "other_state"], errors="ignore").dropna(subset=["built2014on_pct"])
            u = u.assign(b14=pd.cut(u.built2014on_pct, BUILT_CUTS, labels=BUILT_LABELS).astype(str),
                         grew=pd.cut(u.dec_growth_pct, [-101, 5, 20, np.inf], labels=["Under 5%", "+5-20%", "+20% or more"]).astype(str))
            wide = {}
            for when, y in (("2011-13", early), ("2017-19", late)):
                p = M.pooled(f, y, ["movers", o])
                v = u.merge(p, left_on="tract", right_index=True)
                v = v[v.movers > 0]
                for by, col, order in (("homes built 2014+", "b14", BUILT_LABELS), ("housing growth 2010-20", "grew", ["Under 5%", "+5-20%", "+20% or more"])):
                    adj, raw = by_bin(v, o, "movers", col, order)
                    lev += [{"sample": s, "outcome": o, "period": when, "grouped_by": by, "group": b, "tracts": int((v[col] == b).sum()), "metro_adj": adj[b], "pct": raw[b]} for b in order]
                wide[when] = 100 * p[o] / p.movers.where(p.movers > 0)
                wide[when + "n"] = p.movers
            u = u.assign(before=u.tract.map(wide["2011-13"]), after=u.tract.map(wide["2017-19"]), w=u.tract.map(wide["2011-13n"] + wide["2017-19n"]), big=(u.dec_growth_pct > 20) * 1.,
                         mid=u.dec_growth_pct.between(5, 20, inclusive="right") * 1., b10=(u.built2014on_pct > 10) * 1., b5=u.built2014on_pct.between(5, 10, inclusive="right") * 1.,
                         b0=u.built2014on_pct.between(0, 5, inclusive="right") * 1. * (u.built2014on_pct > 0)).dropna(subset=["before", "after"])
            u = u.copy()
            u["change"] = u.after - u.before
            for when in ("before", "after", "change"):
                chg.append({"sample": s, "outcome": o, "gap": "10%+ built 2014+ minus none", "when": when, **gap_fit(f"{when} ~ b10 + b5 + b0 | cbsa", u, "b10")})
                chg.append({"sample": s, "outcome": o, "gap": "grew 20%+ minus under 5%", "when": when, **gap_fit(f"{when} ~ big + mid | cbsa", u, "big")})
    return pd.DataFrame(lev), pd.DataFrame(chg)


def versus_survey(d):
    f = M.pooled(flows("flows_in.csv", d), None, ["movers", "other_state"]).rename(columns={"movers": "mm", "other_state": "ms"})
    t = d.merge(f, left_on="tract", right_index=True).dropna(subset=["us_2019", "other_state_2019"])
    t = t[t.us_2019 > 0].copy()
    (a, _), (b, _) = by_bin(t, "other_state_2019", "us_2019"), by_bin(t, "ms", "mm")
    t["m_pct"] = 100 * t.ms / t.mm
    big = t[t.us_2019 >= 300]
    lv = pd.DataFrame({"housing_growth": LABELS, "another_state_survey_2015_19": a.values, "another_state_migrate_2010_19": b.values, "tract_rank_correlation": big.state_2019.corr(big.m_pct, method="spearman")})
    sl = pd.DataFrame([{"source": s, **fit(f"{y} ~ {X} | cbsa", t, X, weights=w)} for s, y, w in (("survey, another state", "state_2019", "us_2019"), ("MIGRATE, another state", "m_pct", "mm"), ("MIGRATE, 50+ miles", "far50_pct", "movers"))])
    # The survey by rent and renter share, relative to the metro average of all tracts, as in levels().
    t["gap_s"], t["gap_m"] = M.metro_adjust(t, "other_state_2019", "us_2019"), M.metro_adjust(t, "ms", "mm")
    rows = []
    for c, n in (("tract_rent", "rent"), ("renter_share", "renter share")):
        for (g, b), u in t.groupby([c, "bin"]):
            rows.append({"tracts": f"{g} {n}", "housing_growth": b, "n": len(u), "another_state_survey_2015_19": 100 * u.gap_s.sum() / u.us_2019.sum() + 100 * t.other_state_2019.sum() / t.us_2019.sum(),
                         "another_state_migrate_2010_19": 100 * u.gap_m.sum() / u.mm.sum() + 100 * t.ms.sum() / t.mm.sum()})
    return lv, sl, pd.DataFrame(rows)


def metro_definitions(d):
    """Why the gap between fast- and slow-growing metros depends on the definition of an outsider."""
    d = E8.add_place_types(d.copy())
    f = flows("flows_border.csv", d)
    t = f.groupby(f.tract.map(d.set_index("tract").metro_growth))[OVERLAP].sum()
    return pd.DataFrame({"other_metro_pct": 100 * t.other_metro / t.movers, "far50_pct": 100 * t.far50 / t.movers, "other_metro_50_or_less_pct_of_all_movers": 100 * (t.other_metro - t.far50_other_metro) / t.movers,
                         "far50_from_nonmetro_pct_of_all_movers": 100 * t.far50_from_nonmetro / t.movers, "far50_same_metro_pct_of_all_movers": 100 * t.far50_same_metro / t.movers}).reset_index(names="metros")


if __name__ == "__main__":
    DEST.mkdir(parents=True, exist_ok=True)
    d = C.load()
    names = {overlap: ["border_overlap"], levels: ["levels"], slopes: ["slopes"], extra: ["extra_movers_by_distance"], survey_in_miles: ["survey_movers_in_miles"],
             totals: ["totals", "tract_counts"], places: ["places"], timing: ["timing_levels", "timing_gaps"], versus_survey: ["migrate_vs_survey", "migrate_vs_survey_slopes", "migrate_vs_survey_by_group"], metro_definitions: ["metro_definitions"]}
    with ProcessPoolExecutor(4) as pool:
        jobs = {f: pool.submit(f, d) for f in names}
        done = {f: j.result() for f, j in jobs.items()}
    pd.set_option("display.width", 230, "display.max_columns", 40, "display.max_rows", 400, "display.max_colwidth", 90)
    for f, out in done.items():
        for name, df in zip(names[f], out if isinstance(out, tuple) else (out,)):
            df.to_csv(DEST / f"{name}.csv", index=False)
            print(f"\n== {name}\n{df.round(2).to_string(index=False)}")
