# Can eleven straight improvements fall short of a 5% test?

**Yes, even if the test designer gets to target this exact sequence.** In eleven Czech Senate elections, a simple forecasting rule saved decision cost every time. Yet a model with zero expected savings on each date can give the entire observed win and loss sequence **5.81% probability**. Any deterministic test that rejects on this sequence would reject too often under that model.

The assumption that matters here is how much results on the same date can move together. We allow any dependence within an election. We also allow the forecasts to update between elections.

## One election you can check by hand

Use the [same decision rule](czech-decisions.md). A false win call costs 0.75 and a missed win costs 0.25. Call the first-round leader a winner only above a 75% forecast. The historical baseline always calls a loss in this replay. The model using the size of the lead adds some win calls.

In 2018 it added 13 calls and got 12 right. The saving was 12 × 0.25 − 1 × 0.75 = **2.25** across those races. Suppose that, before the results came out, the following two scenarios were possible.

| Probability | Results for the 13 calls | Saving |
| ---: | --- | ---: |
| 13/16 | The exact twelve winners and one loser recorded in the archive | +2.25 |
| 3/16 | All thirteen lose | −9.75 |

The expected saving is zero. The probability of the exact observed result is **81.25%**. The second scenario is deliberately extreme. Any test that promises to work under arbitrary dependence has to cover it.

## Why the probability is sharp

Let n be the number of added calls and K the number correct. Saving equals K − 0.75n. The null hypothesis says that, given the past and this date's forecasts, expected saving is at most zero on every date.

A particular result with k correct calls and probability p contributes pk to the expected number correct. All other outcomes contribute at least zero. Therefore p cannot exceed **min(1, 0.75n/k)** when k is positive. With k = 0 the upper bound is one. Putting any remaining mass on all losses attains the bound. Outcomes where the two rules agree can stay at their recorded values.

Multiply the conditional probabilities along the specified history. This uses the chain rule. At a history that leaves the target sequence we can always choose results that favour the old calls. Each later forecast may depend on earlier outcomes. The construction only needs the recorded forecasts along the target history.

## Three misses make the difference

The model added 94 calls, including one void race in 2016. Of the 93 with results, **90 were correct**. The three observed misses came in 2018, 2022 and 2024. Try both binary assignments for the void race purely as a sensitivity check.

| Year or group | Correct / added | Maximum probability of the specified result |
| --- | ---: | ---: |
| Seven dates with every call correct and no void | All | 3/4 per date |
| 2016 with the void counted as correct | 9 / 9 | 3/4 |
| 2016 with the void counted as wrong | 8 / 9 | 27/32 |
| 2018 | 12 / 13 | 13/16 |
| 2022 | 7 / 8 | 6/7 |
| 2024 | 9 / 10 | 5/6 |

Even counting the void as a win, the product is (3/4)⁸ × (13/16) × (6/7) × (5/6) = **426465/7340032**, about **5.81%**. Counting it as a loss gives **6.54%**. Omitting it from the 2016 counts gives 8/8, with the same factor as 9/9. These calculations do not assign a legal outcome to the race.

![The strongest evidence value reaches 17.21 or 15.30 depending on the void assignment. A hypothetical perfect record could reach 23.68.](streak.svg)

An evidence value here is any nonnegative statistic whose expected value under every null model is at most one. A value of 20 or more can then occur with probability at most 5%. If a model can put probability p on a history, the statistic there cannot exceed 1/p. For this sequence that ceiling is **17.21** even with the more favourable assignment. The same argument limits an earlier rejection, since that rejection would also occur on the complete path.

For any one history chosen in advance, a statistic paying the reciprocal of its maximum probability on that history and zero elsewhere attains its ceiling. Picking the target after seeing the results forfeits that guarantee. Each point in the chart is a separate upper bound. The perfect line holds the counts of calls fixed and illustrates the most the formula could reach with all calls correct. Changing earlier results could change later forecasts in a fresh replay.

## Scope and replay

This is a retrospective diagnostic for binary outcomes and the stated conditional mean restriction. The two-scenario construction is a counterexample to a statistical guarantee. It does not estimate how Czech voters behave. Additional assumptions about [dependence](pairwise.md) or the [distribution of winners](exchangeability.md) change the question. The [historical archive](czech.md) gives no proof of timely inputs or executable prices.

Run from the repository root with Python 3.10 or later and the standard library.

```sh
python3 -m research.streak
python3 -m research.streak --svg | cmp - docs/streak.svg
python3 -m unittest discover -s tests -p 'test_streak.py'
```

[Calculation](../research/streak.py) · [Figure](../research/streak_chart.py) · [Tests](../tests/test_streak.py) · [Anonymous input](../research/data/czech.csv)

Statistical data © Český statistický úřad (ČSÚ) 2026. [Adaptation and CC BY 4.0 attribution](../research/data/README.md#czech-senate-runoffs).
