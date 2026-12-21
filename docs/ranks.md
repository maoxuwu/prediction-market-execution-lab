# Can the order of tied reports settle the score?

Yes, for these 11 Czech Senate elections. When two districts both print 54%, it matters which first-round leader actually had the larger share. With a fixed rule for checking those ties, **eight checks per election still allow a reversal. Nine rule it out.**

![With at most eight checks per election the largest Brier difference is positive at +0.00003003. With nine the maximum is negative at −0.00021350. Full ranks reduce the maximum to −0.00035287.](ranks.svg)

[Original forecasts](czech.md) · [What rounding erases](precision.md) · [Data and licence](../research/data/README.md#czech-senate-runoffs) · [Replay](../research/ranks.py) · [Tests](../tests/test_ranks.py)

## Why one comparison can matter

Take four previous elections, each with a single runoff. Every leader printed 70% in round one and 50% in the runoff. Each won. The smoothed historical win rate is 5/6.

Now two leaders both print 70%. One will lose and the other will win. Each could receive a [lead-model probability](czech.md#the-comparison) ranging from 1/6 to 5/6. With no rank evidence, the loser could get 5/6 and the winner 1/6. The lead model would score **1/3 worse** on average than the historical rate.

Suppose we also know the losing leader had the smaller first-round share. For the same history, a smaller share cannot produce a higher forecast. The most damaging pair of forecasts is now a tie at either endpoint. Both models then have the same average loss. The extra fact rules out the reversal.

## What we kept

Start with the same anonymous table of 15 elections. Keep each winner, source status and both shares rounded to whole percentages of the top two votes. Keep the first four elections as training. In every later election, freeze the whole batch before adding the outcomes to history. One of the 284 forecasts was later voided. Score the other 283, weighting races equally within each election and elections equally in the final average.

For each election, start with a proposed list sorted by first-round share. Look only inside groups that printed the same percentage. Check the largest groups first, breaking size ties by the lower printed percentage. Within a group, start at the low end and check adjacent pairs. Each check establishes one strict inequality. Unchecked positions are free to change unless other evidence fixes their order. This counts comparisons on a supplied list. It excludes the work of finding the list.

| Checks per test election | Checked pairs across 11 elections | Largest possible Brier difference |
| --- | ---: | ---: |
| Up to eight | 87 | +0.000030028522 |
| Up to nine | 96 | −0.000213497317 |
| All available | 113 | −0.000352865143 |

Difference means loss of the lead model minus loss of the historical rate. Each number is a maximum over complete histories and is rounded here for display. At eight checks a compatible history favours the historical rate. At nine, even the worst history favours the lead model. Smaller caps admit every history allowed at eight and larger caps preserve all the constraints at nine. This establishes the boundary for this particular order of checks.

For the two limited cases, the upper bound uses no ranks from the initial four elections. The matching example satisfies all those ranks too. The full case retains all ranks throughout. Each test election keeps the same checked pairs when it becomes training data.

## How to check the maximum

Run from the repository root with Python 3.10+ and the standard library.

```sh
python3 -m research.ranks
python3 -m research.ranks --svg | cmp - docs/ranks.svg
python3 -m unittest discover -s tests -p 'test_ranks.py'
```

The [upper bound](../research/rank_bound.py) and [matching example](../research/ranks.py) answer different questions. Could any history score worse? Can one history actually attain that score? The program requires the answers to agree exactly as fractions. The answer is conditional on the archived report cells, outcomes, eligibility and extra comparisons. We do not know that such a ranked bulletin was available before voting. A lower loss here establishes no trading result.

<details>
<summary>Proof and certificate format</summary>

### One value in both roles

Scale shares by 200. Call the first share X, the runoff share Y and the historical threshold T = 100 + X − Y. A printed 54% gives 107 ≤ X &lt; 109. Intersect every interval with the winner evidence and the definition of a first-round leader. The same X affects its own forecast and every later use of T.

A tie between the current X and an earlier T gives half credit. To bound the worst score, consider adding a tiny positive amount to every X, using a different amount per year. In one version the amounts increase by year, in the other they decrease. Upper endpoints are open. The changes can preserve all strict comparisons and ranks while sending every tie in opposite directions. The original forecasts are the means of the two versions. Convexity of squared loss ensures that one version scores at least as badly. This justifies using strict comparisons in the maximization.

### A bound that anyone can verify

Write m = 1 when the current X falls below an earlier T. At the centre c of the current printed interval, the quantity

    A = m + 1[X ≥ c] − 1[T ≥ c]

is always 0 or 1. The same threshold indicators are connected to the earlier first-round share by the allowed range of X − T. Indicator comparisons at the ends of the cells and the verified rank inequalities give further implications.

Each row of [rank_weights.csv](../research/data/rank_weights.csv) assigns a signed multiplier to an earlier race and a later target. These are zero-based positions after excluding the incomplete first-round row and retaining the void row. Divide units by 10¹³ for full, 10¹⁶ for nine and 10¹⁷ for eight. Positive multipliers add their magnitude times A to the objective. Negative ones add their magnitude times (1 − A). Either adjustment can only raise the score on a real history. We can now drop the requirement that A stay between zero and one. The file contains coefficients for checking this bound. It carries no additional vote observations.

For a single forecast q = U − Σ aᵢmᵢ with L = U − Σ aᵢ and outcome z, expand the square.

    (q − z)² = (U − z)² + (2z − L − U) Σ aᵢmᵢ − Σᵢ<ⱼ aᵢaⱼ |mᵢ − mⱼ|

The remaining problem has linear gains, hard implications and disagreement charges. After clearing denominators, an [integer flow](../research/rank_flow.py) gives a bound. The checker verifies capacity, conservation and equality of flow and cut. The multipliers were found by linear optimization after seeing the labels. Their provenance is unnecessary for the inequality. A poor choice can leave a gap.

Finally, solve the strict difference inequalities for the maximizing comparison signs. Allow a small positive clearance by multiplying integer boundaries by more than the number of variables and subtracting one on strict edges. Reconstruct one X and one Y per race with a result. Check every percentage, outcome and required rank. Replay the [original forecasting routine](../research/czech.py) on that history. Exact equality between its score and the upper bound proves the maximum.

</details>

Statistical data © Český statistický úřad (ČSÚ) 2026. The [anonymous table](../research/data/README.md#czech-senate-runoffs) is used under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This study rounds shares again, retains selected comparisons and computes new bounds and examples. No endorsement is implied.
