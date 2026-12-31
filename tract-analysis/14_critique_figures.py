"""Charts for 13_critique_checks.py and the survey tables from 11, in output/critique/.

both_sources.png   share of movers from another metro by housing growth, in the survey and in MIGRATE
extra_movers.png   where the additional movers came from, beside where movers usually come from
before_after.png   share from another state before and after, for all tracts and for those that built little in the 2000s
rent_renters.png   share from another metro by housing growth, split by rent and by renter share (survey)
"""
from importlib import import_module

import matplotlib.pyplot as plt
import pandas as pd

from common import OUT

T = import_module("12_more_figures")
F, NAVY, BLUE, LIGHT, ORANGE, pct = T.F, T.NAVY, T.BLUE, T.LIGHT, T.ORANGE, T.pct
C, X = OUT / "critique", OUT / "more_checks"
ACS = "https://www2.census.gov/programs-surveys/acs/summary_file"
MOVED = ("U.S. Census Bureau, {years} American Community Survey 5-year estimates, table B07003 - Geographical Mobility in the Past Year by Sex for "
         "Current Residence, by tract (" + ACS + "/)")
METRO = ("U.S. Census Bureau, 2015-2019 American Community Survey 5-year estimates, table B07201 - Geographical Mobility in the Past Year, Metropolitan "
         "Statistical Area Level, by tract (" + ACS + "/2019/prototype/5YRData/)")
BUILT = "2015-2019 table B25034 - Year Structure Built"
RENT = "2006-2010 tables B25064 - Median Gross Rent and B25003 - Tenure (" + ACS + "/2010/)"


def finish(fig, title, sub, note, name, src, note2=T.SURVEY_NOTE, bottom=2.2, **kw):
    keep = F.SRC, F.NOTE
    F.SRC, F.NOTE = "Sources: " + src + ". {housing} " + T.CBSA, note2
    F.finish(fig, title, sub, note, C / name, bottom, **kw)
    F.SRC, F.NOTE = keep


def both_sources():
    t = pd.read_csv(X / "acs_vs_migrate.csv").set_index("housing_growth").loc[T.BINS]
    fig, ax = plt.subplots(figsize=(10, 6.6))
    T.two_lines(ax, [t.acs_adj, t.migrate_adj], [NAVY, LIGHT], ["Census Bureau survey, 2015-19", "MIGRATE estimates, 2010-19"], T.TICKS, 40)
    ax.set_xlabel(T.GROWTH, color=F.MUTED, labelpad=8)
    ax.legend(frameon=False, loc="lower right")
    finish(fig, "Neighborhoods that add housing draw more people from other metros",
           "Share of movers who came from another metro area, comparing neighborhoods within the same metro",
           "60,045 metropolitan-area census tracts. Each point is the average gap from the metro average, weighted by movers, added to the overall share.",
           "both_sources.png", METRO + ". IPUMS NHGIS, MIGRATE Version 1.0 (https://www.nhgis.org/migrate; doi.org/10.18128/D052.V1 and "
           "doi.org/10.1038/s41467-025-68019-2)",
           "Moves from abroad are excluded. MIGRATE is modeled and is itself scaled to the survey's state-level flows, so the two are not fully independent.")


