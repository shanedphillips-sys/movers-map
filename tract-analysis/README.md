# Do tracts that add housing draw more movers from other metros?

A tract-level companion to the movers map. The map compares *new vs. old housing* using
ACS microdata; this compares *census tracts* by how many housing units they added, using
MIGRATE's block-group-to-block-group migration flows.

**Status: Census inputs are real and processed. MIGRATE is not downloaded yet, so there are no
results; the flow code has been tested on synthetic data only.**

## Run

```
pip install -r requirements.txt
python tests/test_pipeline.py         # synthetic data with known answers
python 01_download_census.py          # Census files; no key needed
python 01b_download_migrate.py        # needs an IPUMS API key; read the terms in that file first
python 02_build_tract_inflows.py
python 03_build_housing.py
python 04_analyze.py                  # writes output/regressions.csv, deciles.csv, sources.csv
```

Use national, not state, MIGRATE files: an interstate move appears in both states' files.
`02` finds the origin, destination and flow columns by name and stops if it is unsure; the
real column names have not been checked yet (`PATTERNS` in that script).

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
to the last third of years against housing added, within metro. Weighted by movers, standard
errors clustered by metro.

## Caveats

- MIGRATE is a *modeled* estimate that combines Infutor address histories with Census totals.
  Because it is fitted to Census population data, mover *counts* may rise with housing growth
  partly by construction. Shares should be less exposed, but this needs checking.
- Infutor may capture people at newly built addresses less well.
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
