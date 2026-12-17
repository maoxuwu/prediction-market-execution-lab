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

## Can both prices fall during a rebound?

Yes. At **02:35 UTC on November 4**, the NO price on a Tennessee 9th District contract had fallen from 44.569¢ to 41.946¢. Halfway back was 43.258¢. Here is [market 1350, second 9300](../research/data/moves.csv). Each side's price is its average over the indicated period.

| Period | Buyer-initiated shares | Buy price | Seller-initiated shares | Sell price | Buyers' share of volume | Pooled |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Last available minute | 12.51 | 53.000¢ | 250 | 41.393¢ | 4.77% | 41.946¢ |
| Next five minutes | 46 | 48.130¢ | 12.489662 | 41.000¢ | 78.65% | 46.608¢ |

Both averages fell. The more expensive side went from less than one twentieth of volume to over three quarters. Apply the old **4.77%** weight to the new buy price and the remaining weight to the new sell price. Using unrounded inputs gives **41.340¢**. This holds the observed side prices fixed for arithmetic. Different orders might also have changed those prices.

That reversal was rare. Across all five nights, 1,078 of 1,732 moves lacked one side in the last minute. Of the other 654, **524** also had both sides in the next five minutes. Only the Tennessee case cleared the line while both averages strictly fell. In those 524 windows, holding the last minute's weights fixed removed 17 of 105 recoveries and added 9 others, leaving 97. November contributed 409 of the 524. By coincidence the shared-second test above also includes 409 November windows. Only 258 pass both tests.

### What could I flag beforehand?

Keep the last minute's buy and sell prices. Restore the **previous nine minutes'** share of buyer-initiated volume. Would that alone be enough to get halfway back? For Tennessee, that share was 27.90%, giving 44.632¢. This question uses only [past trades](../research/data/README.md#historical-buy-volume). It doesn't tell us whether buyers will return.

| Old mix enough? | Known beforehand | Both sides afterwards | Pooled recoveries | Recoveries with last minute's weights |
| --- | ---: | ---: | ---: | ---: |
| Yes | 31 | 21 | 7 | 4 |
| No | 623 | 503 | 98 | 93 |

Compare the last two columns **on the same 21 and 503 windows**. The gap between groups shrinks from **13.85 to 0.56 percentage points**. Only 13 election events have observations in both groups. Require at least 50 shares on each side in the last minute and the first row has just 7 comparable windows left, with 2 recoveries by each measure. This exploratory split is too thin to use as a trading rule. I would first check whether the price relevant to my exit improved.

```sh
python3 -m research.recovery --mix
```

### Does the old volume share add information?

There is a simpler check. **Was either side's average already at the recovery line or higher in the last minute?** A weighted average cannot exceed its higher input. If both side prices fell short, no choice of volume weights could get back to the line.

I split the comparison group after seeing the result above. Run the same `--mix` command to reproduce these counts. The last three columns use only the paired windows.

| What was known beforehand | Before | Paired | Pooled | Fixed weights | Sell average |
| --- | ---: | ---: | ---: | ---: | ---: |
| Old mix enough | 31 | 21 | 7 | 4 | 4 |
| One side high enough, old mix insufficient | 72 | 56 | 19 | 17 | 16 |
| Both below | 551 | 447 | 79 | 76 | 66 |

The first two rows give **7/21 vs 19/56**, or 33.33% vs 33.93% for the pooled price. The apparent advantage vanishes when we set aside the 447 windows where both averages were below the line.

Now compare within the nine election events that contain both groups. That leaves **11 and 18 windows**. Give each event equal weight and the pooled gap becomes **+18.52 percentage points**. The fixed-weight and selling-price gaps are both **zero**. This changes both the sample and the weighting. I can't establish a stable benefit from knowing the old volume share.
