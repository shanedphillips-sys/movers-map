"""Charts for 11_more_checks.py, in output/more_checks/.

survey_before_after.png  share from another state in 2006-10 and 2015-19, by housing growth (ACS)
covid.png                share from another metro in 2015-19 and 2020-24, by share of homes built recently (ACS)
local_distance.png       how far movers came, by housing growth (MIGRATE)
leaving.png              share of residents who left each year, early and late in the decade (MIGRATE)
"""
from importlib import import_module

import matplotlib.pyplot as plt
import pandas as pd

from common import OUT, URL_ACS2024

P = import_module("09_extension_figures")
F, NAVY, BLUE, LIGHT, ORANGE, pct = P.F, P.NAVY, P.BLUE, P.LIGHT, P.ORANGE, P.pct
X = OUT / "more_checks"
BINS = ["Shrank or flat", "+0-5%", "+5-10%", "+10-20%", "+20-50%", "+50% or more"]
TICKS = ["Shrank\nor flat"] + BINS[1:]
GROWTH = "Change in the neighborhood's housing units, 2010 to 2020 Census"
SURVEY_NOTE = "Survey estimates of where people lived one year earlier; moves from abroad are excluded."
CBSA = "U.S. Census Bureau, September 2018 CBSA delineations (https://www2.census.gov/programs-surveys/metro-micro/).{rent}"


def two_lines(ax, ys, colors, labels, ticks, ax_top):
    ax.set_ylim(0, ax_top)
    ys = [list(y) for y in ys]
    for k, (y, col, lab) in enumerate(zip(ys, colors, labels)):
        ax.plot(range(len(y)), y, color=col, lw=2, marker="o", ms=8, mec="white", mew=1.5, label=lab)
        for i in (0, len(y) - 1):
            gap = y[i] - ys[1 - k][i]                      # push labels apart where the two lines are close
            dy = 0 if abs(gap) > .06 * ax_top else 6 if gap > 0 else -6
            ax.annotate(f"{y[i]:.0f}%", (i, y[i]), xytext=(-10 if i == 0 else 10, dy), textcoords="offset points",
                        ha="right" if i == 0 else "left", va="center", fontsize=10)
    ax.set_xlim(-.4, len(ticks) - .6)
    ax.set_xticks(range(len(ticks)), ticks)
    ax.yaxis.set_major_formatter(pct)


def finish(fig, title, sub, note, name, src=None, note2=None, **kw):
    keep = F.SRC, F.NOTE
    if src:
        F.SRC, F.NOTE = src, note2
    F.finish(fig, title, sub, note, X / name, 2.2, **kw)
    F.SRC, F.NOTE = keep


def survey_before_after():
    t = pd.read_csv(X / "acs_timing_levels.csv").query("from_another == 'state'").set_index(["when", "housing_growth"]).metro_adj
    fig, ax = plt.subplots(figsize=(10, 6.6))
    two_lines(ax, [t["after"].loc[BINS], t["before"].loc[BINS]], [NAVY, LIGHT], ["2015-19", "2006-10, before the 2010s building"], TICKS, 28)
    ax.set_xlabel(GROWTH, color=F.MUTED, labelpad=8)
    ax.legend(frameon=False, loc="lower right")
    finish(fig, "Most of the difference was there before the housing was built",
           "Share of movers who came from another state, Census Bureau survey, comparing neighborhoods within the same metro",
           "60,009 metropolitan-area census tracts. Each point is the average gap from the metro average, weighted by movers, added to the "
           "overall share for that period.", "survey_before_after.png",
           "Sources: U.S. Census Bureau, 2006-2010 and 2015-2019 American Community Survey 5-year estimates, table B07003 - Geographical "
           "Mobility in the Past Year by Sex for Current Residence, by tract (https://www2.census.gov/programs-surveys/acs/summary_file/2010/ "
           "and /2019/). {housing} " + CBSA, SURVEY_NOTE)


