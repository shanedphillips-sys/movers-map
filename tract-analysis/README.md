# Do tracts that add housing draw more movers from other metros?

A tract-level companion to the movers map. The map compares *new vs. old housing* using
ACS microdata; this compares *census tracts* by how many housing units they added, using
MIGRATE's block-group-to-block-group migration flows.

## Results

60,082 metro-area tracts, moves from 2010-11 through 2018-19, housing growth from the 2010 and 2020
Censuses.

![Shares by housing growth](output/fig1_growth_bins.png)

- **Tracts that added more housing draw a larger share of movers from elsewhere, even within the same
  metro.** Between tracts growing 0-5% and those growing 50%+, the share from another metro goes from
  22% to 27%, from 50+ miles 22% to 26%, and from 100+ miles 18% to 23%. Shrinking tracts look like
  stable ones.
- Each 10% of growth goes with +0.9 points from another metro (95% CI 0.8-1.0), +0.7 from 50+ miles
  (0.6-0.8) and +0.7 from 100+ miles (0.6-0.8). Checks are in `output/robustness.csv`. Leaving in the
  few tracts with extreme growth roughly halves the slope, because the relationship flattens.
- Individual tracts vary widely ([scatterplot](output/fig3_scatter.png)): rank correlations are
  0.20-0.23.
- **Much of the difference was there before the housing was built, but not all of it.** Tracts with housing built in 2014 or
  later already had a higher outsider share in 2011-13 ([timing](output/fig2_timing.png)). In MIGRATE the gap then narrowed. In
  the American Community Survey the gap in out-of-state movers grew, most clearly in tracts that had built little before
  (see "Checks made to find weaknesses"). Do not rely on the narrowing.

![By rent](output/fig4_by_rent.png)

- **The link is weakest where rents are high.** Points from another metro per 10% growth: 1.4, 1.1 and
  0.8 in low-, middle- and high-rent metros; 1.0, 0.9 and 0.5 in low-, middle- and high-rent tracts.
- High-rent tracts draw about 24-28% of movers from another metro at every level of growth.
  Low-rent tracts go from 18% to 25%.
- Same charts for each group: [`output/metro_rent/`](output/metro_rent) and
  [`output/tract_rent/`](output/tract_rent).

![By rent growth](output/fig5_by_rent_growth.png)

- **Rent growth separates places less than rent does.** Points from another metro per 10% housing growth:
  1.3, 1.0 and 0.7 in metros with low, middle and high rent growth (high minus low: -0.56, 95% CI -1.04 to
  -0.08). For tracts it is 0.9, 1.0 and 0.8 (high minus low: -0.12, -0.26 to 0.02).
- Tracts with high rent growth draw 1-2 points more outsiders than other tracts at most levels of
  housing growth. Same charts for each group: [`output/metro_rent_growth/`](output/metro_rent_growth) and
  [`output/tract_rent_growth/`](output/tract_rent_growth).

![By renter share](output/fig7_by_renter_share.png)

- **The link is strongest in high-renter neighborhoods.** Points from another metro per 10% growth: 0.5, 0.9 and
  1.2 in tracts with a low, middle and high renter share (high minus low: 0.70, 0.52 to 0.89); from 50+
  miles, 0.3, 0.8 and 1.0. Same charts: [`output/renter_share/`](output/renter_share).
- High-renter tracts start lower: where little is built, 20% of their movers come from another metro, against 24% in
  low-renter tracts. Where housing grew 50%+, all three groups are at about 27%.
- This is not just the rent pattern again. Renter share and rent each matter with the other held
  constant (`output/renter_share_vs_rent.csv`).

**Tracts with precise rents only.** [`output/precise_rents/`](output/precise_rents) repeats everything for the
14,702 tracts whose median rent has a margin of error of 10% or less in both surveys.

![At other cutoffs](output/precise_rents/fig6_cutoffs.png)

- The main link holds and is a little stronger: +1.1 points from another metro per 10% growth (0.9-1.2),
  against +0.9 for all tracts.
- **Cleaner rents do not reveal a bigger split by tract rent growth**: 1.0, 1.1 and 0.9 in low-, middle- and
  high-growth tracts (high minus low: -0.10, -0.34 to 0.15). This holds at every cutoff from 20% to 7.5%.
- By metro rent growth the pattern is the same (1.6, 1.2, 0.9), but with fewer tracts the gap is no longer
  clearly different from zero (-0.72, -1.55 to 0.12).
