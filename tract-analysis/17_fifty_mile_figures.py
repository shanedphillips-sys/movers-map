"""Charts for 16_fifty_miles.py, in output/fifty_miles/. Run after 16.

growth.png        share from 50+ and 100+ miles away by housing growth
scatter.png       the same, one dot per tract
extra_movers.png  how far the additional movers came, beside how far movers usually come
places.png        by region, metro size and metro growth
before_after.png  50+ miles in 2011-13 and 2017-19 (MIGRATE), and another state in 2006-10 and 2015-19 (survey)
metro_thirds.png  share from 50+ miles each year in slow-, middle- and fast-growing metros
rent_renters.png  by housing growth, split by rent and by renter share
"""
from importlib import import_module

import matplotlib.pyplot as plt
import pandas as pd

from common import OUT, WORK

K = import_module("14_critique_figures")
T, F, NAVY, BLUE, LIGHT, ORANGE, pct = K.T, K.F, K.NAVY, K.BLUE, K.LIGHT, K.ORANGE, K.pct
D = OUT / "fifty_miles"
MILES = "Miles are straight lines between the population centers of block groups."
GROWTH_X = "Change in housing units, 2010 to 2020"
SF = "https://www2.census.gov/programs-surveys/acs/summary_file"


def finish(fig, title, sub, note, name, extra="", bottom=2.2, **kw):
    """MIGRATE's sources and note, as in 05; extra = other sources."""
    F.finish(fig, title, sub, note + " " + MILES, D / name, bottom, rent=(" " + extra) if extra else "", **kw)


def growth():
    t = pd.read_csv(D / "levels.csv").query("tracts == 'all'").pivot(index="housing_growth", columns="outcome", values="metro_adj").loc[T.BINS]
    fig, ax = plt.subplots(figsize=(10, 6.6))
    T.two_lines(ax, [t.far50, t.far100], [NAVY, LIGHT], ["From more than 50 miles away", "From more than 100 miles away"], T.TICKS, 35)
    ax.set_xlabel(T.GROWTH, color=F.MUTED, labelpad=8)
    ax.legend(frameon=False, loc="lower right")
    finish(fig, "Neighborhoods that add housing draw more people from far away",
           "Share of movers by how far they came, 2010-2019, comparing neighborhoods within the same metro",
           "60,082 metropolitan-area census tracts. Each point is the average gap from the metro average, weighted by movers, added to the overall share.", "growth.png")


def scatter():
    d = pd.read_csv(WORK / "tract_analysis_file.csv", usecols=["movers", "far50", "far100", "far50_pct", "far100_pct", "dec_growth_pct"])
    shown = d[d.dec_growth_pct.between(-30, 100)]
    fig, axes = plt.subplots(1, 2, figsize=(11, 7.2), sharey=True)
    for ax, k, lab, col in zip(axes, ("far50", "far100"), ("From more than 50 miles away", "From more than 100 miles away"), (BLUE, "#00b894")):
        ax.scatter(shown.dec_growth_pct, shown[k + "_pct"], s=2.5, color=col, alpha=.05, lw=0, rasterized=True)
        g = shown.groupby(pd.qcut(shown.dec_growth_pct, 20, duplicates="drop"), observed=True)
        ax.plot(g.dec_growth_pct.median(), 100 * g[k].sum() / g.movers.sum(), color=F.INK, lw=2, marker="o", ms=5, mec="white", mew=1)
        ax.set_title(lab, loc="left", fontsize=10.5, weight="bold", pad=10)
        ax.axvline(0, color=F.MUTED, lw=.8)
        ax.set_xlim(-30, 100)
        ax.set_ylim(0, 100)
        ax.set_xticks([-25, 0, 25, 50, 75, 100])
        ax.xaxis.set_major_formatter(lambda v, _: f"{v:+.0f}%" if v else "0%")
        ax.yaxis.set_major_formatter(pct)
        ax.set_xlabel(GROWTH_X, color=F.MUTED, labelpad=8)
    finish(fig, "The relationship is real, but loose",
           "Share of each neighborhood's movers by how far they came, 2010-2019. One dot per census tract; the black line is the average",
           f"{len(d) - len(shown):,} of {len(d):,} tracts lost more than 30% of homes or grew more than 100% and are not shown. Black points are averages of 20 "
           "equal-sized groups, weighted by movers. Not adjusted for metro area.", "scatter.png")


