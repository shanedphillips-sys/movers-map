"""Draw the figures: national, then one set per rent group, then the rent groups side by side.

output/fig1-3            all metro-area tracts
output/metro_rent/       same charts for metros in the low / middle / high third by median gross rent
output/tract_rent/       same charts for tracts in the low / middle / high third by median gross rent
output/metro_rent_growth/, output/tract_rent_growth/   the same by growth in median gross rent
output/renter_share/     the same by renters as a share of occupied homes, 2006-10 (all-tract sample only)
output/fig4_by_rent.png, fig5_by_rent_growth.png, fig7_by_renter_share.png   the comparisons across groups

python 05_figures.py --sample precise    the same set for tracts with precise rents, in output/precise_rents/,
                                         plus fig6_cutoffs.png: results at other margin-of-error cutoffs
"""
import argparse
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from common import MAX_RENT_MOE_PCT, RENT_GROUPS, SAMPLES, sample_paths

INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
SERIES = {"other_metro": ("#257de0", "From another metro area"),
          "far50": ("#f47230", "From more than 50 miles away"),
          "far100": ("#00b894", "From more than 100 miles away")}
SRC = ("Sources: IPUMS NHGIS, MIGRATE Version 1.0, 2011-2019 national files, flows between 2010 census block groups "
       "(https://www.nhgis.org/migrate; Agostini et al. 2026, doi.org/10.18128/D052.V1 and "
       "doi.org/10.1038/s41467-025-68019-2). {housing} U.S. Census Bureau, 2010 Centers of Population by block group "
       "(https://www2.census.gov/geo/docs/reference/cenpop2010/) and September 2018 CBSA delineations "
       "(https://www2.census.gov/programs-surveys/metro-micro/).{rent}")
CENSUS = ("U.S. Census Bureau, 2010 and 2020 Census Redistricting Data (P.L. 94-171), table H1 - Occupancy Status, total "
          "housing units (https://www2.census.gov/census_2010/01-Redistricting_File--PL_94-171/ and "
          "https://www2.census.gov/programs-surveys/decennial/2020/data/), with 2020 blocks put on 2010 tracts using IPUMS "
          "NHGIS Geographic Crosswalks (https://www.nhgis.org/geographic-crosswalks).")
ACS = ("U.S. Census Bureau, 2015-2019 American Community Survey 5-year estimates, table B25034 - Year Structure Built "
       "(https://www2.census.gov/programs-surveys/acs/summary_file/2019/).")
RENT = {"all": "",
        "metro_rent": " Rent: U.S. Census Bureau, 2015-2019 ACS 5-year estimates, table B25064 - Median Gross Rent, by "
                      "metropolitan area (https://www2.census.gov/programs-surveys/acs/summary_file/2019/).",
        "tract_rent": " Rent: U.S. Census Bureau, 2006-2010 ACS 5-year estimates, table B25064 - Median Gross Rent, by "
                      "tract (https://www2.census.gov/programs-surveys/acs/summary_file/2010/)."}
_BOTH = (" Rent growth: U.S. Census Bureau, 2006-2010 and 2015-2019 ACS 5-year estimates, table {} "
         "(https://www2.census.gov/programs-surveys/acs/summary_file/2010/ and /2019/).")
RENT["metro_rent_growth"] = _BOTH.format("B25063 - Gross Rent, tracts summed to metropolitan areas")
RENT["tract_rent_growth"] = _BOTH.format("B25064 - Median Gross Rent, by tract")
RENT["renter_share"] = (" Renter share: U.S. Census Bureau, 2006-2010 ACS 5-year estimates, table B25003 - Tenure, by tract "
                        "(https://www2.census.gov/programs-surveys/acs/summary_file/2010/).")
NOISY = "Tract rent growth has a typical margin of error of about {:.0f} percentage points, so {} tracts are in the wrong group."
PRECISE_SUB = "; tracts with precise rents"
PRECISE_NOTE = (f" Only tracts whose median gross rent has a margin of error of {MAX_RENT_MOE_PCT}% or less in both the "
                "2006-10 and 2015-19 ACS.")
