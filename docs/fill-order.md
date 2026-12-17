# Which limit order trades again?

[The 2¢ bid that filled 35 times](resting-bids.md) · [The cost of cancelling](repeat-fills.md) · [Data and raw rebuild](../research/data/README.md#position-in-a-match)

Suppose a seller hits two 40¢ bids. The exchange reports A buying 30 shares, then B buying 10. **Which order would you check for remaining risk?**

If the seller used up A and only part of B, the next sale might hit B again. But the two trades alone do not give the original sizes. To test that intuition, I looked for the **same order** trading again in Polymarket election markets. I used the sequence of fill logs within one match, without assuming I knew the queue.

## The comparison

Across five additional UTC dates, **11,927** earlier bids and **5,349** last bids could be compared within a match at the same price. From 11 to 900 seconds later, **none** of those earlier bids bought again passively. **544** of the last bids did.

| UTC date and selection | Earlier bids | Bought again | Last bids | Bought again |
|---|---:|---:|---:|---:|
| May 7 · UK mayors | 54 | 0 | 37 | 2 |
| Jun 21 · Colombia | 1,257 | 0 | 541 | 160 |
| Jul 22 · Arizona primaries | 97 | 0 | 55 | 6 |
| Oct 4 · Brazil | 9,009 | 0 | 4,170 | 359 |
| Oct 28 · US general election markets | 1,510 | 0 | 546 | 17 |
| **Total** | **11,927** | **0** | **5,349** | **544** |

One match can contain several earlier bids. Each group has one last bid. The last-bid rate varies from 3.1% to 29.6% across these dates. Brazil alone supplies 78% of the groups. The orders share election results, news and liquidity. Five dates give limited evidence about other markets.

```sh
python3 -m research.fill_order
python3 -m research.fill_order --side sell
python3 -m research.fill_order --group second
```

The [first calculation](../research/fill_order.py) runs offline. Try the same test on resting sell orders. In groups with both positions represented, 98 of 999 last offers sold again in that window, compared with 0 of 1,683 earlier offers.

## Why two denominators matter

- **First observation.** For each order, start with the first block second of passive fills observed on that date. Use its final leg in that second to assign one position. Require the full 900 seconds of follow-up. Only filled orders are visible.
- **Same match.** Take passive fills for the same token, side and price under one incoming summary. Keep groups with at least two distinct passive orders. Call the order on the final log in that group *last*. Split prices to a tenth of a cent and check the rounding on each leg.
- **Same starting point.** If B had already traded in a previous second, it has an earlier starting point. A still counts as earlier in this match, but B cannot be used as its paired comparison. The table requires both the last order and at least one earlier order to take their position from that group.

Of 30,348 eligible bids, 11,615 had no other order in their group. Before requiring a paired comparison, there were 12,412 earlier bids and 6,321 last bids. Of the latter, 787 bought again at +11 to +900 seconds. The separate denominators in the program let you check what the pairing removes.

## Two ways to get the story wrong

**Assume an earlier order must be finished.** Among all 12,412 earlier bids, 21 bought again just one or two block seconds later. None did from +3 through +900. The short delays are counterexamples to the stronger claim. The archive cannot say when a trader received that information. Silence could also mean cancellation, expiry or no further demand.

**Treat a second as a match.** In the example, suppose a different seller hits C at 40¢ in the same second, then B trades again 20 seconds later. Grouping A, B and C together would incorrectly count B as an earlier bid that traded again. Switching to seconds raises the observed count at +11 through +900 from 0 of 12,412 to **17 of 13,046**. Both the classification and the population change.

## What this changes in a replay

I found this pattern while studying [repeat purchases](repeat-fills.md), then fixed these additional dates and filters before measuring it again. The dates cover a mix of election days and other trading days. Some US markets overlap the earlier study. This is a historical check of the pattern.

For a replay, preserve the incoming match boundary and treat the log position as a clue about remaining size. The [V2 contract processes an array of maker orders](https://github.com/Polymarket/ctf-exchange-v2/blob/ccc0596074f4dfd62c944fbca4de252893b82b4b/src/exchange/mixins/Trading.sol#L368-L401). Its position in that array cannot establish when an order joined the queue. [Matching precedes blockchain settlement](https://docs.polymarket.com/concepts/order-lifecycle).

For your own orders, reconcile actual fills and the remaining amount before releasing any reserved cash. A later purchase is evidence of further exposure. Whether avoiding it would have made money is a [separate test](repeat-fills.md#what-i-would-monitor).

[Would a new 50¢ bid have bought anything?](queue-case.md) Seven purchases totaling 38,253.162 shares went to one existing order in a Seoul election market. Change the amount ahead to see what a later bid could have received.