def extra_movers():
    t = pd.read_csv(D / "extra_movers_by_distance.csv").set_index(["sample", "came_from"])
    v = pd.read_csv(D / "survey_movers_in_miles.csv").query("distances_from == 'all tracts'").set_index("sample")
    order = [("within 5 miles", "Within 5 miles", NAVY, "white"), ("5-10 miles", "5-10 miles", BLUE, "white"), ("10-50 miles", "10-50 miles", LIGHT, F.INK),
             ("more than 50 miles", "More than 50 miles", ORANGE, F.INK)]
    fig, ax = plt.subplots(figsize=(10, 8.2))
    names, ys = [], []
    for y, lab, s, col in ((1, "All movers, 2017-19", "all", "share_of_all_movers_2017_19_pct"), (2, "Additional movers", "all", "share_of_extra_pct"),
                           (3, "... where little was built in the 2000s", "little built 2000-09", "share_of_extra_pct"), (4, "... with 1+ homes per acre", "built-up", "share_of_extra_pct"),
                           (5, "... where most people rent (top third)", "high renter share", "share_of_extra_pct")):
        left = 0
        for b, _, c, ink in order:
            w = t.loc[(s, b), col]
            ax.barh(y, w, left=left, color=c, height=.68, edgecolor="white", lw=1.5)
            ax.text(left + w / 2, y, f"{w:.0f}%", ha="center", va="center", color=ink, fontsize=10)
            left += w
        names.append(lab), ys.append(y)
    for y, lab, far in ((7, "All movers, 2015-19", v.all_movers_50_plus_pct["all"]), (8, "Additional movers", v.extra_50_plus_pct["all"]),
                        (9, "... where little was built in the 2000s", v.extra_50_plus_pct["little built 2000-09"]), (10, "... where most people rent (top third)", v.extra_50_plus_pct["high renter share"])):
        ax.barh(y, 100 - far, color="#8a9bb0", height=.68, edgecolor="white", lw=1.5)
        ax.barh(y, far, left=100 - far, color=ORANGE, height=.68, edgecolor="white", lw=1.5)
        ax.text((100 - far) / 2, y, f"50 miles or less: {100 - far:.0f}%", ha="center", va="center", color=F.INK, fontsize=10)
        ax.text(100 - far / 2, y, f"{far:.0f}%", ha="center", va="center", color=F.INK, fontsize=10)
        names.append(lab), ys.append(y)
    ax.set_yticks(ys, names)
    ax.tick_params(axis="y", length=0, labelsize=10, labelcolor=F.INK)
    for y, s in ((.35, "MIGRATE estimates"), (6.35, "Census Bureau survey, converted to miles (includes people from other countries)")):
        ax.text(0, y, s, fontsize=10, weight="bold", color=F.INK, va="center")
    ax.set_ylim(10.6, -.5)
    ax.set_xlim(0, 100)
    ax.set_xticks([])
    ax.grid(False)
    ax.spines[:].set_visible(False)
    ax.legend([plt.Rectangle((0, 0), 1, 1, color=c) for *_, c, _ in order], [o[1] for o in order], frameon=False, loc="upper center", ncols=4, bbox_to_anchor=(.4, 1.07))
    finish(fig, "Most of the additional movers came from within 50 miles",
           "How far people came: all movers, and the increase in movers that went along with new housing",
           f"{t.loc[('all', 'within 5 miles'), 'tracts']:,} metropolitan-area census tracts, without those that lost over 20% of homes or grew over 200%. The increase is the change in yearly movers (2011-13 to 2017-19 in MIGRATE, "
           "2006-10 to 2015-19 in the survey) for each home added from 2010 to 2020, compared with other tracts in the same metro. The survey records county and state, not miles, so its movers "
           "are converted using how far MIGRATE's movers from the same kind of place came; people from other countries count as more than 50 miles. The MIGRATE rows leave them out.",
           "extra_movers.png",
           f"U.S. Census Bureau, American Community Survey 5-year estimates: 2006-2010 and 2015-2019 table B07003 - Geographical Mobility in the Past Year by Sex for Current Residence, "
           f"2015-2019 table B25034 - Year Structure Built, and 2006-2010 table B25003 - Tenure, by tract ({SF}/). U.S. Census Bureau, 2010 Gazetteer, tract land area "
           "(https://www2.census.gov/geo/docs/maps-data/data/gazetteer/Gaz_tracts_national.zip).", left=.29)


