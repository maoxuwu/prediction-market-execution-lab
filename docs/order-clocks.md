# How deep was the winning 2¢ bid?

[Recorded buys and hypothetical fills](withdrawals.md#can-one-winner-in-fifteen-lose-money-at-2) · [A Missouri bid with 35 matches](resting-bids.md) · [Data and audit trail](../research/data/README.md#order-creation-clocks)

A bid at 2¢ sounds far from the market. For the one paying direction in the June sample of recorded 2¢ purchases, **the last visible bid before the buyer's order timestamp was only 0.3¢**. A 2¢ bid would have improved it.

This example stands out because it paid. To see how typical it was, the comparison below includes every recorded 2¢ purchase in the June sample.

## A buyer on each side

Take Barbara Kirkmeyer NO in the [Colorado Republican governor primary](https://polymarket.com/event/colorado-governor-republican-primary-winner). On July 1 UTC, the best bid fell from 20.1¢ to 0.1¢ in less than two seconds. The best ask stayed above 21¢.

![The NO bid falls away, recovers to 0.3 cents and steps up to 2 cents just after the NO buyer's order time. The ask changes little.](order-clocks.svg)

The order times come from **client-supplied creation fields**. The quotes and trade report use archive source times. These clocks need not agree. The step lines connect observations.

| UTC | Evidence |
|---|---|
| 01:56:12.784 | The last paired update before the maker timestamp showed 0.3¢ bid and 21.6¢ offered. |
| 01:56:13.311 | The NO order specified 100 shares for \$2. |
| 01:56:13.378 | The best bid rose to 2¢ with 100 shares displayed. |
| 01:56:14.737 | The incoming YES order carried a \$10 budget and a limit near 99.5¢. |
| 01:56:15.738 | The 2¢ level showed 89.79 shares. |
| 01:56:15.766 | The feed reported a YES purchase of 10.20405 shares at 98¢. |

The [on-chain match](https://polygonscan.com/tx/0xa540bd98efbdcd4c8eee0cc9b2871472849c769af74f26066464114798e4998e) paired **two buyers**. The YES buyer supplied \$9.999969 and the NO buyer supplied \$0.204081, before fees. Together they funded 10.20405 pairs. The incoming buyer used almost the whole budget at a single price. No large sale through several bids was needed.

The NO purchase marked to **+\$9.999969** at settlement, in isolation. Subtracting 10.20405 from 100 leaves 89.79595. The display was 0.00595 shares lower. The two-decimal size is suggestive, but there is no order identifier in the quote data tying that update to the buyer. The 67 ms between the order field and the quote update cannot measure submission latency.

The [standing-bid replay](withdrawals.md) gets 50 shares on this direction. It uses a **different transaction**. A trade report at 01:45:18.372, about 11 minutes earlier, included matches below 2¢. The replay assumes an existing 2¢ bid could intercept that flow. Crediting both purchases to one 50-share budget would count the capacity twice.

## How early were the other orders?

```sh
python3 -m research.order_clocks
python3 -m research.order_clocks --error-ms 0
```

Across nine races, **64 passive buy legs** map to 54 distinct maker orders and 46 incoming orders. For each leg, subtract the maker creation field from the incoming creation field. A positive difference places the maker earlier on these clocks. One incoming timestamp was zero, covering 71.42 shares. Another incoming field preceded the maker field by 909 ms.

| Minimum lead | Shares meeting it on observed clocks | Allow ±5 s on each clock and unknowns |
|---|---:|---:|
| 1 second | 2,698.53 | 2,216.03 to 2,831.52 |
| 10 seconds | 2,217.05 | 1,383.93 to 2,802.50 |
| 1 minute | 942.44 | 942.44 to 1,095.99 |
| 5 minutes | 245.61 | 245.61 to 327.03 |
| 1 hour | 0 | 0 to 71.42 |

Five-second errors in opposite directions can move a difference by ten seconds. Even the upper endpoint at one minute covers just 38.7% of the 2,831.52 shares. The allowance is a stress test. A precomputed or inaccurate timestamp could miss it entirely.

The time question differs from the price question. Take the last paired quote strictly before each maker timestamp, at most one second old. Of 54 orders, 23 would have ranked behind the best bid, 10 would have joined it and 8 would have improved it. **13 remain unknown.** The market could change between creation and acceptance.

The strongest evidence that an order spanned multiple matches comes from seeing the same order hash again. One 200-share order bought 70, 7.35, 39.38 and 83.27 shares in four transactions whose block timestamps span 69 seconds. Even that sequence leaves continuous queue residence unobserved.

For the SIG question, I'd record the best bid when deciding to quote, when the acknowledgement arrives, and immediately before the fill report. I'd keep the orders that never traded. This sample conditions on purchases, so it cannot estimate how often an order placed hours earlier would have traded.
