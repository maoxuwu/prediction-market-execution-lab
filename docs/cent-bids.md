# Who sells to a one-cent bid?

[Back to the SIG retrospective](retrospective.md#what-would-have-to-happen-for-my-bid-to-fill) · [Could I sell on a rebound?](price-recovery.md)

In the SIG Predictions Cup I spent time trying to get filled near the best bid. I largely left a different question open. **If I leave a bid far below the market, how often does what I buy still pay out?** I came back to it after the competition using historical Polymarket election trades.

## How one sale got through five prices

At 18:13:16 UTC on 6 November 2024, Polygon recorded a [sale of 11,533.16 YES shares](https://polygonscan.com/tx/0x0c14ba9cfee3c1c16432a871614f63474cd943bd38231ea4d0c40f8bc17da679) on Jacky Rosen in the [Nevada Senate race](https://polymarket.com/event/nevada-us-senate-election-winner). The seller accepted as little as 1¢. The matched orders show where the better bids went.

| Effective YES price | Shares | Seller proceeds (USD) |
| ---: | ---: | ---: |
| 10¢ | 20 | 2.0000 |
| 5¢ | 100 | 5.0000 |
| 3¢ | 1,000 | 30.0000 |
| 2¢ | 1,000 | 20.0000 |
| 1¢ | 9,413.16 | 94.1316 |
| **Total** | **11,533.16** | **151.1316** |

The first match paired two sellers. Selling NO for 90¢ left 10¢ for YES when the pair was merged. The other four matches were direct purchases. The seller averaged **1.31¢**. The final buyer had signed for 90,000 shares at 1¢ and bought 9,413.16 in this transaction. Each of those shares ultimately paid a dollar.

Had my 1¢ bid stood behind that order, this sale alone gives me no reason to count a fill. Under price priority a 2¢ bid would rank ahead of the final slice. That distinction motivates the replay below. The transaction reveals neither the full queue nor how long either order rested.

## Count what was bought

Across 97 election events on 5 and 6 November 2024 UTC, **2 of 81** tokens with passive 1¢ purchases paid out. Counting tokens equally gives 2.47%. But 830 matched purchases acquired 2,787,653.8706 shares, of which just **9,455.4279 (0.3392%)** paid. Breaking even at 1¢ before costs requires 1% by quantity.

Nevada accounted for 99.55% of the paying shares. The other 42.2679 came from a [Maryland Senate match](https://polygonscan.com/tx/0x4a02f12f6f55ebf8ffdd25039f184612b58fe4035a6ca80f09ae44ed7c6308d2). Marking all purchases to settlement gives **−\$18,421.11**. Removing the national presidential event alone changes it to **+\$3,402.82**. These totals price one side of the trades in isolation. The buyers could have hedged or sold.

**Could I have waited for the result?** Both purchases preceded the Associated Press calls. The Nevada trade was about 59 hours before the [Rosen call](https://www.kolotv.com/2024/11/09/why-ap-called-nevada-senate-race-jacky-rosen/). Maryland's trade at 21:33:42 UTC on 5 November was about five hours before the [Alsobrooks call](https://www.news4jax.com/news/politics/2024/11/06/why-ap-called-the-maryland-senate-race-for-angela-alsobrooks/). A rule that waited for those calls could not have captured these two trades. The earlier information available to the buyers is unknown.

## Would bidding one cent higher help?

In the replay I reserved a dollar per token and compared **1¢ and 2¢** bids, buying at most 100 or 50 shares respectively. I only activated bids where the preceding day's volume-weighted price was at least 20¢. The idea was to avoid buying outcomes that already looked nearly worthless. An inactive or untouched bid earns zero. No cash is reused.

Holding incoming flow fixed, a bid at the **back** gets only the flow that traded through its price. A bid at the **front** also gets flow at its price. Each column is a separate scenario. Figures are gross dollars at settlement.

| Start (UTC) | Events | Active bids | 1¢ back | 1¢ front | 2¢ back | 2¢ front |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2024-11-05 | 97 | 178 | −25.75 | +112.82 | +62.78 | +209.78 |
| 2025-11-04 | 12 | 31 | −4.00 | −4.16 | −4.32 | −6.17 |
| 2026-03-03 | 14 | 35 | −6.00 | −6.00 | −6.00 | −6.00 |
| 2026-03-17 | 8 | 26 | −10.00 | −10.00 | −10.00 | −10.00 |

The 2024 comparison suggested trying 2¢ at the back. Even there, excluding both Nevada and Maryland Senate changes +\$62.78 to −\$28.07.

Before calculating the three later results, I set a test. A 2¢ bid at the back had to beat both holding cash and bidding 1¢ at the back on at least two dates, in aggregate and after dropping any one event. **It failed on all three dates.** It lost \$20.32 against \$20.00 at 1¢, with \$136 reserved across separate sessions.

Conditioning on execution changes the picture. Of 92 tokens that passed the screen, 67 paid. **Of the 22 that reached the simulated 2¢ bid, zero paid.** Giving the bid first place at 2¢ added one token, also a loser. The previous day’s price may have been informative when I set the bid and obsolete by the time it traded. The tape alone cannot distinguish an urgent trade from a response to news.

## Could I wait for the first low trade?

After seeing those results I tried a narrower check. Keep the same 2¢ bid at the back, but wait until 30 seconds after the first trade implying a price strictly below 2¢ for that token. The triggering trade cannot fill the new bid.

In 2024 the model bought 32 tokens with standing bids, three of which paid. **None of those three had another qualifying trade after the delay.** Of the 29 losing tokens, 27 still traded through the bid. Buying them cost \$27. On the three later dates the count fell from 22 to 21, still with no payout.

That is the trade-off I would take back to the competition. Waiting for evidence that someone will trade that far down can miss a single sweep and still leave a bid exposed to repeated selling. This exploratory comparison uses block times. It cannot tell me how fast an order reached a matching engine.

## Reproduce the comparison

```sh
python3 -m research.cent_bids
python3 -m unittest discover -s tests -p 'test_cent_bids.py'
```

The [offline panel](../research/data/cent_bids.csv) also supports removing the price screen or changing the dollar cap in [the replay](../research/cent_bids.py). The [data notes](../research/data/README.md#polymarket-election-trades) give the source, licence, exact sample, allocation rules and optional rebuild from the original files.

This is a post-competition reconstruction on a different venue. The 2024 case informed the design. The later dates use a different mix of elections and a retrospective event catalogue. A chain timestamp cannot establish when a trader saw the news. The tape lacks cancellations, order arrival times and continuous depth. Adding a bid could change behaviour, priority and subsequent trades. Neither column bounds attainable profit.

[Next experiment](withdrawals.md) · What happens if I cancel the 2¢ bid when its own price or a related contract falls?

[A sweep across 15 prices](referendum.md) · Why can a 97.3¢ NO bid face a different opportunity than 97¢?
