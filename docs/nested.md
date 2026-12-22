# When two smoothed probabilities leave zero for a possible outcome

On 29 November 2020, a Swiss initiative won a popular majority but failed the cantonal test. A historical model gave that combination **zero probability**, even though it had smoothed both forecasts that went into the calculation.

Here's what it predicted before using that day's labels.

| Question | Separate binary smoothing | Reserve half a count for the gap |
|---|---:|---:|
| Will it win the popular vote? | 31/280 | 4/35 |
| Will it be legally adopted? | 31/280 | 3/28 |
| Will it win the popular vote but fail adoption? | **0** | **1/140** |

The last row is the first minus the second. In [these votes](swiss.md), legal adoption requires a popular majority. For mandatory referendums and drafted initiatives, a cantonal majority is also required. For optional referendums, a gap is impossible. That distinction gives two very different reasons a model might report zero.

![The difference between two smoothed forecasts stayed at zero through the 22nd initiative date. A three-state forecast gave the gap a 0.714 percent chance on that date.](nested.svg)

The figure covers the 54 drafted initiatives on 33 voting dates. Each point is a forecast for **one** initiative. Proposals of the same form on the same date receive the same probability. A point does not measure the chance that *at least one* of them will produce a gap.

## Where the extra count goes

Use three mutually exclusive outcomes. Let A count legal adoption, G count a popular majority without adoption, and R count failure to win a popular majority. On each past date, split one unit among these outcomes according to the proportions for that legal form. After n such dates, A + G + R = n.

Separate add-one estimates are (1 + A + G)/(n + 2) and (1 + A)/(n + 2). Subtract them and **both added ones cancel**. The gap gets G/(n + 2). On the date in the example, there were 68 eligible prior initiative dates and G was zero.

Instead, reserve half a count for G. Take a quarter each from the other two additions. The three estimates now have numerators A + ¾, G + ½ and R + ¾. They still sum to n + 2. The gap gets ½/70 = 1/140. Its loss when it occurs is log(140), about 4.94, instead of infinity.

This choice changes both original probabilities. If the popular vote estimate must stay fixed, take the entire half from A. If legal adoption must stay fixed, take it from R. All three alternatives give the gap exactly the same forecast. Optional referendums keep their structural zero throughout.

## What the change costs

Train from 1980 and score 2010–25. For each date use earlier outcomes strictly more than seven days old. Average the individual losses within each day, then weight the 42 days equally. The 111 proposals include 48 optional referendums. Among the remaining 63 proposals, separate smoothing gave the gap zero probability **36 times**. There were two actual gaps. The first, in March 2013, had a 3.75% forecast. The second was the miss above.

| Average loss, lower is better | Separate | Take ¼ from each | Take ½ from A | Take ½ from R |
|---|---:|---:|---:|---:|
| Legal adoption, Brier | .12617438 | .12608767 | .12602237 | .12617438 |
| Popular vote, Brier | .12937569 | .12935366 | .12937569 | .12935304 |
| Gap, Brier | .01947339 | .01925592 | .01925592 | .01925592 |
| Legal adoption, log | .41589543 | .41533761 | .41483918 | .41589543 |
| Popular vote, log | .42546304 | .42546768 | .42546304 | .42553069 |
| Gap, log | ∞ | .09232967 | .09232967 | .09232967 |

Splitting the cost improved all three squared errors. The popular vote log loss got slightly worse. The difference is small enough that rounding both values to three decimal places hides it.

Drop each voting date in turn, first from scoring alone and then also from later training. Reserving half a count lowers the gap Brier score in all 84 comparisons. It raises gap log loss in just two, both of which remove 29 November 2020. With retraining, the gap Brier score falls from .007746 to .007682 while log loss rises from .030628 to .033138. The 84 comparisons reuse the same observations.

These are retrospective estimates from a later archive. The dates and seven-day delay do not establish what anyone actually knew at the time. Two observed gaps provide little evidence for choosing a particular prior. The exercise uses no market prices, orders or fills.

## Reproduce the example

From the repository root with Python 3.10 or later, run

```sh
python3 -m research.nested
python3 -m research.nested --omit
python3 -m research.nested --svg
python3 -m unittest discover -s tests -p 'test_nested.py'
```

[Model and losses](../research/nested.py) · [Chart](../research/nested_chart.py) · [Tests](../tests/test_nested.py) · [Vote definitions and source files](swiss.md) · [Another consistency check](joint.md)

The regrouped vote counts, comparisons and chart use Swissvotes (2026), [*Swissvotes – die Datenbank der eidgenössischen Volksabstimmungen*](https://swissvotes.ch/page/dataset), Année Politique Suisse, Universität Bern. The derived vote statistics and chart are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Swissvotes did not endorse this analysis.

[Back to the execution lab](../README.md)
