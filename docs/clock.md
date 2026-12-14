# A quote from 954 milliseconds in the future

Replaying the last quote *in* a second as if it were available at the *start* of that second can change both order size and apparent execution. This example uses actual book updates from the **Lucyd Sepolia testnet**. No real capital was involved. No order was submitted.

```sh
python3 -m research.clock
python3 -m research.clock --day 2026-12-08
python3 -m research.clock --json
```

The commands use the [included panel](../research/data/README.md) with Python 3.10+ and no dependencies. The [clock comparison](../research/clock.py) and [sweep arithmetic](../research/sweep.py) are separate, so the timing control can hold the requested orders fixed.

## One decision by hand

Take BTC round 3, counting from zero, on 1 December 2026. It starts at 00:45 UTC. The decision is at 00:58:00, two minutes before the round ends. For each of two independent budgets, buy up to the displayed number of whole shares offered within two cents of the best ask. Reserve the entire limit per requested share. The price cap cannot exceed 1.

![The point marked at plus 954 ms belongs to the same calendar second but was unavailable at the decision](clock.svg)

| Outcome A | Last receipt relative to decision | Best ask | Limit | Request with 10 | Request with 50 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Exact clock | −358 ms | 0.1950 | 0.2150 | 46 | 232 |
| Truncated clock | +954 ms | 0.1725 | 0.1925 | 51 | 259 |

At 0.2150, 46 shares require 9.8900 and 47 require 10.1050. At 0.1925, 51 require 9.8175 and 52 require 10.0100. Depth covers these requests. A favourable later price cannot justify the larger request at the original decision.

Now keep the exact clock. Three seconds later, the latest book is from +2,970 ms. The small sweep takes 46 at 0.1500. The large sweep takes 176 at 0.1500 and 56 at 0.1525. The extra 186 shares cost **28.04**. Pricing them all at the last price of the small sweep gives 27.90. This 0.14 gap survives even after fixing the timestamp.

## Clock test

Use every 15-minute BTC round starting that UTC day. There were 96 slots and 96 files. Label outcomes A and B in lexical order of the two asset IDs known before the decision. A has no directional meaning. B is a paired check on the same 96 rounds. There are no winner labels. Use each complete market publication, including empty snapshots. Mark a state stale if its recorded age exceeds two seconds, and exclude locked or crossed books. An empty ask side is valid and supports zero buying.

* **Exact** uses the last receipt at or before each scheduled millisecond.
* **Truncated** deliberately rounds each receipt down to seconds, then uses the last publication tagged at or before the scheduled second. At an integer-second clock this admits up to 999 ms of future information. Age uses the truncated stamp. Future picks are counted using the original receipt time.
* **Closed second** uses only publications strictly before the integer boundary, with their original times. It drops exact-boundary updates. There were none at either primary cutoff here.

| Comparison with exact time | A, truncated | B, truncated | A or B, closed second |
| --- | ---: | ---: | ---: |
| Decision from the future | 64 / 96 | 64 / 96 | 0 / 96 |
| Arrival from the future | 59 / 96 | 59 / 96 | 0 / 96 |
| Limit differs | 48 / 85 | 42 / 85 | 0 / 85 |
| Either request size differs | 37 / 85 | 35 / 85 | 0 / 85 |
| Either price and quantity vector differs | 47 / 68 | 47 / 68 | 0 / 68 |
| Either vector differs with exact requests and limits held fixed | 32 / 68 | 36 / 68 | 0 / 68 |

The median future decision was **773 ms** ahead among the 64 affected rounds. All scheduled lookups count for timing. Size comparisons require valid decisions on both clocks. Sweep comparisons require valid decisions and arrivals on both. Truncation also changes validity at four decisions and five arrivals. Keeping exact orders fixed isolates the effect of using the wrong arrival book. The two counts of changed sweeps need not be nested.

## How much additional depth remains?

At arrival, simulate both orders on separate copies of the same visible ask ladder up to the original limit. The [common protocol](archive.md) defines additional requested size E and additional visible size d. These are simultaneous counterfactuals, with no queue, fees, market impact or feedback into future observations. A larger budget cannot be treated as an additional order sent after the smaller one.

