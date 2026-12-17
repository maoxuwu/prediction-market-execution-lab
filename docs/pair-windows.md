# How long did both offers last?

[The SIG two-leg example](experiments.md#when-two-nos-are-a-hedge) · [One-leg replay](offers.md) · [Data and rebuild](../research/data/README.md#two-no-windows)

A NO share on Alex Kelloff cost 85¢ at the best ask. A NO share on Dwayne Romero cost 9¢. If at most one can win, buying both NO contracts for 94¢ looks attractive. In Colorado’s third district, the cheaper offer showed 60 shares. **224 milliseconds later it still cost 9¢, but the displayed size had fallen to 2.55.**

I went back to the question behind my simulated trades in the SIG Predictions Cup. How much room is there for a second order once the first looks feasible? I used historical Polymarket books for 56 primary races, with a separate limit on each leg. These are retrospective observations. No orders were sent.

## Replay all four cases

```sh
python3 -m research.pair_windows --delay-ms 0
python3 -m research.pair_windows --delay-ms 250
python3 -m research.pair_windows --delay-ms 1000
python3 -m research.pair_windows --delay-ms 344 --shares 20
```

The clock starts the first time both best asks total at most 98¢ and each shows at least 50 shares. Each two-sided quote and each explicit size can be at most one second old. Require agreement with the complementary display. Keep the original limits and triggers even when changing the recheck quantity. The program accepts every integer delay from 0 through 1,000 ms.

| Race and UTC book date | NO A + NO B | First sizes A / B | First break | At +250 ms | At +1 s |
| --- | ---: | ---: | --- | --- | --- |
| NY-07 D, Jun 24 | 10 + 87¢ | 282.06 / 143.95 | 44 ms, B rises to 89¢ | A only | A unknown, B higher |
| CO-03 D, Jul 1 | 85 + 9¢ | 814.50 / 60 | 224 ms, B drops to 2.55 shares | A only | A only |
| Colorado governor R, Jul 1 | 29 + 65.5¢ | 83.94 / 84 | 6 ms, A rises to 39.1¢ | B only | A higher, B short |
| MI-13 D, Aug 5 | 26.3 + 71.2¢ | 76 / 60.01 | 344 ms, A drops to 21.03 shares | Both | Both short |

Michigan breaks a tempting rule. The smaller initial offer failed first in all three June-election cases. In Michigan the **larger** one failed first. At one second both asks were back at their starting prices, with just 1.03 and 30.01 shares. A price chart sampled at these two instants would miss the problem.

At +250 ms, only Michigan still showed both lots. A sequential check of one leg at +250 ms and the other at +1 s fails there in either order. A simultaneous check cannot establish that two orders would have filled together. The archive gives source timestamps, without the trader’s receipt clock, queue position, order acknowledgement or response to our own trade. A later display may come from a new order.

## What the archive can identify

Eight races met the price test. Four also met the size test. Here is where the **30.817 seconds** of qualifying price time went, summed across unrelated races.

| Evidence at both best offers | Seconds |
| --- | ---: |
| At least one size unknown or stale | 23.609 |
| Both sizes observed, at least one below 50 | 6.590 |
| At least 50 on each | 0.618 |

All four confirmed windows lasted less than 350 ms. That describes these observations only. Most low-price time lacks adequate depth evidence, and even the price test requires two fresh two-sided books. A missing update can hide a resting order. A valid but carried quote can already be gone. With a better ask, a short top level can also hide more shares up to the original limit.

The June elections contributed 3 cases across 24 races. Four other dates in July and August contributed 0 across 15. August 4, a date previously studied separately, contributed 1 across 17. The June 16 election lacked the required book file. Neither the available dates nor the 98¢ threshold constitute a blind market-wide test. [All 56 rows](../research/data/pair_windows.csv) include the races with zero detections.

## What one leg can cost

In CO-03 let `x` and `y` denote confirmed NO fills on Kelloff and Romero at the initial asks. If at most one wins and both contracts settle normally, at least `min(x, y)` dollars pay out. If neither wins, both pay. Subtract the full debit on **each** leg.

| Hypothetical fills | Debit | Lowest payout | Lowest gross P&L |
| --- | ---: | ---: | ---: |
| 50 A and 50 B | 47.00 | 50.00 | +3.00 |
| 50 A and 2 B | 42.68 | 2.00 | −40.68 |
| 50 A alone | 42.50 | 0.00 | −42.50 |
| 50 B alone | 4.50 | 0.00 | −4.50 |

Suppose every attempt ends with either +3 or −42.50. Breaking even would require the good state on 42.50 / 45.50 = **93.4%** of attempts. This is a two-outcome stress calculation. It omits zero fills, other payouts, partial fills, repairs and costs. The four windows cannot estimate that probability.

Costs can matter even with both fills. At the Michigan limits the 50-pair gross floor is \$1.25. Applying the [documented fee formula](https://docs.polymarket.com/trading/fees) at an **illustrative** rate of 0.05 to both legs would consume about \$1.00 before rounding. I did not reconstruct the historical fee schedule.

The [single-winner mechanism](https://docs.polymarket.com/concepts/negative-risk) and the archived questions support checking this scenario. Review the actual settlement terms before assuming a payout floor. If both could resolve YES, both NO positions could lose. A void or refund requires its own calculation. A [fill-or-kill instruction](https://docs.polymarket.com/trading/orders/create) on one order gives no joint guarantee. A missing reply leaves the position unresolved. The [offline journal exercise](experiments.md#when-the-reply-goes-missing) shows why guessing zero can lead to a second purchase.

## Starting with inventory

What if the first leg is already in the account? [Sell the NO I hold or buy the other NO?](exits.md) compares both routes at the original price limits, including cases where the second level changes the choice.
