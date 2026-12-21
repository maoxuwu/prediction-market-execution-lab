# Two small moves, two different winners

Take the first five test elections in the [Czech Senate replay](czech.md). A forecast using the size of each first-round lead beats a forecast using only the historical win rate. That conclusion holds when all decision thresholds get equal weight.

Now move 9.9% of the weight into a narrow interval just below 0.599. **The historical rate wins.** Slide both the source and the destination of that move to the right by 0.001. **The lead forecast wins again.** Both changes move the same mass by the same average distance.

![Loss difference in the five elections from 2004 to 2012 and a close-up of the jump near 0.59919. The two changes give mean loss differences of +0.000105 and −0.000180.](cost-shift.svg)

## What the curves measure

A false win call costs *t* and a missed win costs *1 − t*. Call a win only for a forecast strictly above *t*. The [decision replay](czech-decisions.md) works through individual calls. For a runoff with outcome *y*, the loss of the lead forecast *q* minus that of the historical rate *h* is

    (1{q > t} − 1{h > t}) × (t − y).

Average within each election and give every election equal weight to obtain the green curve, *g*. A negative value favours the lead forecast. At a forecast value, a call can change abruptly. The vertical lines mark these jumps. The area under *g* equals half the difference in Brier loss. For one race, integrate *t − y* from *h* to *q* to see why.

Suppose a reader wants to vary how much weight different costs receive. Start with a uniform threshold U. Let T be its replacement. Use the same distribution for every election and for both forecasts. Consider two restrictions.

* **Local density.** Every interval must receive between half and one and a half times its original weight.
* **Average movement.** It must be possible to move the original mass so that the mean of |T − U| is at most 0.005. Individual thresholds can move farther.

These are illustrative choices. The examples and the dashed guide were selected after examining the data.

## What each restriction permits on its own

**Density alone.** Move half the mass in [0.60, 0.85] left by 0.25. The destination [0.35, 0.60] has density 1.5 and the source has density 0.5. The average movement is 0.125 × 0.25 = 0.03125.

**Movement alone.** Take all the mass in [0.599, 0.698] and spread it evenly over [0.598, 0.599]. Each moved threshold goes left. The distance between the interval centres is 0.05, giving an average movement of 0.099 × 0.05 = 0.00495 across the whole population. The receiving interval now has density 100, including its original mass. The source has density zero.

**Shift both intervals.** Now move [0.600, 0.699] into [0.599, 0.600]. The jump at 8397/14014, about 0.59919, falls inside the receiving interval. Most of the moved mass lands on the lower side of that jump. The calculation also accounts for the change at the source.

| Elections | Uniform | Density alone | Movement alone | Shift both | Upper bound with both restrictions |
|---|---:|---:|---:|---:|---:|
| 2004–2024 | −0.008331 | −0.000775 | −0.004650 | −0.004785 | **−0.002944** |
| 2004–2012 | −0.008292 | +0.001888 | +0.000105 | −0.000180 | **−0.001381** |
| 2014–2024 | −0.008363 | −0.002994 | −0.008612 | −0.008621 | **−0.000992** |

The middle three columns are particular examples. Only the last column gives a guarantee across a class of distributions. Values are rounded for display.

## Why both restrictions together rule out a reversal

Split *g* into a continuous guide *s* and a residual *g − s*. For any admissible density *f*, the change from uniform is

    ∫ (g − s)(f − 1) dt  +  E[s(T) − s(U)].

The first term is at most half the area between the curves because |f − 1| ≤ 0.5. Each segment of the guide has slope at most 0.5 in absolute value. The second term is therefore at most 0.5 × 0.005.

For the early elections, the area between the curves is 0.008823 to six places. Even allowing both terms their full upper bounds gives

    −0.00829243 + 0.5 × 0.00882254 + 0.0025 ≈ −0.00138116.

The same guide suffices in all three periods. Join the following points by straight lines.

    (0, 0)  (0.40, 0)  (0.45, 0.025)  (0.55, 0.025)
    (0.73, −0.065)  (0.86, 0)  (1, 0)

The bound need not be sharp. Its negative sign settles the ranking for this pair of restrictions on these observed records.

## Scope and replay

This comparison reuses the 283 labelled runoffs in eleven test elections. It keeps the [archive's coverage and missing outcomes](czech.md). It does not establish the distribution of anyone's costs, show that inputs were available at a particular time or measure trading returns.

Run from the repository root with Python 3.10 or later and the standard library.

```sh
python3 -m research.cost_shift
python3 -m research.cost_shift --svg | cmp - docs/cost-shift.svg
python3 -m unittest discover -s tests -p 'test_cost_shift.py'
```

[Exact calculation](../research/cost_shift.py) · [Figure](../research/cost_shift_chart.py) · [Tests](../tests/test_cost_shift.py) · [Anonymous input](../research/data/czech.csv)

Statistical data © Český statistický úřad (ČSÚ) 2026. [Adaptation and CC BY 4.0 attribution](../research/data/README.md#czech-senate-runoffs).