PRECISE_RENT = (" Margins of error: U.S. Census Bureau, 2006-2010 and 2015-2019 ACS 5-year estimates, table B25064 - Median "
                "Gross Rent, by tract (https://www2.census.gov/programs-surveys/acs/summary_file/2010/ and /2019/).")
NOTE = ("Movers are people who changed block group; moves from abroad are excluded. MIGRATE flows are modeled estimates.")
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK,
                     "axes.edgecolor": GRID, "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
                     "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "axes.axisbelow": True,
                     "xtick.major.size": 0, "ytick.major.size": 0})


def finish(fig, title, sub, note, path, bottom, housing=CENSUS, rent="", width=150, left=.07):
    if SAMPLE == "precise":
        sub += PRECISE_SUB
        if "B25064 - Median Gross Rent, by tract (https://www2.census.gov/programs-surveys/acs/summary_file/2010/ and" not in rent:
            rent += PRECISE_RENT
    text = (textwrap.fill("Notes: " + note + " " + NOTE, width) + "\n"
            + textwrap.fill(SRC.format(housing=housing, rent=rent), width))
    # Room for the notes below the axis labels; the figure grows so the plot keeps its size.
    has_xlabel = any(ax.get_xlabel() for ax in fig.axes)
    need = .15 + .133 * (text.count("\n") + 1) + (.62 if has_xlabel else .35)
    grow = max(0, need - bottom)
    bottom += grow
    h = fig.get_figheight() + grow
    fig.set_figheight(h)
    fig.text(.06, 1 - .25 / h, title, fontsize=14, weight="bold", va="top")
    fig.text(.06, 1 - .64 / h, sub, fontsize=10, color=MUTED, va="top")
    fig.text(.06, .1 / h, text, fontsize=7, color=MUTED, va="bottom", linespacing=1.35)
    fig.subplots_adjust(left=left, right=.97, top=1 - 1.35 / h, bottom=bottom / h)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=170, facecolor="white")
    plt.close(fig)


def pick(df, k, g):
    return df[(df.grouping == k) & (df.rent_group == g)]


def fig_bins(b, who, note, rent, path):
    fig, ax = plt.subplots(figsize=(10, 7.2))
    for k, (col, lab) in SERIES.items():
        t = b[(b.outcome == k) & (b.tracts >= 30)]
        ax.plot(t.bin, t.metro_adj, color=col, lw=2, marker="o", ms=8, mec="white", mew=1.5, label=lab)
    ax.set_ylim(0, 35)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.set_xlabel("Change in the tract's housing units, 2010 to 2020 Census", color=MUTED, labelpad=8)
    ax.legend(frameon=False, loc="lower right", bbox_to_anchor=(1, .04))
    finish(fig, f"Housing growth and where movers come from{who}",
           "Share of in-movers by origin, 2010-2019, comparing tracts within the same metro area",
           note + " Each point is the mover-weighted average gap from the tract's own metro, added to the group's "
           "overall share.", path, 2.4, rent=rent)


