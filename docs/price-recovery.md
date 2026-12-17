# Whose price recovered?

[Deep bids after the SIG Predictions Cup](cent-bids.md) · [What to do with a partial fill](repeat-fills.md) · [Data and raw rebuild](../research/data/README.md#price-recovery)

Suppose my low bid fills during a sell-off. Five minutes later the chart shows that half the drop has reversed. **Could I have sold there?** I came back to that question after the competition using Polymarket election trades.

## A rebound with no sale at the line

At 00:15 UTC on November 4, 2026, the NO token on one Kentucky 6th District contract had fallen from **12.052¢ to 10.000¢**. Halfway back was **11.026¢**. Over the next five minutes the following trades went through, expressed in NO.

| Who initiated the trade? | Shares | Cash equivalent | Volume-weighted price |
| --- | ---: | ---: | ---: |
| Buyers | 426.78 | $49.0736 | 11.499¢ |
| Sellers | 100.00 | $9.3000 | 9.300¢ |
| Both | 526.78 | $58.3736 | **11.081¢** |

Divide $58.3736 by 526.78 and the pooled price clears the line. Among the 100 shares sold by aggressive sellers, **zero** traded that high. Someone with a resting offer might have sold to the buyers. Someone wanting to sell immediately needed a bid. The trades alone cannot establish which bids I could have reached or where an offer would have sat in the queue.

This is [market 895, second 900](../research/data/moves.csv) in the panel. I picked the first November example by time, then market number, with trades both ways, a pooled recovery and no incoming sale averaging that high. I then checked each leg of those sales. The two sides traded in different seconds here, so prices could also have moved between the trades.

## Count it three ways

From the repository root with Python 3.10+ and no network access, run

```sh
python3 -m research.recovery
```

On each of the [five election dates](repeat-fills.md), use the following UTC morning. Every five minutes from 00:15 through 04:40, leave ten seconds of history unused. Compare the last available minute with the previous nine. Both periods need trades. Take whichever side, YES or NO, fell at least 2¢. This defines a **move** before looking at what happens next.

Use the next five minutes to ask whether each volume-weighted price came at least halfway back. Restrict that comparison to windows with trades **both ways**. Buy and sell refer to the incoming order's economic direction after converting complementary trades. The last two columns count pooled recoveries where the sale average fell short and, more strictly, where every individual sale leg fell short.

| Election date | Moves | Both ways | Buy | Pooled | Sell | Sell average short | Every sale short |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026-08-04 | 81 | 57 | 16 | 14 | 11 | 5 | 3 |
| 2026-08-11 | 108 | 81 | 21 | 18 | 12 | 7 | 3 |
| 2026-08-18 | 46 | 27 | 12 | 11 | 9 | 2 | 2 |
| 2026-09-08 | 16 | 14 | 1 | 1 | 0 | 1 | 1 |
| 2026-11-03 | 1,481 | 931 | 260 | 207 | 149 | 69 | 34 |

November also had 182 windows with only buying, 155 with only selling and 213 with no subsequent trade. I kept all 550 in the move count. The 931 comparable windows are a selected subset. No signal at 00:15 could require observing both sides by 00:20.

## What if buyers and sellers traded at different times?

| November comparison | Windows | Buy recoveries | Sell recoveries |
| --- | ---: | ---: | ---: |
| Full window, both sides traded | 931 | 260 | 149 |
| Full window, at least one shared block second | 409 | 104 | 75 |
| Same 409 windows, only shared seconds, equal time weights | 409 | 95 | 84 |

First the sample changes. Then the weighting changes. For the last row, compute a buy and a sell average within each shared second, then weight those seconds equally. Only 11 more windows clear the line on the buy measure. Giving each of the 70 election events equal weight changes the buy-minus-sell difference from **+2.69 to −0.21 percentage points**. A few active markets can dominate the count. A block second can cover several matches, and [settlement follows matching](https://docs.polymarket.com/concepts/order-lifecycle). The comparison cannot isolate the spread.

For an inventory replay I would track price recovery separately from an [exit at a visible bid](exits.md). A passive exit needs its own queue and timing assumptions. These historical marks tell us how much the choice of price matters. They leave the trader's information and the ability to exit unresolved.
