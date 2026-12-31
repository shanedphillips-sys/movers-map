# Do tracts that add housing draw more movers from other metros?

A tract-level companion to the movers map. The map compares *new vs. old housing* using
ACS microdata; this compares *census tracts* by how many housing units they added, using
MIGRATE's block-group-to-block-group migration flows.

## First results

60,062 metro-area tracts, moves from 2010-11 through 2018-19.

![Shares by new housing](output/fig1_new_housing_bins.png)

- **Tracts with more new housing draw a larger share of movers from elsewhere, even within the
  same metro.** From tracts with no post-2010 housing to those where it is 35%+ of units, the
  share from another metro goes from 20% to 28%, from 50+ miles 20% to 27%, and from 100+ miles
  17% to 23%.
- Each 10 points of new housing goes with +2.7 points from another metro (95% CI 2.4-3.0), +2.3
  from 50+ miles (2.0-2.6) and +2.1 from 100+ miles (1.8-2.4). This holds within counties,
  unweighted, in larger and smaller metros, and with imprecise tracts dropped
  (`output/robustness.csv`).
- **The new housing does not appear to be what raised the outsider share.** Tracts with a lot of
  housing built in 2014 or later already had a higher outsider share in 2011-13, and the gap
  narrowed as the housing went up. With the early-years share held fixed, new housing no longer
  predicts a higher late-years share.

![Timing](output/fig2_timing.png)

Every tract, for each origin measure: net change in units
([figure 3](output/fig3_scatter_net_change.png)) and units built since 2010
([figure 4](output/fig4_scatter_built_since_2010.png)). The averages rise steadily but tracts vary
widely around them: rank correlations are 0.21-0.24 for net change and 0.28-0.35 for units built
since 2010 (`output/scatter_correlations.csv`).

One reading: builders add housing in places that already attract newcomers, and it brings in more
people of every kind, local movers slightly more than proportionally. This is not proof of that.

## Run

```
pip install -r requirements.txt
python tests/test_pipeline.py         # synthetic data with known answers
python 01_download_census.py          # Census files; no key needed
python 01b_download_migrate.py        # needs an IPUMS API key; read the terms in that file first
python 02_build_tract_inflows.py
python 03_build_housing.py
python 04_analyze.py                  # writes CSVs to output/
python 05_figures.py
```

Use national, not state, MIGRATE files: an interstate move appears in both states' files.
The file for year t covers moves between t-1 and t, so 2011-2019 covers the decade.

## Measures

**Movers**: people whose origin block group differs from their destination block group, summed
to the destination tract. Shares use all such movers as the denominator.

| Outcome | Origin is |
|---|---|
| `other_metro` | in a different metropolitan area |
| `outside_metro` | in a different metropolitan area or a non-metro county (matches the original map) |
| `far50`, `far100` | more than 50 / 100 straight-line miles away |
| `other_metro_far50`, `_far100` | in a different metropolitan area *and* that far away |

Distance runs between block groups' 2010 population-weighted centers.

| Housing measure | Definition |
|---|---|
| `built2010_pct` | units built 2010 or later as % of 2015-19 units (gross additions, one survey) |
| `net_growth_pct` | change in units, 2006-10 to 2015-19, as % of 2006-10 units (net of demolition) |

Both ACS files and MIGRATE use 2010-era tracts, so no 2010-2020 crosswalk is needed. A few
tracts were renumbered after 2010 and are recoded in `common.py`; unmatched ones are listed in `data/work/acs_unmatched_tracts.csv`.

`built2010_pct` is the main measure: net change is smaller than its own 90% margin of error in
about 60% of tracts.

**Comparisons**: pooled; within metro (metro fixed effects); and change in share from the first
to the last third of years against housing added, within metro. A timing test regresses each
year's share on housing built 2010-13 and 2014-or-later together. Weighted by movers, standard
errors clustered by metro.

## Caveats

- MIGRATE is a *modeled* estimate that combines Infutor address histories with Census totals.
  Because it is fitted to Census population data, mover *counts* may rise with housing growth
  partly by construction. Shares should be less exposed, but this needs checking.
- Infutor may capture people at newly built addresses less well, or with a lag. If long-distance
  movers into new homes are the ones missed, that would hide a real effect in the timing test.
- Tracts building after 2014 may also have been building before 2010, which is not controlled for.
- To protect privacy MIGRATE omits outflows from some origin block groups (under 0.63% a year).
- Domestic moves only, and moves within a block group are not visible.
- MIGRATE counts people; the original map counts households. Levels are not directly comparable.
- Tract housing estimates have sampling error, which biases slopes toward zero. This is worse
  for `net_growth_pct`, which differences two surveys.
- Associations only: demand from outsiders can cause construction as well as follow it.

## Sources

| Organization | Dataset | Detail |
|---|---|---|
| IPUMS NHGIS / Cornell Tech | [MIGRATE, 2010-2019](https://www.nhgis.org/migrate) | Annual flows between 2010 block groups. Method: [Nature Communications](https://www.nature.com/articles/s41467-025-68019-2) |
| U.S. Census Bureau | 2006-2010 ACS 5-year | [Table B25001 - Housing Units](https://www2.census.gov/programs-surveys/acs/summary_file/2010/data/5_year_seq_by_state/) |
| U.S. Census Bureau | 2015-2019 ACS 5-year | [Table B25001 - Housing Units](https://www2.census.gov/programs-surveys/acs/summary_file/2019/prototype/5YRData/acsdt5y2019-b25001.dat) |
| U.S. Census Bureau | 2015-2019 ACS 5-year | [Table B25034 - Year Structure Built](https://www2.census.gov/programs-surveys/acs/summary_file/2019/prototype/5YRData/acsdt5y2019-b25034.dat) |
| U.S. Census Bureau | 2010 Census Centers of Population | [Block group file](https://www2.census.gov/geo/docs/reference/cenpop2010/blkgrp/CenPop2010_Mean_BG.txt) |
| U.S. Census Bureau / OMB | CBSA delineations, September 2018 | [List 1](https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/2018/delineation-files/list1_Sep_2018.xls) |

**MIGRATE terms.** Academic, government or journalistic use only; no attempt to identify
individuals; share the data only with people who have agreed to the terms; cite both:

- Agostini, Young, Fitzpatrick, Garg, and Pierson. *Inferring Fine-Grained Migration Patterns across
  the United States.* Nature Communications 17, 1265. 2026. https://doi.org/10.1038/s41467-025-68019-2
- Agostini, Young, Fitzpatrick, Garg, and Pierson. *MIGRATE: Fine-Grained Migration Flows across the
  United States: Version 1.0* [dataset]. Minneapolis, MN: IPUMS. 2026. https://doi.org/10.18128/D052.V1

`data/` is kept out of git for this reason. `output/` holds only national summaries.
