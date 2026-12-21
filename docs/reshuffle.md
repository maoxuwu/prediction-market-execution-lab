# Shuffle yesterday’s result and tomorrow’s forecast changes

A wins six days in a row. B wins on day seven. How often would a forecaster who learns from earlier wins score at least this well if each day were an independent fair coin toss?

**4 out of 128 sequences.** Reuse the original forecasts for every sequence and the answer changes to **14 out of 128**. At a 5% cutoff, the two calculations give opposite decisions.

![B wins on day two instead of day seven. This brings the forecast for A on day three down from 75% to 50%. Keeping the original forecasts makes the changed sequence appear easier to predict.](reshuffle.svg)

## Follow one changed result

Before each day, estimate A’s probability as `(1 + earlier A wins) / (2 + earlier days)`. For B, use the complement. Score the mean squared error of A’s forecast against a one for A and a zero for B. B has the same squared error.

| Sequence | How to predict A | Day three | Mean loss |
| --- | --- | ---: | ---: |
| AAAAAAB | Update daily | 75% | 0.182489 |
| ABAAAAA | Keep the first row’s forecasts | 75% | 0.122965 |
| ABAAAAA | Update daily | 50% | 0.194241 |

The second row gives the model credit for a win by A on day two when it builds the forecast for day three. In that row B actually won on day two. The extra confidence helps because A wins the rest of the week.

If the model learns again on every sequence, only AAAAAAA and BBBBBBB do strictly better than the original. AAAAAAB and BBBBBBA tie. Include ties to get 4/128.

You can count the frozen comparison by hand. Against seven wins by A, the extra squared loss when B wins on day *i* is `(i − 1) / (i + 1)`. Day one costs zero. The observed sequence spends 3/4 on day seven. A single B on any day from two to seven stays within that amount. The two cheapest such days together cost 1/3 + 1/2, already too much. That leaves seven choices, including no B after day one. Either outcome on day one works, giving 14/128.

Freezing would answer a useful question for a forecast fixed before the week began. Here the later probabilities contain information about the earlier results. The gap on this particular sequence also tells us little about how often a test rejects across all sequences. At 5%, refitting rejects 6 of 128 possible weeks and freezing rejects 2.

## A replay with 42 voting days

The [Swiss federal vote study](swiss.md) includes 111 proposals from 2010 to 2025. Start with 1980–2009. Group proposals by legal form. Each earlier date with that form contributes its share adopted, even when it contains several proposals. Add one to the sum and divide by two plus the number of contributing dates. Use only results from more than seven days earlier.

For a hypothetical comparison, hold each date’s number of adoptions fixed. Give every subset of that size the same probability, independently across dates. The total enters **only after prediction**, when constructing the comparison. Shuffling can change which forms record successes. On 21 dates there is more than one possible allocation across forms. The other dates still count in the score and the history.

| Calculation | Strictly lower loss | Same loss | Fraction at least as good |
| --- | ---: | ---: | ---: |
| Refit after each date | 69,080,064 | 2,304 | 0.00001785 |
| Freeze the original probabilities | 75,756,448 | 2,304 | 0.00001958 |

Both rows use all **3,869,835,264,000** equally likely assignments. The observed mean loss per date is 0.126174. An alternative that pools all forms receives the same score on every reshuffle because each day’s total stays fixed.

Uniform assignment is a strong hypothetical assumption. Proposals can differ systematically for many reasons. These fractions describe a particular comparison on a previously studied archive. They do not establish a causal effect of legal form, a real-time forecast or a trading return.

## Counting without a random sample

1. Group allocations by the number of successes in each form. A group of three proposals with one adoption has three possible winners. Keep that multiplicity. This reduces the calculation to 42,467,328 paths with unequal weights.
2. Refit once for every single change and every pair of changes. Each forecast is linear in earlier days’ success counts plus a constant, since the calendar and group sizes stay fixed. Squaring the errors introduces products of two changes at most. After subtracting both single effects from each paired effect, adding the remaining interactions gives the exact loss on any path.
3. Sum over branches in any convenient order. For a partial assignment, add the most favourable remaining single and pair contributions separately. Even if those choices cannot occur together, the sum bounds the loss from below. The least favourable choices give an upper bound. Count a whole branch at once when those bounds settle the comparison. All losses use a common integer denominator.

This shortcut depends on the linear update and squared loss. A different learning rule can require a full replay.

## Reproduce the comparison

Use Python 3.10 or later with the standard library from the repository root.

```sh
python3 -m research.reshuffle
python3 -m research.reshuffle --svg
python3 -m unittest discover -s tests -p 'test_reshuffle.py'
```

[Calculation](../research/reshuffle.py) · [Figure](../research/reshuffle_chart.py) · [Independent enumeration tests](../tests/test_reshuffle.py) · [Input and reconstruction](../research/data/README.md#swiss-federal-votes)

The seven-day illustration is synthetic. The historical results regroup the [published daily counts](../research/data/swiss.csv) from Swissvotes (2026), [*Swissvotes – die Datenbank der eidgenössischen Volksabstimmungen*](https://swissvotes.ch/page/dataset), Année Politique Suisse, Universität Bern. Derived vote statistics are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Swissvotes did not endorse the analysis.

[Back to the execution lab](../README.md)
