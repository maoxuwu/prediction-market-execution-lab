# A negative probability hiding in three forecasts

Suppose three proposals each have an 87.5% chance of passing. For each pair, put the chance of both passing halfway between independence and perfect agreement. For all three, move only a quarter of the way.

Every number looks plausible on its own. Even the ordering looks right. Three passes are less likely than two, and two are less likely than one.

| Event | Forecast | Probability |
|---|---:|---:|
| Any specified proposal passes | p | 87.5000% |
| Both proposals in any specified pair pass | q = (p² + p) / 2 | 82.03125% |
| All three pass | h = (3p³ + p) / 4 | 72.1191% |

Now ask for **A to pass while B and C fail**. Start with the probability of A. Subtract both pairs containing A. That subtracts the three-way intersection twice, so add it back once.

    p − 2q + h = −91/2048 ≈ −4.44%

The quotes cannot describe one distribution. Holding p and q fixed, the three-way forecast has to be at least **76.5625%** just to keep that one outcome nonnegative.

## A repair that preserves the individual forecasts

Swiss federal votes offer a concrete example. On a date with both referendums and drafted popular initiatives, what is the probability that **every referendum passes and every initiative fails**?

For each proposal let p be the probability of its required result. Imagine flipping one fair coin for the entire date. Heads adds `c × min(p, 1−p)` to every probability. Tails subtracts the same amount. Conditional on that coin, multiply the adjusted probabilities. Then average the two products.

The individual probabilities stay unchanged. The coin gives a recipe for every combination of successes and failures. Removing a proposal from a question leaves the other probabilities intact. For two items with shifts a and b, the joint probability rises from the independent product by exactly ab.

The response coefficients are **1/32 for referendums and 5/8 for initiatives**. They were selected after inspecting historical scores. This is a worked example of a coherent model and a check on its sensitivity. A shared coin is one possible explanation of dependence. The data do not identify that mechanism.

## What happened on 23 voting dates

The replay uses the [existing Swiss vote counts](../research/data/README.md#swiss-federal-votes). For each group, start with one success and one failure. Add one observation per date on which the group appears, using the share of proposals with the required result. Each forecast uses all eligible earlier dates, including dates with just one group. The archive is a later compilation. The published counts cannot establish whether the same information was available before the vote.

Training starts in 1980. Of 42 eligible voting dates in 2010–25, 23 had both groups. The joint event occurred on 12 of those dates. Each date contributes one binary outcome and has equal weight. The shared sign reduced mean Brier loss by **0.001082** and mean log loss by **0.002176** relative to multiplying the original probabilities.

The gain survived every single deletion. Removing two dates exposed a weakness.

![Brier gains for 253 omitted pairs. Three are negative with fixed forecasts and after refitting.](joint.svg)

The first check removes each pair from the score and keeps all forecasts fixed. The second also removes those two dates from all later estimates. The two response coefficients stayed fixed throughout. In both versions, **any two of the following three dates reversed both scores**.

| Omitted dates | Brier gain after refitting | Log gain after refitting |
|---|---:|---:|
| 28 Feb 2016 and 5 Jun 2016 | −0.000097 | −0.000249 |
| 28 Feb 2016 and 9 Jun 2024 | −0.000139 | −0.000261 |
| 5 Jun 2016 and 9 Jun 2024 | −0.000169 | −0.000390 |

The joint event happened on all three dates. The shared sign raises its probability, so those hits help the model. Each pair of deletions leaves 21 of the same 23 dates. Treating the 253 comparisons as independent trials would greatly exaggerate the amount of evidence.

A practical check for a joint forecast is to name a specific outcome that the model prices only indirectly. If its implied probability is negative, fix the model before comparing scores. Even a consistent model still needs fresh evidence. This replay contains no market quotes, orders or fills.

## Reproduce the example

From the repository root with Python 3.10 or later, run

```sh
python3 -m research.joint
python3 -m research.joint --table
python3 -m research.joint --svg
python3 -m unittest discover -s tests -p 'test_joint.py'
```

[Forecasts and deletions](../research/joint.py) · [Figure code](../research/joint_chart.py) · [Independent checks](../tests/test_joint.py) · [Earlier comparison of referendum types](referendums.md)

Source for the regrouped votes, comparisons and chart is Swissvotes (2026), [*Swissvotes – die Datenbank der eidgenössischen Volksabstimmungen*](https://swissvotes.ch/page/dataset), Année Politique Suisse, Universität Bern. The derived vote statistics and chart are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Swissvotes did not endorse this analysis.

[Back to the execution lab](../README.md)
