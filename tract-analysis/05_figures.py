"""Draw the two summary figures from output/*.csv."""
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from common import OUT

INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
SERIES = {"other_metro": ("#257de0", "From another metro area"),
          "far50": ("#f47230", "From more than 50 miles away"),
          "far100": ("#00b894", "From more than 100 miles away")}
SRC = ("Sources: IPUMS NHGIS, MIGRATE Version 1.0, 2011-2019 national files, flows between 2010 census block groups "
       "(https://www.nhgis.org/migrate; Agostini et al. 2026, doi.org/10.18128/D052.V1 and "
       "doi.org/10.1038/s41467-025-68019-2). U.S. Census Bureau, 2015-2019 American Community Survey 5-year estimates, "
       "table B25034 - Year Structure Built, and 2006-2010 5-year estimates, table B25001 - Housing Units "
       "(https://www2.census.gov/programs-surveys/acs/summary_file/). U.S. Census Bureau, 2010 Centers of Population by "
       "block group (https://www2.census.gov/geo/docs/reference/cenpop2010/) and September 2018 CBSA delineations "
       "(https://www2.census.gov/programs-surveys/metro-micro/).")
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK,
                     "axes.edgecolor": GRID, "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
                     "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "axes.axisbelow": True,
                     "xtick.major.size": 0, "ytick.major.size": 0})


def finish(fig, title, sub, note, name, bottom):
    fig.text(.06, .965, title, fontsize=14, weight="bold", va="top")
    fig.text(.06, .905, sub, fontsize=10, color=MUTED, va="top")
    fig.text(.06, .02, textwrap.fill("Notes: " + note, 150) + "\n" + textwrap.fill(SRC, 150),
             fontsize=7, color=MUTED, va="bottom", linespacing=1.35)
    fig.subplots_adjust(left=.07, right=.97, top=.80, bottom=bottom)
    fig.savefig(OUT / name, dpi=200, facecolor="white")
    plt.close(fig)


def fig_bins():
    b = pd.read_csv(OUT / "new_housing_bins.csv")
    fig, ax = plt.subplots(figsize=(10, 6.6))
    for k, (col, lab) in SERIES.items():
        t = b[b.outcome == k]
        ax.plot(t.bin, t.metro_adj, color=col, lw=2, marker="o", ms=8, mec="white", mew=1.5, label=lab)
        for i in (0, len(t) - 1):
            v = t.metro_adj.iloc[i]
            if k == "far50" and i == 0:
                continue            # same rounded value and position as other_metro
            dy = 9 if k == "other_metro" else -18
            ax.annotate(f"{v:.0f}%", (i, v), xytext=(0, dy), textcoords="offset points", ha="center")
    ax.set_ylim(0, 32)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.set_xlabel("Share of the tract's housing units built in 2010 or later", color=MUTED, labelpad=8)
    ax.legend(frameon=False, loc="lower right", bbox_to_anchor=(1, .04))
    finish(fig, "Tracts with more new housing draw more of their movers from elsewhere",
           "Share of in-movers by origin, 2010-2019, comparing tracts within the same metro area",
           "Metropolitan-area tracts with 200+ housing units in 2006-10. Movers are people who changed block group; moves "
           "from abroad are excluded. Each point is the mover-weighted average gap from the tract's own metro, added to "
           "the overall share. MIGRATE flows are modeled estimates.", "fig1_new_housing_bins.png", .29)


def fig_timing():
    t = pd.read_csv(OUT / "timing.csv")
    t = t[t.built == "2014on"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 6.6))
    panels = ((axes[0], ["log_movers"], "Number of in-movers: rises as it is built", "%"),
              (axes[1], ["other_metro_pct", "far50_pct"], "Outsider share: already higher before it was built", " pts"))
    for ax, ys, title, unit in panels:
        for y in ys:
            s = t[t.outcome == y].copy()
            if y == "log_movers":       # 100 x log points -> percent
                v = ["per_10pp", "ci_low", "ci_high"]
                s[v] = 100 * (np.exp(s[v] / 100) - 1)
            col, lab = SERIES[y[:-4]] if y != "log_movers" else (INK, "In-movers")
            ax.fill_between(s.year, s.ci_low, s.ci_high, color=col, alpha=.13, lw=0)
            ax.plot(s.year, s.per_10pp, color=col, lw=2, marker="o", ms=7, mec="white", mew=1.5, label=lab)
        ax.set_title(title, loc="left", fontsize=10.5, weight="bold", pad=10)
        ax.axvline(2013.5, color=MUTED, lw=1)
        ax.set_ylim(0, None)
        top = ax.get_ylim()[1]
        ax.set_ylim(0, top * 1.12)
        ax.text(2013.4, top * 1.1, "before", ha="right", va="top", color=MUTED, fontsize=9)
        ax.text(2013.6, top * 1.1, "after", ha="left", va="top", color=MUTED, fontsize=9)
        ax.yaxis.set_major_formatter(lambda v, _, u=unit: f"+{v:g}{u}" if v else "0")
        ax.set_xticks(range(2011, 2020, 2))
    axes[1].legend(frameon=False, loc="lower right", fontsize=9, bbox_to_anchor=(1.02, 0))
    finish(fig, "Outsiders were already coming to these tracts before the new housing was",
           "Difference associated with 10 more points of housing built in 2014 or later, by year of move",
           "Metro fixed effects, holding constant housing built 2010-13; shaded bands are 95% confidence intervals clustered "
           "by metro. Year is the end of each one-year move period. "
           "MIGRATE flows are modeled estimates.", "fig2_timing.png", .27)


if __name__ == "__main__":
    fig_bins()
    fig_timing()
