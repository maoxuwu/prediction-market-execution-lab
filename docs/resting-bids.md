# What could a trader still cancel after the first fill?

[The Colorado bid](order-clocks.md) · [Data and audit trail](../research/data/README.md#partial-purchases) · [Offline code](../research/resting_bids.py)

One 2¢ order bought **7,948.28 shares in 35 matches**. The first block already contained four purchases. Even if the trader took 30 seconds to react to that block, most of the incoming orders by volume still lay ahead on their recorded clocks.

This matters for a low bid. Predicting the first trade and limiting the loss on the rest of the order are separate problems. [Would pulling the order after a quick repeat have helped across 107,264 orders?](repeat-fills.md)

![Cumulative Missouri purchases by incoming order time. Only 1,306 of 7,948 shares arrived by the first block timestamp plus 40 seconds. The final step alone adds 3,011 shares.](missouri.svg)

## A bid far behind the market

The [Colorado buyer](order-clocks.md) would have improved a 0.3¢ bid. In [Missouri's first district](https://polymarket.com/event/mo-01-democratic-primary-winner), the last paired quote 24 ms before a Cori Bush YES order's creation field was **31¢ bid, 33¢ offered**. Here a 2¢ order really would have been deep.

- **August 4, 13:47:12.179 UTC.** The order specified 7,948.30 shares. After 82 ms, the 2¢ bid level grew by exactly that amount. The complementary 98¢ offer showed the same size.
- **August 5, 00:17:18.243.** The [earliest incoming creation field](https://polygonscan.com/tx/0xdf4536a994e4f5742283ca2fb8d2d42327fe76d15a7b918790e976f09ddcb8b0) came 10½ hours later. It appeared second among the four matches for this bid in the block. The first one's field was 21 ms later.
- **00:17:21.** Four matches in [the first block](https://polygonscan.com/block/91456010) totalled 1,175.87 shares. The remaining 31 matched across 17 more blocks.
- **00:35:50.715.** The [last incoming order](https://polygonscan.com/tx/0x8e3e2785c4ef3b0d95b82fa7367c1f7be22aee9f13d63d96b9ff19884edbac03) bought NO. Of its 3,048.91 shares, 3,011.30 paired with this YES buyer. Across all matches the buyer received 7,948.28075. Bush YES paid zero. Holding these purchases alone would lose **\$158.97** before fees.

Could the order have been visible throughout? If so, before the first incoming order the *entire level* had to contain at least the amount later bought. Across 497 observed sizes, the minimum was 7,948.30. That passes a necessary test. But the longest gap was **63½ minutes**. The archive has no order IDs at that level, and a client can set an order clock before sending. We cannot tell whether the order stayed in the queue.

## A choice after the first purchase

Suppose a trader learns about the first match 30 seconds after the block timestamp. Allow five seconds to cancel and another five for error on the incoming clock. The cutoff is **00:18:01**. Incoming fields strictly later account for 6,642.10 shares, or 83.6% of this order's purchases. The chart uses creation fields for that comparison. Actual receipt, matching and cancellation times are unknown.

This order alone accounts for 88% of the purchased quantity in the later sample below. Remove it and a rule that waits for the first block has **zero** subsequent purchases to prevent in that sample.

## How much did the scheduled check help?

```sh
python3 -m research.resting_bids
python3 -m research.resting_bids --cancel-ms 30000
```

I also tried a warning that doesn't require a first fill. Start at midnight UTC following the catalogue date. Every five minutes, look at the last active second in the preceding 15 minutes, excluding the latest 30 seconds. If its volume-weighted price is below 20¢, stop taking risk on that side for the rest of the window. Missing data gives no warning.

At 00:15 the latest eligible price in Missouri was 29¢. At 00:20 it was 3.4¢. A one-minute check at **00:17** already saw 6.629¢. To see how much depended on starting on the minute, I moved the start in one-second steps. Every side uses the same offset.

| Review cadence | Offsets early enough for the first Missouri match, 5 s cancellation | With 30 s cancellation | Gross retained across both periods, 5 s cancellation |
|---|---:|---:|---:|
| Five minutes | 51 of 300 | 26 of 300 | −\$64.13 to −\$5.55 |
| One minute | 51 of 60 | 26 of 60 | −\$26.41 to −\$0.58 |

Allow ±5 seconds on **each** order clock. A warning strictly before the earliest possible maker time skips a new order. A later warning can remove an existing order only if it follows the latest possible maker time and takes effect strictly before the earliest possible incoming time. Keep the other purchases. The code holds all other flow fixed.

The offsets are alternative schedules on one history. None produced a positive total. The one-minute check on the minute excluded *every* later purchase, including the only paying one. A large saving against buying everything can come from doing almost nothing.

## Where the money went

[The standing-bid replay](withdrawals.md) assigns trades through 2¢ to a hypothetical new bid. Here I ask what **actual passive buyers at exactly 2¢** received. I restricted all nine dates to the same five-hour window. That keeps 57 of the original 64 June purchases and adds 51 from July and August. Only 18 of 161 eligible directions had such purchases. The two paying orders each requested 100 shares.

| Period | Orders | Shares requested | Shares bought | Paying shares bought | Gross if bought proportionally | Gross on recorded quantities |
|---|---:|---:|---:|---:|---:|---:|
| June | 50 | 3,584.85 | 2,670.70 | 10.20405 | +\$21.09 | −\$43.21 |
| July and August | 17 | 9,398.30 | 9,029.74 | 1.51 | −\$84.52 | −\$179.08 |

Count each order's original size once. Keep total purchases fixed and spread them in proportion to requested quantities. In June this would allocate 74.50 shares to the paying order. It actually received 10.20. With the same cost, **the missing 64.30 dollars of payout explain the entire difference**. The proportional column is an accounting comparison. No evidence says that extra winning quantity was available.

The [Tennessee match](https://polygonscan.com/tx/0xd6fb25326c493e41b4f17715d6b17eea32bae9849795eb709909023e122af158) shows why. The incoming order sold just eight shares. Another resting order accounted for 6.49 of them. This NO buyer got the remaining 1.51.

One more comparison shows how much this sample depends on Missouri. In June the maker creation field led the incoming field by at least one minute for **35.0% of purchased shares**. That rose to **90.4%** in July and August. Excluding the single Missouri order takes it down to **19.6%**. Excluding the whole race leaves only 259.51 shares and a 37.8% rate.

These are retrospective, conditional marks to settlement. The records omit unfilled orders, other positions and subsequent exits. I selected the Missouri case after seeing its size. Its timing says little about what a trader knew, how often a new order would fill, or the odds of another such trade.
