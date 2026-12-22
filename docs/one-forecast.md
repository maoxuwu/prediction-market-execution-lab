# Three votes, four ways to score one forecast

Suppose three proposals come to a vote, one at a time. You learn each result before forecasting the next. Each proposal can pass, win the popular vote but fail adoption, or miss a popular majority. This is a **synthetic** version of the [gap between popular support and adoption](nested.md).

Say all three proposals pass. A forecast that handled the three outcomes well can still lose badly on a simpler question. How much probability did it give to **no gap** each time?

The example below has 27 possible sequences. With the same four inputs, the best worst-case guarantee changes when a reader can score the forecast on any of four questions.

| Forecast | Score only the three-way outcome | Allow all four scores |
|---|---:|---:|
| Equal thirds every time | 1.728000 | 1.728000 |
| Optimized for the three-way outcome | **1.560000** | 1.682697 |
| Optimized for all four scores | 1.604290 | **1.604290** |

Smaller is better. Each number is the largest ratio of a reference model's likelihood to the forecast's likelihood over three votes. Its natural logarithm gives the extra cumulative log loss. The worst case can choose the sequence, the reference and the score. It must keep **the same reference and score for all three votes**.

## What goes into the forecast?

Each reference repeats its row on every vote. The forecaster may update the weights on these rows after each result. The three entries in any one forecast must use the same weights. Here that allows every probability vector with no entry above 40%.

| Reference | Adoption | Popular vote only (gap) | No popular majority |
|---|---:|---:|---:|
| A | 40% | 20% | 40% |
| B | 40% | 40% | 20% |
| C | 20% | 40% | 40% |
| Average of B and C | 30% | 40% | 30% |

There are four scores. One uses the probability assigned to the actual outcome. The other three ask whether adoption occurred, whether a gap occurred, and whether a popular majority failed. Each binary score uses the assigned probability for a yes and its complement for a no.

![The third forecast after two adoptions gives 31.0% to no popular majority. After adoption and a gap it gives that outcome 22.0%.](one-forecast.svg)

## Where the extra loss comes from

For the three-way score, list the best fixed-reference likelihood for every sequence. On the 21 sequences with a repeated outcome, one reference assigns 40% to every observed label. The other six contain all three labels. On those, the average of B and C wins with 0.30 × 0.40 × 0.30 = **0.036**. Each of the first three rows gives only 0.032. Dropping a model just because it averages two others would change the answer.

The 27 best likelihoods sum to 21 × 0.064 + 6 × 0.036 = **1.56**. Dividing each by 1.56 gives a distribution over sequences. Condition on the votes already observed to obtain the next forecast. Every sequence now has ratio 1.56. A smaller bound would require probabilities summing to more than one.

Go back to three adoptions. The three-way policy gives the gap a probability of 1/3, then 41/130, then 1/3. Reference A says 20% every time. The likelihood ratio for the binary question about a gap is

```text
0.8³ / [(2/3) × (89/130) × (2/3)] = 1.682697 rounded.
```

The reference earns credit each time the gap fails to occur. The probability of adoption alone cannot tell you that score.

## How to check the four-score answer

The first forecast is uniform. Set t to the positive root of 113t² − 23t − 8 = 0, about 0.386645. After one result, give that outcome t and split the rest equally.

- If the first two results match, give each unseen outcome r = (1+t)/(1+9t), about 0.309533.
- If they differ, assign 16/41 to each observed outcome and 9/41 to the remaining one.

The [program](../research/one_forecast.py) checks every sequence and every score using fractions. That gives an **upper bound**. To show that a competing strategy cannot do better, it also checks the following weighted cases. Pick any ordering of the three labels i, j, k and use all six orderings. Set g = (1−t) × (r/t + (1−r)/(1+t)).

| Sequence | Score | Weight |
|---|---|---:|
| i i j | Three-way | r |
| i i i | Did j occur? | 1−r |
| i j i | Three-way | 16g/41 |
| i j j | Three-way | 16g/41 |
| i j k | Three-way | 9g/41 |

At each observable history, sum the weighted log probabilities of the events that actually occur in these cases. The proposed probabilities maximize this sum. A short way to verify it is to check that the three partial derivatives agree. The log of a probability or a sum of probabilities is concave, so no reallocation can raise the weighted score.

After normalizing the weights, any competitor's worst loss is at least its average loss against this challenge. The proposed strategy minimizes that average, so its **smallest** ratio in the 30 cases is already a lower bound on the optimum. With the exact root all 30 ratios coincide. The rational approximation used in the program puts the two bounds less than 10⁻²¹ apart.

```sh
python3 -m research.one_forecast
python3 -m unittest discover -s tests -p 'test_one_forecast.py'
```

The [tests](../tests/test_one_forecast.py) also check the one- and two-vote versions. Both objectives have the same optimal ratio through two votes. Any two labels fit inside one reference's 40% pair. The first sequence that can expose the fourth row needs all three votes.

This exercise measures worst-case log loss for a fixed set of forecasts with immediate feedback. It supplies no historical prices, fills or estimate of trading returns.
