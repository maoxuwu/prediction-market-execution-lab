# Why did every replacement trade?

A resting bid in a quiet election market may wait a long time. I wanted to compare activity in the next ten seconds with activity at a recent quiet time in the same market. Even if every observation is historical, **the search for a comparison can select the very trade we are trying to predict**.

Try it on ten US primary nights on Polymarket. From the repository root, run

```sh
python3 -m research.quiet
python3 -m research.quiet --traded-only
```

## One choice changes the result

Call a ten-second bucket active when the archive records at least one incoming order trading a share or more. A bucket starts quiet if the previous five buckets were inactive. Every five minutes, when the market starts quiet, look back two minutes. If the preceding five buckets at that reference contained a trade, search backwards to the most recent quiet start, up to ten minutes before the decision.

| Comparison | Quiet decisions | Active now | Active two minutes earlier | Active at chosen start |
| --- | ---: | ---: | ---: | ---: |
| Reference already quiet | 151,946 | 95 | 66 | 66 |
| Had to search | 566 | 28 | 46 | **566** |
| Total | 152,512 | 123 | 112 | 632 |

The selected history makes activity look **5.14 times** as likely as at the scheduled times (632 vs 123). Keep the two-minute anchor on these same rows and the count falls to 112. That comparison allows different activity histories. If both starts must be quiet, keep just the first row, where the earlier count is 66 against 95 now. That restriction changes the population. None of these comparisons measures the effect of posting a bid.

## Work through a replacement

Here is a fictional tape. The two-minute reference is bucket 8, well before the scheduled decision. A dot means no qualifying order and X means at least one.

```text
bucket       0  1  2  3  4  5  6  7  8
activity     .  .  .  .  .  X  .  .  .
                            ^        ^
                         selected   anchor
```

Buckets 8, 7 and 6 all have an X in their preceding five buckets. Bucket 5 qualifies. Where did the trade occur? Exactly at 5.

In general, let j be a replacement. Its previous five buckets were empty. The search rejected j + 1, whose history drops the oldest empty bucket and adds j. **Only a trade in j could have made j + 1 fail.** This works for any positive lookback and any pattern of trades. It requires searching every bucket with that one eligibility condition. Adding a missing-book filter, for instance, gives other reasons to skip j + 1.

## An independent coin also fails

Suppose activity is independent across buckets with probability p. With unlimited history and p below one, the search finds a start. An inactive match requires the original anchor and the preceding L buckets all to be empty. The selected activity rate is therefore `1 − (1 − p)^(L+1)`. At p = 1% and L = 5 that is 5.85%, even without any information in the tape.

For a finite search, let w be the probability of finding any eligible start. The conditional rate is `1 − (1 − p)^(L+1) / w`. [The code](../research/quiet.py) computes w by tracking runs of empty buckets. [Tests](../tests/test_quiet.py) enumerate every short tape. The coin calculation assumes the target filter is independent of the earlier search. Real trades can cluster.

## What I would use instead

Choose the lag before observing activity. Report how many pairs have comparable histories and how the decision sample changes. For a live forecast, compare predictions made at scheduled times on later dates, including inactive periods. Historical availability alone cannot validate the control.

In a [follow-up with ten watchlist places](watchlist.md), a trade in a related market helped at the top of the list but displaced more active questions further down.

## Data and checks

- The [same ten-date calendar](thin-bids.md#reconstruction) gives 2,839 binary questions across 160 races. Check UTC 00:15 through 04:40 the next day at five-minute intervals. Of 153,306 checks, 794 failed the quiet rule. All remaining checks found a comparison. Some earlier buckets can be reused.
- Count an incoming summary once, either direction. Require a single group of at least one share. Use half-open buckets of **block time** on the [order lifecycle](https://docs.polymarket.com/concepts/order-lifecycle). A missing archived trade is treated as inactivity. The data cannot establish arrival times, fills for a new bid or a trader's information.
- [The offline panel](../research/data/quiet.csv) keeps occupied five-second bucket numbers from midnight to 04:45 UTC exclusive. Each row counts questions with the same activity pattern within a race. Empty lists matter. Race numbers rank slugs within date. The `--traded-only` diagnostic retains 413 questions active at least once during the full period. That uses future activity. Even there, the comparison is 632 to 123, on 21,508 quiet decisions.
- Removing any date leaves 0.303 to 0.361 percentage points of extra activity at the selected control versus the original anchor. With 30-second buckets the current quiet window covers the anchor itself, forcing its count to zero. Treat `--step 30` as an overlap example.

### Optional archive check

```sh
python3 -m research.rebuild_quiet /path/to/archives
```

Use DuckDB 1.4.4, the two market catalog files and ten OrderFilled files listed with [pinned sources and digests](thin-bids.md#optional-source-check). No minute books are needed. I checked the bucket reader against the retained transaction columns and compared all race counts with a second implementation. I did not repeat the full downloads.

Activity bins and counts adapt [Time Seventeen's OrderFilled data](https://huggingface.co/datasets/xfox25/Polymarket-v2/tree/7f4ab659efce4e5a25affa91b063a16db952d53e/OrderFilled) and [Polyflux Research's market directory](https://huggingface.co/datasets/ieshuaganocry/polymarket-onchain-trades/tree/fe905c1dc9b62a4ac9a7e22929940beb2114a2b1) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). August also uses [SII-WANGZJ's market list](https://huggingface.co/datasets/SII-WANGZJ/Polymarket_data/tree/6da535df1882daf4b28efac034e0a44ace8bbf69/2026-12-14) under the [MIT notice](../research/data/market_catalog.LICENSE). No endorsement or warranty is implied.
