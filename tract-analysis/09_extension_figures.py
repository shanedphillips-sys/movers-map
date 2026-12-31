"""Charts for 08_extensions.py, in output/extensions/.

income.png             income of newcomers, local movers and people who stayed, by housing growth
before_and_after.png   outsider share before and after 2014, all neighborhoods and those that built little earlier
places.png             the main result by region, metro size and metro growth
metro_thirds.png       outsider share each year in slow-, middle- and fast-growing metros
"""
import importlib.util
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from common import OUT

spec = importlib.util.spec_from_file_location("figures", Path(__file__).with_name("05_figures.py"))
F = importlib.util.module_from_spec(spec)
spec.loader.exec_module(F)
F.SAMPLE = "all"
X = OUT / "extensions"
NAVY, BLUE, LIGHT, ORANGE = "#0e3d7e", "#257de0", "#84b9f3", "#f47230"
YB = ("U.S. Census Bureau, 2015-2019 American Community Survey 5-year estimates, table B25034 - Year Structure Built, by tract "
      "(https://www2.census.gov/programs-surveys/acs/summary_file/2019/prototype/5YRData/acsdt5y2019-b25034.dat).")
pct = lambda v, _: f"{v:.0f}%"


def income():
    t = pd.read_csv(X / "income_levels.csv").query("tracts == 'all' and housing_growth != 'All'")
    bins = ["Shrank or flat", "+0-5%", "+5-10%", "+10-20%", "+20-50%", "+50% or more"]
    fig, ax = plt.subplots(figsize=(10, 6.6))
    for g, col, lab in (("stayed", NAVY, "Did not move in the past year"), ("other_state", ORANGE, "Moved from another state"),
                        ("same_county", BLUE, "Moved within the same county")):
        s = t[t.moved_from == g].set_index("housing_growth").loc[bins].pct_75k_metro_adj
        ax.plot(range(6), s, color=col, lw=2, marker="o", ms=8, mec="white", mew=1.5, label=lab)
        for i in (0, 5):
            ax.annotate(f"{s.iloc[i]:.0f}%", (i, s.iloc[i]), xytext=(-10 if i == 0 else 10, 0), textcoords="offset points",
                        ha="right" if i == 0 else "left", va="center", fontsize=10)
    ax.set_ylim(0, 30)
    ax.set_xlim(-.4, 5.4)
    ax.yaxis.set_major_formatter(pct)
    ax.set_xticks(range(6), ["Shrank\nor flat"] + bins[1:])
    ax.set_xlabel("Change in the neighborhood's housing units, 2010 to 2020 Census", color=F.MUTED, labelpad=8)
    ax.legend(frameon=False, loc="upper left", title="Where they lived a year earlier", alignment="left")
    keep = F.SRC, F.NOTE
    F.NOTE = "Survey estimates; each point pools thousands of tracts, or about 1,900 in the fastest-growing group."
    F.SRC = ("Sources: U.S. Census Bureau, 2015-2019 American Community Survey 5-year estimates, table B07010 - Geographical Mobility "
             "in the Past Year by Individual Income in the Past 12 Months (in 2019 Inflation-Adjusted Dollars), by tract "
             "(https://www2.census.gov/programs-surveys/acs/summary_file/2019/prototype/5YRData/acsdt5y2019-b07010.dat). {housing} "
             "U.S. Census Bureau, September 2018 CBSA delineations (https://www2.census.gov/programs-surveys/metro-micro/).{rent}")
    F.finish(fig, "Incomes are higher in growing neighborhoods, and not just among newcomers",
             "Share of residents age 15+ with personal income of $75,000 or more, 2015-19, comparing neighborhoods within the same metro",
             "60,081 metropolitan-area census tracts with 200+ housing units in 2010. Income is personal, not household. Each point is the "
             "average gap from the metro average, weighted by people, added to the overall share.", X / "income.png", 2.2)
    F.SRC, F.NOTE = keep


def before_and_after():
    t = pd.read_csv(X / "clean_timing.csv").query("outcome == 'other_metro'")
    fig, ax = plt.subplots(figsize=(10, 6.6))
    for g, col, lab in (("quiet before 2014", ORANGE, "Neighborhoods with little building, 2000-2013"), ("all", BLUE, "All neighborhoods")):
        s = t[t["sample"] == g].sort_values("year")
        ax.fill_between(s.year, s.ci_low, s.ci_high, color=col, alpha=.15, lw=0)
        ax.plot(s.year, s.estimate, color=col, lw=2, marker="o", ms=8, mec="white", mew=1.5, label=lab)
    ax.axvspan(2013.5, 2019.4, color="#f3f3f3", zorder=0)
    ax.text(2013.6, .15, "Homes going up", color=F.MUTED, fontsize=9.5)
    ax.text(2013.4, .15, "Before", color=F.MUTED, fontsize=9.5, ha="right")
    ax.set_ylim(0, 5.5)
    ax.set_xlim(2010.6, 2019.4)
    ax.set_xticks(range(2011, 2020))
    ax.yaxis.set_major_formatter(lambda v, _: f"+{v:.0f}" if v else "0")
    ax.set_xlabel("Year of move", color=F.MUTED, labelpad=8)
    ax.legend(frameon=False, loc="upper right")
    F.finish(fig, "Outsiders were already coming before the new homes were built",
             "Extra percentage points of movers from another metro, per 10 points of a neighborhood's housing built in 2014 or later",
             "Compared with other neighborhoods in the same metro, holding constant housing built 2010-13. Little building means less than 5% "
             "of 2015-19 homes built in 2000-09 and less than 2% in 2010-13 (21,407 tracts). Shaded bands are 95% confidence intervals.",
             X / "before_and_after.png", 2.2, housing=YB)