- The split by rent *level* survives: 1.1, 0.9 and 0.6 in low-, middle- and high-rent tracts (high minus
  low: -0.44, -0.74 to -0.14).

## Four checks on the result

From `08_extensions.py`; numbers are in [`output/extensions/`](output/extensions).

![Income](output/extensions/income.png)

- **Newcomers to growing neighborhoods earn more, but so does everyone else there.** Between neighborhoods that did not grow
  and those growing 50%+, the share with personal income of $75,000+ goes from 12% to 22% for people from another state, 10%
  to 19% for people who moved within the county, and 14% to 24% for people who did not move.
- The gap between out-of-state and same-county movers barely changes: +0.15 points per 10% growth (0.02 to 0.29). For arrivals
  from any other county or state it is +0.02 (-0.10 to 0.13).

![Before and after](output/extensions/before_and_after.png)

- **The timing result is not explained by earlier building.** In 21,407 tracts with little building in 2000-13, those with more
  housing built in 2014 or later already drew more outsiders in 2011-13 (+2.9 to +3.7 points per 10 points of housing), and
  the gap was +2.2 in 2019 (MIGRATE; the ACS does not show it narrowing). The change from the first three to the last three years is -0.7 (-1.2 to -0.2).

![Places](output/extensions/places.png)

- **The pattern appears in every region, metro size and metro growth group**, and is about twice as strong in slow-growing metros.
  The early gap narrowed in all four regions. In metros under 100,000 homes it did not (+2.0 to +2.7).

![Metros](output/extensions/metro_thirds.png)

- **Between metros the evidence is mixed.** Metros that grew 10% more drew 3.2 points more movers from other metros (1.9 to 4.5; 1.9
  within regions). The gap between fast- and slow-growing thirds was already about 3 points in 2011 and was the same in 2019.
- But in a regression, metros with more housing built in 2014 or later did see their outsider share rise more (+8.7 points per 10
  points of housing, 4.1 to 13.3). Controlling for building in 2000-09 cuts that to +2.8 (-2.0 to 7.6). Metro comparisons
  cannot remove differences in demand, so they say less about cause than the within-metro ones.

## Four more checks

From `10_build_flow_extras.py` and `11_more_checks.py`; numbers are in [`output/more_checks/`](output/more_checks).

![Survey](output/more_checks/survey_before_after.png)

**Does a second source agree?** Partly. The American Community Survey (ACS) asks people where they lived a year earlier. The two are not
fully independent: MIGRATE is scaled to ACS block-group populations, to 1-year ACS counts of movers by state, and to 1-year ACS
state-to-state flows. The mix of origins in each tract is not fitted directly, so tract-level comparisons still carry information.

- The ACS finds the same pattern but a stronger one: 22% of movers from another metro where housing grew 0-5%, 31% where it grew 50%+
  (MIGRATE: 22% and 27%). Per 10% growth, +1.3 points against +0.9.
- The share from another *state* was already higher in 2006-10 in tracts that later built: 20% against 15%. By 2015-19 it was 23%
  against 16%, so about three-quarters of the gap came first. In tracts that built little in 2000-09 it was closer to 60%.
- **The sources disagree on what happened next.** In the same test (another state, homes built 2014+, holding 2010-13 building constant),
  MIGRATE's gap fell from 1.8 to 0.9 (change -0.9, -1.1 to -0.7) and the ACS gap went from 1.5 to 1.8 (+0.3, -0.2 to 0.8). Using all
  2010s housing, the ACS gap grew by 0.4 (0.1 to 0.6). Counting other counties too, it *fell* by 0.3 (0.02 to 0.6).
  If MIGRATE misses people at new addresses, that could explain the difference.

![COVID](output/more_checks/covid.png)

**Which results depend on the source?** ([survey_totals.csv](output/more_checks/survey_totals.csv), [survey_slopes.csv](output/more_checks/survey_slopes.csv))
Most hold in the ACS: 66% of movers into tracts that grew 20%+ came from the same metro, and those tracts had 12% of homes and took in 23% of movers
from other metros. Three are weaker:

- Extra movers in tracts that grew 50%+ split about evenly between locals and people from other metros (+8 each per 100 homes a year). In
  MIGRATE locals are the larger part (+11 and +8). This compares levels, and depends on how homes are counted; script 13 follows changes instead.
