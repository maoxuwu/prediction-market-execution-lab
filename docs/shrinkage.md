# Did matching similar seats improve the forecast?

A forecast that gave more weight to similar seats cut average Brier loss from **0.260105 to 0.256006**. Then I switched off the matching and kept the same pull toward 50%. Loss fell further, to **0.252155**.

The second step changes the interpretation of the first. The model improved on the baseline even though the extra weight on similar seats made its predictions worse. All three forecasts still lost to reporting 50% on every seat.

![At half scale, the forecast with both changes saves 0.00410 in loss. Changing only the amount of shrinkage saves 0.00795.](shrinkage.svg)

```sh
python3 -m research.shrinkage
python3 -m research.shrinkage --scale 1 --omit 2021-12-16
python3 -m research.shrinkage --certify
python3 -m research.shrinkage --svg
```

[Data and sources](../research/data/README.md#uk-by-elections) · [Original forecast](retention.md) · [Calculation](../research/shrinkage.py) · [Tests](../tests/test_shrinkage.py)

## Two things change when a weight gets smaller

Use the same [38 UK by-elections on 30 dates](retention.md). The target is whether the party that won the general election holds the seat. Use only by-election results more than 14 days old. Each historical date starts with one unit of weight split evenly among its seats. A gap of ten percentage points between the historical and target general-election margins halves the weight. A gap of twenty points cuts it to a fifth.

Suppose a forecast starts with 8 historical dates and a hold rate of 75%. Adding one hold and one loss gives **70%**. Now suppose the weights add up to 2 and the weighted hold rate is still 75%. The same two extra observations bring the forecast to **62.5%**. The estimated rate did not move. The smaller total weight gave the two extra observations more influence.

To separate those effects, let *n* be the number of dates, *M* the total similarity weight, *r* the ordinary hold rate and *s* the similarity-weighted rate. Multiply all similarity weights by the same positive number *x*. This changes their total while keeping *s* fixed. Every forecast uses (1 + strength × rate) / (2 + strength).

| Forecast | Rate | Strength | Mean loss at x = ½ |
| --- | --- | --- | ---: |
| Baseline | r | n | 0.260105 |
| Matching alone, with the original normalisation | s | n | 0.265586 |
| Shrinkage control | r | xM | **0.252155** |
| Both changes | s | xM | 0.256006 |

The control still uses the election margin to set the amount of shrinkage. It gives each historical date equal influence on the estimated hold rate. We average squared errors within each test date and then across dates. Half scale illustrates the decomposition. It was chosen after looking at this history.

## Checking every positive scale

On the complete panel, matching raises loss relative to the shrinkage control **for every x > 0**. An integer calculation checks the entire range, including scales outside the chart.

For a seat with outcome *y*, subtract the control's squared error from the squared error with both changes. The difference is

```text
x M (s − r) [2(1 − 2y) + x M (s + r − 2y)] / (2 + x M)².
```

Divide each term by the number of seats voting that day. Remove the common positive factor *x* and multiply by the product of all 38 positive denominators. That leaves a polynomial of degree at most 75. **All 76 coefficients are positive.** The sign follows without testing a grid. The program uses exact fractions for the stored margins and integer polynomial arithmetic. The optional certificate takes longer than the score calculation.

## Which result can overturn this?

[Richmond Park](retention.md#give-both-forecasts-the-same-information) had no candidate from the original winning party. Repeat the comparison giving every forecast the same information. First give the seat zero probability, then also exclude its outcome from later training. Its contribution to the difference vanishes. In both cases all 74 remaining coefficients are positive.

The comparison is sensitive to the dates used for scoring. At scale 1, remove **16 December 2021** from scoring alone. Keep its outcome in the history of later forecasts.

| Treatment of Richmond Park | Both minus control, all 30 dates | Without that score, 29 dates |
| --- | ---: | ---: |
| Original | +0.004729 | +0.002949 |
| Give every forecast zero on that date | +0.001522 | −0.000370 |
| Also refit without that result | +0.002763 | −0.001319 |

The negative entries favour matching. This deletion is a retrospective sensitivity check. It gives no reason to exclude the date from the original test. A result about all scales on one fixed history does not establish performance on future elections. The archive also cannot establish the information available before each vote or any trading return.

Contains Parliamentary information licensed under the [Open Parliament Licence v3.0](https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/). No endorsement is implied.
