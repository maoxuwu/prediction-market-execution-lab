# When does the count change the order?

On the A winner contract, the baseline model and frozen polls made **the same 11 purchases**. Halve the assumed error floor and a model that keeps the last valid count drops three purchases. Across seven contracts, blending that model with the market at the original floor improves the Brier score yet increases the known simulated loss from \$47.90 to \$99.96. Most of that difference depends on decisions made **before** the first usable tally.

These are retrospective checks on [one Colombian election](information-value.md). The outcome and baseline results were already known. Every order uses the same [displayed-depth assumptions](runoff.md#what-an-order-means-here). The examples use a 30-second news delay unless specified. Times are UTC.

[Code](../research/runoff_sensitivity.py) · [Tests](../tests/test_runoff_sensitivity.py) · [Data and credits](../research/data/README.md#colombia-runoff) · [Back to the study](information-value.md)

```sh
python3 -m research.runoff_sensitivity
python3 -m unittest discover -s tests -p 'test_runoff*.py' -v
```

## Which assumption keeps the orders identical?

The observed margin is (A − B)/(A + B). With reported progress r and n counted votes for A and B, the model uses observation variance `[0.20(1 − r)]² + f² + 1/n`. The floor f sets a minimum standard deviation for error in the margin. The original floor of 0.01 is one percentage point (pp). Halving f gives a late tally more influence. It leaves the frozen polls unchanged.

The table shows **attempts / net dollars** on A. F freezes the polls. After a bad edit R resets to the polls and V carries the last valid count. The fee per share at price p is `c × p × (1 − p)`.

| Floor (pp) | c | F | R | V |
| ---: | ---: | ---: | ---: | ---: |
| 1.0 | 0.01 | 11 / +6.09621 | 11 / +6.09621 | 11 / +6.09621 |
| 1.0 | 0.04 | 10 / +4.86382 | 10 / +4.86382 | 10 / +4.86382 |
| 0.5 | 0.01 | 11 / +6.09621 | 9 / +7.71195 | 8 / +8.51982 |
| 0.5 | 0.04 | 10 / +4.86382 | 8 / +6.52677 | 7 / +7.35826 |

At **22:08** the NO ask was 1.8¢. With c = 0.01, buying NO requires `1 − P(A) − 0.018 − 0.01 × 0.018 × 0.982 > 0.02`, or **P(A) < 96.182324%**. The original estimate was 90.12%. The smaller floor raised it to 96.51%. Cash, the fresh snapshot and the ten-minute cooldown all allowed the purchase.

Both update rules now skip the NO buys at 22:08, 22:18 and 22:28. Skipping 22:18 frees the token for a new decision at **22:19**. An invalid edition sends R back to the polls. It buys 50 NO at 1.6¢ for \$0.807872 including fees. V skips. A won, so spending less on NO helped here. A different result could reward the extra NO shares.

There is no longer a [constant probability](runoff.md#how-much-room-did-the-forecast-have-to-move) that reproduces this path. At the lower fee the 21:18 NO purchase required P(A) below 87.91%. Any such value would still buy NO at 22:08 given the same earlier orders. Even a smaller change matters. At a 0.71 point floor the original lower-fee A path survives, while at 0.70 it first changes at 22:18. None of these alternatives was chosen before the election.

## When did the apparent forecasting gain arise?

For each YES midpoint m and forecast q, fit one weight w in `m + w(q − m)` against the final payout. The table shows the unrestricted fit by row for V at the original floor. A negative weight becomes zero when restricted to [0, 1]. A0 is the winning 0–5 point margin bracket.

| Time window | Rows | V Brier | Midpoint Brier | Raw w | Rows without A0 | Raw w without A0 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 645 | 0.070117 | 0.033800 | −0.225595 | 535 | +0.163647 |
| Before | 257 | 0.121711 | 0.083441 | −0.529420 | 220 | +0.521622 |
| From first count | 388 | 0.035943 | 0.000919 | −0.097881 | 315 | −0.100038 |

Dropping A0 made the full-window weight positive. That gain came from the **poll-only minutes** before 21:39. From the first count onward, the fitted weight is zero even after dropping A0. On the full post-count panel, each of the seven contracts separately prefers zero weight. A10 contributes only four rows. At 90 seconds there are 381 rows. At 300 seconds there are 360 and A10 is absent. Both fits still choose zero on the contracts observed. These are repeated quotes on a single election.

## Does a better score make a better trading rule?

Run four fixed weights on V from 20:55. Each run starts with its own \$1,000 shared across seven contracts. Use the YES midpoint for both sides of a contract. When only NO is available, use one minus its midpoint for valuation (41 contract-minutes). A missing side stays unavailable for orders. The score always uses the same 645 YES rows, including skips. A blend uses market information, so only the model component is independent of price.

| Model w | Brier | Attempts | Positive fills | Known net (\$) | Held (\$) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0.00 | 0.033800 | 0 | 0 | +0.00000 | 0.000 |
| 0.25 | 0.038187 | 35 | 34 | −120.87881 | 0.000 |
| 0.50 | 0.045702 | 53 | 50 | −99.96280 | 0.000 |
| 1.00 | 0.070117 | 60 | 58 | −47.89716 | 5.125 |

At c = 0.01, the midpoint alone never clears the ask, fee and 2¢ hurdle. At w = 1, one A10 YES order has unknown arrival depth. Charging the full reserve for that losing claim lowers its path to −\$53.02216. Even then the 50% blend loses more.

At the lower fee the 50% blend and the pure model both attempt the same 12 A0 NO orders and buy 508.20 shares, losing \$104.62. The blend skips two A YES and two Bmargin NO orders worth a combined +\$37.86 on the model path. All four preceded the first count. A lower average forecast error can leave an expensive mistake untouched while removing profitable orders.

## Hold the earlier orders fixed

Switch weights at **21:39**, preserving all earlier attempts, cash, reserves and cooldowns. Compare rows with the same first column. Each fee column shows attempts / known net dollars over the whole run.

| Before | From first count | c = 0.01 | c = 0.04 |
| ---: | ---: | ---: | ---: |
| 0.50 | 0.50 | 53 / −99.96280 | 52 / −122.69169 |
| 0.50 | 1.00 | 53 / −99.96280 | 52 / −122.69169 |
| 1.00 | 0.50 | 60 / −48.18997 | 58 / −61.20353 |
| 1.00 | 1.00 | 60 / −47.89716 | 59 / −62.04531 |

After a 50% start, switching to 100% changes no orders. After a 100% start, switching to 50% costs \$0.29 at the lower fee but saves \$0.84 at the higher fee. For the 100% start the missing arrival predates the switch. Assuming the same fill on both paths cancels this uncertainty within each fee comparison. The \$52.07 gap in the lower-fee full runs cannot be attributed to the count alone.

As a separate check, start flat at 21:39 with fresh cash and no order history. The two weights produce identical 30-attempt paths at the lower fee, each losing \$29.58. Repeat at a 90-second news delay from its first usable count and the paths differ. Forecast accuracy, order selection and realised payoffs each need their own comparison.