def covid():
    t = pd.read_csv(X / "acs_levels.csv").query("recent_housing != 'All'")
    order = list(dict.fromkeys(t.recent_housing))
    t = t.set_index(["survey", "recent_housing"]).other_metro_adj
    fig, ax = plt.subplots(figsize=(10, 6.6))
    two_lines(ax, [t["2020-24"].loc[order], t["2015-19"].loc[order]], [ORANGE, BLUE], ["2020-24", "2015-19"], order, 40)
    ax.set_xlabel("Share of the neighborhood's homes built recently (since 2020, or since 2014 for 2015-19)", color=F.MUTED, labelpad=8)
    ax.legend(frameon=False, loc="lower right")
    finish(fig, "After COVID, outsiders increased most where little was built",
           "Share of movers who came from another metro area, Census Bureau survey, comparing neighborhoods within the same metro",
           "60,089 metropolitan-area census tracts in 2015-19 and 69,215 in 2020-24, each with 200+ homes. Tract and metro boundaries differ "
           "between the two surveys; the share from another state, which metro boundaries do not affect, shows the same pattern.", "covid.png",
           "Sources: U.S. Census Bureau, 2015-2019 and 2020-2024 American Community Survey 5-year estimates, tables B07201 - Geographical "
           "Mobility in the Past Year for Current Residence, Metropolitan Statistical Area Level, and B25034 - Year Structure Built, by tract "
           f"(https://www2.census.gov/programs-surveys/acs/summary_file/2019/prototype/5YRData/ and {URL_ACS2024}/). "
           "U.S. Census Bureau, September 2018 and July 2023 CBSA delineations (https://www2.census.gov/programs-surveys/metro-micro/).", SURVEY_NOTE)


def local_distance():
    t = pd.read_csv(X / "local_distance.csv").query("share_of == 'movers'").pivot(index="housing_growth", columns="miles", values="pct").loc[BINS]
    parts = [("Within 5 miles", t[5], NAVY, "white"), ("5-10 miles", t[10] - t[5], BLUE, "white"), ("10-25 miles", t[25] - t[10], LIGHT, F.INK),
             ("Over 25 miles", 100 - t[25], "#c9c9c9", F.INK)]
    fig, ax = plt.subplots(figsize=(10, 6.6))
    base = pd.Series(0.0, index=BINS)
    for lab, v, col, ink in parts:
        ax.bar(range(6), v, bottom=base, color=col, width=.62, label=lab, edgecolor="white", lw=1.5)
        for i, (y, h) in enumerate(zip(base, v)):
            ax.text(i, y + h / 2, f"{h:.0f}%", ha="center", va="center", color=ink, fontsize=10)
        base = base + v
    ax.set_ylim(0, 116)
    ax.set_yticks(range(0, 101, 20))
    ax.yaxis.set_major_formatter(pct)
    ax.set_xticks(range(6), TICKS)
    ax.set_xlabel(GROWTH, color=F.MUTED, labelpad=8)
    ax.legend(frameon=False, loc="upper center", ncols=4)
    finish(fig, "Most movers didn't come far", "Share of people moving into a neighborhood by how far away they lived, 2010-2019",
           "60,082 metropolitan-area census tracts. Straight-line miles between block group centers. Moves within a block group are not "
           "counted, so very short moves are understated. Simple totals.", "local_distance.png")


def leaving():
    t = pd.read_csv(X / "leaving_levels.csv").query("outcome == 'left'").set_index(["sample", "period", "housing_growth"]).metro_adj.sort_index()
    fig, axes = plt.subplots(1, 2, figsize=(11, 6.6), sharey=True)
    for ax, (s, title) in zip(axes, (("all", "All neighborhoods"), ("high renter share", "High-renter neighborhoods"))):
        two_lines(ax, [t[s, "early"].loc[BINS], t[s, "late"].loc[BINS]], [LIGHT, NAVY], ["2011-13", "2017-19"],
                  ["Shrank\nor flat", "+0-5%", "+5-\n10%", "+10-\n20%", "+20-\n50%", "+50%\nor more"], 20)
        ax.set_title(title, loc="left", fontsize=10.5, weight="bold", pad=10)
        ax.set_xlim(-.7, 5.7)
        ax.set_yticks(range(0, 21, 5))
        ax.set_xlabel("Change in housing units, 2010 to 2020", color=F.MUTED, labelpad=8)
    axes[0].legend(frameon=False, loc="lower right")
    finish(fig, "Fewer people left over time, but the drop was smaller where housing grew",
           "Share of residents who moved out each year, comparing neighborhoods within the same metro",
           "60,082 metropolitan-area census tracts; high-renter is the top third by renter share, 2006-10. Includes people who arrived "
           "recently, so this is not a measure of displacement.", "leaving.png", rent=F.RENT["renter_share"])


if __name__ == "__main__":
    survey_before_after()
    covid()
    local_distance()
    leaving()
