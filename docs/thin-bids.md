# Does a smaller bid trade more often?

A thin bid looks easy to reach. A seller still has to show up. Across ten US primary nights on Polymarket, **the smaller bid traded at its displayed price slightly less often**. When that price did trade, the first matching group more often included a lower price.

```sh
python3 -m research.thin_bids
python3 -m research.thin_bids --omit 2026-08-04
```

**[Can the messages confirm the displayed quantities?](quote-audit.md)** Both prices agree on 5,773 pairs. In the 573 where I could also check both quantities, each side had 18 cases with an at-price trade and a lower leg in the first group.

## Two decisions, two denominators

Take one binary question at one time. Compare the shares displayed at the best YES bid with the shares at the best NO bid. Call the smaller side thin. The two sides are views of the same book.

Suppose the thin YES bid shows 10 shares at 40¢. One incoming order matches those 10 shares and another 3 at 39¢. This counts once in each row below. If a **second** order accounts for the 39¢ trade, only the first row counts. If the 40¢ bid disappears and trades occur only at 39¢, none of the rows count.

| Observed on the tape | Thin | Thick |
| --- | ---: | ---: |
| At least one share at the original bid (E) | 178 / 7,398 (2.41%) | 195 / 7,398 (2.64%) |
| First group trading at the bid also includes a lower leg, given E | 57 / 178 (32.02%) | 36 / 195 (18.46%) |
| Both conditions, per initial quote | 57 / 7,398 (0.77%) | 36 / 7,398 (0.49%) |

Before placing a bid, the relevant frequency for this particular path is in the **last row**. The joint frequency equals the first rate times the second. Holding the conditional rate at its two-side average, the difference in trading frequency contributes −0.058 percentage points. Holding trading frequency at its average, the conditional difference contributes +0.342 points. The sum is +0.284 points. This is arithmetic. Choosing a thinner queue need not cause the change.

There were also **51 thin and 43 thick** cases with at least a share trading below the bid but less than one at it. A quote could have been withdrawn. Even a large trade right at a bid might all go to an [older order](queue-case.md).

## Does the decline continue?

The lower leg becomes visible after matching. It cannot be used to choose the original quote. Compare the 373 side observations with E. Each fraction uses the bids available at the required endpoints.

| First group | Below initial at 1 minute | Below initial at 5 minutes | Lower at 5 minutes than at 1 |
| --- | ---: | ---: | ---: |
| Includes a lower leg | 62 / 83 | 56 / 80 | 29 / 78 |
| No lower leg | 92 / 242 | 102 / 227 | 69 / 222 |

Follow just the 300 paths with **both** later quotes. Among bids already down at one minute, **48/60 versus 67/81** remained below their initial level at five minutes. The two groups differ most in how often the early decline happens. The five-minute comparison with the original price includes that early move. It gives little guidance about an exit decision one minute in.

Returning to what was visible at the start, 83 of the 178 thin observations with E had a lower five-minute bid and 27 lacked that mark. For the thick side the counts were 75 and 39 out of 195. Counting every missing bid first as a non-decline and then as a decline gives **46.63–61.80% vs 38.46–58.46%**. Those ranges overlap. They describe missing data, without any allowance for sampling uncertainty.

## How narrow is the evidence?

- The initial comparison is paired. E occurred on both sides at the same time only **23 times**. In those pairs the lower leg appeared 10 times on the thin side and 5 on the thick side. Conditioning on E generally compares different times.
- Only 36 of 160 races have E on both sides somewhere in the race. The conditional gap shrinks from 13.56 points pooled to 7.93 points weighting those races equally. Dropping August leaves 27 such races and a 2.95-point gap. August alone even reverses which side trades more often (67 thin, 58 thick).
- This is exploratory. Related candidates share news, a market can appear repeatedly, and the comparison was chosen after looking at activity. It cannot identify informed traders, fill probabilities for a new order or profit after costs.

