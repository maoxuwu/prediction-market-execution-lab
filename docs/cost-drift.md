# A forecast that wins at every shared cost can still lose

In a replay of eleven Czech Senate elections, raising the probabilities of first-round leaders reduced the average Brier loss by 0.01699. The comparison also survived a tougher test. **For every fixed cost of a false win call, the change either helped or broke even across the eleven elections.**

Now set that cost to 0.50 through 2012 and 0.53 from 2014 onward. The original forecast wins. No probabilities, results or election weights changed.

![Four pairs of costs and the contributions from two periods. Switching from 0.50 to 0.53 makes the loss difference positive. Reversing the switch gives the largest benefit to the upward shift.](cost-drift.svg)

## How a reversal works

A false win call costs *t*. A missed win costs *1 − t*. Predict a win only when the forecast exceeds *t*. Both forecasts face the same cost within each election. The four rows in the chart pair just two possible values of *t*.

At 0.50 the shift barely helps in the early period and does most of its work in the later one. At 0.53 it helps early and hurts late. The third row pairs the small early benefit with the late setback. The fourth row combines the two larger benefits. Add the contributions before rounding.

For example, in 2020 the shift added six win calls at 0.50 and only one was correct. At 0.53 it added seven calls and still only one was correct. With a false call costing 0.53, those seven changes add 6 × 0.53 − 0.47 = 2.71 units of loss before the averages. Other contests where both rules make the same call contribute zero to the difference.

## The forecasts and the score

The original forecast *q* uses the size of the first-round lead and the outcomes of earlier elections in the [Czech Senate replay](czech.md). The alternative is the [smoothed shift](caps.md). Within each election, add a common amount to each *q*, stopping at (k + 1)/(k + 2) after *k* training elections. Choose the amount so the average matches the result of raising only probabilities below the historical win forecast to that level.

The shift uses all 284 forecasts, including one for a contest later voided. The loss averages use the 283 valid outcomes. Average within each election and give each of the eleven elections equal weight. The chart divides **both** period sums by eleven, so their sum is the full difference.

Let *r* be the shifted forecast and *y* equal one if the leader won and zero otherwise. Only a call that changes can affect the score. Its contribution before averaging is

    t − y   if q ≤ t < r
    0       otherwise.

Integrating over all *t* and doubling gives (r − y)² − (q − y)². This explains why every fixed cost favouring the shift or tying implies a weakly lower Brier loss. It also protects every **common** distribution of costs, including the kinds in the [cost weighting example](cost-shift.md). It leaves open what happens if that distribution changes over time. In fact, every one of these eleven elections has some cost at which the shift does worse.

## How far apart must the costs be?

Keep the split after 2012. The infimum of the distance between the two costs that makes the original rule strictly better is **75629 / 5765760**, about 0.013117. At the boundary the original rule still cannot win. A gap of 0.0132 suffices with costs 0.5159 and 0.5291. The mean loss difference is then +0.000313. Letting the split date vary gives the smallest boundary after 2008, about 0.007880.

To check the boundary, cut each period's loss curve at every forecast value. On each interval the loss difference is a line with a nonnegative slope. It can jump at the next forecast. Choose one interval from each period, ordered by their right endpoints, [a,b) and [c,d) with b ≤ d. If the allowed distance is *w*, the best possible sum for the original forecast approaches the two lines evaluated at

    b   and   min(d, b + w).

The second point must be strictly above *c*. Otherwise no pair in those intervals fits. When it is above *c*, move both points left by the same small amount. This respects the distance limit and approaches the bound. The program solves the two strict inequalities for each rectangle and takes the smallest lower bound. An independent test slides a window across the breakpoints to check both sides of the reported boundary.

The costs and dates are retrospective examples. They illustrate a limitation of combining elections. They say nothing about actual preferences, accessible prices or fills.

## Reproduce the comparison

Use Python 3.10 or later and the standard library from the repository root.

```sh
python3 -m research.cost_drift
python3 -m research.cost_drift --svg | cmp - docs/cost-drift.svg
python3 -m unittest discover -s tests -p 'test_cost_drift.py'
```

[Replay](../research/cost_drift.py) · [Figure](../research/cost_drift_chart.py) · [Tests](../tests/test_cost_drift.py)

Statistical data © Český statistický úřad (ČSÚ) 2026. [Adaptation and CC BY 4.0 attribution](../research/data/README.md#czech-senate-runoffs).