def places():
    t = pd.read_csv(D / "places.csv").set_index("group")
    rows = [("All metros", "All metros"), None, ("Northeast",) * 2, ("Midwest",) * 2, ("South",) * 2, ("West",) * 2, None,
            ("Under 100k homes", "Metros under 100,000 homes"), ("100k-400k homes", "100,000-400,000"), ("400k-1M homes", "400,000-1 million"), ("1M+ homes", "Over 1 million"), None,
            ("Slow-growing", "Slow-growing metros"), ("Middle", "Middle"), ("Fast-growing", "Fast-growing")]
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 7.4), sharey=True)
    ys = []
    for i, r in enumerate(rows):
        if r is None:
            continue
        y, s, col = -i, t.loc[r[0]], NAVY if i == 0 else BLUE
        ys.append((y, r[1]))
        a.plot([s.ci_low, s.ci_high], [y, y], color=col, lw=2, solid_capstyle="round")
        a.plot(s.estimate, y, "o", ms=8, color=col, mec="white", mew=1.5)
        b.plot(s.within50_pct_in_20pct_growth, y, "o", ms=8, color=col, mec="white", mew=1.5)
        b.text(s.within50_pct_in_20pct_growth + 2.5, y, f"{s.within50_pct_in_20pct_growth:.0f}%", va="center", fontsize=10)
    a.set_yticks(*zip(*ys))
    a.tick_params(axis="y", labelcolor=F.INK)
    for ax in (a, b):
        ax.grid(axis="y", visible=False)
        ax.grid(axis="x", visible=True)
    a.set_xlim(0, 2)
    a.set_xticks([0, .5, 1, 1.5, 2], ["0", "+0.5", "+1", "+1.5", "+2"])
    b.set_xlim(0, 100)
    b.xaxis.set_major_formatter(pct)
    a.set_title("Extra share of movers from 50+ miles away\nper 10% growth in housing", loc="left", fontsize=10.5, weight="bold", pad=10)
    b.set_title("Movers who came 50 miles or less,\nneighborhoods that grew more than 20%", loc="left", fontsize=10.5, weight="bold", pad=10)
    a.set_xlabel("Percentage points", color=F.MUTED, labelpad=8)
    b.set_xlabel("Share of movers", color=F.MUTED, labelpad=8)
    finish(fig, "The pattern looks similar all over the country", "Movers into metropolitan neighborhoods, 2010-2019, by region, metro size and metro housing growth",
           "60,082 census tracts in 384 metros. Left: comparisons within the same metro, with 95% confidence intervals. Metro size is 2010 homes; growth groups are equal thirds of metros by "
           "change in homes, 2010-2020 (cutoffs 3.7% and 8.3%). Metros that cross regions count where most of their homes are.", "places.png", left=.22)


def before_after():
    groups = ["Under 5%", "+5-20%", "+20% or more"]
    m = pd.read_csv(D / "timing_levels.csv").query("sample == 'all' and outcome == 'far50' and grouped_by == 'housing growth 2010-20'").set_index(["period", "group"]).metro_adj
    s = pd.read_csv(OUT / "critique/growth_group_levels.csv").query("from_another == 'state' and sample == 'all'").set_index(["period", "housing_growth"]).metro_adj
    fig, axes = plt.subplots(1, 2, figsize=(11, 6.6), sharey=True)
    for ax, t, (late, early), title in ((axes[0], m, ("2017-19", "2011-13"), "From more than 50 miles away (MIGRATE)"), (axes[1], s, ("2015-19", "2006-10"), "From another state (Census Bureau survey)")):
        T.two_lines(ax, [[t[p, g] for g in groups] for p in (late, early)], [NAVY, LIGHT], [late, early], groups, 32)
        ax.set_title(title, loc="left", fontsize=10.5, weight="bold", pad=10)
        ax.set_xlabel(GROWTH_X, color=F.MUTED, labelpad=8)
        ax.legend(frameon=False, loc="lower right")
    finish(fig, "Most of the gap was there early on. Then the two sources disagree", "Share of movers from far away, early and late, comparing neighborhoods within the same metro",
           "60,081 metropolitan-area census tracts on the left and 60,009 on the right. In MIGRATE, 92% of movers from another state came more than 50 miles. Some of the 2010-2020 homes were "
           "built by 2013; grouping tracts by homes built in 2014 or later gives the same result in MIGRATE.", "before_after.png",
           f"U.S. Census Bureau, 2006-2010 and 2015-2019 American Community Survey 5-year estimates, table B07003 - Geographical Mobility in the Past Year by Sex for Current Residence, by tract ({SF}/).")


