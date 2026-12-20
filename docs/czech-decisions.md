# When does a better forecast lead to a worse call?

Suppose a first-round leader has a 70% chance of winning the runoff. Should you call the race for that candidate?

- With equal costs for the two mistakes, call a win. The chance of error is 30% instead of 70%.
- If a false win call costs three times as much as a missed win, call a loss. Calling a win now costs 3 × 0.30 = 0.90 in expectation. Calling a loss costs 1 × 0.70 = 0.70.

The probability stayed at 70%. The better action changed.

## Same 283 runoffs, different costs

Take the two [Czech Senate forecasts](czech.md) as given. The lead model **q** uses the size of the first-round lead. The historical rate **h** gives everyone in the same election the same probability. Across eleven elections, q had lower mean squared error, 0.15959 against 0.17626.

Normalize the two error costs to sum to one. Charge **t** for predicting a win that never happens and **1 − t** for missing a win. A correct call costs zero. Call a win when the probability exceeds t. None of the scored forecasts ties these three thresholds.

| False call to missed win | t | Calls corrected by q | Calls made worse by q | Mean cost of q minus h |
| --- | ---: | ---: | ---: | ---: |
| 1 to 3 | 0.25 | 0 | 0 | 0 |
| Equal | 0.50 | 26 | 35 | +0.01628 |
| 3 to 1 | 0.75 | 90 | 3 | −0.07126 |

The counts pool races. The cost column averages within each election first and weights all eleven elections equally. At equal costs, h calls every leader a winner. Switching to q changes 61 calls and adds nine mistakes. At the higher threshold, h calls every leader a loser. Of the 93 leaders q picks to win, 90 do.

Why can the model with lower Brier loss make more mistakes? Brier loss equals twice the average decision cost across the **whole** range of thresholds from 0 to 1. For an eventual loser with forecast p, twice the area under the cost curve is twice the integral of t from 0 to p, or p². For a winner it is twice the integral of 1 − t from p to 1, or (1 − p)². A smaller total area allows a higher cost at a particular threshold.

## How much did the choice of baseline matter?

Give a second benchmark a strong advantage. After seeing each election’s results, let it pick the cheaper of calling **every** leader a winner and calling **every** leader a loser. If the observed win rate is u, those two costs are t(1 − u) and (1 − t)u. This is a way to measure how much it helps to distinguish races within an election. It requires hindsight.

At t = 0.75, this benchmark prefers calling everyone a winner in eight elections. The average saving from the lead model falls from **0.07126 to 0.01671**. It still saves cost in seven elections, and across both halves of the sample. Skipping any one election’s score while keeping its contribution to later training also leaves a saving.

![Cost difference by election. At equal cost the lead model beats the historical rate in one election. At three to one it beats that rate in eleven and the better constant call in seven.](czech-decisions.svg)

In 2008, 23 of 26 leaders won. At t = 0.75 the lead model picked five winners and missed 18. Its cost was 18 × 0.25 / 26, about 0.173. Calling everyone a loser cost 0.221. Calling everyone a winner cost just 0.087. Beating the historical rate that year required only a few good calls.

## Can the four uncertain records change the answer?

Keep the [same source exceptions](../research/data/README.md#czech-senate-runoffs). Allow the incomplete 1998 race and the three disputed 2006 races to be absent or to take any valid two-round shares and either result. A replacement must be the same race when scoring its own election and training later forecasts. The void race stays excluded. Compare q to the better constant call in hindsight.

| Cost difference at t = 0.75 | Main records | Worst case |
| --- | ---: | ---: |
| All eleven elections | −0.01671 | −0.00489 |
| 2004–2012 | −0.02009 | +0.00399 |
| 2014–2024 | −0.01389 | −0.01229 |
| Skip the 2020 score | −0.01068 | +0.00135 |

Here is a short way to check the worst case.

1. Bound each forecast by giving every uncertain earlier comparison zero or one. Adding zeros can only lower an average and adding ones can only raise it. This covers absent records too.
2. Give each known winner the lowest forecast and each loser the highest. Allow a harmful choice at an exact tie. Count every additional race as a mistake. This deliberately allows predictions that may be impossible together.
3. For the three 2006 races, try each number present and every possible number of wins. That fixes the cost of the better constant. Average the resulting bounds by election and compare all ten configurations.

With at most two disputed leaders losing, every group still favours q. To reach the upper bounds, leave out the incomplete 1998 race. Give **all three** disputed leaders 80% of the first-round top-two vote and 40% in the runoff. Refit the whole history. This single example attains all fourteen upper bounds. Only the early group and the group skipping the 2020 score change sign.

All three leaders actually won in the main records. This example deliberately reverses their outcomes, far beyond the observed publication discrepancies. At equal costs the opposite conclusion is stable. Even if every uncertain choice favours q, it costs at least 0.00434 more than the better constant in each group.

## Replay

Run from the repository root with Python 3.10+ and the standard library.

```sh
python3 -m research.czech_decisions
python3 -m research.czech_decisions --svg | cmp - docs/czech-decisions.svg
python3 -m unittest discover -s tests -p 'test_czech_decisions.py'
```

[Code and chart](../research/czech_decisions.py) · [Tests](../tests/test_czech_decisions.py) · [Anonymous inputs](../research/data/czech.csv) · [Forecast construction](czech.md)

The costs are hypothetical. The comparison followed inspection of the historical forecasts. The archive cannot show which versions were available before voting. These results cover eleven election dates and contain no quotes, fills or evidence of tradable returns.

Statistical data © Český statistický úřad (ČSÚ) 2026. [Adaptation and CC BY 4.0 attribution](../research/data/README.md#czech-senate-runoffs).
