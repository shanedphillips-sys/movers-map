"""Two extra charts for the blog post, in output/post/. Run after 04, 05 and 06.

movers_per_100_homes.png    where movers came from, per 100 homes, by housing growth
rent_and_renter_share.png   share from another metro by housing growth, for thirds of tract rent and renter share
"""
import importlib.util
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from common import OUT, RENT_GROUPS

spec = importlib.util.spec_from_file_location("figures", Path(__file__).with_name("05_figures.py"))
F = importlib.util.module_from_spec(spec)
spec.loader.exec_module(F)
F.SAMPLE = "all"

BINS = ["shrank or flat", "+0-5%", "+5-10%", "+10-20%", "+20-50%", "+50% or more"]
t = pd.read_csv(OUT / "post_stats.csv").set_index("housing_growth").loc[BINS]
rural = t.movers_per_100_units_per_year - t.from_same_metro_per_100_units - t.from_other_metro_per_100_units
parts = ((t.from_same_metro_per_100_units, "#0e3d7e", "white", "Same metro area"),
         (t.from_other_metro_per_100_units, "#f47230", F.INK, "Another metro area"), (rural, "#c9c9c9", None, "Outside any metro area"))
fig, ax = plt.subplots(figsize=(10, 6.6))
base = pd.Series(0.0, index=BINS)
for v, col, ink, lab in parts:
    ax.bar(range(len(BINS)), v, bottom=base, color=col, width=.62, label=lab, edgecolor="white", lw=1.5)
    if ink:
        for i, (y0, h) in enumerate(zip(base, v)):
            ax.text(i, y0 + h / 2, f"{h:.0f}", ha="center", va="center", color=ink, fontsize=10)
    base = base + v
for i, y in enumerate(base):
    ax.text(i, y + .7, f"{y:.0f}", ha="center", weight="bold", fontsize=10)
ax.set_ylim(0, 55)
ax.set_xticks(range(len(BINS)), ["Shrank\nor flat"] + BINS[1:])
ax.set_xlabel("Change in the neighborhood's housing units, 2010 to 2020 Census", color=F.MUTED, labelpad=8)
ax.legend(frameon=False, loc="upper left", title="Moved from", alignment="left")
F.finish(fig, "Growing neighborhoods draw more of everyone, and most of them are local",
         "People moving in each year per 100 homes, 2010-2019, by where they moved from",
         "60,082 metropolitan-area census tracts with 200+ housing units in 2010. Homes are the average of the 2010 and "
         "2020 counts. Simple totals, not adjusted for metro area.", OUT / "post" / "movers_per_100_homes.png", 2.2)

b = pd.read_csv(OUT / "growth_bins.csv")
fig, axes = plt.subplots(1, 2, figsize=(11, 6.6), sharey=True)
shades = dict(zip(RENT_GROUPS, ("#84b9f3", "#257de0", "#0e3d7e")))
for ax, (k, title, word) in zip(axes, (("tract_rent", "By neighborhood rent, 2006-10", "rent"),
                                       ("renter_share", "By neighborhood renter share, 2006-10", "renter share"))):
    for g in RENT_GROUPS:
        s = F.pick(b, k, g)
        s = s[s.outcome == "other_metro"]
        ax.plot(range(len(s)), s.metro_adj, color=shades[g], lw=2, marker="o", ms=7, mec="white", mew=1.2,
                label=f"{g.capitalize()} {word}")
    ax.set_title(title, loc="left", fontsize=10.5, weight="bold", pad=10)
    ax.set_ylim(0, 35)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.set_xticks(range(7), ["Lost\n5%+", "Lost\n0-5%", "+0-5%", "+5-\n10%", "+10-\n20%", "+20-\n50%", "+50%\nor more"], fontsize=8.5)
    ax.set_xlabel("Change in housing units, 2010 to 2020", color=F.MUTED, labelpad=8)
    ax.legend(frameon=False, loc="lower right")
F.finish(fig, "Expensive neighborhoods draw outsiders whether or not they build",
         "Share of in-movers coming from another metro area, 2010-2019, comparing neighborhoods within the same metro",
         "Metropolitan-area census tracts with 200+ housing units in 2010, in equal thirds by median gross rent (left) and "
         "renters as a share of occupied homes (right). Each point is the mover-weighted average gap from the metro average "
         "for tracts in the same group, added to the group's overall share.",
         OUT / "post" / "rent_and_renter_share.png", 2.2, rent=F.RENT["tract_rent"] + F.RENT["renter_share"])