For a separate check on timing, [why did all 566 replacement intervals contain a trade?](quiet.md) Searching the same ten dates for a recent quiet period can bias a comparison even when all the data precede the decision.

## Reconstruction

1. The [ten dates](../research/data/thin_sources.json) are the US primary dates in the study calendar with next-day minute files in the pinned archive. June 17 UTC is missing. The retrospective directory supplies binary Yes/No questions created before the election date, ending on it, with event slugs ending in `-primary-winner` and an optional numeric suffix. In August an earlier tape selection restricts 557 candidates to the 170 also present in a second directory. No later price or payout is required.
2. Each of 2,839 questions has 54 checks, every five minutes from 00:15 through 04:40 UTC the following day. Use the minute **ending** at the check. Of 153,306 scheduled checks, 124,081 lacked a YES row and 19,501 had a one-sided YES book. Only 7,452 were valid, strictly uncrossed and mirrored in price and size across both tokens. Exclude 54 equal-size pairs. A missing minute is never carried forward. These [archive limitations](https://huggingface.co/datasets/Joseph3222/polymarket-orderbook#coverage-and-known-gaps) select a small part of the calendar.
3. Use block seconds from +10 inclusive to +60 exclusive. A passive BUY YES and SELL NO both supply YES bids. Convert the latter at one minus the NO price. Reverse the roles for NO. Allow one microdollar of rounding on a whole leg. Within each block and question, reconcile passive legs to the next incoming summary in log order. Do not count the summary as another trade. The first group with **any** at-price quantity is fixed even when E requires more trades. A lower leg of any positive size in that group qualifies. The archive shows co-occurrence, without the exact [off-chain matching time](https://docs.polymarket.com/concepts/order-lifecycle) or queue position.
4. The [offline table](../research/data/thin_bids.csv) keeps every race including zero counts. Race numbers rank event slugs within date. `with` and `without` partition E by the lower leg. `15` compares minute 5 with minute 1. `stayed`, `recovered` and `new` count bids below the initial bid at both later marks, only the first, and only the second.

## Optional source check

The [reader](../research/rebuild_thin_bids.py) checks local SHA-256 digests and compares all race rows. Use DuckDB 1.4.4 and the 22 local files below (19.23 GB). The study processed the original archives once. The separate reader was cross-checked against retained columns for all 14,904 valid side observations, including ties. That check does not repeat the full raw download and depth parsing.

```sh
python3 -m research.rebuild_thin_bids /path/to/archives
```

Place the two catalogs and the ten `YYYY_MM_DD.parquet` order files in that folder. Keep the ten books in `date=YYYY-MM-DD/data_0.parquet`. Both daily filenames use the day **after** each election. Sources checked 17 December 2026.

- [Polyflux Research, Polymarket Onchain Trades](https://huggingface.co/datasets/ieshuaganocry/polymarket-onchain-trades/tree/fe905c1dc9b62a4ac9a7e22929940beb2114a2b1), `markets_full.parquet`.
- [Time Seventeen, Polymarket v2](https://huggingface.co/datasets/xfox25/Polymarket-v2/tree/7f4ab659efce4e5a25affa91b063a16db952d53e/OrderFilled), OrderFilled layer.
- [pmxt](https://archive.pmxt.dev/) order book archive, normalized into [minute files by Joseph3222](https://huggingface.co/datasets/Joseph3222/polymarket-orderbook/tree/efe472f1f00a62f2cab1fed2851da439d9c1fe11/orderbook_1min).
- [SII-WANGZJ, Polymarket_data](https://huggingface.co/datasets/SII-WANGZJ/Polymarket_data/tree/6da535df1882daf4b28efac034e0a44ace8bbf69/2026-12-14), `markets.parquet` for the August intersection. [MIT notice](../research/data/market_catalog.LICENSE). The [shared source list](../research/data/repeat_sources.json) supplies this digest and the order file base URL.

The race counts and tables adapt the first three sources by filtering, matching and aggregating under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). No endorsement or warranty is implied.
