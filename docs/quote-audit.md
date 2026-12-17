# Did the smaller bid really show fewer shares?

In the [ten-night study](thin-bids.md), the first group trading at a thin bid more often included a lower price. That comparison uses sizes from reconstructed minute books. How much of it can we check against the messages in the minute before the decision?

**All 20 extra cases on the thin side came from pairs where I could verify the prices but at most one of the two sizes.** When both sizes could be checked, the count was 18 on each side. Size evidence is selective, so this does not establish equal risk.

```sh
python3 -m research.quote_audit
python3 -m research.quote_audit --omit 2026-08-04
```

## What survives the check?

Take the same 7,398 pairs with unequal displayed sizes. Hold the original thin and thick labels fixed. E means at least one share traded at the initial bid across the observation window. The joint event requires E and a lower leg in the **first** group with any trade at that price. As before, settlement block seconds run from +10 inclusive to +60 exclusive.

| Agreement with the minute prices | Pairs | E thin | E thick | Joint thin | Joint thick |
| --- | ---: | ---: | ---: | ---: | ---: |
| Both prices, neither size verified | 3,487 | 43 | 39 | 13 | 3 |
| Both prices, one size verified | 1,713 | 60 | 74 | 19 | 9 |
| Both prices and both sizes | 573 | 51 | 55 | 18 | 18 |
| All price matches | 5,773 | 154 | 168 | 50 | 30 |

With matching prices, the conditional rates are 50/154 and 30/168. That is a **14.61 percentage point gap**. The joint frequency per original quote differs by just **0.35 points**. A trader deciding whether to bid has yet to observe E.

On the 573 pairs with matching sizes, the conditional gap falls to 2.57 points. Omitting August 4 reverses it to −5.66 points. Compare how often the thin price traded in the first and third rows, 1.23% and 8.90%. A recent update can make a quantity easier to verify in an active book. Restricting to verifiable sizes changes which markets and times enter the comparison.

## Could the missing pairs reverse the result?

Hold agreements in and disagreements out. For each unresolved pair, either include both sides or neither. Keep the original recorded sizes and trade labels if included. The [program](../research/quote_audit.py) finds the smallest and largest possible differences under that rule.

| Evidence required | Agree | Unknown | Differ | Joint gap, points | Conditional gap, points |
| --- | ---: | ---: | ---: | ---: | ---: |
| Prices | 5,773 | 477 | 1,148 | +0.29 to +0.40 | +11.88 to +16.90 |
| Prices and sizes | 573 | 5,677 | 1,148 | −2.22 to +5.60 | −31.18 to +49.93 |

These are selection bounds. They cannot cover arbitrary errors in the reported quantities, unseen markets, or sampling uncertainty.

The [small table](../research/data/quote_checks.csv) groups each date by evidence and a pair of outcomes. Code 0 means less than one share at the bid, 1 means E without the lower leg, and 2 means the joint event. To maximize the conditional gap, take all optional (2,0), (0,1) and (2,1) pairs. Each can only help. Skip their reversals. The two sides have different denominators, so enumerate how many (1,1) and (2,2) pairs to keep. Swap sides to minimize. [Tests](../tests/test_quote_audit.py) compare this shortcut with every subset of small examples and check daily totals against the original table.

## What counts as evidence?

I compared two representations in the **same archive**. They can share errors. Neither gives the receipt time on my machine.

1. Use the [original markets, UTC schedule, minute books and trade groups](thin-bids.md#reconstruction), including 54 tied pairs during the data check. Read the prior minute of [normalized events](https://huggingface.co/datasets/Joseph3222/polymarket-orderbook/tree/efe472f1f00a62f2cab1fed2851da439d9c1fe11/orderbook) for both tokens. Exclude events at the decision millisecond.
2. Require a unique best bid and ask combination at the last `price_change` millisecond per token. The tokens must share that millisecond and give complementary prices. A simultaneous or later book snapshot blocks this comparison. An explicit 0 or 1 boundary disagrees with an interior minute price. Among unequal pairs, 1,067 disagreements were interior and 81 involved a boundary.
3. For each matching bid, check its latest direct level size and the opposite token's corresponding ask size. A later full snapshot replaces updates and must show that level at the top. Conflicting sizes at one timestamp or a tie with a snapshot leave the size unresolved. No direct size contradicted a matching minute price's quantity in this sample. Most were unavailable.
4. In the [table](../research/data/quote_checks.csv), `no_price` covers 311 pairs potentially touched by ten unavailable byte ranges on June 9, 165 with a superseding or simultaneous snapshot and one conflicting update. `other_price` records a disagreement. The price matches split into `no_size`, `one_size` and `agree`. These codes say how much evidence was available within the minute. A missing update never means zero size.

I checked the projected message columns with independent Python and SQL implementations. The offline command starts from daily counts. It does not download or reconstruct the source messages. The [archive coverage notes](https://huggingface.co/datasets/Joseph3222/polymarket-orderbook#coverage-and-known-gaps) also apply. Message time, [matching and settlement](https://docs.polymarket.com/concepts/order-lifecycle) can differ. No count establishes queue priority or the fill probability of a new bid.

Derived counts adapt [pmxt](https://archive.pmxt.dev/) messages normalized by [Joseph3222](https://huggingface.co/datasets/Joseph3222/polymarket-orderbook), Polyflux Research's market directory and Time Seventeen's OrderFilled data under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See the [pinned trade and catalog sources](thin-bids.md#optional-source-check) and the [MIT notice](../research/data/market_catalog.LICENSE) for SII-WANGZJ's additional August directory. No endorsement or warranty is implied.
