# When should I pull a two-cent bid?

[Back to the SIG retrospective](retrospective.md) · [Why try 2¢?](cent-bids.md) · [Data, clocks and licences](../research/data/README.md#bid-withdrawals)

A rule that avoided **14 of 16 losing bids** also cost **\$40.93** relative to leaving the bids alone. Two missed winners came from one Colorado primary.

In the SIG Predictions Cup I wondered whether a bid far below the market could pick up a temporary rush to sell. On real Polymarket election trades I tested the other side of that decision. If the market starts moving towards my bid, should I cancel? Would the other candidate's contract warn me in time?

## Decide before seeing the trade

Each eligible token gets a separate dollar for up to 50 shares at 2¢. Its preceding day's volume-weighted price had to be at least 20¢. Keep untouched bids in the sample. Compare three policies on the same orders.

- **Standing** leaves the bid in place for up to 48 hours, stopping before recorded resolution.
- **Own** checks every five minutes, starting at midnight UTC. It cancels permanently if the latest eligible price is below 20¢.
- **Either** also accepts a warning from the opposite side of the other selected candidate's contract. For example, pair Marx YES with Kirkmeyer NO. If a third candidate wins, the first pays zero and the second pays one.

Each check uses the last block second in the 15 minutes ending **strictly before** the last 30 seconds. It weights the matches in that second by shares. Missing data generates no warning. Cancellation takes five seconds. These are assumed delays on recorded block times. A trader's actual receipt and cancellation times are unknown.

The main replay credits only flow that traded through the bid, holding incoming orders fixed. A seller can hit the bid directly. A buyer of the opposite token can also reach it via complementary matching. Everything below is gross USD at settlement, without fees or rebates. These are hypothetical orders.

## The rule failed its transfer test

In six development windows, the own rule improved gross settlement value by **\$60.92**. Adding the second contract produced 40 earlier warnings but changed just one purchase. It removed the 50 winning shares in [Nevada](cent-bids.md), costing \$49.

The dates, rule and score were recorded locally before the four additional June tapes were read. Each change had to help on at least three dates, in aggregate and after dropping any one race. These are retrospective checks with a historical event catalogue. The June cases were held back for this comparison.

| Start in 2026 | Bids | Standing | Own | Either | Peer warned first | Sizes changed by peer |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| June 9 | 24 | −3.00 | 0.00 | 0.00 | 4 | 0 |
| June 16 | 15 | +47.00 | +49.00 | +49.00 | 3 | 0 |
| June 23 | 21 | −5.00 | −1.00 | −1.00 | 3 | 0 |
| June 30 | 20 | +48.93 | −1.00 | −1.00 | 4 | 0 |
| **Total** | **80** | **+87.93** | **+47.00** | **+47.00** | **14** | **0** |

Standing reached 19 bids, three of which paid. The own rule left three, one of which paid. It helped on three dates, yet failed the aggregate test. Holding cash earned zero. A fixed withdrawal at 24 hours plus five seconds earned \$49. Both that policy and the own rule relied on a single Oklahoma winner. Without its race, the own rule lost \$2.

The peer often moved the clock. In all 14 gaps between the earlier withdrawal and the own cutoff, there was **no pressure even at the bid**. Reassigning peer times within date, side and prior price band could move 53 clocks but could change zero purchased quantities. This sample has very little to say about the quality of peer signals in a busier market.

## One reversal, two missed purchases

In the [Colorado Republican primary for governor](https://polymarket.com/event/colorado-governor-republican-primary-winner), both positions expressed a similar view. The latest qualifying prices for Kirkmeyer NO and Marx YES fell below 20¢ on consecutive reviews.

| July 1 UTC | What the replay sees |
| --- | --- |
| 01:40:05 | The Kirkmeyer NO bid comes out. Its signal used a 12.83¢ observation from 01:39:25. |
| 01:45:05 | The Marx YES bid comes out. Its signal used a 10.41¢ observation from 01:44:14. |
| 01:45:20 | An incoming Kirkmeyer YES buy reaches resting NO bids for five shares at 1¢ and 265 at 0.1¢. |
| 03:38:14 | The first pressure below 2¢ reaches Marx YES. Across the window this bid could have bought 6.051020 shares under the model. |

The [01:45 block](https://polygonscan.com/block/89443550) explains why the route matters. On the last 270 shares the buyer spent 269.685 dollars on YES. With a resting 2¢ NO bid, 98¢ a share would have been enough to match the other side. Even the tail alone covers the 50-share cap. A replay restricted to direct sales misses both winning directions and shows a **\$9.22 improvement** for the alarm.

[Kirkmeyer led on election night and Marx ultimately won](https://www.cpr.org/2026/07/09/victor-marx-wins-gop-governor-primary-race/). The outcome enters only at scoring. Avoiding 700 losing shares saved \$14. Missing 56.051020 paying shares cost \$54.93. At 2¢, missing one paying share costs as much as buying 49 losers. Remove this race and the own rule improves the result by \$14.

## How much depends on the queue?

Allowing uncertain priority at 2¢, while requiring cheaper flow to reach the bid, puts the own rule's June change between **−\$41.56 and −\$40.93**. The same calculation in development ranges from **−\$101.28 to +\$62.76**. If even cheaper trades might bypass the hypothetical bid, the June range widens to **−\$61.52 to +\$16.00**. The tape alone cannot establish an executable edge.

## Can one winner in fifteen lose money at 2¢?

Yes. The 64 recorded passive buy matches at exactly 2¢ span 15 directions in June. One direction paid, or 6.67%. It accounted for just 10.20405 of the 2,831.52435 shares. For a bid at 2¢, each 100 shares cost two dollars. Two of those shares must pay just to break even before fees.

| June, no withdrawals | Paying directions with volume | Shares | Paying shares | Paying share fraction | Gross USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| Recorded buys at 2¢ | 1/15 | 2,831.52435 | 10.20405 | 0.36% | −46.43 |
| Same buys, capped at 50 shares per direction | 1/15 | 572.22695 | 10.20405 | 1.78% | −1.24 |
| Standing bid, strict pressure, same cap | 3/19 | 906.05102 | 106.05102 | 11.70% | +87.93 |

The middle row caps the total for each direction **after** summing its matches. It changes the weights without adding a single winner. The last row asks a different question. If a new bid had priority over worse prices, the model would redirect flow to it, including complementary matches. It can buy on directions where nobody in the tape bought at exactly 2¢.

The cap alone changes the sign in development. The same three paying directions out of 50 account for 0.87% of recorded shares and 5.00% after capping. This is a retrospective sensitivity check. Neither reweighting nor redirecting flow establishes a place in the queue. The gross marks assume holding to settlement and say nothing about the original buyers' hedges or exits.

[How deep was that winning 2¢ bid?](order-clocks.md) The last observed bid before the order timestamp was 0.3¢. Compare creation times with the available quotes across all 64 purchases.

## Reproduce or challenge the conclusion

```sh
python3 -m research.withdrawals
python3 -m research.withdrawals --weights
python3 -m research.withdrawals --event colorado-governor-republican-primary-winner
python3 -m research.withdrawals --route direct
python3 -m research.withdrawals --route inclusive
python3 -m research.withdrawals --level 10
```

A 10¢ warning changes the June comparison to **+\$3.60**. The bid is still 2¢. That sensitivity is a reason to require another independent sample before adopting a threshold. For the original competition question, measure which purchases a warning could actually prevent, then price the winners it could remove.

[Next question](offers.md) · Could I buy 50 shares after seeing a sale at 1¢?