def fig_timing(t, who, note, rent, path):
    t = t[t.built == "2014on"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 6.8))
    panels = ((axes[0], ["log_movers"], "Number of in-movers", "%",
               125 if SAMPLE == "precise" else 115),
              (axes[1], ["other_metro_pct", "far50_pct"], "Share of in-movers from elsewhere", " pts",
               11 if SAMPLE == "precise" else 8.5))
    for ax, ys, title, unit, top in panels:
        for y in ys:
            s = t[t.outcome == y].copy()
            if y == "log_movers":       # 100 x log points -> percent
                v = ["per_10pp", "ci_low", "ci_high"]
                s[v] = 100 * (np.exp(s[v] / 100) - 1)
            col, lab = SERIES[y[:-4]] if y != "log_movers" else (INK, "In-movers")
            ax.fill_between(s.year, s.ci_low, s.ci_high, color=col, alpha=.13, lw=0)
            ax.plot(s.year, s.per_10pp, color=col, lw=2, marker="o", ms=7, mec="white", mew=1.5, label=lab)
        ax.set_title(title, loc="left", fontsize=10.5, weight="bold", pad=10)
        ax.axhline(0, color=MUTED, lw=.8)
        ax.axvline(2013.5, color=MUTED, lw=1)
        ax.set_ylim(-1.4 if top < 50 else -.07 * top, top)        # same scale in every rent group
        ax.text(2013.4, top, "before", ha="right", va="top", color=MUTED, fontsize=9)
        ax.text(2013.6, top, "after", ha="left", va="top", color=MUTED, fontsize=9)
        ax.yaxis.set_major_formatter(lambda v, _, u=unit: f"{v:+g}{u}" if v else "0")
        ax.set_xticks(range(2011, 2020, 2))
    axes[1].legend(frameon=False, loc="upper right", fontsize=9, bbox_to_anchor=(1.02, 1.02))
    finish(fig, f"Before and after new housing was built{who}",
           "Difference associated with 10 more points of housing built in 2014 or later, by year of move",
           note + " Metro fixed effects, holding constant housing built 2010-13; bands are 95% confidence intervals "
           "clustered by metro. Year is the end of each one-year move period. Uses the ACS because the Census does not "
           "date construction within the decade.", path, 1.75, housing=ACS, rent=rent)


def fig_scatter(d, who, note, rent, path):
    """One dot per tract, one panel per origin measure, with the average at each growth level."""
    x, lim = "dec_growth_pct", (-30, 100)
    shown = d[d[x].between(*lim)]
    fig, axes = plt.subplots(1, 3, figsize=(13, 7.2), sharey=True)
    corr = {}
    for ax, (k, (col, lab)) in zip(axes, SERIES.items()):
        y = k + "_pct"
        ax.scatter(shown[x], shown[y], s=2.5, color=col, alpha=min(.25, .05 * (60000 / len(d)) ** .5), lw=0,
                   rasterized=True)
        # Average line: mover-weighted mean in 20 equal-sized groups of tracts (ties kept together).
        g = shown.groupby(pd.qcut(shown[x], 20, duplicates="drop"), observed=True)
        ax.plot(g[x].median(), 100 * g[k].sum() / g.movers.sum(), color=INK, lw=2, marker="o", ms=5,
                mec="white", mew=1)
        corr[k] = d[x].corr(d[y], method="spearman")
        ax.set_title(lab, loc="left", fontsize=10.5, weight="bold", pad=22)
        ax.text(0, 1.02, f"rank correlation {corr[k]:.2f}", transform=ax.transAxes, color=MUTED, fontsize=9)
        ax.axvline(0, color=MUTED, lw=.8)
        ax.set_xlim(*lim)
        ax.set_ylim(0, 100)
        ax.set_xticks([-25, 0, 25, 50, 75, 100])
        ax.tick_params(axis="x", pad=7)
        ax.xaxis.set_major_formatter(lambda v, _: f"{v:+.0f}%" if v else "0%")
        ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    axes[1].set_xlabel("Change in the tract's housing units, 2010 to 2020 Census", color=MUTED, labelpad=8)
    finish(fig, f"Housing growth and where movers come from, tract by tract{who}",
           "Share of each tract's in-movers by origin, 2010-2019. Each dot is one census tract; black line is the average",
           f"{note} {len(d) - len(shown):,} tracts that lost more than 30% or grew more than 100% are not shown but are "
           "in the correlations. Black points are mover-weighted averages of up to 20 equal-sized groups of tracts. Not "
           "adjusted for metro area.", path, 2.0, rent=rent, width=200)
    return corr


