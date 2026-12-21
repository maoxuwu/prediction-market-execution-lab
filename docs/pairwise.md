# How sensitive is the evidence to same-day dependence?

A forecast ranks districts. The first-round leaders in its strongest districts keep winning the runoffs. Could every leader still have the same chance, with groups of districts moving together?

The answer depends on how much dependence we allow. In an eleven-election Czech Senate replay, the peak evidence factor is **174** if every pair of results has absolute correlation at most **0.07**. Raising that limit to **0.08** brings the peak down to **127**. Removing the 2020 election and retraining brings it down to **40** even at 0.07.

![Peak factors fall below the reference level of 160 at 0.08 for the full history and 0.04 after removing 2020. Across fifteen refits the last passing grid point ranges from 0.03 to 0.08.](pairwise.svg)

The horizontal line marks 160. The vertical dashed line on the right marks the full history’s last passing grid point, 0.07. Each refit removes the year from both training and testing, then waits for four earlier elections again. Removing 2016 gives the highest last passing point, 0.08. Removing 2020 gives the lowest, 0.03.

The limit is an assumption about the joint distribution of results **given the information at forecast time**. We did not estimate a correlation of 0.07. A failure to reach the line leaves open both unequal chances and many ways districts might move together.

## Start with four districts

Take [the four leaders from the winner-list example](exchangeability.md). Give A and B forecasts of 80% and C and D forecasts of 20%. Suppose A and B win. Count a win as 1 and a loss as 0.

| Assumed limit on absolute correlation | Weight per win for A and B | Weight per win for C and D | Sum for these results | Evidence factor |
| ---: | ---: | ---: | ---: | ---: |
| 0 | +1.20 | −1.20 | 2.40 | 4.74 |
| 1 | +0.30 | −0.30 | 0.60 | 1.88 |

If one fair coin decides whether A and B win together or C and D win together, each leader has a 50% chance. The second row allows this process. The first rules it out. When C and D win instead, the second row’s factor is 0.118. The coin toss gives an average factor of exactly 1.

The first row still allows some dependence. Toss two independent fair coins and let a third indicator be 1 when the coins disagree. Every pair is independent, but knowing the first two indicators determines the third.

## Turn one election into one factor

The claim under test has two parts. Everyone on the same date has the same unknown win probability, and every pair has absolute correlation at most ρ. The common probability may change from one election to the next.

Choose weights w that sum to zero before seeing any runoff results. The weighted sum S of the winners has conditional mean zero. Write N for the sum of the absolute weights. A bound on its variance is

```text
V = ((1 − ρ) sum of squared weights + ρ N²) / 4.
```

Expand the variance, bound each covariance by ρ times the common variance, and use the fact that a binary result has variance at most ¼. The bound is sharp. With probability 1−ρ give every leader an independent fair coin. Otherwise give the positive group one fair coin and the negative group its opposite. This construction reaches V. Positions with zero weight can have their own independent coins.

Now compute **T = max(0, 1 + S)² / (1 + V)**. Before clipping, the numerator has conditional expectation at most 1 + V. Clipping prevents a large move against the forecast from earning a large factor. It can reduce the mean, so the denominator may be conservative for T.

### Where the weights come from

Replace each unknown outcome by its first-round forecast q. Maximize the forecast-weighted sum minus half the variance bound. This rewards separation while charging for shared movements. The optimum obeys a testable condition for a single constant c.

```text
Positive weight     4qᵢ − (1 − ρ)wᵢ = c + ρN
Zero weight         |4qᵢ − c| ≤ ρN
Negative weight     4qᵢ − (1 − ρ)wᵢ = c − ρN
```

These conditions follow by differentiating the concave objective with the zero-sum constraint. At zero weight the absolute value allows slopes anywhere from −1 to 1. The program starts at the two ends of the sorted forecasts and adds positions until both cutoffs fit. At ρ = 0 the weights are four times the forecasts’ deviations from the mean. At ρ = 1 only the highest and lowest groups receive weight. Tied forecasts receive equal weights.

## Read the path

For each fixed s from 0 to 1, multiply **1 − s + sT** across elections. Average the products by integrating over s. Use the same s throughout each product. This lets some of each product remain unaffected by a particularly bad election. The code integrates the resulting polynomial exactly.

Under the two assumptions, every new factor has conditional expectation at most 1. The average product starts at 1 and is a nonnegative supermartingale. A procedure fixed in advance would therefore have probability at most 1/160 of ever reaching 160 under a fixed valid limit. The reference level comes from dividing a 5% error budget among eight comparisons in the broader study. This replay uses a previously examined archive. Treat the level as a sensitivity reference. It gives no fresh significance guarantee.

| Absolute correlation limit | Peak, all elections | Peak, refit without 2020 |
| ---: | ---: | ---: |
| 0 | 17,160.41 | 1,914.26 |
| 0.03 | 1,094.09 | 177.05 |
| 0.04 | 614.30 | 110.42 |
| 0.07 | 173.79 | 39.96 |
| 0.08 | 127.14 | 31.18 |
| 0.10 | 70.09 | 19.39 |

A **peak** is the largest reading after an election. The first miss is the smallest limit on the grid whose peak is below 160. The grid runs from 0 to 1 in steps of 0.01. The test stops counting passes at the first miss because changing the limit also changes the weights. The evidence can rise again.

For example, repeat a four-position forecast of (0, 0.1, 0.9, 1) with only the last position winning, ten times. The final factors at limits 0, ½, ⅔ and 1 are **292.94, 113.01, 442.59 and 186.09**. The underlying assumptions get weaker in one direction, yet the reading crosses the line twice.

## Reproduce the checks

```sh
python3 -m research.pairwise --refit
python3 -m unittest discover -s tests -p test_pairwise.py
```

The [calculation](../research/pairwise.py) prints all 101 limits, all omissions and the four-position example. Use `--svg` to print the [figure](pairwise.svg). The [tests](../tests/test_pairwise.py) verify the variance construction, optimality conditions, ties, path integration and training history.

The [original lead forecast](czech.md#the-comparison) uses strictly earlier elections and the current first-round shares of the two finalists. The full calculation includes 284 positions in 2004–2024. For the void race in 2016 we keep the forecast and take the smaller factor across its two possible outcomes. There are 283 observed results. The [archive limitations](czech.md#what-the-archive-cannot-tell-us) still apply. A large factor challenges a joint claim about chances and dependence. It cannot establish that the forecasts are calibrated or that any price was available.

Statistical data © Český statistický úřad (ČSÚ) 2026. [Adaptation and CC BY 4.0 attribution](../research/data/README.md#czech-senate-runoffs).