def extra_movers():
    t = pd.read_csv(C / "extra_movers.csv").query("control == 'none'").set_index(["sample", "origin"])
    order = [("same_county", "Same county", NAVY, "white"), ("other_county", "Elsewhere in the state", BLUE, "white"), ("other_state", "Another state", ORANGE, F.INK),
             ("abroad", "Another country", "#c9c9c9", F.INK)]
    rows = [("All movers, 2015-19", "all", "share_of_all_movers_2015_19_pct"), ("All neighborhoods", "all", "share_of_extra_pct"),
            ("Built little in the 2000s", "little built 2000-09", "share_of_extra_pct"), ("Built-up (1+ homes per acre)", "built-up", "share_of_extra_pct"),
            ("Most renters (top third)", "high renter share", "share_of_extra_pct"), ("Mostly added apartments", "mostly apartments added", "share_of_extra_pct")]
    ys = [0, 1.5, 2.5, 3.5, 4.5, 5.5]
    fig, ax = plt.subplots(figsize=(10, 7))
    for y, (_, s, col) in zip(ys, rows):
        left = 0
        for o, _, c, ink in order:
            v = t.loc[(s, o), col]
            ax.barh(y, v, left=left, color=c, height=.68, edgecolor="white", lw=1.5)
            ax.text(left + v / 2, y, f"{v:.0f}%", ha="center", va="center", color=ink, fontsize=10)
            left += v
    ax.set_yticks(ys, [r[0] for r in rows])
    ax.tick_params(axis="y", length=0, labelsize=10, labelcolor=F.INK)
    ax.text(0, .86, "Additional movers where housing was added:", fontsize=10, weight="bold", color=F.INK, va="center")
    ax.set_ylim(6.1, -1.1)
    ax.set_xlim(0, 100)
    ax.set_xticks([])
    ax.grid(False)
    ax.spines[:].set_visible(False)
    ax.legend([plt.Rectangle((0, 0), 1, 1, color=c) for *_, c, _ in order], [o[1] for o in order], frameon=False, loc="upper center", ncols=4,
              bbox_to_anchor=(.45, 1.04))
    finish(fig, "About half of the additional movers were already in the county",
           "Where people lived a year earlier: all movers, and the increase in movers that went along with new housing",
           "59,388 metropolitan-area census tracts in the top two rows (without tracts that lost over 20% of homes or grew over 200%), fewer below. The increase is the change in movers per year from 2006-10 to 2015-19 for each home added from 2010 to "
           "2020, compared with other tracts in the same metro.", "extra_movers.png",
           MOVED.format(years="2006-2010 and 2015-2019") + "; " + BUILT + "; 2006-2010 and 2015-2019 table B25024 - Units in Structure; " + RENT
           + ". U.S. Census Bureau, 2010 Gazetteer, tract land area (https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html)",
           "Survey estimates.", left=.24)


def before_after():
    t = pd.read_csv(C / "growth_group_levels.csv").query("from_another == 'state'").set_index(["sample", "period", "housing_growth"]).metro_adj.sort_index()
    groups = ["Under 5%", "+5-20%", "+20% or more"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 6.6), sharey=True)
    for ax, (s, title) in zip(axes, (("all", "All neighborhoods"), ("little built 2000-09", "Neighborhoods that built little in the 2000s"))):
        T.two_lines(ax, [[t[s, p, g] for g in groups] for p in ("2015-19", "2006-10")], [NAVY, LIGHT], ["2015-19", "2006-10, before the 2010s building"], groups, 28)
        ax.set_title(title, loc="left", fontsize=10.5, weight="bold", pad=10)
        ax.set_xlabel("Change in housing units, 2010 to 2020", color=F.MUTED, labelpad=8)
    axes[0].legend(frameon=False, loc="lower right")
    finish(fig, "Much of the gap was there first, and then it grew",
           "Share of movers who came from another state, Census Bureau survey, comparing neighborhoods within the same metro",
           "60,009 metropolitan-area census tracts on the left and 24,228 on the right, where under 5% of homes were built in 2000-09.", "before_after.png",
           MOVED.format(years="2006-2010 and 2015-2019") + "; " + BUILT)


def rent_renters():
    t = pd.read_csv(X / "survey_totals.csv").set_index(["tracts", "housing_growth"]).other_metro_metro_adj
    fig, axes = plt.subplots(1, 2, figsize=(11, 6.6), sharey=True)
    ticks = ["Shrank\nor flat", "+0-5%", "+5-\n10%", "+10-\n20%", "+20-\n50%", "+50%\nor more"]
    for ax, (k, title) in zip(axes, (("rent", "By median rent"), ("renter share", "By share of homes that are rented"))):
        for g, c in (("high", NAVY), ("middle", BLUE), ("low", LIGHT)):
            ax.plot(range(6), [t[f"{g} {k}", b] for b in T.BINS], color=c, lw=2, marker="o", ms=8, mec="white", mew=1.5, label={"high": "Highest", "middle": "Middle", "low": "Lowest"}[g] + " third")
        ax.set_xticks(range(6), ticks)
        ax.set_xlim(-.4, 5.4)
        ax.set_ylim(0, 40)
        ax.yaxis.set_major_formatter(pct)
        ax.set_title(title, loc="left", fontsize=10.5, weight="bold", pad=10)
        ax.set_xlabel("Change in housing units, 2010 to 2020", color=F.MUTED, labelpad=8)
        ax.legend(frameon=False, loc="lower right")
    finish(fig, "Expensive neighborhoods start higher; the link is strongest where most rent",
           "Share of movers who came from another metro area, Census Bureau survey, comparing neighborhoods within the same metro",
           "Metropolitan-area census tracts split into national thirds by median rent or renter share in 2006-10.", "rent_renters.png", METRO + "; " + RENT)


if __name__ == "__main__":
    both_sources()
    extra_movers()
    before_after()
    rent_renters()