def fig_compare(b, word, by, metro, tract, title, note, name):
    """word, by: short and full names of what the groups rank; metro, tract: grouping names (metro may be None)."""
    rows = ((tract, f"Tracts by {word}, nationally"), (tract + "_in_metro", f"Tracts by {word}, within own metro"))
    if metro:
        rows = ((metro, f"Metros by {word}"),) + rows
    shades = dict(zip(RENT_GROUPS, ("#84b9f3", "#257de0", "#0e3d7e")))      # one hue: ordered groups
    fig, axes = plt.subplots(len(rows), 3, figsize=(12.5, 3.65 + 2.95 * len(rows)), sharex=True, sharey=True)
    for i, (k, rlab) in enumerate(rows):
        for ax, (c, (_, clab)) in zip(axes[i], SERIES.items()):
            for g in RENT_GROUPS:
                t = pick(b, k, g)
                t = t[(t.outcome == c) & (t.tracts >= 30)]
                ax.plot(t.bin, t.metro_adj, color=shades[g], lw=2, marker="o", ms=6, mec="white", mew=1,
                        label=f"{g.capitalize()} {word}")
            ax.set_title(f"{rlab}\n{clab}", loc="left", fontsize=9.5, weight="bold")
            ax.set_ylim(0, 35)
            ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
            ax.set_xticks(range(7), ["Lost\n5%+", "Lost\n0-5%", "+0-5%", "+5-\n10%", "+10-\n20%", "+20-\n50%", "+50%\nor more"],
                          fontsize=8)
    axes[0, 0].legend(frameon=False, loc="lower right", fontsize=9)
    axes[-1, 1].set_xlabel("Change in the tract's housing units, 2010 to 2020 Census", color=MUTED, labelpad=8)
    fig.subplots_adjust(hspace=.3)
    finish(fig, title,
           "Share of in-movers by origin, 2010-2019, within the same metro area, by " + by,
           f"Metropolitan-area tracts with 200+ housing units in 2010.{EXTRA} Groups are equal "
           + ("thirds of metros (top row) or of tracts (other rows)" if metro else "thirds of tracts") + ". Each point is the mover-weighted average gap from the metro average for tracts in the "
           "same group, added to the group's overall share." + note, OUT / name, 2.3,
           rent=(RENT[metro] if metro else "") + RENT[tract], width=190)


