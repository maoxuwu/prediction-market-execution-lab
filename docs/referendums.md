# Four dates out of 42

On 12 February 2017, Swiss voters decided three federal referendums. A simple historical model put **74.92%** on each of the two mandatory referendums and **79.20%** on the optional one. Both mandatory proposals passed. The optional one failed.

Giving all three the same **76.35%** would have preserved the forecast total and cut that day’s mean squared error by 0.019415. That day alone accounts for 56% of the net cost of separating the two types across the 42 voting dates.

Did the model usually put the higher probability on the right proposal? Only **four dates** even let us change which type passed while keeping the day’s number of referendum wins fixed.

![All 36 allocations on the four informative dates. The actual gain ties for the lowest value. The highest gain also occurs twice.](referendums.svg)

## Hold the forecast total fixed

Use the [published counts](../research/data/swiss.csv) for 73 training dates in 1980–2009 and 42 evaluation dates in 2010–2025. For each group, add one to the sum of its past daily adoption fractions. Divide by two plus the number of dates on which the group appeared. Only results more than seven days old enter. Each model forecasts all proposals together before learning the outcomes.

| Method | How to forecast referendums | Brier loss |
| --- | --- | ---: |
| Pooled | Combine mandatory and optional proposals within each historical day | 0.12539864 |
| Daily average | Learn the two rates separately, then give both types their shared average for today | 0.12535035 |
| Separate | Use each type’s own historical forecast | 0.12617438 |

All three methods forecast popular initiatives in their own group. Score each of the 111 proposals against legal adoption, average within each day, then average over the 42 days. Lower is better. The daily average weights each type by its number of proposals that day. In the opening example it uses two copies of 236/315 and one of 1283/1620.

The distinction matters because learning two historical rates can change **both** the overall level and which proposal gets the higher forecast. Changing just the level saved 0.00004829 on average. Keeping that level and pulling the probabilities apart cost 0.00082403. The chart shows the second comparison, with positive values for an improvement.

## Where the 36 dots come from

* On 35 dates at most one type of referendum appeared. Separate and daily-average forecasts coincide on those dates.
* On three more dates both appeared and every referendum passed. Pulling the probabilities apart can add loss even when the outcomes are identical. Those results leave no room to move a win between types.
* That leaves four dates with two, two, three and three possible sets of referendum winners. In the 2017 example, there are three ways to choose two winners out of three. Two ways give one win to each type. Only one gives both wins to the mandatory type.

For the comparison, keep all initiative outcomes, the full calendar, legal forms, training data and each date’s number of referendum wins fixed. Give each possible winning set equal probability, independently across dates. Refit the historical rates along **every** resulting path. Daily totals enter the comparison only after forecasts are issued.

The four dates give 2 × 2 × 3 × 3 = 36 equally weighted assignments. They collapse to 16 different histories of counts by type. Swaps inside a single type on the remaining dates multiply every count by 144. The full total is **5,184**. Treating the 16 histories as equally likely would change the experiment.

## What can this test resolve?

The observed gain ties for last. **4,896** assignments give a larger gain, **288** tie, and none give a smaller one. Even the highest gain occurs 288 times. So the smallest possible inclusive upper tail for this statistic is 288/5,184 = **1/18**, just above 5%. The observed upper tail is one. These calculations also give no basis for claiming the forecasts reliably get the order backwards.

The [broader shuffle](reshuffle.md) let a win move between an initiative and a referendum. It found a small upper tail for legal form as a whole. Holding initiative results fixed asks a narrower question of the same data. These are retrospective, conditional comparisons. The archive does not establish when a forecaster could have received each version. The exercise uses no market prices or fills.

## Reproduce it offline

From the repository root with Python 3.10 or later and the standard library, run

```sh
python3 -m research.referendums --table
python3 -m research.referendums --svg
python3 -m unittest discover -s tests -p 'test_referendums.py'
```

[Forecasts and counts](../research/referendums.py) · [Figure](../research/referendums_chart.py) · [Enumeration tests](../tests/test_referendums.py) · [Data and reconstruction](../research/data/README.md#swiss-federal-votes)

Source for the regrouped votes, comparisons and chart is Swissvotes (2026), [*Swissvotes – die Datenbank der eidgenössischen Volksabstimmungen*](https://swissvotes.ch/page/dataset), Année Politique Suisse, Universität Bern. The derived vote statistics and chart are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Swissvotes did not endorse this analysis.

[Back to the execution lab](../README.md)