- High-rent tracts are less flat: 24-26% from another metro where little was built, 32% at 50%+ (MIGRATE: 24-28% throughout). The slope is still
  smaller than in low-rent tracts (0.8 against 1.5 per 10% growth).
- In high-renter tracts that grew 50%+, 35% came from another metro (MIGRATE: 27%).

**After COVID** (ACS, 2020-24)**, outsiders increased most where nothing was built.** The share from another metro rose from 22% to 27% in
tracts with no recent homes, and from 31% to 34% where 20%+ of homes were recent. The slope fell from 5.2 to 3.6 points per 10 points
of recent housing; from another state, 4.1 to 3.0. Holding earlier building constant, it went from 2.6 to -0.1 (-0.8 to 0.6): in 2020-24,
homes built since 2020 have no association beyond that of homes built in 2010-19. "Earlier" covers homes built in 2010-13 in the first
survey's test and 2010-19 in the second's, so the two are not exactly alike.

![Distance](output/more_checks/local_distance.png)

**How local is local?** 39% of movers came from within 5 miles and 56% from within 10. Where housing grew 50%+, 29% and 48%.

**There is no sign that nearby housing brought outsiders to the neighborhoods around it.** This uses tracts that grew under 5% themselves, against
housing in tracts centered within 1 mile. They already drew more outsiders before it was built; the gap then fell in MIGRATE (-1.1,
-1.5 to -0.6) and did not clearly change in the ACS (-0.3, -1.0 to 0.4). Slightly fewer residents left (-0.3 points a year per 10 points of
nearby housing, -0.5 to -0.1), including in high-renter tracts (-0.4, -0.7 to -0.1); within 2 miles the overall difference is not distinguishable from zero.

![Leaving](output/more_checks/leaving.png)

**Leaving is murkier where the housing itself was built.** The share of residents moving out each year fell everywhere, but by less where
more was built (+0.7 points per 10 points of housing, 0.6 to 0.8; +0.6 in high-renter tracts). People who left were not more likely to go
to another metro or a lower-rent tract, with two small exceptions: more left the metro from low-rent, high-renter tracts (+0.4, 0.1 to 0.7),
and more went to lower-rent tracts from tracts with little earlier building (+0.4, 0.1 to 0.8). New
buildings hold recent movers, who move again more often, so this cannot be read as displacement or as its absence.

## Checks made to find weaknesses

From `13_critique_checks.py` and `14_critique_figures.py`, mostly with the ACS; numbers are in [`output/critique/`](output/critique).
Homes per acre are from the 2010 Census; rent, renters, apartments and students are from the 2006-10 ACS.

![Extra movers](output/critique/extra_movers.png)

**New housing goes along with more people from everywhere, and tilts somewhat toward outsiders.** For every 100 homes added, 33 more people
a year moved in: 17 from the same county, 6 from elsewhere in the state, 8 from another state and 2 from abroad. So 24% of the *additional*
movers were from another state (21 to 26), against 16% of all movers. The split for all tracts barely moves under other choices
(`stress_extra_movers.csv`). In tracts that built little in 2000-09 it was 29% (21 to 40), but that is fragile: 24% without student,
group-quarters and military tracts, 39% using only tracts that grew 0-100%. These are movers per net home *added*, compared with
other tracts; they are not the number of people moving into each new home.

![Before and after](output/critique/before_after.png)

**Where little had been built before, the out-of-state gap grew.** Between tracts that grew 20%+ and those that grew under 5%:

| | 2006-10 | 2015-19 | Change |
|---|---|---|---|
| Another state, all tracts | 4.5 | 5.3 | +0.8 (0.4 to 1.2) |
| Another state, little built 2000-09 | 3.4 | 5.4 | +2.0 (1.0 to 3.1) |
| Another county or state, all tracts | 8.7 | 8.2 | -0.4 (-1.0 to 0.1) |
| Another county or state, little built 2000-09 | 6.0 | 7.4 | +1.5 (-0.1 to 3.0) |

That +2.0 is steady: 1.6 to 2.3 with other cutoffs for "little built", and 2.1 (0.5 to 3.8) without student, group-quarters and military
tracts (`stress_tests.csv`). How much of the gap *came first* is not: about 60% in the table, half in the simpler averages in the chart, and 37% without
those tracts. For all tracts the growth weakens without them (+0.5, 0.0 to 1.0). MIGRATE's gap shrank in every
sample tested (`mirror_timing.csv`).

