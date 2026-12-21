# How many first-round leaders will win?

In 2008, 26 Czech Senate races went to a runoff. Two forecasts gave each leader exactly the same chance of winning. Both expected 15.56 leaders to win. Yet one put the chance of **at least 20 wins at 4.57%** and the other put it at **14.19%**.

| Forecast made from earlier elections | At least 14 | At least 20 | Expected wins |
| --- | ---: | ---: | ---: |
| Treat races as independent | 80.76% | 4.57% | 15.56 |
| Share one earlier election | 74.17% | 14.19% | 15.56 |

In the archive, **23 won**. Sharing helped at 20 and hurt at 14. The example was chosen after scoring. The test below uses every cutoff.

[How much did sharing help identify which leaders won?](winners.md)

![Shared minus independent squared loss in eleven Czech Senate elections. Sharing improves the count score in every test except 2020 and worsens the strict majority score in all eleven.](counts.svg)

[District probabilities](czech.md) · [Data and licence](../research/data/README.md#czech-senate-runoffs) · [Code](../research/counts.py) · [Checks](../tests/test_counts.py)

## Change only the dependence between races

Start with the [first-round lead model](czech.md#the-comparison). A leader's share is measured among the top two candidates. For each earlier election, apply each historical change in that share to the current lead. Let **f** be the fraction of those comparisons that would leave the leader ahead, counting a tie as half. With k earlier elections the district forecast is q = (1 + sum of f) / (k + 2).

1. **Independent.** Each leader wins with probability q, independently of every other race.
2. **Shared.** Draw one earlier election uniformly for the whole batch. Each leader wins independently conditional on that draw, using (1 + k × f) / (k + 2) for the selected election. Averaging over the draw gives exactly q in each district.
3. **Historical.** Give every leader the same smoothed historical win rate, independently. This comparison changes the district probabilities too.

The code computes the full distributions without simulation. Multiply one polynomial (1 − p) + pX per district. The coefficient of X to the power s is the probability of exactly s wins. For the shared model, multiply first for each earlier election and then average the resulting distributions.

## Which prediction improved?

For n runoffs, ask whether at least r leaders won, for r from 1 to n. Average the squared errors of the n probabilities. This is a ranked probability score divided by n. The majority score uses just one cutoff, the smallest integer above n/2. Each election gets equal weight. Lower scores are better.

| Model | Average over all cutoffs | Strict majority only |
| --- | ---: | ---: |
| Independent | 0.105711 | 0.008399 |
| Shared | 0.088860 | 0.031342 |
| Historical | **0.085537** | **0.005169** |

Sharing beat independence on the count in 10 of 11 elections. The historical rate still did better overall. That ordering holds when any one election's score is removed while its training data remain in place.

The lead model [underestimated the win rate in all 11 elections](czech.md). Sharing increased count variance in each one. A wider distribution gave more probability to some of the high totals that occurred. In 2020 the two models expected 17.44 wins and 18 occurred. That was the one year the independent count forecast won.

**Every test election had a strict majority of leaders win.** Sharing lowered the probability of that event in every test. The archive gives no example of how either model would score on a failed majority.

## What can the district probabilities alone tell us?

In 2008, the same district probabilities permit **any chance from 0% to 75.76%** of reaching 20 wins. This range treats every q as correct and leaves dependence unspecified. Its endpoints describe separate joint distributions.

For an upper bound at r, exclude the j largest probabilities for any j below r. At least r − j of the others must win. Divide the expected number of wins among those others by r − j. The smallest of those bounds and one is attainable. Apply the same argument to failures for the lower bound.

Here is why the upper bound u is attainable. For 0 < u < 1, use a common event with probability u. On it, let each district succeed with conditional probability min(1, q/u). These probabilities sum to r. Outside that event, only districts with q above u can succeed. There are fewer than r of them. Use (q − u)/(1 − u) for each such district so the unconditional probabilities stay unchanged.

To get exactly r wins on the event, lay those conditional probabilities end to end on a line. Mark a uniform offset between zero and one, then each point one unit farther along. Each interval gets at most one point and exactly r intervals get one. The [witness function](../research/counts.py) enumerates the finitely many offset intervals. If u is zero or one, using the original probabilities in this construction already attains the bound. Bounds at different cutoffs need separate checks. Adding their upper endpoints can give an impossible expected count.

## Reproduce the comparison

From the repository root, with Python 3.10 or later and the standard library, run any of these commands.

```sh
python3 -m research.counts
python3 -m research.counts --year 2008 --at-least 20
python3 -m research.counts --year 2020
python3 -m research.counts --svg
python3 -m unittest discover -s tests -p 'test_counts.py'
```

Choose an even election year from 2004 through 2024. Omitting the cutoff selects a strict majority. The first four earlier elections start the history. The [source rules](czech.md) exclude one partial record in 1998 and use the XML figures for three disputed records in 2006. Before checking current winners, the code forecasts every possible single omission as well as the full batch. One of 284 races was later voided in 2016. The replay uses its corresponding omission and scores 283 races.

The statistical files were regenerated after these elections. The dependence question followed inspection of district errors. This is a retrospective test on eleven dates, with no historical receipt times, market prices or execution evidence.

Statistical data © Český statistický úřad (ČSÚ) 2026. The table and plot adapt the [anonymous Czech runoff data under CC BY 4.0](../research/data/README.md#czech-senate-runoffs). The statistical office did not endorse this analysis.
