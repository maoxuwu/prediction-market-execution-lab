# Would a new 50¢ bid have bought anything?

[Which orders trade again?](fill-order.md) · [How a rebound is measured](price-recovery.md) · [Change the assumptions](../research/queue_case.py)

At 18:45 UTC on June 3, 2026, a Polymarket contract on Oh Se-hoon winning the Seoul mayoral election showed **39,214.86 YES shares bid at 50¢**. In a 50-second window starting ten seconds later, one order bought 38,253.162 shares at that price. Five minutes later, the bid was 60¢.

**Would a new bidder have shared in that gain?** This case was picked for its unusually large gain in hindsight. The example tests what a new order could have received.

```sh
python3 -m research.queue_case
python3 -m research.queue_case --size 50 --departed 1000
```

## One order spans the window

The seven fills in the sample share one order hash. The same order also bought passively at 50¢ before and after the window. The reconstruction uses the hash for grouping and omits it from the published figures.

| Time relative to 18:45, using block seconds | Passive purchases at 50¢ by that order | Shares |
| --- | ---: | ---: |
| Before the minute, on this UTC date | 1 | 273.400 |
| From 0 to just before 10 seconds | 1 | 138.160 |
| From 10 to just before 60 seconds | 7 | 38,253.162 |
| From 60 seconds onward, on this UTC date | 3 | 961.690 |

The order also appears as the incoming side for 10,373.58 shares at an average below 50¢ in block second zero. Counting that as extra demand for a resting bid at 50¢ would be a mistake. In the selected 50 seconds, the archive shows no passive purchase of YES below 50¢, even when a sale of NO counts as the equivalent purchase of YES.

Subtract the seven fills from the initial display. That leaves **961.698** shares. The next display was **961.69**. The 0.008-share difference is small, but the quote feed has no order identifier linking it to that buyer. Other additions or cancellations could have offset each other.

## Change the place in line

Suppose a new bid joins behind the displayed size. Let some shares ahead leave before the flow starts. Give the rest price-time priority, hold the incoming volume fixed and assume nothing else changes. The new bid gets any excess over the remaining queue, up to its size.

| Shares ahead removed | New 50-share bid gets | Gross change at 60¢ |
| ---: | ---: | ---: |
| 0 | 0 | \$0 |
| 961.698 | 0 | \$0 |
| 1,000 | 38.302 | \$3.8302 |
| 1,011.698 | 50 | \$5 |

The ten-second gap deliberately separates the observation and the measured flow. We do not deduct the 138.16 shares from the display. The matching engine may have already reflected that fill in the initial quote. [Orders match before blockchain settlement](https://docs.polymarket.com/concepts/order-lifecycle). Block times cannot pin down when someone saw the book, the matching order, or what a new order would have changed. The fraction in the third row is a volume allocation in a scenario.

**What about crossing?** The initial ask showed 127 YES at 50.1¢. Had 50 shares traded there, the later bid would have marked them to a **\$3.20 loss** at two minutes and a **\$4.95 gain** at five. These are gross marks. The displayed quantities might have changed before either order arrived.

| UTC | YES bid | Shares bid | YES ask | Shares offered |
| --- | ---: | ---: | ---: | ---: |
| 18:45 | 50.0¢ | 39,214.86 | 50.1¢ | 127 |
| 18:46 | 50.0¢ | 961.69 | 50.1¢ | 53 |
| 18:47 | 43.7¢ | 90 | 49.8¢ | 7.04 |
| 18:48 | 51.0¢ | 441.87 | 53.9¢ | 602.92 |
| 18:49 | 56.0¢ | 49,294.95 | 58.9¢ | 954.77 |
| 18:50 | 60.0¢ | 47,299.52 | 61.0¢ | 1,154.93 |

## How much came from the spread?

The same 50 seconds also contained 53 passive NO shares at 49.9¢. Imagine assigning both sides to one holder. If one YES and one NO jointly pay a dollar, 53 pairs lock in **\$0.053** before costs. The remaining 38,200.162 YES shares account for **\$3,820.0162** of gross appreciation at the five-minute bid. Almost all the apparent gain comes from holding YES. There is no evidence here of common ownership or an actual exit.

This window had the largest combined five-minute gross mark in an exploratory screen on May 31 and June 3. The screen looked at the side that had fallen at least 2¢ and included trades at both original bids. The screen was designed to study what happened after price drops. The gain in its best window is a poor estimate of a strategy's return. What transfers to other markets is the check for an older order on both sides of the observation window.

## Audit the example

The [offline figures](../research/queue_case.py) and the tables here are filtered, grouped adaptations of three sources under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit goes to [Polyflux Research](https://huggingface.co/datasets/ieshuaganocry/polymarket-onchain-trades/tree/fe905c1dc9b62a4ac9a7e22929940beb2114a2b1) for the retrospective market directory, [Time Seventeen](https://huggingface.co/datasets/xfox25/Polymarket-v2/tree/7f4ab659efce4e5a25affa91b063a16db952d53e/OrderFilled) for the fills, and [pmxt](https://archive.pmxt.dev/) for the order book archive, normalized and rolled into [minute observations by Joseph3222](https://huggingface.co/datasets/Joseph3222/polymarket-orderbook/tree/efe472f1f00a62f2cab1fed2851da439d9c1fe11/orderbook_1min/date=2026-06-03). No endorsement or warranty is implied.

For an independent check, obtain the three local files below from those revisions. This optional check uses DuckDB 1.4.4. It verifies the [file hashes and published numbers](../research/rebuild_queue.py), without downloading anything. It reproduces this case only.

```sh
python3 -m research.rebuild_queue markets_full.parquet 2026_06_03.parquet data_0.parquet
```

The directory supplies the Yes and No asset mapping. For the price at 18:45 the script reads the minute **starting at 18:44**. It checks both sides' price and size at each minute close. Minute reconstructions can contain [gaps and ordering errors](https://huggingface.co/datasets/Joseph3222/polymarket-orderbook#coverage-and-known-gaps). Each passive trade is compared with its level using a tolerance of one millionth of a dollar on the entire leg.

[What happens when the queue is smaller?](thin-bids.md) Compare both bids on the same question before looking at which one traded.