**The check for an earlier trend is weak.** With 2006-10 and 2009-13 both before homes built in 2014 or later, the out-of-state
gap in tracts with 1+ homes per acre barely moved first (+0.2, -0.3 to 0.7) and grew afterward (+1.0, 0.6 to 1.5). It is similar in high-renter
tracts (+0.8, 0.3 to 1.4). In spread-out tracts it did not grow. But the first two surveys share two years and are half as far apart as the
last two. Allowing for an earlier trend at the same yearly pace leaves +0.6 (-0.6 to 1.8), and with a cutoff of 3+ homes per acre the gap was already
growing (+0.9, 0.2 to 1.5). So this neither shows nor rules out that the housing caused it. Tracts with 1+ homes per acre are two-thirds of the sample and include
ordinary suburbs. Delaware is missing from this test because the Census site refuses its 2009-13 file.

**The pattern holds in the kinds of places where new housing is contested.** Points from another metro per 10% growth, MIGRATE and ACS: 0.9 and
1.4 in tracts with 1+ homes per acre, 1.4 and 1.7 with 5+, 0.7 and 1.0 in spread-out tracts. For apartments, 0.9 and 1.3. 54% of the tracts that grew 20%+
had under 1 home per acre. In both kinds about two-thirds of movers into the fast growers came from the same metro (68% and 64%).

**About half of the gap is the kind of neighborhood that builds.** Holding density, rent, renters, apartments and students constant cuts the slope from
0.9 to 0.5 (MIGRATE) and 1.3 to 0.7 (ACS). Adding 2000-09 building brings it to 0.3 and 0.5, both still distinguishable from zero.

**What does not change the main result:** dropping tracts with many students, group quarters or military (0.9 and 1.2); weighting every
tract equally or by 2010 homes; dropping tracts that grew 50%+ or shrank; counting people from abroad as outsiders (26% to 35%, in place of 22% to 31%).
One version of the before-and-after test does weaken without those tracts: per 10 points of 2010s housing, the out-of-state gap grew
+0.2 (-0.1 to 0.5), and +0.7 (-0.1 to 1.6) where little was built before.

**Between metros** (ACS, 2006-10 to 2015-19), those that grew 10% more gained 0.6 more out-of-state movers a year per 100 homes (0.4 to 0.9), and 2.1 more
from within the state (1.4 to 2.9). The share from another state did not clearly rise (+0.3 points, -0.2 to 0.9; unweighted +1.0, 0.5 to 1.6).

**MIGRATE's 2015 file has a break.** People in tracts that grew 50%+ fall 6% that year and rise 15% the next; other years rise 6-9%
(`migrate_people_by_year.csv`). The before-and-after comparisons leave out 2015 but compare years on either side of it.

One reading: builders add housing where newcomers already want to live, and it brings in more people of every kind, including somewhat
more from elsewhere. None of this proves cause.

## The same questions using moves of more than 50 miles

From `15_build_border_overlap.py`, `16_fifty_miles.py` and `17_fifty_mile_figures.py`; numbers are in [`output/fifty_miles/`](output/fifty_miles).
A move between metros can be short for someone who lives near the border. Only MIGRATE has distance (straight lines between block-group population
centers); the ACS has county, metro and state.

**How much the two definitions differ** (`border_overlap.csv`). 17% of movers from another metro came 50 miles or less, and 9% came 25 or less. In the other direction, 14% of
50-mile movers came from outside any metro, so the metro measure does not count them. About 23% of movers count as outsiders either way.

![Growth](output/fifty_miles/growth.png)

**The main result is about the same.** 22% of movers came more than 50 miles where housing grew 0-5%, and 26% where it grew 50%+: +0.7 points per 10% growth
(0.6 to 0.8). It is 0.8 in tracts with 1+ homes per acre, 0.5 in others, and 0.4 holding density, rent, renters, apartments and students constant (`slopes.csv`).

![Extra movers](output/fifty_miles/extra_movers.png)

**Most of the additional movers came from within 50 miles, but the sources disagree on how many did not.** Per 100 homes added, MIGRATE has 28 more movers a year, 7 of them
from more than 50 miles away: 25% (23 to 28), about the same as all movers (24%). The ACS's additional movers can be converted to miles with the share of each origin's movers who came
50+ miles in MIGRATE (0.1% from the same county, 28% from elsewhere in the state, 92% from another state). That gives 29%, against 22% of all movers; with people from abroad, 33% against 26%.
In tracts that built little in 2000-09 they are far apart: 18% in MIGRATE (14 to 21) and 34% in the ACS (38% with people from abroad).

