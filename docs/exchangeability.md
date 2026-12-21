# If every leader has the same chance, is every winning list equally likely?

Four districts hold runoffs. In one possible world, a coin toss decides whether leaders **A and B** win together or leaders **C and D** win together. Every leader has a 50% chance. Exactly two leaders win. Four of the six possible pairs can never win together.

In a second world, each pair wins with probability 1/6. The number of winners and each leader’s individual chance are unchanged. The two worlds disagree about **which leaders win together**.

That distinction matters in an [eleven-election Czech Senate replay](czech.md). Treating every list of a given size as equally likely gives a cumulative evidence factor of **352,714,764**. If all we know is that each leader has the same chance, the same score with the smallest valid divisor finishes at **1.21 × 10⁻²¹** here. A different test designed for equal chances finishes at **2.43**.

![The cumulative factor against uniform winner lists rises to 353 million. The adjusted score under equal chances falls to 1.21 times ten to the minus 21. A contrast ends at 2.43.](exchangeability.svg)

## Score a particular list

Before a runoff, take the [lead model’s probabilities](czech.md#the-comparison) and convert each one to odds, **a = q/(1−q)**. Give a list of winners the product of their odds. Divide by the average product over **all lists of the same size**. Call the result W. The program prepares the averages for every size before reading any winners.

Suppose the forecasts for A through D are 80%, 80%, 20%, 20%. Their odds are 4, 4, ¼, ¼.

| Winning pair | Product | W |
| --- | ---: | ---: |
| AB | 16 | 512/107 |
| AC, AD, BC or BD, each | 1 | 32/107 |
| CD | 1/16 | 2/107 |

The mean product is 107/32. Under uniform pairs, W has mean 1. In the coin-toss world it has mean **257/107**, about 2.40. Repeated observations from that world could make W look impressive even though all four leaders have exactly the same chance.

## Why the adjustment is so large

An evidence factor is nonnegative and has expected value at most 1 under the claim being tested. Here the expectation conditions on the earlier elections and the current first-round information. Such factors can be multiplied across elections if the condition holds at every step.

**Uniform lists.** Allow the number of winners to have any distribution. If all lists are equally likely given their size, W has conditional mean 1 for every size. This argument needs no assumption that seats are independent. The average product for size k is the coefficient of xᵏ in ∏(1 + aᵢx), divided by the number of size-k lists.

**Equal chances.** Let every leader share an unknown win probability, with arbitrary dependence within the election. Keep W and divide it by a single positive number R fixed before seeing either the count or the names. Pick any list and its complement with equal probability. Every leader now has a 50% chance. To work for this distribution, R must be at least the average W of the two lists.

For each k, try the k largest odds and their complement. Take the largest average across k. This gives the **smallest valid divisor**. The [proof](complements.md) covers every joint distribution with equal chances, including those supported on many lists. In the four-district example the coin toss between AB and CD is the worst case. Dividing W by 257/107 brings its expected value down to 1.

If the common chance is known to be 75%, use the same coin toss half the time and let all four leaders win the rest of the time. The required divisor drops to **182/107**. You would need evidence for that 75% assumption before using the smaller number.

In 2006, 20 of 27 leaders won. Their list scored 33.52. The test had to cover other possible totals as well. A coin toss between the top 13 and the other 14 gives the exact worst case. Dividing by about **1,956.80** gives that election a factor of about **0.0171**.

| Across 11 elections | Cumulative value |
| --- | ---: |
| W under uniform lists | 352,714,764 |
| W rescaled for equal chances | 1.21 × 10⁻²¹ |
| W divided by its maximum each time | 5.89 × 10⁻²⁵ |
| Separate test of equal chances | 2.43 |

For comparison, dividing W by its largest possible value keeps every factor at or below one. With the equal-chance divisor, each factor stays below two because even the complementary list has a positive score. These limits apply only to this particular score.

## Use a different test

Compare the leaders with the highest forecast H to those with the lowest forecast L. Let Z be the observed win rate in the top group minus the rate in the bottom group. Average tied forecasts within each group. Under equal chances the expected difference is zero, whatever the common probability.

Use **1 + cZ** with **c = (H−L) / [min(H, 1−L) + min(L, 1−H)]**. Since c is between 0 and 1, the factor stays nonnegative. To see why this weight is useful, consider one leader at each extreme. With their forecast probabilities fixed, the largest possible probabilities of a top-only and a bottom-only win are A = min(H, 1−L) and B = min(L, 1−H). Both arise when the two leaders win together as seldom as possible. This gives the lowest expected log factor. Maximising A log(1+c) + B log(1−c) gives c = (A−B)/(A+B). Averaging tied pairs cannot lower this worst-case log guarantee by concavity.

Only two elections moved this test. In 2018 both top leaders won, as did one of the two bottom leaders. In 2020 the top leader won and both bottom leaders lost. The two factors were 1.3807 and 1.7627.

## Reproduce the comparison

From the repository root, use Python 3.10+ and the standard library.

```sh
python3 -m research.exchangeability
python3 -m research.exchangeability --svg | cmp - docs/exchangeability.svg
python3 -m unittest discover -s tests -p 'test_exchangeability.py'
```

[Replay](../research/exchangeability.py) · [Chart code](../research/exchange_chart.py) · [Enumeration and timing tests](../tests/test_exchangeability.py) · [Data and exclusions](../research/data/README.md#czech-senate-runoffs)

The first four elections train the model. The replay issues 284 forecasts from 2004 through 2024. A court voided one race in 2016. Keep the original roster and take the smaller score across its two possible completions, each with its own count. W in 2016 ranges from 0.6521 to 3.5834. Using the other completion raises the eleven-election product to about 1.94 billion. The comparison assumes a meaningful complete binary outcome could have existed. Later training uses valid outcomes only.

This question followed inspection of historical results. The source files were generated in 2026 and combine both rounds. They cannot establish what was available before each runoff. A large factor against uniform lists does not tell us whether individual probabilities were calibrated or whether a trade was available. A small value after rescaling leaves the equal-chance question open.

Statistical data © Český statistický úřad (ČSÚ) 2026. The analysis and chart adapt the [Czech runoff table](../research/data/README.md#czech-senate-runoffs) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). No endorsement is implied.