def fig_cutoffs(s, path):
    """Within-metro slope for each rent-growth third as the margin-of-error limit tightens."""
    s = s[s.max_moe_pct.isin(["none", "20", "15", "10", "7.5"])]
    shades = dict(zip(RENT_GROUPS, ("#84b9f3", "#257de0", "#0e3d7e")))
    fig, axes = plt.subplots(2, 3, figsize=(12.5, 9.6), sharex=True, sharey=True)
    for i, (k, rlab) in enumerate((("metro_rent_growth", "Metros by rent growth"),
                                   ("tract_rent_growth", "Tracts by rent growth, nationally"))):
        for ax, (c, (_, clab)) in zip(axes[i], SERIES.items()):
            for j, g in enumerate(RENT_GROUPS):
                t = s[(s.grouping == k) & (s.outcome == c) & (s.rent_group == g)]
                pos = np.arange(len(t)) + (j - 1) * .2
                ax.vlines(pos, t.ci_low, t.ci_high, color=shades[g], lw=2, alpha=.55)
                ax.plot(pos, t.pp_per_10pp_housing, color=shades[g], lw=0, marker="o", ms=7, mec="white", mew=1,
                        label=f"{g.capitalize()} rent growth")
            ax.set_title(f"{rlab}\n{clab}", loc="left", fontsize=9.5, weight="bold")
            ax.set_ylim(0, 2.6)
            ax.yaxis.set_major_formatter(lambda v, _: f"+{v:g} pts" if v else "0")
            ax.set_xticks(range(len(t)), ["No limit" if m == "none" else f"\u00b1{m}%" for m in t.max_moe_pct])
    axes[0, 2].legend(frameon=False, loc="upper right", fontsize=9)
    axes[1, 1].set_xlabel("Largest margin of error allowed in a tract's median rent, in both surveys", color=MUTED, labelpad=8)
    fig.subplots_adjust(hspace=.3)
    n = s[(s.grouping == "metro_rent_growth") & (s.outcome == "far50") & (s.rent_group == "high minus low")].n_tracts
    global SAMPLE
    SAMPLE = "all"          # this figure compares samples, so it takes neither subtitle nor note
    finish(fig, "The rent-growth results at different margin-of-error limits",
           "Difference in the share of in-movers by origin associated with 10% more housing, within the same metro area",
           "Metropolitan-area tracts with 200+ housing units in 2010. Tracts at each limit, left to right: "
           + ", ".join(f"{v:,}" for v in n) + ". Tract groups are equal thirds redrawn at each limit; metro groups are fixed. "
           "Bars are 95% confidence intervals clustered by metro.", path, 1.95,
           rent=RENT["metro_rent_growth"] + RENT["tract_rent_growth"], width=190)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", choices=SAMPLES, default="all")
    SAMPLE = ap.parse_args().sample
    EXTRA = PRECISE_NOTE if SAMPLE == "precise" else ""
    OUT, tract_file = sample_paths(SAMPLE)
    b, t = pd.read_csv(OUT / "growth_bins.csv"), pd.read_csv(OUT / "timing.csv")
    d = pd.read_csv(tract_file, dtype={"tract": str})
    NOISY = NOISY.format(d.tract_rent_growth_moe.median(), "some" if SAMPLE == "precise" else "many")
    info = pd.read_csv(OUT / "rent_groups.csv").set_index(["grouping", "rent_group"])
    corr = []
    for k, g in [("all", "all")] + [(k, g) for k in ("metro_rent", "tract_rent", "metro_rent_growth", "tract_rent_growth")
                                   + (("renter_share",) if SAMPLE == "all" else ())
                                   for g in RENT_GROUPS]:
        q = info.loc[(k, g)]
        note = f"{q.tracts:,.0f} metropolitan-area tracts with 200+ housing units in 2010.{EXTRA}"
        if k == "all":
            who, sub, stem = "", d, ""
        else:
            unit, growth = "metros" if k.startswith("metro") else "tracts", k.endswith("growth")
            who = f": {unit} with {g} rent growth" if growth else f": {g}-rent {unit}"
            sub, stem = d[d[k] == g], f"{k}/{g}_"
            note += (f" {q.metros:.0f} metros" if unit == "metros" else " Tracts") + \
                    (f" with nominal growth in median gross rent of {q.min_value:.0f}% to {q.max_value:,.0f}%, "
                     "2006-10 to 2015-19." if growth else
                     f" with median gross rent of \\${q.min_value:,.0f} to " +
                     ("\\$2,000+." if q.max_value == 2001 else f"\\${q.max_value:,.0f}."))
            if k == "renter_share":
                who = f": tracts with a {g} renter share"
                note = (f"{q.tracts:,.0f} metropolitan-area tracts with 200+ housing units in 2010, where renters were "
                        f"{q.min_value:.0f}% to {q.max_value:.0f}% of occupied homes in 2006-10.")
            if k == "tract_rent_growth":
                note += " " + NOISY
        fig_bins(pick(b, k, g), who, note, RENT[k], OUT / f"{stem}fig1_growth_bins.png")
        fig_timing(pick(t, k, g), who, note, RENT[k], OUT / f"{stem}fig2_timing.png")
        corr.append({"grouping": k, "rent_group": g, "tracts": len(sub),
                     **fig_scatter(sub, who, note, RENT[k], OUT / f"{stem}fig3_scatter.png")})
    fig_compare(b, "rent", "median gross rent", "metro_rent", "tract_rent",
                "High-rent tracts draw many outsiders even where little is built", "",
                "fig4_by_rent.png")
    fig_compare(b, "rent growth", "growth in median gross rent, 2006-10 to 2015-19", "metro_rent_growth",
                "tract_rent_growth", "The link to housing growth shows up at every level of rent growth",
                " " + NOISY, "fig5_by_rent_growth.png")
    if SAMPLE == "all":
        fig_compare(b, "renter share", "renters as a share of occupied homes, 2006-10", None, "renter_share",
                    "The link to housing growth is strongest in high-renter neighborhoods", "", "fig7_by_renter_share.png")
    if SAMPLE == "precise":
        fig_cutoffs(pd.read_csv(OUT / "cutoff_slopes.csv", dtype={"max_moe_pct": str}), OUT / "fig6_cutoffs.png")
    corr = pd.DataFrame(corr)
    corr.to_csv(OUT / "scatter_correlations.csv", index=False)
    print(corr.round(2).to_string(index=False))