![Before and after](output/fifty_miles/before_after.png)

**The gap was there early, and MIGRATE's shrank.** Between tracts that grew 20%+ and under 5% it went from 4.7 points in 2011-13 to 3.1 in 2017-19 (change -1.7, -2.0 to -1.4). By homes built in 2014
or later (10%+ of homes against none), 6.4 to 4.3. Where little was built in 2000-09, 1.9 to 1.5 (-0.4, -0.9 to 0.1). The ACS's out-of-state gap grew instead (see above). On the one measure both
have, another state, the ACS link with growth is about 1.5 times MIGRATE's (1.0 against 0.7 points per 10%), so MIGRATE may understate the 50-mile link too (`migrate_vs_survey_slopes.csv`).

**Other differences from the metro version.** The gap between fast- and slow-growing metros is larger: 25% against 19% in 2011, 29% against 22% in 2019. By metro of origin it is 27% against 24%
in 2019. Short moves across a metro border are 5% of all movers in slow-growing metros and 3% in fast-growing ones (`metro_definitions.csv`). High-rent tracts range from 24%
to 27%. High-renter tracts go from 20% to 28%, the strongest link of any group (1.0 per 10% growth).

![Metros](output/fifty_miles/metro_thirds.png)

## Run

```
pip install -r requirements.txt
python tests/test_pipeline.py         # synthetic data with known answers
python 01_download_census.py          # Census files; no key needed
python 01c_download_decennial.py      # needs an IPUMS API key for the crosswalk
python 01b_download_migrate.py        # needs an IPUMS API key; read the terms in that file first
python 02_build_tract_inflows.py
python 03_build_housing.py
python 04_analyze.py                  # writes CSVs to output/
python 05_figures.py
python 06_post_stats.py               # simple totals for the blog post
python 07_post_figures.py             # two extra charts for the blog post, in output/post/
python 08_extensions.py               # income, cleaner timing, regions, metros
python 09_extension_figures.py
python 10_build_flow_extras.py        # second pass over MIGRATE; about 10 minutes and 10 GB of free disk
python 11_more_checks.py              # who left, distance, after COVID, nearby housing
python 12_more_figures.py
python 13_critique_checks.py          # tests meant to find weaknesses: extra movers, earlier trends, place types, exclusions
python 14_critique_figures.py
python 15_build_border_overlap.py     # third pass over MIGRATE: 50-mile moves against metro and state borders; about 5 minutes and 10 GB
python 16_fifty_miles.py              # the main results with "outsider" meaning a move of more than 50 miles
python 17_fifty_mile_figures.py
python 04_analyze.py --sample precise # tracts with precise rents; writes to output/precise_rents/
python 05_figures.py --sample precise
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
| `dec_growth_pct` (main) | change in units, 2010 Census to 2020 Census, as % of 2010 units |
| `built2010_pct` | units built 2010 or later as % of 2015-19 ACS units (gross additions) |
| `net_growth_pct` | change in units, 2006-10 ACS to 2015-19 ACS, as % of 2006-10 units |

The Census is a full count, so it has no sampling error. 2020 blocks are put on 2010 tracts with the NHGIS
crosswalk; only 0.6% of units are in blocks split between tracts, and no units are lost. The ACS
measures are kept as a check (`output/regressions.csv`) and for the timing test, which needs to know
when in the decade housing was built.

**Rent groups** (median gross rent, equal thirds)

| Grouping | Rent data |
|---|---|
| `metro_rent` | metros, 2015-19 ACS (its metro definitions match ours) |
| `tract_rent` | tracts nationally, 2006-10 ACS |
| `tract_rent_in_metro` | tracts within their own metro, 2006-10 ACS |
| `metro_rent_growth` | metros, % change 2006-10 to 2015-19 |
| `tract_rent_growth` | tracts nationally, % change 2006-10 to 2015-19 |
| `tract_rent_growth_in_metro` | tracts within their own metro, % change 2006-10 to 2015-19 |
| `renter_share`, `renter_share_in_metro` | tracts nationally / within their own metro, renters as % of occupied homes, 2006-10 ACS (table B25003) |

Renter-share cutoffs: 0-20%, 20-43% and 43-100%. The typical margin of error is about 7 points. The
precise-rent sample is not split this way, because precision itself depends on the number of renters.

Tract rents come from the earlier survey because new buildings raise a tract's own median rent, so later
rents would partly sort tracts by how much they built. 920 tracts with too few renters for a median
are left out of the tract groups. High-rent metros hold 64% of the sample's housing units.

Rent growth is nominal; one national inflation adjustment would not change any ranking. Metro medians for
both years are rebuilt on September 2018 boundaries from renters by rent bracket (table B25063), because
published 2006-10 metro medians use older boundaries. The rebuilt 2015-19 medians match the published ones
within 0.1%. For tract growth, 3,323 tracts are left out: too few renters in either survey, or a 2006-10
median top-coded at $2,000+.

**Precise-rent sample**: the 90% margin of error on table B25064 is at most 10% of the median in *both* surveys
(`MAX_RENT_MOE_PCT` in `common.py`). Tract thirds are redrawn among the tracts kept; metro groups stay as they
were. Precision follows the number of renters, more than the number of homes:

| Largest margin allowed | Tracts | Median housing units | Median renters | Renter share | Typical error in rent growth |
|---|---|---|---|---|---|
| none | 60,082 | 1,710 | 412 | 25% | 20 points |
| 20% | 35,788 | 1,818 | 588 | 34% | 15 |
| 15% | 27,456 | 1,850 | 655 | 37% | 13 |
| **10%** | **14,702** | **1,922** | **798** | **43%** | **10** |
| 7.5% | 7,225 | 1,987 | 929 | 48% | 9 |

So this sample leaves out many homeowner neighborhoods. Housing growth (8.6% against 8.1%) and the share
of movers from another metro (22.3% against 22.9%) are close to the full sample's.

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
- The 2020-24 ACS uses 2020 tracts and July 2023 metros, so it is a separate cross-section, not the same tracts followed over time.
- Tracts building after 2014 may also have been building before 2010. `fig2_timing.png` does not control for this;
  `extensions/before_and_after.png` does.
- In the income data, "did not move" means in the past year, so in growing tracts it includes people who arrived earlier in
  the decade. The table gives counties and states, not metros, and personal rather than household income.
- To protect privacy MIGRATE omits outflows from some origin block groups (under 0.63% a year).
- Domestic moves only, and moves within a block group are not visible.
- MIGRATE counts people; the original map counts households. Levels are not directly comparable.
- Someone who moves twice counts twice, and MIGRATE cannot link moves by the same person. A newcomer
  who rents first and then moves into new housing counts as local the second time.
- Tract rents are survey estimates, so some tracts near a cutoff are in the wrong group. This is much worse
  for tract rent *growth*: the typical margin of error is about 20 percentage points, wider than the middle
  third (17% to 33%), and 44% of tracts have a change within their margin of error. In the
  precise-rent sample those fall to 10 points and 12%.
- Rent growth covers the same years as the building, and new units can raise a tract's median rent directly.
- Associations only: demand from outsiders can cause construction as well as follow it.

## Sources

| Organization | Dataset | Detail |
|---|---|---|
| IPUMS NHGIS / Cornell Tech | [MIGRATE, 2010-2019](https://www.nhgis.org/migrate) | Annual flows between 2010 block groups. Method: [Nature Communications](https://www.nature.com/articles/s41467-025-68019-2) |
| U.S. Census Bureau | [2010 Census Redistricting Data (P.L. 94-171)](https://www2.census.gov/census_2010/01-Redistricting_File--PL_94-171) | Table H1 - Occupancy Status, total housing units, by tract |
| U.S. Census Bureau | [2020 Census Redistricting Data (P.L. 94-171)](https://www2.census.gov/programs-surveys/decennial/2020/data/01-Redistricting_File--PL_94-171) | Table H1 - Occupancy Status, total housing units, by block |
| IPUMS NHGIS | [Geographic Crosswalks](https://www.nhgis.org/geographic-crosswalks) | 2020 blocks to 2010 census tracts |
| U.S. Census Bureau | 2015-2019 ACS 5-year | [Table B25064 - Median Gross Rent](https://www2.census.gov/programs-surveys/acs/summary_file/2019/prototype/5YRData/acsdt5y2019-b25064.dat), by metro |
| U.S. Census Bureau | 2006-2010 ACS 5-year | [Table B25064 - Median Gross Rent](https://www2.census.gov/programs-surveys/acs/summary_file/2010/data/5_year_seq_by_state/), by tract |
| U.S. Census Bureau | 2015-2019 ACS 5-year | [Table B25064 - Median Gross Rent](https://www2.census.gov/programs-surveys/acs/summary_file/2019/prototype/5YRData/acsdt5y2019-b25064.dat), by tract |
| U.S. Census Bureau | 2006-2010 ACS 5-year | [Table B25063 - Gross Rent](https://www2.census.gov/programs-surveys/acs/summary_file/2010/data/5_year_seq_by_state/), tracts summed to metros |
| U.S. Census Bureau | 2015-2019 ACS 5-year | [Table B25063 - Gross Rent](https://www2.census.gov/programs-surveys/acs/summary_file/2019/prototype/5YRData/acsdt5y2019-b25063.dat), tracts summed to metros |
| U.S. Census Bureau | 2006-2010 ACS 5-year | [Table B25003 - Tenure](https://www2.census.gov/programs-surveys/acs/summary_file/2010/data/5_year_seq_by_state/), by tract |
| U.S. Census Bureau | 2006-2010 ACS 5-year | [Table B25001 - Housing Units](https://www2.census.gov/programs-surveys/acs/summary_file/2010/data/5_year_seq_by_state/) |
| U.S. Census Bureau | 2015-2019 ACS 5-year | [Table B25001 - Housing Units](https://www2.census.gov/programs-surveys/acs/summary_file/2019/prototype/5YRData/acsdt5y2019-b25001.dat) |
| U.S. Census Bureau | 2015-2019 ACS 5-year | [Table B25034 - Year Structure Built](https://www2.census.gov/programs-surveys/acs/summary_file/2019/prototype/5YRData/acsdt5y2019-b25034.dat) |
| U.S. Census Bureau | 2015-2019 ACS 5-year | [Table B07010 - Geographical Mobility in the Past Year by Individual Income](https://www2.census.gov/programs-surveys/acs/summary_file/2019/prototype/5YRData/acsdt5y2019-b07010.dat), by tract |
| U.S. Census Bureau | 2015-2019 and 2020-2024 ACS 5-year | Table B07201 - Geographical Mobility in the Past Year, Metropolitan Statistical Area Level, by tract ([2019](https://www2.census.gov/programs-surveys/acs/summary_file/2019/prototype/5YRData/acsdt5y2019-b07201.dat), [2024](https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b07201.dat)) |
| U.S. Census Bureau | 2006-2010, 2015-2019 and 2020-2024 ACS 5-year | Table B07003 - Geographical Mobility in the Past Year by Sex, all movers, by tract ([2010](https://www2.census.gov/programs-surveys/acs/summary_file/2010/data/5_year_seq_by_state/), [2019](https://www2.census.gov/programs-surveys/acs/summary_file/2019/prototype/5YRData/acsdt5y2019-b07003.dat), [2024](https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b07003.dat)) |
| U.S. Census Bureau | 2020-2024 ACS 5-year | [Table B25034 - Year Structure Built](https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b25034.dat) |
| U.S. Census Bureau / OMB | CBSA delineations, July 2023 | [List 1](https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/2023/delineation-files/list1_2023.xlsx), used only with the 2020-24 ACS |
| U.S. Census Bureau | 2010 Census Centers of Population | [Block group file](https://www2.census.gov/geo/docs/reference/cenpop2010/blkgrp/CenPop2010_Mean_BG.txt) |
| U.S. Census Bureau / OMB | CBSA delineations, September 2018 | [List 1](https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/2018/delineation-files/list1_Sep_2018.xls) |

**MIGRATE terms.** Academic, government or journalistic use only; no attempt to identify
individuals; share the data only with people who have agreed to the terms; cite both:

- Agostini, Young, Fitzpatrick, Garg, and Pierson. *Inferring Fine-Grained Migration Patterns across
  the United States.* Nature Communications 17, 1265. 2026. https://doi.org/10.1038/s41467-025-68019-2
- Agostini, Young, Fitzpatrick, Garg, and Pierson. *MIGRATE: Fine-Grained Migration Flows across the
  United States: Version 1.0* [dataset]. Minneapolis, MN: IPUMS. 2026. https://doi.org/10.18128/D052.V1

`data/` is kept out of git for this reason. `output/` holds only national summaries.
