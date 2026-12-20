# The offer just fell. Should I wait five seconds?

With a five-second delivery delay, waiting appeared to save **$2.93** after payments. One change to how the replay reads the order book reversed that result. At the same decisions waiting now cost **$0.50**. Repeating the search for the first opportunity in each event put the cost at **$0.85**.

The difference matters because a missing quote can look like a trade a buyer wisely avoided. This post-competition test uses [historical Polymarket data](../research/data/README.md#first-price-breaks). It models separate five-share decisions and makes no claim about actual fills.

[Run the calculation](../research/price_breaks.py) · [Derived observations](../research/data/price_breaks.csv) · [Rebuild](../research/rebuild_price_breaks.py) · [Tests](../tests/test_price_breaks.py) · [Back to waiting](waiting.md)

```sh
python3 -m research.price_breaks
python3 -m research.price_breaks --events
python3 -m research.price_breaks --panel fixed
```

## What the buyer can know

Reuse the [17 election hours](../research/data/waiting_hours.csv) in the two waiting samples, excluding the Swiss reference. Each second from minute 5 through minute 55, look for a 5–90¢ offer with five shares. Require the midpoint **30 seconds earlier** to exceed the current offer plus the fee by at least 2¢. Keep the first trigger per event across contracts and sides, including cases where neither approach buys. Only six of 16 election dates trigger.

The old midpoint is an observable benchmark. News may already have invalidated it. These hours have been studied before. This is a retrospective test of execution assumptions, with no independent estimate of win probability.

- **Now** sets a limit at the current ask. **Wait** checks once five seconds later. Set a limit at that ask only if price and size still qualify and the ask has not risen above the first offer.
- Apply the **same delivery delay** to both. Count a purchase only when five shares are still shown at or below the limit. Use the arrival ask. At every check both source and recording timestamps must be strictly earlier. Price and size evidence expire separately after 30 seconds.
- Model a fee of `0.04 × p × (1 − p)` per share for consistency with the [earlier replay](waiting.md). The [election schedule](https://docs.polymarket.com/trading/fees) checked in December 2026 lists 0.05. Historical fees and [minimum order requirements](../research/data/README.md#reconstructing-the-decision) may differ. Small attempts can be ineligible.

## A missing quote can change the sign

In Oklahoma event `527423` the intended purchase is No. A full snapshot arrives between the later decision and its five-second arrival check. Treating every snapshot as a reset loses the quantity. The later order then escapes a losing purchase of **$3.83648**. Yet both tokens' snapshots and the changes in that venue millisecond agree on 19.9 shares at 76¢. Both paths qualify when that evidence is used.

| Delivery after either order | Reset | Check snapshots, fixed decisions | Check snapshots, rescan |
|---|---:|---:|---:|
| 1s | −14.85 to −9.85 | −3.49 | −7.65 to −2.65 |
| 2s | −11.03 to −6.03 | −3.41 | −6.99 to −1.99 |
| 3s | −1.92 to +3.08 | +1.58 | −3.64 to +1.36 |
| 4s | +1.41 to +6.41 | +0.42 | −3.64 to +1.36 |
| 5s | +2.93 | −0.50 | −0.85 |

Values are **Wait minus Now**, total dollars across 16 events if held. The intervals cover unknown binary payments, with the same outcome on both paths. They are not confidence intervals. The middle delays and snapshot checks were added after the initial comparison.

The [snapshot check](../research/waiting_snapshots.py) requires matching complete ladders and compatible same-millisecond changes. Fixed keeps the original contracts, sides and times. Rescan also uses the evidence to find the first decision. Five decisions change, including two switches of contract.

## Spending less versus buying better

With one-second delivery under rescan, Now spends $24.73 on 14 qualifying arrivals. Wait spends $22.38 on 12. The closed binary prices in the frozen catalogue serve as payment proxies. Two outcomes are unknown.

| Who buys? | Events | Entry bill saved by Wait | Change in payments |
|---|---:|---:|---:|
| Both | 11 | +$0.0566 | $0, including a shared unknown |
| Now only | 3 | +$3.5143 | −$5 to −$10, one win, one loss and one unknown |
| Wait only | 1 | −$1.2212 | $0 |
| Neither | 1 | $0 | $0 |

Only **5.66 cents of $2.35** saved came from getting a better price on common purchases. Wait trails by $2.65 to $7.65 in total. Average the decisions within each date, then give each date equal weight including zero-trigger dates, and the difference spans **−27.23¢ to +4.02¢** per five-share decision. Against skipping, Now spans +$0.27 to +$10.27 in total, Wait −$2.38 to +$2.62. Only three of 26 qualifying arrivals have a new size observation after submission.

## Can the buyer sell the rebound?

At one minute three midpoints have risen. Only one bid has improved. Try selling once at the minute's bid. Require five shares there and again one second later at that bid or better. Now closes eight positions for **−$2.20** and leaves $14.88 of cost open. Wait closes seven for **−$1.91** and leaves $14.33 open. Use the payment proxy only for the remaining positions. The difference spans **−$4.16 to +$0.84**.

The sample cannot justify a general timing rule. Before crediting a delay, separate price improvement on common purchases, exposure gained or lost, and missing evidence. A buyer still needs an independent reason to believe the offer is cheap.

[US primaries follow-up](arrival-clocks.md) compares the same trigger under two clocks. Allowing one more attempt in the next hour changes the sign of the comparison.