def places():
    t = pd.read_csv(X / "places.csv").query("outcome == 'other_metro'").set_index("group")
    rows = [("All metros", "All metros"), None, ("Northeast",) * 2, ("Midwest",) * 2, ("South",) * 2, ("West",) * 2, None,
            ("Under 100k homes", "Metros under 100,000 homes"), ("100k-400k homes", "100,000-400,000"),
            ("400k-1M homes", "400,000-1 million"), ("1M+ homes", "Over 1 million"), None,
            ("Slow-growing", "Slow-growing metros"), ("Middle", "Middle"), ("Fast-growing", "Fast-growing")]
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 7.4), sharey=True)
    ys = []
    for i, r in enumerate(rows):
        if r is None:
            continue
        y, s = -i, t.loc[r[0]]
        ys.append((y, r[1]))
        col = NAVY if i == 0 else BLUE
        a.plot([s.ci_low, s.ci_high], [y, y], color=col, lw=2, solid_capstyle="round")
        a.plot(s.estimate, y, "o", ms=8, color=col, mec="white", mew=1.5)
        b.plot(s.same_metro_pct_in_20pct_growth, y, "o", ms=8, color=col, mec="white", mew=1.5)
        b.text(s.same_metro_pct_in_20pct_growth + 2.5, y, f"{s.same_metro_pct_in_20pct_growth:.0f}%", va="center", fontsize=10)
    a.set_yticks(*zip(*ys))
    a.tick_params(axis="y", labelcolor=F.INK)
    for ax in (a, b):
        ax.grid(axis="y", visible=False)
        ax.grid(axis="x", visible=True)
    a.set_xlim(0, 2.5)
    a.set_xticks([0, .5, 1, 1.5, 2, 2.5], ["0", "+0.5", "+1", "+1.5", "+2", "+2.5"])
    b.set_xlim(0, 100)
    b.xaxis.set_major_formatter(pct)
    a.set_title("Extra share of movers from another metro\nper 10% growth in housing", loc="left", fontsize=10.5, weight="bold", pad=10)
    b.set_title("Movers who came from the same metro,\nneighborhoods that grew 20% or more", loc="left", fontsize=10.5, weight="bold", pad=10)
    a.set_xlabel("Percentage points", color=F.MUTED, labelpad=8)
    b.set_xlabel("Share of movers", color=F.MUTED, labelpad=8)
    F.finish(fig, "The pattern looks similar all over the country",
             "Movers into metropolitan neighborhoods, 2010-2019, by region, metro size and metro housing growth",
             "60,082 census tracts in 384 metros. Left: comparisons within the same metro, with 95% confidence intervals. Metro size is 2010 "
             "homes; growth groups are equal thirds of metros by change in homes, 2010-2020 (cutoffs 3.7% and 8.3%). Metros that cross "
             "regions count where most of their homes are.", X / "places.png", 2.2, left=.22)


def metro_thirds():
    t = pd.read_csv(X / "metro_thirds.csv").query("sample == 'all metros'")
    fig, ax = plt.subplots(figsize=(10, 6.6))
    for g, col, lab in (("Fast-growing", NAVY, "Fast-growing metros"), ("Middle", BLUE, "Middle"), ("Slow-growing", LIGHT, "Slow-growing metros")):
        s = t[t.third == g].sort_values("year")
        ax.plot(s.year, s.other_metro, color=col, lw=2, marker="o", ms=8, mec="white", mew=1.5, label=lab)
        for i in (() if g == "Middle" else (0, -1)):      # its labels would touch the others
            ax.annotate(f"{s.other_metro.iloc[i]:.0f}%", (s.year.iloc[i], s.other_metro.iloc[i]), xytext=(-10 if i == 0 else 10, 0),
                        textcoords="offset points", ha="right" if i == 0 else "left", va="center", fontsize=10)
    ax.set_ylim(0, 32)
    ax.set_xlim(2010.5, 2019.5)
    ax.set_xticks(range(2011, 2020))
    ax.yaxis.set_major_formatter(pct)
    ax.set_xlabel("Year of move", color=F.MUTED, labelpad=8)
    ax.legend(frameon=False, loc="lower right")
    F.finish(fig, "Fast-growing metros started the decade with more outsiders",
             "Share of movers who came from another metro area, by how much the whole metro's housing grew, 2010 to 2020",
             "384 metropolitan areas in equal thirds by change in homes, 2010-2020 (cutoffs 3.7% and 8.3%). Simple totals.",
             X / "metro_thirds.png", 2.2)


if __name__ == "__main__":
    income()
    before_and_after()
    places()
    metro_thirds()
