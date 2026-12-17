# After a quick repeat fill, should you cancel the rest?

[The Missouri order](resting-bids.md) · [Data and raw rebuild](../research/data/README.md#repeat-purchases) · [Offline calculation](../research/repeat_fills.py) · [Which limit order trades again?](fill-order.md)

One 2¢ bid in Missouri bought 7,948 shares in 35 matches. All of those shares expired worthless. One way to limit that loss would have been to pull the rest of the bid after a quick repeat fill, if it was still open.

Across **107,264** Polymarket buy orders with at least one recorded passive fill, a quick repeat did pick out orders likely to buy more. Removing those later purchases would have **given up \$46,034** of gross value at settlement. Leave out the November races in Texas and the same calculation **saves \$15,511**.

```sh
python3 -m research.repeat_fills
python3 -m research.repeat_fills --exclude-texas
```

## Stop the clock before asking what happened next

I expanded the study to all prices and dropped the [earlier two-candidate screen](resting-bids.md#where-the-money-went). The sample covers four US primary dates and the November general election. Each window starts at midnight UTC following the date in the table.

1. Start each order at the first second in which the archive shows it buying passively. Combine all its fills in that second. The order could already have traded before the window.
2. Flag a **repeat** if the same order buys passively in another second strictly before +25. Imagine reviewing at +30 with five seconds of data lag.
3. Leave the first 40 seconds untouched. Count another passive purchase only if its block time falls **after +40 and through +900 seconds**. End entry at 04:45 UTC, exclusive, so even the last order gets 15 minutes of observation.

| Election | Flagged orders | Buying again later | Matched rate | Cost avoided less payout forgone |
|---|---:|---:|---:|---:|
| Aug 4 | 336 | 43 (12.80%) | 5.45% | +\$1,254 |
| Aug 11 | 629 | 61 (9.70%) | 2.63% | +\$36,003 |
| Aug 18 | 117 | 18 (15.38%) | 5.14% | +\$1,110 |
| Sep 8 | 18 | 3 (16.67%) | 3.47% | −\$551 |
| Nov 3 | 6,395 | 746 (11.67%) | 3.17% | −\$83,850 |
| **All five** | **7,495** | **871 (11.62%)** | **3.26%** | **−\$46,034** |

For the matched rate, group orders by election date and first-second purchase price rounded down to the cent. Pick the same number of orders at random in each group. The expected number buying again is 244, compared with 871 observed. This benchmark knows the final number of flags in each group. It controls for differences in entry prices but does not give a trader a live decision rule.

## What does an alarm buy you?

**More shares to watch.** Only 871 of the 3,069 orders that bought again were flagged. But they accounted for 55.66% of the later shares. Count just the first 50 shares per order, including purchases already made in the first 40 seconds, and coverage falls to **9.55%**. The cap trims historical quantities. A genuinely smaller order could have filled differently.

**No stable reason to pull the bid.** The flagged orders spent \$1,364,609 on later shares with a terminal payout proxy of \$1,410,643. Removing them gives up the difference. Including the recorded fees changes the cost of removal to \$46,023. Texas is a sensitivity check chosen after seeing the results. Several contracts depend on the same election, so the number of orders overstates the number of independent bets.

What if the alarm just selects larger orders? Match the quantity removed within each date and price group as well. Relative to removing the same volume at each group's average loss per share, the flags save \$1,439. Excluding November in Texas changes that small advantage to a \$611 disadvantage. The [calculation](../research/data/README.md#repeat-purchases) uses future volume for comparison only.

**A warning can arrive too late.** A different rule checks the last traded second after the first fill and before +25. Did its volume-weighted average price, in the buyer's direction, fall at least 2¢ below this order's own first-second average? Across 7,775 such orders, **zero** bought again in the later interval. A buy limit above a subsequent trade may already have been consumed or withdrawn. This result says nothing about losses on shares already bought.

## What I would monitor

After a partial fill, first reconcile the executed quantity and check how much of the order is still open. A quick repeat gives a reason to prioritise that check. Deciding whether to cancel also requires a fresh valuation of the remaining risk.

The figures pool historical orders across traders and assume the later shares are held to their terminal value. The calculation erases purchases while holding other flows fixed. An actual cancellation could change the queue, the trades that follow and the price. [Polymarket matches orders offchain](https://docs.polymarket.com/concepts/order-lifecycle). A block timestamp alone cannot establish when a match could still be stopped. These records also cannot tell us what the other trader knew.

For inventory already on hand, [whose price recovered?](price-recovery.md) compares the next five minutes of buying and selling on these same election dates.