def metro_thirds():
    t = pd.read_csv(OUT / "extensions/metro_thirds.csv").query("sample == 'all metros'")
    fig, ax = plt.subplots(figsize=(10, 6.6))
    for g, col, lab in (("Fast-growing", NAVY, "Fast-growing metros"), ("Middle", BLUE, "Middle"), ("Slow-growing", LIGHT, "Slow-growing metros")):
        s = t[t.third == g].sort_values("year")
        ax.plot(s.year, s.far50, color=col, lw=2, marker="o", ms=8, mec="white", mew=1.5, label=lab)
        for i in (() if g == "Middle" else (0, -1)):      # its labels would touch the others
            ax.annotate(f"{s.far50.iloc[i]:.0f}%", (s.year.iloc[i], s.far50.iloc[i]), xytext=(-10 if i == 0 else 10, 0), textcoords="offset points",
                        ha="right" if i == 0 else "left", va="center", fontsize=10)
    ax.set_ylim(0, 35)
    ax.set_xlim(2010.5, 2019.5)
    ax.set_xticks(range(2011, 2020))
    ax.yaxis.set_major_formatter(pct)
    ax.set_xlabel("Year of move", color=F.MUTED, labelpad=8)
    ax.legend(frameon=False, loc="lower right")
    finish(fig, "Fast-growing metros started the decade with more people from far away",
           "Share of movers who came more than 50 miles, by how much the whole metro's housing grew, 2010 to 2020",
           "384 metropolitan areas in equal thirds by change in homes, 2010-2020 (cutoffs 3.7% and 8.3%). Simple totals.", "metro_thirds.png")


def rent_renters():
    t = pd.read_csv(D / "levels.csv").query("outcome == 'far50'").set_index(["tracts", "housing_growth"]).metro_adj
    fig, axes = plt.subplots(1, 2, figsize=(11, 6.6), sharey=True)
    ticks = ["Shrank\nor flat", "+0-5%", "+5-\n10%", "+10-\n20%", "+20-\n50%", "+50%\nor more"]
    for ax, (k, title) in zip(axes, (("rent", "By median rent"), ("renter share", "By share of homes that are rented"))):
        for g, c in (("high", NAVY), ("middle", BLUE), ("low", LIGHT)):
            ax.plot(range(6), [t[f"{g} {k}", b] for b in T.BINS], color=c, lw=2, marker="o", ms=8, mec="white", mew=1.5, label={"high": "Highest", "middle": "Middle", "low": "Lowest"}[g] + " third")
        ax.set_xticks(range(6), ticks)
        ax.set_xlim(-.4, 5.4)
        ax.set_ylim(0, 35)
        ax.yaxis.set_major_formatter(pct)
        ax.set_title(title, loc="left", fontsize=10.5, weight="bold", pad=10)
        ax.set_xlabel(GROWTH_X, color=F.MUTED, labelpad=8)
        ax.legend(frameon=False, loc="lower right")
    finish(fig, "Expensive neighborhoods start higher; the link is strongest where most rent",
           "Share of movers who came more than 50 miles, 2010-2019, comparing neighborhoods within the same metro",
           "Metropolitan-area census tracts split into national thirds by median rent or renter share in 2006-10.", "rent_renters.png",
           f"U.S. Census Bureau, 2006-2010 American Community Survey 5-year estimates, tables B25064 - Median Gross Rent and B25003 - Tenure, by tract ({SF}/2010/).")


if __name__ == "__main__":
    for f in (growth, scatter, extra_movers, places, before_after, metro_thirds, rent_renters):
        f()
