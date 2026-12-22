# One proposal or 22 voting dates?

On 29 November 2020, a Swiss initiative won a popular majority but failed the cantonal test. The [half-count forecast](nested.md) put the probability of that gap at **1 in 140** for each of the two initiatives that day.

How surprising was it to have seen a gap by then? Start watching in 2010 and count the dates with eligible initiatives. By the 22nd date, the model allows a chance between **17.12% and 26.50%** of at least one gap. The distinction matters when judging a forecast after an unusual result.

![The cumulative probability of a first gap rises from zero to a range of 17.12 to 26.50 percent by voting date 22.](first-gap.svg)

## Three questions about the same outcome

Keep the calendar fixed. Suppose each proposal's forecast equals its conditional probability of a gap, given the earlier results available before that date. The two proposals need not have independent outcomes.

| Question asked from the start of 2010 | Allowed probability |
|---|---:|
| Will the first gap occur by voting date 22? | 17.124% to 26.500% |
| Will it occur on voting date 22? | 0.533% to 1.192% |
| Will it occur on date 22 with exactly one gap in the pair? | 0.000% to 1.192% |

The dates were chosen for this analysis after the results were known. The last two rows describe particular outcomes. Reading the small probability of the exact date as evidence against the forecast would ignore all the other dates that could have attracted our attention.

## How the range arises

The [Swissvotes panel](swiss.md) includes 47 dates with eligible drafted initiatives in 1980–2009. None of these initiatives had a gap. In 2010–2025 there were 54 such proposals across 33 dates. The first gap in that second period was on date 22.

Count each date once. A day with one gap in two proposals contributes one half to the historical gap count. Before the first gap, that count stays at zero. Adding half a count to the numerator and two to the denominator gives

    q = 0.5 / (number of earlier visible dates + 2).

With a seven-day reporting delay, all 47 training dates and the previous 21 test dates were visible before date 22. Hence q = 0.5 / 70 = 1/140. This is the probability for a single proposal conditional on no earlier gap.

On a date with m proposals, the chance of at least one gap lies between q and min(1, m q). The lower end is possible if all the proposals have a gap together. For these small probabilities, the upper end is possible if at most one does. Giving each proposal an equal chance of being that one preserves every individual forecast.

For the chance of reaching a date without any gap, multiply the conditional probabilities of continuing without one. This uses the chain rule. None of the test dates had another initiative date still waiting for results under the seven-day rule. Repeating the two extreme choices gives the shaded band. Making an additional assumption of independence within each date gives **26.408%** by date 22, close to the upper edge.

One detail rules out an overly simple explanation. On date 22, one initiative had a gap and one did not. A model in which both always move together cannot produce that split. The lower edge describes an attainable probability for the cumulative event under the stated assumptions. It does not imply that the distribution attaining it explains the full record.

## What if an earlier result is missing?

With a 90-day lag the previous date had not cleared the cutoff. The range for at least one gap by date 22 becomes **13.693% to 26.670%**. A forecast conditional on published results can be consistent with gaps that have happened but are still hidden.

Let S(t) be the probability of no gap through date t. At date t the latest visible date is r. Among histories with no visible gap, today's expected fraction of gaps contributes q S(r) in total probability mass. Some can come from histories that already had a hidden gap. Those histories have mass S(r) − S(t−1). For a first gap today, the fraction must be between 1/m and 1. The two extreme survival curves therefore start at one and obey

    minimum S(t) = max(0, S(t−1) − m q S(r))
    maximum S(t) = min(S(t−1), (1−q) S(r)).

Each line uses its own earlier values. For the minimum, divide through by S(t−1) while it is positive. The smallest next survival ratio increases with the product of earlier survival ratios since r. Taking the smallest attainable ratio each time reaches the lower bound for every prefix. The maximum follows directly because both terms in its minimum increase with earlier survival probabilities.

To check the second row of the table, multiply the smallest probability of reaching date 22 with no previous gap by 1/140. For the upper end, multiply the largest such probability by 2/140. The latter can put all its first gaps on split outcomes. Conversely, always having both proposals move together on that day gives zero chance of a split.

These are model bounds. Their interpretation depends on the assumed information and the accuracy of the probabilities. The archive and hypothetical delays do not establish historical access, market prices or fills.

## Reproduce the example

Run from the repository root with Python 3.10 or later.

```sh
python3 -m research.first_gap
python3 -m research.first_gap --lag 90
python3 -m research.first_gap --curve
python3 -m research.first_gap --svg
python3 -m unittest discover -s tests -p 'test_first_gap.py'
```

[Calculation](../research/first_gap.py) · [Figure](../research/first_gap_chart.py) · [Checks](../tests/test_first_gap.py) · [Vote definitions and source files](swiss.md)

The regrouped counts and probability ranges use Swissvotes (2026), [*Swissvotes – die Datenbank der eidgenössischen Volksabstimmungen*](https://swissvotes.ch/page/dataset), Année Politique Suisse, Universität Bern. The derived vote statistics and chart are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Swissvotes did not endorse this analysis.

[Back to the execution lab](../README.md)