For A, 85 decisions pass the data checks. Of these, 73 allow a larger request. At three seconds, 14 of those arrivals are stale. In the 59 evaluable rounds, ten have no increment, eight retain part of it and 41 retain all of it. Equal-weight retention averages **81.45%**. Assigning the 14 unavailable increments either zero or full retention bounds the mean across 73 known expansions at **65.83% to 85.01%**. Invalid decisions remain outside those bounds.

| Delay | Evaluable A | Reused receipt | Mean d/E | Same 51 rounds, mean d/E |
| --- | ---: | ---: | ---: | ---: |
| 0 ms | 73 | 73 | 100.00% | 100.00% |
| 250 ms | 72 | 43 | 92.81% | 89.85% |
| 1 s | 73 | 22 | 91.99% | 88.96% |
| 3 s | 59 | 0 | 81.45% | 80.69% |
| 5 s | 58 | 0 | 73.30% | 71.93% |

Reuse means both queries selected the same publication. A short simulated delay can look impressive when nothing new was observed. For B, 63 of 77 known expansions were evaluable at three seconds and the mean was 80.85%. Neither sequence estimates a causal return to speed.

**Can original offers alone explain the later sweeps?** For A at three seconds the separate-tier deletion model already fails on the small order in 29 of 59 cases. Among the 30 compatible small orders, it fails once more for the larger order. Under the stricter cheapest-prefix model, 41 small orders fail and **zero** of the remaining 18 fail only after expansion. These counts have different reference sets. The [synthetic examples](identification.md) prove what is possible within each model. Here a single exclusion shows when a model cannot reproduce an archived vector.

## A later date with the rules fixed

After inspecting the pilot, we chose the same weekday one week later. Before opening the 8 December files we recorded three checks locally. This was a retrospective replication, without external preregistration. Both days use the same pricing, data quality and selection rules. The two thresholds were chosen with the pilot visible.

1. Would truncation change either request size in at least one quarter of jointly valid decisions?
2. Would both mean and volume-weighted retention fall strictly at 1, 3 and 5 seconds on the same rounds? Test each weighting separately.
3. Would saving two extra price levels reduce **total cost interval width** by at least 75% for positive increments at three seconds?

| 8 December check | A, primary | B, paired check |
| --- | ---: | ---: |
| Decision from the future | 71 / 96 | 71 / 96 |
| Either size differs | 43 / 77 | 44 / 77 |
| Replayed vector differs, exact plans held fixed | 31 / 67 | 28 / 67 |
| Same eligible rounds at all five lags | 51 | 48 |
| Mean d/E at 1, 3, 5 s | 93.03%, 88.08%, 74.51% | 88.62%, 79.71%, 64.42% |
| Volume-weighted at 1, 3, 5 s | 95.16%, 94.61%, 73.79% | 91.27%, 86.08%, 74.47% |
| Two-tier width reduction | 86.88% | 85.49% |

Both labels cleared the two thresholds, and both averages declined on this second day. A different weighting can change the conclusion. For B on the pilot day, volume-weighted retention on the common rounds **rose** from 87.77% at one second to 91.56% at three seconds.

**What does saving two levels mean?** Keep the total eligible quantity and the smaller sweep. For additional shares without prices, bound the cost between the last known price and the limit. Log the first two remaining price and size tiers, including any unused quantity at the last paid price. Price those shares exactly, then bound only the remainder. For A on 8 December the sum of widths fell from 162.3200 to 21.2975 currency units. Exact intervals rose from 1 to 43 of 52 positive increments. The nine remaining intervals are a reason to store the full eligible prefix up to the largest candidate order when exact replay matters. The [calculation](../research/logging.py) checks that every interval contains the actual simulated cost.

## Limits and credit

This covers two testnet days, one underlying asset and one scheduled entry time per round. Publication clocks describe archive receipt, with no guarantee of availability at a particular trading client. Changes can reflect new orders, cancellations, book reconstruction and collector timing. The intentionally truncated control says nothing about whether another archive used that convention. A displayed sweep is no evidence of an actual fill or a profitable forecast.

Derived from [Lucyd's BTC Up/Down testnet order books](https://lucyd.trade/data), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [Source, transformations and rebuild instructions](../research/data/README.md).
