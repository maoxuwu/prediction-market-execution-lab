# The offer just fell. Should I wait five seconds?

Waiting reduced the entry bill by **$5.15** across 16 election events. Only **half a cent** came from paying less for purchases both policies could make. Most of the difference came from changing which outcomes the buyer held.

This is a post-competition study of [historical Polymarket data](../research/data/README.md#first-price-breaks). Both paths are hypothetical. Each event gets a separate five-share decision. A qualifying quote at arrival is the execution assumption.

[Run the calculation](../research/price_breaks.py) · [See all 16 decisions](../research/data/price_breaks.csv) · [Rebuild](../research/rebuild_price_breaks.py) · [Tests](../tests/test_price_breaks.py) · [Back to waiting](waiting.md)

```sh
python3 -m research.price_breaks
python3 -m research.price_breaks --events
```

## Define a cheap offer before observing the outcome

Reuse the [17 election hours](../research/data/waiting_hours.csv) from the two waiting samples. Exclude the Swiss reference hour. Check every second from minute 5 through minute 55. Require a 5–90¢ offer for five shares. Trigger when the midpoint **30 seconds earlier** exceeds the current ask plus a fee by at least 2¢. Keep the first trigger per catalogue event, across markets and directions. Six of 16 dates produce signals. The other dates count as zero in the date average.

The old midpoint is a testable anchor. New information might have made it obsolete. These hours had been studied before, so this is a retrospective comparison.

- **Now** submits once at the current ask.
- **Wait** checks once five seconds later. Submit at that ask only if it still qualifies on price and size and has not risen above the original offer.
- Check each limit again after the **same delivery delay**. Require five shares at or below the limit and charge the observed ask. Apply a hypothetical fee of `0.04 × p × (1 − p)` per share. The source and receipt timestamps must both precede the check. Price and quantity evidence expire separately after 30 seconds.

The fee is fixed for comparison with the [earlier replay](waiting.md). The [current election schedule](https://docs.polymarket.com/trading/fees) lists 0.05. Separate [order minimums](../research/data/README.md#reconstructing-the-decision) could exclude small attempts. The archive cannot certify historical acceptance.

## Where the money went

With one-second delivery, Now has 14 qualifying arrivals costing $26.241168. Wait has 10 costing $21.088201. For this first comparison, hold each purchase and use the selected side’s closed binary price in a fixed catalogue as a payment proxy. Two outcomes are unknown.

| Which path buys? | Events | Entry bill saved by Wait | Effect on payments |
|---|---:|---:|---:|
| Both | 9 | +$0.005163 | $0, including one unknown shared by both |
| Now only | 5 | +$6.368970 | −$15 to −$20, three wins and one unknown |
| Wait only | 1 | −$1.221166 | $0 |
| Neither | 1 | $0 | $0 |

Wait trails Now by **$9.85 to $14.85**. Missing just two more winners than it gains would already cost $10. The same unresolved outcome must have the same value on both paths. Even Now alone ranges from **−$1.24 to +$8.76** against doing nothing. The comparison does not establish a profitable trade.

## Can the buyer sell the rebound?

At one minute, 15 events still have a two-sided price. Two midpoints rise. In both, the ask rises and the bid stays flat. **No bid improves.** The six dates with marks average a 3.26¢ midpoint decline after giving each date equal weight. One event has no mark.

Try to sell at the minute’s bid once, requiring five shares there and again one second later at that bid or better. Now closes six positions for a combined **−$1.92**, leaving eight with **$17.59** of cost. Wait closes three for **−$1.26**, leaving seven with **$15.48** of cost. Apply the payment proxy only to remaining positions. The paired difference is now **−$2.22 to +$2.78**. The ranking depends on the exit.

## Change delivery time, keep all 16 decisions

The five-second pause stays fixed. The table changes the delay *after* submitting either order, holding to the endpoint. The intermediate delays were added after the one- and five-second comparisons.

| Delivery | Both | Now only | Wait only | Neither | Wait minus Now, USD |
|---|---:|---:|---:|---:|---:|
| 1s | 9 | 5 | 1 | 1 | −14.85 to −9.85 |
| 2s | 7 | 7 | 1 | 1 | −11.03 to −6.03 |
| 3s | 8 | 5 | 0 | 3 | −1.92 to +3.08 |
| 4s | 9 | 2 | 0 | 5 | +1.41 to +6.41 |
| 5s | 8 | 2 | 0 | 6 | +2.93 |

At five seconds, the three known winners previously available only to Now also disappear from Now. A single Oklahoma event (`527423`) adds $3.84 to Wait because the later path loses size evidence on a losing contract. Remove that event and **+$2.93 becomes −$0.90**. Missing size leaves execution unknown.

At one second **none** of the 24 qualifying arrivals has a fresh size observation from after submission. Requiring one eliminates both paths. The records cannot identify a real fill, the reason for a price drop or a good universal delay. The reusable check is to separate price improvement on common purchases, exposure gained or lost, and what the buyer can actually sell.
