# Lucyd BTC testnet panel

[Lucyd](https://lucyd.trade/data), *BTC Up/Down 15-minute order-book history*, rounds starting 1 and 8 December 2026 UTC. [Format](https://testnet.lucyd.trade/api-docs#book-history) · [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).

Both adapted CSVs and the [time diagram](../../docs/clock.svg) use Lucyd's data under CC BY 4.0. The licence applies to these data and the diagram, independently of any code terms. Lucyd did not endorse this analysis. The data are provided without warranties. This is a **Sepolia testnet** archive, with no evidence of real-money returns.

| Source directory | Adapted panel | Round files | Source rows | Selected records | Matching refreshes |
| --- | --- | ---: | ---: | ---: | ---: |
| [1 December](https://data.testnet.lucyd.trade/books/updown/15m/btc/2026-12-01/) | [Pilot](lucyd-20261201.csv) | 96 | 949,591 | 377 | 1,056 |
| [8 December](https://data.testnet.lucyd.trade/books/updown/15m/btc/2026-12-08/) | [Replication](lucyd-20261208.csv) | 96 | 891,593 | 389 | 1,049 |

## What changed

We reconstructed the latest state of both tokens at scheduled cutoffs, replaced identifiers with a round number and A/B labels, kept best bid and all ask tiers, and deduplicated repeated selections. The panels omit wallet information, trades, settlement outcomes and directional mappings. These are selected states, **not a continuous time series**.

| Column | Unit or encoding |
| --- | --- |
| `slot` | 0–95 in UTC start order, beginning at midnight. Each slot spans 15 minutes. |
| `offset_ms` | Original receipt time minus the decision time in milliseconds. Decision is start + 780 seconds. Negative values precede it. |
| `a_bid`, `b_bid` | Best bid in integer ticks of 1/400, blank if absent. |
| `a_asks`, `b_asks` | Space-separated `tick:microshares` in ascending price order. Divide price by 400 and quantity by 1,000,000. Blank means no asks. |

A is the lexicographically smaller of the two asset IDs present before the decision. For each round we keep the last publication at or before offsets −1, 0, 250, 999, 1000, 2999, 3000, 3999 and 5000 ms, if available. These suffice for [the scheduled comparisons](../../docs/clock.md). Never use this subset for an arbitrary timestamp.

## Rebuild from source

The default experiment reads the included CSV. To audit its construction, obtain all 96 Parquet files for a date in a separate directory, preserving original filenames. Install DuckDB in an isolated Python environment as in the [archive guide](../../docs/archive.md). From the repository root run the following.

```sh
python3 -m research.rebuild /path/to/dec-01 | cmp - research/data/lucyd-20261201.csv
python3 -m research.rebuild /path/to/dec-08 --day 2026-12-08 | cmp - research/data/lucyd-20261208.csv
```

The [reconstruction](../rebuild.py) checks a SHA-256 manifest digest before decoding. The manifest contains one line per file in filename order, each with a lowercase SHA-256, two spaces, basename and LF. [The panel reader](../clock.py) verifies both CSV checksums with LF endings.

We assign the UTC slot by flooring the first publication to a quarter hour. All 96 slots occur once per day. Four files each day contain updates after the inferred end. No selected cutoff depends on these later updates. We require nondecreasing receipt times and exchange sequences. The complete publication group is applied before selection. A snapshot replaces both books, including a one-row empty snapshot. A delta assigns absolute size at one level and zero removes it. A repeated sequence on a fresh snapshot does not justify skipping the snapshot. All 2,105 refreshes matched the reconstructed state. The reader fails on a mismatch. Prices within 1e-10 ticks of the documented grid are normalized to integers to remove binary floating-point noise. Larger deviations abort the build.

Only public historical book files are needed. Neither the reader nor the tests contact any service.

## Polymarket election trades

[One-cent case study](../../docs/cent-bids.md) · [Derived panel](cent_bids.csv) · [Event list and file hashes](cent_sources.json) · [Optional builder](../rebuild_cent_bids.py)

Polyflux Research (2026), [*Polymarket on-chain trades, 2022–2026*](https://doi.org/10.57967/hf/11293), Hugging Face, [pinned release](https://huggingface.co/datasets/ieshuaganocry/polymarket-onchain-trades/tree/fe905c1dc9b62a4ac9a7e22929940beb2114a2b1). Adapted under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The source licence covers the compilation and its structure. Exchange descriptions and resolution text are excluded. The adapted election panel uses the same licence. It contains filtered and grouped measurements, labels and model inputs, with no wallet records or order identifiers. No endorsement or warranty is implied.

### What each row means

One row is one outcome token. Each event has two candidate contracts and each contract has two tokens (`yes` is 1 for YES, 0 for NO). Only the two tokens of **one contract** are assumed complementary. `pays` is its final binary payout from `assets.parquet`. It enters the calculation after measuring flow.

- `day` gives the decision at 00:00 UTC. For `eligible`, use the preceding 24 hours ending 30 seconds before the decision, start inclusive and end exclusive. Convert each trade to the token's equivalent price and weight by shares. Set −1 for fewer than 100 shares or fewer than two distinct blocks. With sufficient history, use 0 for a mean below 20¢ and 1 otherwise. This is a historical trade filter. The timestamps are Polygon block times.
- `legs` and `bought` count passive purchase matches at 1¢ and their total microshares. One share is 1,000,000 microshares. The check admits a tolerance of one microdollar per share and verifies exact one-cent pricing on this sample.
- `back1`, `front1`, `back2` and `front2` measure scenario quantities in microshares before imposing a dollar limit. Zero means no qualifying flow under that rule. Both measurements use the 48 hours from the decision, excluding the upper endpoint and stopping before the first observed settlement block for each contract.
- `after30` keeps only 2¢ back quantities in blocks timestamped at least 30 seconds after the first strict trade through 2¢ on that same token. A touch at 2¢ cannot trigger the clock. The first qualifying block is always excluded, even if it contains several orders. The dollar cap is applied to later flow alone. This check was added after inspecting both samples.

### Sample and allocation

The exploratory 2024 sample takes two named candidates per event across the national and 51 state or DC presidential results, 34 Senate races and 11 governor races. Contract numbers are ordered by the YES token identifier as text. The [later calendar](cent_sources.json) covers 40 winner events on [4 November 2025](https://www.vote.nyc/page/election-results-summary-2025) and [3 and 17 March 2026](https://www.fec.gov/resources/cms-content/documents/2026pdates.pdf). The event list and comparison rule were set locally before computing those payoffs. The study uses a retrospective catalogue and has no public preregistration.

For later events the contract must have started before the decision with a listed end date within one calendar day of it. Require the same history minimum for both selected contracts. Rank by prior YES average, then volume, both descending, then numeric YES token ID ascending. Keep the top two. Six events lacked two qualifying contracts. Treat event slugs as keys, since the state or city in a slug can be misleading. The selected sample has 524 tokens with paired payout labels. No independence across tokens or events is assumed.

The [V1 exchange](https://github.com/Polymarket/ctf-exchange/blob/ed5c7708b7be3aa98bf5f0c6602b57cc498e2ef4/src/exchange/mixins/Trading.sol#L132-L213) can match several orders at once. In this archive take the maker records with non-null counterparty. The mirrored rows and the incoming summary would double count trades. Group the matches preceding each summary within a transaction and contract. Check direction, share conservation and cash to one microdollar. For replay only, a resting sale of the other token at price `p` provides equivalent demand at `1 − p` via [complementary matching](https://github.com/Polymarket/ctf-exchange/blob/ed5c7708b7be3aa98bf5f0c6602b57cc498e2ef4/src/exchange/mixins/Trading.sol#L345-L368).

For bid `b` in dollars, use effective prices strictly below `b − 0.000001` at the back or at most `b + 0.000001` at the front. A seller contributes the eligible quantity. A buyer of the complement contributes the cash spent on those matches divided by `1 − b`, rounded down to microshares once per incoming order. In Maryland the 99¢ portion spent \$41.845221 on 42.2679 YES. Against a 2¢ NO bid the same cash at 98¢ would support 42.699205 shares.

Sum by token, cap once using that token's budget and charge the full bid price. The gross change is paying shares minus total cost. Each counterfactual holds the original flow fixed with no refresh, exit, fees, rebates, minimum order or tick check. It assumes the bid could rest throughout. The archive cannot verify that premise.

### Optional rebuild of the election panel

The offline command `python3 -m research.cent_bids` needs only Python 3.10+ and the CSV. To audit the extraction, obtain the 18 files in `cent_sources.json` from the pinned release, preserving the paths under one directory. This is about 8.26 GB. In a separate environment with DuckDB 1.4.4, run from the repository root with a new output path.

```sh
python3 -m research.rebuild_cent_bids /path/to/release /tmp/rebuilt-cent-bids.csv
cmp /tmp/rebuilt-cent-bids.csv research/data/cent_bids.csv
```

The builder checks size and SHA-256 before reading each local partition. No account, API or network connection is used by the builder. The two linked Polygon transactions in the article document order limits for the examples. Those limits are absent from the panel and play no role in the selection rule.

## Bid withdrawals

[Read the result](../../docs/withdrawals.md) · [Replay](../withdrawals.py) · [Optional builder](../rebuild_withdrawals.py)

The two additional CSVs adapt [Polyflux Research (2026), Polymarket on-chain trades, 2022–2026](https://doi.org/10.57967/hf/11293) and [Time Seventeen, Polymarket v2, OrderFilled layer](https://huggingface.co/datasets/xfox25/Polymarket-v2/tree/7f4ab659efce4e5a25affa91b063a16db952d53e/OrderFilled), accessed 16 December 2026. Both source compilations and the adapted tables are [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The [original manifest](cent_sources.json) and [extension](withdrawal_sources.json) pin both revisions and SHA-256 digests. The adaptations select contracts, reconcile order groups, discard account and transaction identifiers, aggregate prices and quantities and compute hypothetical capacities. No exchange descriptions or resolution text are reproduced. No endorsement or warranty is implied.

### Selection and labels

Keep the four windows and prior screen above. Add May 19 and June 2 for development. Hold back the four subsequent Tuesdays in June 2026. The [FEC primary calendar](https://www.fec.gov/resources/cms-content/documents/2026pdates.pdf) anchors the dates. The sample includes state races. The extended catalogue uses the UTC end date, start before that date, Yes/No outcomes and an event slug ending in `-primary-winner` with an optional numeric suffix. These are retrospective metadata. The catalogue can miss events or assign dates that a trader could not have known.

The six additional dates contain 106 candidate events. The prior activity screen leaves 63 with two qualifying contracts. Rank and select as above. Keep every eligible bid even when no trade reaches it. The 434 bids span 174 event windows with eligible orders. Eight bids lack a peer with sufficient history. Opposite sides of two different contracts need not pay alike. No pooled trade count is treated as an independent sample size.

All 776 selected token labels, including directions that fail the price screen, have a binary `assets.resolved_payout`. These are metadata labels. In-window settlement records corroborate 462, with no contradictions. Only the stopping rule uses the first settlement block. The label file is read after constructing the paths. The broad catalogue includes assets absent from that file, so the builder checks coverage on the selected set. The recorded minimum order and tick sizes are compatible with 50 shares at 2¢, subject to the limitations of retrospective metadata.

### Sparse paths and timing

[bids.csv](bids.csv) has one row per eligible bid. Join [bid_paths.csv](bid_paths.csv) by integer `id`. Contract numbers are local to an event. The extended sample uses prior rank. `yes` is 1 for YES, `pays` is the final payment per share, `prior_cents` is the prior price rounded down and `paired` indicates an active comparison contract. A bid can have no path rows.

At review second `t = 0, 300, …`, use the last populated block second in `[t − 930, t − 30)`. Compute its share-weighted YES price from passive matches, converting NO at one minus its price. Orient to the chosen side **before** rounding down. A peer uses the opposite side of the other selected contract even if that side was too cheap to bid on. There are no new observations from a contract after its recorded settlement. A withdrawal is irreversible.

- `end` is the effective cancellation second, `t + 5`. A flow bucket spans `[max(0, end − 300), end)`, clipped to the replay window. Flow exactly at cancellation is excluded. The final bucket can end at 172805 but carries no new signal.
- `own_low` and `peer_low` are new running lows of observed whole cents at scheduled checks. 100 means no new low. The first low below any integer threshold reproduces the original first alarm. These fields cannot recover full prices, price rebounds or a different clock.
- `strict` and `inclusive` are **uncapped** microshares at 2¢ under the price bands and allocation above. `direct` retains only an incoming sale against an actual buy. `buys` and `bought` count passive buy legs and microshares at exactly 2¢. The latter two describe observed quantities, independent of the hypothetical cap.
- An omitted interval adds zero pressure and no new low. Use only the low columns to decide. Flow in the same row includes up to five subsequent seconds, so it must never be a feature.

### Source boundary and fees

[Polyflux](https://huggingface.co/datasets/ieshuaganocry/polymarket-onchain-trades/blob/fe905c1dc9b62a4ac9a7e22929940beb2114a2b1/README.md) stopped retaining aggregate incoming rows on June 25. For June 30 and July 1, identify the missing summaries with the [exchange addresses](https://docs.polymarket.com/resources/contracts) in the second archive. Require the same block and log index, contract, side, direction, timestamp, shares and principal on each of 7,229 post-start passive matches before the cutoff. Restore 4,654 summaries across the catalogue. Check order totals as above. Summaries supply the direction of incoming flow and never enter the volume twice.

The [V2 implementation](https://github.com/Polymarket/ctf-exchange-v2/blob/ccc0596074f4dfd62c944fbca4de252893b82b4b/src/exchange/mixins/Trading.sol#L211-L252) has separate fee and fill fields. The two releases represent fees differently. Four of the eligible exact-price buy legs in the final window have positive fee fields in the secondary source, totalling 0.00205 in its reported dollar units. The replay compares principal and payouts only. It cannot infer historical net fees on an invented order.

### Bounds and controls

Let `S0, F0` be strict and inclusive quantities before the earlier withdrawal and `S1, F1` the quantities between withdrawals. With cap `C = 50`, the avoided quantity lies between `min(S1, max(0, C − F0))` and `min(F1, max(0, C − S0))`. This preserves the shared fill history. Multiply by 0.02 minus the payout and reorder the endpoints for each token before summing. To allow even strict flow to bypass the order, set both strict lower quantities to zero. These are conditional accounting bounds. They do not constrain changes to the incoming orders themselves.

The peer timing check enumerates each possible donor time, including no signal, within the same date, YES/NO side and prior price band of 20–49, 50–79 or 80–99 whole cents. It holds the own alarm fixed and reports the exact mean under uniform permutation. Different times can imply identical quantities. The exercise supplies no significance test.

### Rebuild the two tables

Obtain the 42 Polyflux files and two Time Seventeen files listed across the manifests, about 18.87 GB including the original study. Preserve relative paths in two separate roots. With DuckDB 1.4.4 installed separately, run from the repository root using a new output directory.

```sh
python3 -m research.rebuild_withdrawals /path/to/polyflux /path/to/seventeen /tmp/withdrawals
cmp /tmp/withdrawals/bids.csv research/data/bids.csv
cmp /tmp/withdrawals/bid_paths.csv research/data/bid_paths.csv
```

The builder reads local files only. The default replay needs only the bundled CSVs, their manifest and Python 3.10+.

For the release check, two independent aggregation paths produced byte-identical CSVs. The builder was exercised with 13 original files and the necessary columns from 31 previously verified daily partitions. Those columns used local transaction group keys in place of hashes. The commands above check all 44 original files directly.

## One-cent offers

[Could I buy at the price of that trade?](../../docs/offers.md) uses [pmxt's Polymarket archive](https://archive.pmxt.dev/Polymarket/v2) as normalized by [Joseph3222](https://huggingface.co/datasets/Joseph3222/polymarket-orderbook). Both sources and these adaptations use [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The [roster and stops](offer_sources.json) adapt the [bid sample](#bid-withdrawals) above, with the same credits to Polyflux and Time Seventeen. No endorsement or warranty is implied. The pinned revision and original file sizes and SHA-256 digests are in the manifest.

Use the next UTC date for each June start above, from 00:00 up to 05:00, stopping before the first settlement second. June 17 is absent from the pinned order-book release. Its 15 directions are missing. The first qualifying price change on June 24 arrives 3,599.906 seconds into the window. Coverage within a date can be intermittent. Fourteen of 65 windows end early. The resulting 1,915,910 price updates and separate trade reports produce two small tables.

- [Windows](offer_windows.csv) links each covered bid id to the exclusive stop, count of price changes, raw minimum ask and first triggers. The first same-token SELL report at 1¢ or below starts the sale clock. No inversion of a BUY on the other token. If simultaneous prices differ, take the lowest sale tick. The offer clock starts at the first unique mirrored top with ask at or below 1¢, even if bid or depth evidence is missing.
- [Paths](offer_paths.csv) keeps the states from each trigger through 35 seconds later plus the preceding state if present. Times are integer milliseconds from UTC midnight, prices are thousandths of a dollar and size is in hundredths of a share. −1 marks missing times or prices. A bid of zero or ask of 1,000 marks an absent side. Size zero with time −1 means unavailable.

Read the [stream definitions](https://docs.polymarket.com/market-data/realtime-data) for the distinction between price changes, books and trade reports. Group by the source millisecond. Each token must imply the same top after complementing the other side. A split or crossed top clears the state. A book snapshot resets carried size. Use only the top fields supplied with price changes. Require matching sets of new sizes at the offer and at the complementary bid. Take the smallest tied size, clear it on zero and never add the mirrored quantity. An unchanged ask can carry forward its last explicit size with its **original timestamp**.

The replay reads the last state at or before each deadline. A fresh ask above the cap is `higher`, and a fresh missing ask is `empty`. To return `shown` it needs both sides, a fresh ask within the cap and fresh size meeting the target. `short` means the conservative best-level size falls short. More might be available further up the book. Other cases are `unknown` or `censored` at the exclusive stop. The saved paths support the documented clocks only. A later confirmation can refer to a new order. Source times do not reveal receipt latency or ordering within a millisecond.

### Optional offer rebuild

Use DuckDB 1.4.4, the same Polyflux `markets_full.parquet` as above, the bundled bid roster and the three raw partitions in the offer manifest (26.97 GB total for the books). Preserve `orderbook/date=.../data_0.parquet` under the supplied root. The default replay is standard-library only.

```sh
python3 -m research.rebuild_offers /path/to/markets_full.parquet /path/to/archive /tmp/new-offers
cmp /tmp/new-offers/offer_windows.csv research/data/offer_windows.csv
cmp /tmp/new-offers/offer_paths.csv research/data/offer_paths.csv
```

The rebuild command checks the complete files locally. For the release check I used selected Parquet row groups and columns from the pinned revision, with byte-range checks and local digests. That check did not hash the complete remote partitions. A separate two-stream reconstruction agreed on 3,900 combinations of trigger, delay, quantity and age in the selected windows.

## Two NO windows

[How long did both offers last?](../../docs/pair-windows.md) combines two archives. The [manifest](pair_sources.json) records original file sizes, digests, revisions and expected race counts. The [windows](pair_windows.csv) and [quote paths](pair_quotes.csv) are filtered and transformed adaptations under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). No endorsement or warranty is implied.

- [Polyflux Research (2026)](https://doi.org/10.57967/hf/11293), [pinned catalogue and daily files](https://huggingface.co/datasets/ieshuaganocry/polymarket-onchain-trades/tree/fe905c1dc9b62a4ac9a7e22929940beb2114a2b1). Group prior trades and take the first settlement time. No wallet records, descriptions or rule text included.
- [pmxt](https://archive.pmxt.dev/Polymarket/v2), Polymarket order books normalized by [Joseph3222](https://huggingface.co/datasets/Joseph3222/polymarket-orderbook/tree/efe472f1f00a62f2cab1fed2851da439d9c1fe11). Reconcile complementary updates and compute joint quote durations. Keep a short path at each first detection.

Use catalogue end dates June 9, 23 and 30, July 21 and August 1, 4, 6 and 8 of 2026. Use binary Yes/No contracts listed before the date with event slugs ending in `-primary-winner` and an optional numeric suffix. Catalogue membership is retrospective. A UTC date can be a poor match for local counting hours.

Rank within each event by prior YES volume-weighted price. Count each non-summary maker match once, complement NO prices, and use the 24 hours ending 30 seconds before UTC midnight at the start of the date. Exclude trades from the first settlement block onwards. Require two distinct blocks and 100 shares per candidate. Break ties by greater volume then smaller numeric YES asset id. Take NO on each of the top two candidates (A and B), without the single-token price filter used for the bid study.

Observe the **following** UTC day from midnight until 05:00 or the earlier first settlement second, exclusive. Use the [same mirrored updates](#one-cent-offers) and source-clock conventions. At each timestamp process both books before evaluating the pair. A top or size last seen at time `s` expires at `s + 1001` on the millisecond clock, even without another message. A size update must match on both complementary displays. The first leg to go stale limits the measured overlap.

- `stop`, `start` and `end` are milliseconds since that midnight. Merge adjacent qualifying intervals. The first interval includes its start and excludes its end. Both are −1 if there was no detection.
- `fresh_ms` counts time with two fresh two-sided tops. `depth_ms` also requires explicit fresh sizes on both. `sized_ms` further requires at least 50 on each. Adding a combined ask cap of 980 mills to each definition gives `cheap_ms`, `cheap_depth_ms` and `joint_ms` respectively. These are sums within one race.
- For each leg store the latest state at detection and updates through +1,000 ms. Quote fields use the units and missing values in the [one-cent study](#one-cent-offers). The [offline replay](../pair_windows.py) tests each original limit separately. A fresh two-sided ask above the limit is `higher`. `short` means insufficient best-level size at or below the limit. Missing, one-sided, stale or ambiguous evidence is `unknown`. `shown` requires positive confirmation and `censored` marks the exclusive stop.

### Optional pair rebuild

The default replay needs only Python 3.10+ and the included files. To reconstruct the tables independently, preserve the manifest paths under two local roots. The complete inputs total 93.64 GB. Use DuckDB 1.4.4 and a new output directory.

```sh
python3 -m research.rebuild_pairs /path/to/polyflux /path/to/books /tmp/new-pairs
cmp /tmp/new-pairs/pair_windows.csv research/data/pair_windows.csv
cmp /tmp/new-pairs/pair_quotes.csv research/data/pair_quotes.csv
```

The command checks the full files. Release validation used the catalogue, selected columns and rows including verified byte ranges, and numeric projections of the historical matches. I did not run the full 93.64 GB download. A second reconstruction using explicit expiration clocks agreed on the six durations in each race, all 334 saved states and 40,040 single-leg checks across 5 quantities and 1,001 delays.

## Selling or covering an existing NO

[Sell the NO I hold or buy the other NO?](../../docs/exits.md) uses [the same 56 races, clocks and sources](#two-no-windows). The [exit observations](exits.csv) adapt [Polyflux Research](https://doi.org/10.57967/hf/11293) and [pmxt](https://archive.pmxt.dev/Polymarket/v2) as normalized by [Joseph3222](https://huggingface.co/datasets/Joseph3222/polymarket-orderbook) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). I selected the first qualifying quote per holding and reconstructed the relevant price levels at four instants. See the [pinned inputs](pair_sources.json). No endorsement or warranty is implied.

- Each event has two hypothetical holdings. `held` identifies A or B. A single row with `start` and `delay_ms` equal to −1 and both books empty marks no detection. Otherwise, `start` is milliseconds after UTC midnight on the day following the catalogue date. Add `delay_ms` to obtain the observation clock. All four checks precede the exclusive stop for each observed trigger.
- The trigger uses the [top quote stream](../rebuild_offers.py). A held NO bid is the complement of the corresponding YES ask. Process all updates in a millisecond before comparing both books. Require two-sided prices and a matched explicit top size of at least 50 shares on each relevant side within 1,000 ms. Carry size only while that top price stays unchanged. Select the first net improvement of at least one mill per share under the fee assumption in the article.
- The recheck uses [recent price levels](../rebuild_exits.py). Each of `sale` and `cover` stores `[quote_ms, bid, ask, [[price, size, update_ms], ...]]`. Prices are mills and sizes are hundredths of a share. A missing book is `[-1,-1,-1,[]]`. Keep only bids for sale and asks for cover, best first, using the last 2,000 ms inclusive. Each level retains its own clock, even if it returns to the top. The `--top-only` flag restricts consumption to one level while preserving this same history.
- Treat updates as absolute sizes. Mirror the complementary display once. For each price, require identical sets of sizes on both displays in that millisecond and take the smallest positive observation only if all are positive. Remove conflicting, zero or displaced levels that would contradict the new best price. Clear old levels at a book reset and invalidate ambiguous or inconsistent tops. Full snapshots provide reset markers only.
- The [replay](../exits.py) requires a current top and an explicit size at that top. It skips stale deeper levels. Both the quote and each counted level must pass the age limit. Incomplete size within either original limit leaves that route unconfirmed. No trade or account records are inferred.

With the same local inputs and verification limits as the [pair rebuild](#optional-pair-rebuild), use a new output path.

```sh
python3 -m research.rebuild_pairs /path/to/polyflux /path/to/books /tmp/new-exits --exits
cmp /tmp/new-exits/exits.csv research/data/exits.csv
```

### Checking the contract groups

The catalogue contains 1,100 questions in the 56 events. Each event maps to its own group and all rows carry the negative-risk flag. Run this optional DuckDB check from the repository root against the same catalogue.

```sql
WITH slots AS (
    SELECT event_slug, neg_risk, lower(question_id) AS q,
           left(lower(question_id), 64) AS group_prefix
    FROM read_parquet('/path/to/polyflux/markets_full.parquet')
    SEMI JOIN read_csv_auto('research/data/pair_windows.csv') w ON event_slug = w.event
)
SELECT count(*), count(DISTINCT q), bool_and(neg_risk),
       count(DISTINCT event_slug), count(DISTINCT group_prefix),
       count(DISTINCT (event_slug, group_prefix))
FROM slots;
```

Expected results are `1100, 1100, true, 56, 56, 56`. Here IDs start with `0x`. The [first 31 bytes](https://github.com/Polymarket/neg-risk-ctf-adapter/blob/f78b35b0863b4308a431ca307d06f49b2ea65e78/src/libraries/NegRiskIdLib.sol) identify the group and the last byte indexes a question. I also checked all 1,100 condition IDs using the [documented Neg Risk Adapter](https://docs.polymarket.com/resources/contracts) as the [oracle](https://github.com/Polymarket/neg-risk-ctf-adapter/blob/f78b35b0863b4308a431ca307d06f49b2ea65e78/src/NegRiskAdapter.sol#L73-L78). Concatenate its 20 address bytes, the 32 question bytes and the number two encoded in 32 big-endian bytes. Apply [Keccak-256](https://github.com/gnosis/conditional-tokens-contracts/blob/eeefca66eb46c800a9aaab88db2064a99026fde5/contracts/CTHelpers.sol#L8-L10) and compare the digest bytes with the catalogue's condition ID. This checks group identity. It cannot establish historical conversion terms or account eligibility.

### Historical conversion fee

I checked the [Neg Risk Adapter](https://docs.polymarket.com/resources/contracts) at eight historical Polygon blocks via [dRPC](https://docs.polygon.technology/pos/reference/rpc-endpoints/) on December 17, 2026. Each block is the last included prior trade block among the selected A and B contracts for that catalogue date, before the quote window. These are public protocol settings. No account data are needed.

| Catalogue date | Block | Groups | Registered questions |
|---|---:|---:|---:|
| 2026-06-09 | 88172071 | 9 | 218 |
| 2026-06-23 | 88978515 | 8 | 216 |
| 2026-06-30 | 89381716 | 7 | 151 |
| 2026-07-21 | 90591302 | 7 | 47 |
| 2026-08-01 | 91224224 | 1 | 18 |
| 2026-08-04 | 91397681 | 17 | 325 |
| 2026-08-06 | 91512854 | 6 | 113 |
| 2026-08-08 | 91627990 | 1 | 12 |

To verify with an archive node, append a zero byte to the 31-byte prefix above. Use this 32-byte group ID and the historical block in a read-only [eth_call](https://ethereum.org/en/developers/docs/apis/json-rpc/#eth_call) to [getMarketData(bytes32)](https://github.com/Polymarket/neg-risk-ctf-adapter/blob/f78b35b0863b4308a431ca307d06f49b2ea65e78/src/modules/MarketDataManager.sol#L23-L44), selector `0x30f4f4bb`. The [returned word](https://github.com/Polymarket/neg-risk-ctf-adapter/blob/f78b35b0863b4308a431ca307d06f49b2ea65e78/src/types/MarketData.sol) uses zero-based byte offsets, most significant byte first.

- Byte 0 matched each event's question count, from 6 to 42. Byte 1 was zero, indicating an undetermined group. The oracle field was nonzero. Reject an empty group even if its fee field is zero.
- Bytes 3 and 4, read together as an unsigned big-endian integer, gave zero basis points in all 56 cases. For the first event slug in alphabetical order per date, `getFeeBips(bytes32)` with selector `0x2582cb5e` agreed in all eight checks.

Both methods used one provider. A second provider declined the request. The replay itself stays offline. Neither the fee field nor the question count establishes historical availability, network costs, receipt timing or a completed conversion.

## Order creation clocks

[How deep was the winning bid?](../../docs/order-clocks.md) · [64 purchase legs](order_clocks.csv) · [Offline comparison](../order_clocks.py)

The new table and [price chart](../../docs/order-clocks.svg) adapt the same [Polyflux and Time Seventeen trade sources](#bid-withdrawals) and [pmxt archive normalized by Joseph3222](#one-cent-offers), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes include selecting June 2¢ purchases, assigning local order and transaction numbers, aligning prior quotes and plotting a six-second window. I checked public Polygon contract facts separately on December 17, 2026 via [dRPC](https://drpc.org/docs/polygon-api). No wallet data, order hashes or signatures are included in the table. No endorsement or warranty is implied.

**Reconciliation.** Join `id` to [bids.csv](bids.csv). Each row represents one passive BUY leg from the four June windows. `micros` is millionths of a share and `fee_micros` is the maker fee field in millionths of a dollar. Four legs reported positive fees, totalling \$0.00205. The Polyflux projection, which maps absent fee values to zero, showed zero on those legs. The contract events and the separate Time Seventeen extract agree on all 27 selected legs in the June 30 window, including the four fees. The earlier gross marks exclude fees. Counts and quantities reconcile by direction with [bid_paths.csv](bid_paths.csv).

**From archive to order.** For an independent audit, use the [withdrawal catalogue and trade extraction](../rebuild_withdrawals.py). Retain block number and log index for each eligible, pre-settlement, non-summary passive buy where integer share quantity equals 50 times cash in millionths. Keep the June 30 window through July 1. The following steps describe the extra checks that created the offline measurements.

1. Retrieve [OrderFilled](https://github.com/Polymarket/ctf-exchange-v2/blob/ccc0596074f4dfd62c944fbca4de252893b82b4b/src/exchange/mixins/Events.sol#L45-L61) logs from the [Neg Risk CTF Exchange](https://docs.polymarket.com/resources/contracts) for those 40 Polygon blocks. Match token, side, cash, quantity and log index. Look up each transaction and receipt by its public hash. The 46 transactions here each contained one [matchOrders call](https://github.com/Polymarket/ctf-exchange-v2/blob/ccc0596074f4dfd62c944fbca4de252893b82b4b/src/exchange/CTFExchange.sol#L41-L66) and one incoming order. Number transactions by block then first selected log index, starting at 1 (`match`).
2. Decode the maker array and the incoming order. Check condition, side and token. For each order compare the [typed order hash](https://github.com/Polymarket/ctf-exchange-v2/blob/ccc0596074f4dfd62c944fbca4de252893b82b4b/src/exchange/mixins/Hashing.sol#L10-L37) to the receipt. Use chain 137, the exchange as verifying contract and the first eleven [static fields](https://github.com/Polymarket/ctf-exchange-v2/blob/ccc0596074f4dfd62c944fbca4de252893b82b4b/src/exchange/libraries/Structs.sol#L25-L57). Before fees a partial maker fill delivers `floor(fillAmount × takerAmount / makerAmount)` units. Reconcile each maker event, the incoming event and its OrdersMatched summary. In this sample all selected maker orders had a 2¢ limit. Number distinct selected maker hashes by first appearance (`order`). Repeated legs remain separate. `opposite=1` means the incoming order bought the opposite token. Otherwise it sold the maker's token.
3. Subtract each order's creation timestamp from the block's Unix second times 1,000 to get `maker_ms` and `incoming_ms`. One incoming field was zero, coded as −1 in the table. Both offsets in a row use the same block, so that time cancels in the difference. The [Python client](https://github.com/Polymarket/py-clob-client-v2/blob/f1dd868a2da8d169342084ac03aa95b4ebc3c0d6/py_clob_client_v2/order_builder/builder.py#L155-L205) illustrates how a local clock can set this field. The chain attests to the value in the order. It cannot attest to clock accuracy, signing time or queue entry.
4. Use the [three book partitions and stops](offer_sources.json) from the offer study. Align at the last source millisecond strictly before maker creation, inside the window. Require one consistent, nonempty, uncrossed top across both complementary displays. Invalidate an unmatched or conflicting top. A snapshot or tick-size message without a fresh paired top clears the state. Store the two prices in thousandths of a dollar (`bid`, `ask`) and the elapsed time (`age_ms`). All three are −1 when unavailable. The display comparison also excludes ages over 1,000 ms. It cannot identify the owner of a quote.

**Check the example.** For direction 434 use the NO side of catalogue key 3315 on July 1. The origin is Unix millisecond `1782870973311`. The chart carries the last paired prices from −3,000 through +3,000 ms, with no update interval exceeding one second. At +67 and +2,427 ms compare the 2¢ bid to the opposite 98¢ offer, counting mirrored updates once. The BUY report at +2,455 ms matches the incoming YES size of 10.20405 at 98¢. Polygon block 89,443,988 has the maker leg at log 983, incoming event at 987 and summary at 988. The earlier trade-through in the replay is in block 89,443,550, incoming log 3079.

The offline program recomputes the clock bounds and checks the published totals. Repeating the contract and archived book checks needs the original sources. The log and receipt checks used a single RPC provider. No estimate here covers unfilled orders.

## Partial purchases

[Study](../../docs/resting-bids.md) · [Offline calculation](../resting_bids.py) · [Checks](../../tests/test_resting_bids.py)

[The purchase table](partials.csv), [trade seconds](review_seconds.csv), [Missouri observations](missouri.csv) and [chart](../../docs/missouri.svg) are adaptations under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). They select and reorient trades, group orders, shift clocks, aggregate seconds, compare displayed depth with requested size and plot cumulative quantities. Sources checked December 17, 2026. No endorsement or warranty is implied.

- [Polyflux Research (2026), Polymarket on-chain trades](https://doi.org/10.57967/hf/11293), [pinned revision](https://huggingface.co/datasets/ieshuaganocry/polymarket-onchain-trades/tree/fe905c1dc9b62a4ac9a7e22929940beb2114a2b1). [Time Seventeen](https://huggingface.co/datasets/xfox25/Polymarket-v2/tree/7f4ab659efce4e5a25affa91b063a16db952d53e/OrderFilled) supplies an additional June check. See [the original manifests](#bid-withdrawals) and [additional dates](pair_sources.json).
- [pmxt](https://archive.pmxt.dev/Polymarket/v2) via [Joseph3222](https://huggingface.co/datasets/Joseph3222/polymarket-orderbook/tree/efe472f1f00a62f2cab1fed2851da439d9c1fe11). Use August 5 from the latter manifest and the [August 4 partition](https://huggingface.co/datasets/Joseph3222/polymarket-orderbook/blob/efe472f1f00a62f2cab1fed2851da439d9c1fe11/orderbook/date%3D2026-08-04/data_0.parquet), 11,588,014,668 bytes, publisher SHA-256 `c93160fa2b78ee0bba3b6d0afa01eccbe7dea20b12a4a718da4e973b4401f9e0`. I read selected column ranges. The full digest identifies the source file.
- Public Polygon exchange events, transaction inputs and receipts via [dRPC](https://drpc.org/docs/polygon-api). Use the [same contract checks](#order-creation-clocks). The extract has no wallet, order hash or signature columns. Public block and log numbers locate transactions on the chain and can lead to public addresses.

**Population.** Combine the four June validation dates with July 21 and August 1, 4, 6 and 8. Use the [two-candidate ranking](#two-no-windows), test YES and NO separately, and keep directions with prior volume-weighted prices of at least 20¢. This gives 80 June and 81 later directions. All times are relative to 00:00 UTC **the day after** the catalogue date. Stop at the earlier of 18,000 seconds and that contract's first settlement second, exclusive. In the trade archive, omit incoming summaries and keep the passive side of each economic leg once. Select BUY legs with quantity exactly 50 times principal. Ten races had such purchases. Only their 18 purchased directions enter the offline timing comparison. No order book is required for this selection.

**Purchases.** Sort by Polygon block and log index. Group by the maker order hash within each period, then number orders by first occurrence across the sorted table. `side` numbers the selected contract and outcome pairs. `market` is the contract slug, `yes` orients the token, `opposite` flags an incoming purchase of its complement. `pays` is the resolved dollar payment from the catalogue and enters only at scoring. For all 108 selected legs, the maker limit in the order data was 2¢. `requested` is the original size, repeated on each partial, and `bought` is the matched size in that leg, both in microshares. The order fields use milliseconds and the block time uses seconds. Negative maker times precede midnight. One incoming field is 909 ms earlier than the maker field. Keep that leg in all comparisons. Fees are excluded.

**Timing.** For each selected side aggregate eligible passive matches in each block second from −930 through the last second before `stop`. Sum shares and the corresponding token value, using shares minus principal on the other side. Both quantities use millionths. At integer review time `t`, find the last second `s` in `[t − 930, t − 30)`. Trigger if `5 × cost < volume`. Equivalently the observation can trigger from `s + 31` until the earlier of `s + 931` and the next trade second plus 31, exclusive. A three-second dip at 19¢ just before midnight first became eligible at 00:00:21 in Missouri. Some schedules see it and others miss it. No state is inherited from reviews before midnight.

**Missouri.** For order 55, measure milliseconds from its creation field, Unix ms `1785851232179`. From the first equal increase through the last incoming field, group observations by source millisecond. Use the 2¢ bid and its mirrored 98¢ offer, counting agreeing updates once. Include full-book snapshots, treating an absent level in a complete side as zero. Omit conflicting sizes. `snapshot` marks the presence of a snapshot size, `paired` marks support from both displays and `excess` is level size less requested size in microshares. The later-block check counts only volume in blocks whose earliest incoming field is more than five seconds ahead of the observation. It weakens the required minimum as new matches approach. It cannot establish priority, cancel success or continuity across missing observations.

The offline module starts from these three tables. Rebuilding them from the original sources requires the historical catalogue, trade and depth archives and chain data. As a cross-check, the four legs of order 55 at block 91,456,010 use log indices 349, 358, 367 and 611. Two incoming orders later shared a creation millisecond despite appearing in different blocks. The chart groups them together.

## Repeat purchases

[Study](../../docs/repeat-fills.md) · [Aggregate cells](repeat_fills.csv) · [Pinned files, byte lengths and SHA-256](repeat_sources.json)

The CSV is an adaptation under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). It uses two public archives checked on 17 December 2026. It selects US elections, identifies passive orders, groups matches and converts outcomes, times and units. No account identifiers, order hashes or original transactions are in the CSV. No endorsement or warranty is implied.

- [Time Seventeen, Polymarket v2](https://huggingface.co/datasets/xfox25/Polymarket-v2), [OrderFilled layer at 7f4ab659efce4e5a25affa91b063a16db952d53e](https://huggingface.co/datasets/xfox25/Polymarket-v2/tree/7f4ab659efce4e5a25affa91b063a16db952d53e/OrderFilled), CC BY 4.0. Use the UTC day after each election.
- [Polymarket Data Contributors, Polymarket_data](https://huggingface.co/datasets/SII-WANGZJ/Polymarket_data), [14 December market directory at 6da535df1882daf4b28efac034e0a44ace8bbf69](https://huggingface.co/datasets/SII-WANGZJ/Polymarket_data/tree/6da535df1882daf4b28efac034e0a44ace8bbf69/2026-12-14), [MIT notice](market_catalog.LICENSE).

**Rebuild.** The standard library command in the study uses the small CSV. For a fresh rebuild, place the six Parquet files in one directory. Use `catalog.url` for `markets.parquet`, then append each `file` to `orders_root` in the manifest. Together they occupy about 2.22 GB. The optional reader checks file digests before use. With DuckDB 1.4.4 installed, run from the repository root. Choose a new output path.

```sh
python3 -m research.rebuild_repeat_fills /path/to/files rebuilt.csv
cmp rebuilt.csv research/data/repeat_fills.csv
python3 -m unittest discover -s tests -p audit_repeat_fills.py
```

**Selection.** The [reader](../rebuild_repeat_fills.py) uses the directory's end dates and event names for primaries, then House, Senate and governor races ending on November 3 or 4. It requires two distinct YES and NO tokens and a creation date before the election day. The retrospective directory gives 1,511 contracts. Only orders with observed passive purchases enter the sample. A closed market with outcome prices exactly [1, 0] or [0, 1] gives a binary payout proxy for scoring. The directory cannot recover a complete contemporary listing, a trader's exits or redemptions.

**Event accounting.** In the [V2 exchange](https://github.com/Polymarket/ctf-exchange-v2), incoming summaries can coexist with the maker fills they aggregate. Exclude records whose taker is either [public V2 exchange contract](https://docs.polymarket.com/resources/contracts). That leaves 195,032 passive legs out of 300,977 logs during the five 00:00–05:15 observation windows. Count an order by its hash within a date. Sum every passive purchase in the first block second before computing its entry price. For the market comparison, use all passive legs in the contract, including sales. Convert the opposite token's principal to shares less principal, then divide the total by shares. Never sum both sides of the same match. A decline on an individual leg need not be a decline in the whole second's average.

**Fields.** Each row groups orders by election day, November Texas indicator, first-second price cent rounded down, repeat flag and decline flag. Both flags use only seconds 1 through 24. No new second means both flags are zero. The flags can overlap. `orders` counts orders and `later` counts those with any passive purchase in seconds 41–900 inclusive. All following columns refer to those later purchases, in millionths. `shares` is the quantity. `principal`, `payout` and `fees` are dollar amounts. `remaining50` is later quantity counting only each order's first 50 observed shares, including the initial and intervening purchases in the cap.

**Benchmark.** Within a date and cent, let p be the fraction of orders flagged, v the fraction of later quantity flagged (zero if none), L the cost less payout of all later purchases and A that amount for flagged orders alone. Equal-count random selection has expected avoided loss pL. The difference A − pL splits exactly into (v − p)L for quantity and A − vL for the remainder at equal quantity. Sum these amounts across cells. The second term also reflects the mix of elections and prices within a cent. Both benchmarks use realised quantities or flag counts. Neither is a deployable policy.

## Position in a match

[Study](../../docs/fill-order.md) · [20 count rows](fill_order.csv) · [Files and checksums](fill_order_sources.json) · [Reader](../rebuild_fill_order.py)

The counts adapt the following two archives under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), checked on 17 December 2026. Changes include selecting dates and markets, reconstructing match boundaries, grouping prices and counting later fills. No endorsement or warranty is implied.

- [Time Seventeen, Polymarket v2](https://huggingface.co/datasets/xfox25/Polymarket-v2), [OrderFilled at 7f4ab659efce4e5a25affa91b063a16db952d53e](https://huggingface.co/datasets/xfox25/Polymarket-v2/tree/7f4ab659efce4e5a25affa91b063a16db952d53e/OrderFilled), CC BY 4.0.
- [Polyflux Research, Polymarket on-chain trades](https://huggingface.co/datasets/ieshuaganocry/polymarket-onchain-trades), [markets_full.parquet at fe905c1dc9b62a4ac9a7e22929940beb2114a2b1](https://huggingface.co/datasets/ieshuaganocry/polymarket-onchain-trades/blob/fe905c1dc9b62a4ac9a7e22929940beb2114a2b1/markets_full.parquet), CC BY 4.0.

**Population.** Use the five named UTC days in the manifest. In this August directory, require YES/NO outcomes, different tokens and creation before that UTC day. Select UK mayoral markets ending May 7, Colombia's presidential election ending June 21, Arizona primaries ending July 21 (observe July 22), Brazil election markets ending October 4, and US House, Senate and governor elections ending November 3–4 (observe October 28). The reader gives the exact slug filters. Brazil includes margin and qualification questions as well as winners. Late listings can be missing. Of 4,298 selected contracts, 558 have fills that day. No final outcome enters the calculation.

**Reconstruction.** In increasing block and log order, close the pending legs of one contract at its next incoming summary in the same block. Identify summaries by the two [V2 contracts](https://docs.polymarket.com/resources/contracts) in the taker field. Check shares exactly. For the other outcome use shares less collateral. The sum must match the incoming principal to within one microdollar. This leaves 62,646 passive fills and 34,424 summaries. For each passive fill, round the collateral per share to the nearest 0.1¢, breaking ties up. Flag the entire price group if this changes the leg's principal by more than one microdollar.

**Columns.** The key is UTC date, passive side and grouping (`match` or entire `second`). Never sum the two groupings. Each order hash enters once per day if its first passive fill is before 23:45 UTC. The last leg in that first second assigns its group. Within the same token, side, grouping key and price, split `orders` into `off_grid`, `alone` (one distinct order), `earlier` and `last`. Suffixes such as `11_900` count orders with at least one later passive fill in that inclusive delay range in block seconds. These windows overlap. `paired_groups` counts groups in which the last order and at least one earlier order both take their starting label. Each contributes one last order. `paired_earlier` counts all their eligible earlier orders.

**Optional rebuild.** The offline example already includes the counts. For a full rebuild, place the catalog from `catalog.url` and the five files from `orders_root` plus each `file` in one folder (1,947,691,165 bytes). Use a fresh output path. With DuckDB 1.4.4 installed, run the following commands from the repository root.

```sh
python3 -m research.rebuild_fill_order /path/to/files position.csv
cmp position.csv research/data/fill_order.csv
python3 -m unittest discover -s tests -p audit_fill_order.py
```

## Price recovery

[Study](../../docs/price-recovery.md) · [Moves](moves.csv) · [Shared seconds](paired_seconds.csv) · [Reader](../recovery.py) · [Optional builder](../rebuild_recovery.py)

These are filtered and aggregated adaptations of [Time Seventeen's Polymarket v2 OrderFilled archive](https://huggingface.co/datasets/xfox25/Polymarket-v2/tree/7f4ab659efce4e5a25affa91b063a16db952d53e/OrderFilled) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), with the [Polymarket Data Contributors' directory](https://huggingface.co/datasets/SII-WANGZJ/Polymarket_data/tree/6da535df1882daf4b28efac034e0a44ace8bbf69/2026-12-14) under its [MIT notice](market_catalog.LICENSE). The derived tables use CC BY 4.0. No endorsement or warranty is implied. See [Repeat purchases](#repeat-purchases) for the same six inputs, the selection of 1,511 contracts and [file checksums](repeat_sources.json). The retrospective directory cannot establish all the listings available at the time. No result or payout enters this comparison.

**Clock and units.** For each contract use all 54 scheduled times M on the next UTC morning. The two histories use block seconds [M−610, M−70) and [M−70, M−10). The mark uses [M, M+300). The unused interval is a buffer. Block time cannot prove when a message reached a trader. The next five-minute intervals do not overlap, but histories overlap and several contracts can share a race.

- One row of `moves.csv` represents one drop of at least 2¢ in the selected direction. `day` is the election date. `race` ranks event labels within that date. `market` is the directory row number after sorting by election, event label and first token. `start` counts seconds from the next midnight UTC. `yes` is 1 for a YES drop, 0 for NO. Map a complementary price to one minus that price.
- Suffixes `q` and `u` count millionths of a share and millionths of a dollar of cash equivalent. Use their ratio as the volume-weighted price in dollars. `slow` and `fast` are the two histories. `buy` and `sell` are the subsequent five minutes, split by incoming direction. Both zero means no observation for that side. `sell_at_line_or_higher_q` counts shares in individual legs of incoming sales priced at or above the mean of the two historical prices. Equality counts throughout. Integer amounts and rational comparisons precede display rounding.
- A passive YES sale or NO purchase faces incoming YES demand. A passive YES purchase or NO sale faces incoming YES supply. Reverse these roles for a NO drop. The builder checks each set of passive legs against its incoming summary, allowing one millionth of a dollar of rounding. It counts only the legs. Amounts exclude fees.
- Each row of `paired_seconds.csv` gives both sides' totals for one shared block second. Join by `market` and `start = 300 * (time // 300)`. The reader computes both the original whole-window comparison on that subset and the equal-weight comparison across shared seconds.

**Optional rebuild.** With the [pinned local files](#repeat-purchases) and DuckDB 1.4.4, choose a new directory and run

```sh
python3 -m research.rebuild_recovery /path/to/files rebuilt-recovery
cmp rebuilt-recovery/moves.csv research/data/moves.csv
cmp rebuilt-recovery/paired_seconds.csv research/data/paired_seconds.csv
python3 -m unittest discover -s tests -p audit_recovery.py
```

## Fees by match

[match_fees.csv](match_fees.csv) is a filtered and aggregated adaptation of [Time Seventeen's OrderFilled data](https://huggingface.co/datasets/xfox25/Polymarket-v2/tree/7f4ab659efce4e5a25affa91b063a16db952d53e/OrderFilled) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), using the Polymarket Data Contributors' [directory](https://huggingface.co/datasets/SII-WANGZJ/Polymarket_data/tree/6da535df1882daf4b28efac034e0a44ace8bbf69/2026-12-14) under its [MIT notice](market_catalog.LICENSE). The adapted table uses CC BY 4.0. No endorsement or warranty is implied.

The [reader](../rebuild_match_fees.py) takes the same six files and 00:00–05:15 UTC windows as [Repeat purchases](#repeat-purchases). It uses all 300,977 rows before any purchase filters. It reconciles each incoming summary to its maker legs, expresses the legs in the incoming token and keeps each side's own fee. Count the principal once. The additional field `builder` is reduced to 0 (all zeros) or 1 (nonzero) on each row. No code or order identifier is included.

- Each row groups a date, a role and that flag. `records` counts logs and `positive` counts positive fees. Money is in millionths of a dollar. `fee` sums the recorded field. `estimate` sums a historical benchmark of zero for makers and the 0.04 average-price rule for incoming orders. `above`, `below` and `exact` compare the recorded fee to that estimate per log.
- For incoming orders, `exact_05` changes the coefficient to 0.05. `exact_levels` keeps 0.04 and sums fees on individual legs before rounding. Each candidate rounds down once per summary to a multiple of ten microdollars. `additional` and `largest` give the sum and maximum of the 0.04 average estimate less the leg estimate after rounding.
- `off_by_one` counts principal discrepancies of one microdollar. Larger discrepancies fail the rebuild. `disputed` requires exact principal and a gap above 100 microdollars between unrounded 0.04 estimates. `closer_mean` and `closer_levels` compare their absolute errors there. Maker rows use zero for incoming-only columns.
- The [fixed-route check](../../docs/exits.md#does-the-fee-model-change-the-choice) also uses the [earlier book evidence and its own credits](#selling-or-covering-an-existing-no). It reprices already selected orders. It cannot identify how fees would change the first qualifying time.

With DuckDB 1.4.4 installed, choose a new output file.

```sh
python3 -m research.rebuild_match_fees /path/to/files rebuilt-fees.csv
cmp rebuilt-fees.csv research/data/match_fees.csv
python3 -m unittest discover -s tests -p audit_recovery.py
```

## Historical buy volume

[The Tennessee example](../../docs/price-recovery.md#can-both-prices-fall-during-a-rebound) uses an additional aggregation of the same [Time Seventeen archive and Polymarket Data Contributors directory](#price-recovery), with the same attributions and notices. The derived [past_sides.csv](past_sides.csv) is under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

Join one row to each move on `market` and `start`. For each history (`slow`, `fast`), `buy_q` and `buy_u` give the incoming buys in the falling token, in millionths of a share and of a dollar. Subtract from the corresponding move totals to recover incoming sales. The minimum in `--mix` applies to each side of the fast minute in whole shares. A side with no volume has no price even at a minimum of zero.

To rebuild all three tables from the [six inputs](#repeat-purchases) use a new directory.

```sh
python3 -m research.rebuild_recovery /path/to/files rebuilt-history --with-sides
cmp rebuilt-history/moves.csv research/data/moves.csv
cmp rebuilt-history/paired_seconds.csv research/data/paired_seconds.csv
cmp rebuilt-history/past_sides.csv research/data/past_sides.csv
```

## Colombia runoff

The [study](../../docs/runoff.md) uses two small transformed panels. Times are seconds relative to 21 June 2026 at 21:00 UTC. Both files are sorted, with LF line endings. The ranking, settlement and new-information comparison run offline with the Python standard library. The larger historical inputs stay outside this repository.

**Market data.** [runoff-books.csv](runoff-books.csv) adapts [PMXT](https://archive.pmxt.dev/) order books via PendulumFlow's [V2 index](https://huggingface.co/datasets/phobia76/polymarket-l2-orderbook-archive/blob/15d37b9e29886b5168061326f7442134dcf09c98/pmxt/v2/FILE_INDEX.tsv) and [three hours](https://huggingface.co/datasets/phobia76/pmxt-l2-dump/tree/8d6dc5dd6c5acec12cd89934fdbbb8b82351293b/hours/2026/06/21) from 20 through 22 UTC. The [licence](https://huggingface.co/datasets/phobia76/polymarket-l2-orderbook-archive/blob/15d37b9e29886b5168061326f7442134dcf09c98/LICENSE.txt) assigns the `pmxt/` prefix to PMXT under CC BY 4.0. It has separate terms for other archives. The contract and outcome mapping uses Polyflux Research (2026), [Polymarket on-chain trades, 2022–2026](https://doi.org/10.57967/hf/11293), [fixed directory version](https://huggingface.co/datasets/ieshuaganocry/polymarket-onchain-trades/tree/fe905c1dc9b62a4ac9a7e22929940beb2114a2b1), CC BY 4.0 for the compilation. No market prose is reproduced. The adapted book panel uses [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

One row per minute, contract and side. Market IDs in code order are 569366, 569368 and 2446677 through 2446681. Map each condition and its two tokens in the directory, then apply full snapshots and absolute quantity updates in stable recorder receipt order. At equal receipt times keep archive row order, including multiple changes at the same price. Replay all earlier events from the 20:00 hour. Reject a state without a snapshot, with one side missing, crossed or locked prices, an inconsistent final touch or a last receipt over 60 seconds old. No assumption of exchange sequence completeness.

- `age_ms` and `seed_age_ms` measure time since the last update (including a snapshot) and the last full snapshot respectively, at the **decision read cutoff** one second before the minute. `bid` and `ask` use 0.0001 dollars per tick. All four fields are blank if the quote fails.
- `arrival` uses a **separate** cutoff one second after the minute. Each `ticks:microshares` entry is an ask. Only the first 50 shares are needed. A blank means unknown. Both cutoffs are strict. [Reconstruction code](../rebuild_runoff.py) checks the pinned file hashes.

**Report data.** [runoff-news.csv](runoff-news.csv) and the six poll contrasts credit the Wikipedia contributors to [2026 Colombian presidential election](https://en.wikipedia.org/wiki/2026_Colombian_presidential_election), [page history](https://en.wikipedia.org/w/index.php?curid=79603998&action=history), [poll edition](https://en.wikipedia.org/w/index.php?oldid=1360480811) and the individual revision IDs in the CSV. See [reuse terms](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use/en#7._Licensing_of_Content). This is a change log derived from numeric fields. `votes` is the two-candidate total, `lead` is A minus B and `progress_bp` is the reported progress in basis points. Invalid versions reset all three to zero. Zero carries no claim about the number counted. Unchanged states are omitted. The derived news table and [diagram](../../docs/runoff.svg) are available under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The diagram also adapts the above book data. No source endorses these calculations.

**Optional rebuild.** Use PyArrow 21 and Python 3.12 in a separate environment. In a local input folder place `markets_full.parquet` and `polymarket_orderbook_2026-06-21T20.parquet` with the matching `T21` and `T22` files from the versions above. Allow about 1.34 GB for those four source files. Also save the [English revision batches](https://en.wikipedia.org/w/api.php?action=query&format=json&formatversion=2&prop=revisions&pageids=79603998&rvstart=2026-06-21T21%3A00%3A00Z&rvend=2026-06-21T23%3A00%3A00Z&rvdir=newer&rvprop=ids%7Ctimestamp%7Csha1%7Ccontent&rvslots=main&rvlimit=10) as `en-v01.json`, `en-v02.json` and so on. Follow the [revisions API](https://www.mediawiki.org/wiki/API:Revisions) with an identifying user agent, passing the entire `continue` object back until it disappears. The reader checks 63 revision IDs, save times and content hashes within the two-hour window. The prior is transcribed separately in [runoff.py](../runoff.py).

Choose a new output folder and run from the repository root.

```sh
python3 -m research.rebuild_runoff /path/to/inputs rebuilt-runoff
cmp rebuilt-runoff/runoff-news.csv research/data/runoff-news.csv
cmp rebuilt-runoff/runoff-books.csv research/data/runoff-books.csv
python3 -m unittest discover -s tests -p test_runoff.py
```

## Italian referendum

[Worked example](../../docs/referendum.md) · [Summary](italy.json) · [File hashes and four version IDs](italy_sources.json) · [Offline rebuild](../rebuild_italy.py)

The unit is one matched order in [market 1124253](https://polymarket.com/event/italy-nordio-reform-referendum-passes). The example was selected after seeing the price path. It uses two possible decisions around the same flow. It is unsuitable for estimating a frequency, a conditional fill probability or a strategy return.

**Attribution and changes.** The adapted Italy summary is shared under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). It uses the following [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) sources. Credit each provider, retain the licence link and describe further changes. No endorsement is implied.

- [ondata, referendum-download](https://github.com/ondata/referendum-download/tree/29dfb53509970d744719e04f7ad9bd002cf47b41), based on Ministero dell'Interno, Eligendo. [Licence](https://github.com/ondata/referendum-download/blob/29dfb53509970d744719e04f7ad9bd002cf47b41/LICENSE.md). The [GitHub activity log](https://api.github.com/repos/ondata/referendum-download/activity?ref=main&per_page=100) supplied UTC push timestamps. Each selected version is pinned by its public commit and file hash. The push clock is a proxy for availability on that mirror. The rolling activity list may change. The rebuild takes the supplied push times as inputs.
- [PMXT](https://archive.pmxt.dev/), via the [PendulumFlow V1 mirror](https://huggingface.co/datasets/phobia76/polymarket-l2-orderbook-archive/tree/15d37b9e29886b5168061326f7442134dcf09c98/pmxt/v1). Only `pmxt/v1/` is used. The [licence by prefix](https://huggingface.co/datasets/phobia76/polymarket-l2-orderbook-archive/blob/15d37b9e29886b5168061326f7442134dcf09c98/LICENSE.txt) credits PMXT under CC BY 4.0. See the [two clock definitions](https://archive.pendulumflow.com/formats/v1).
- Polyflux Research (2026), [Polymarket on-chain trades, 2022–2026](https://doi.org/10.57967/hf/11293), [pinned files](https://huggingface.co/datasets/ieshuaganocry/polymarket-onchain-trades/tree/fe905c1dc9b62a4ac9a7e22929940beb2114a2b1). The compilation licence does not cover third-party market prose. See [What a row is](https://huggingface.co/datasets/ieshuaganocry/polymarket-onchain-trades/blob/fe905c1dc9b62a4ac9a7e22929940beb2114a2b1/README.md) for this period's aggregate taker log and the two economic sides. [Exchange match types](https://github.com/Polymarket/ctf-exchange/blob/main/docs/Overview.md) explain why different assets can represent the same exposure.

**Vote transformation.** The turnout file at 14:55:39 supplies voters, electorate and reporting fractions by region. For each of 20 regions, project valid votes as the lower of electorate and 99% of voters divided by the reporting fraction. Subtract counted valid votes, with a zero floor. Estimate the remaining YES share by shrinking current regional counts toward the current domestic share with weight 100,000 votes. The simple model uses the common domestic share. Both project overseas valid votes as 30% of the electorate, floored at the already counted votes. Use the latest published overseas row, shrinking its share toward 50% with the same weight. The 15:35:14 municipal file supplies that row for both later provincial editions. Do not add the domestic layers. At 15:46:48 a regional file also changed. This example consistently uses the provincial release when both exist.

The summary gives the two projected shares of *remaining* votes and the share needed to win, `0.5 − (YES counted − NO counted) / (2 × estimated remaining)`. The last two releases include the observed NO bid, YES midpoint and the later NO ask in mills. Source clocks, turnout, pooling and uncertainty are scenario inputs. No final ballots are used to tune them.

**Market transformation.** The market catalogue maps a pair of assets. Group the selected block's market fills by transaction and log, validate both sides, and reconcile the terminal aggregate once. The four columns of `levels` are the NO price in mills, resting NO buys, equivalent resting YES sells and the net reduction of displayed NO bid size. The two share columns are disjoint. Only normalize prices within 0.0001 of a mill of the grid. The book has two decimal places of size precision. The rebuild selects the largest displayed decrease between consecutive snapshots within 120 seconds of the block. It replays absolute changes up to that image, isolates the last later-clock group, and verifies both assets agree. The clocks conflict throughout this hour. No order or wallet identifiers are in the output.

**Optional original-file verification.** The usual command `python3 -m research.italy` needs no downloads. To reconstruct the small summary using your own permitted copies, use Python 3.12 and PyArrow 21. Put these three files in one input directory.

- `markets_full.parquet` and `data/year=2026/day_2026-03-23.parquet` from the pinned Polyflux release, both stored directly under the input directory by basename.
- `polymarket_orderbook_2026-03-23T15.parquet` from PMXT V1, as specified in the pinned [file index](https://huggingface.co/datasets/phobia76/polymarket-l2-orderbook-archive/blob/15d37b9e29886b5168061326f7442134dcf09c98/pmxt/v1/FILE_INDEX.tsv).

For each `ondata` entry in [the manifest](italy_sources.json), get `data/20260322/<name>` at `<commit>` and put it in `INPUT/<commit>/<name>`. No trading accounts or live endpoints are involved. Use an output path outside the repository.

```sh
python3 -m research.rebuild_italy INPUT > rebuilt-italy.json
cmp rebuilt-italy.json research/data/italy.json
```

## Farrer by-election

[Case study](../../docs/farrer.md) · [47 decision states](farrer.json) · [Standard library replay](../farrer.py) · [Optional archive rebuild](../rebuild_farrer.py)

**Attribution and changes.** The derived Farrer panel and chart are shared under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit the sources, retain the licence link and identify any further changes. No endorsement is implied.

- Australian Electoral Commission (AEC), © Commonwealth of Australia 2017. [Results archive](https://results.aec.gov.au/) · [Copyright and licence](https://www.aec.gov.au/footer/copyright.htm) · [Service plan, pp. 11–12](https://www.aec.gov.au/Elections/supplementary_by_elections/2026-farrer/files/farrer-service-plan.pdf#page=12). Adapted AEC counts into share estimates, forecast errors and release times. No maps, logos or third-party works.
- [PMXT](https://archive.pmxt.dev/) via PendulumFlow’s [V2 mirror, 9 May](https://huggingface.co/datasets/phobia76/pmxt-l2-dump/tree/8d6dc5dd6c5acec12cd89934fdbbb8b82351293b/hours/2026/05/09) and [fixed file index](https://huggingface.co/datasets/phobia76/polymarket-l2-orderbook-archive/blob/15d37b9e29886b5168061326f7442134dcf09c98/pmxt/v2/FILE_INDEX.tsv). The [prefix licence](https://huggingface.co/datasets/phobia76/polymarket-l2-orderbook-archive/blob/15d37b9e29886b5168061326f7442134dcf09c98/LICENSE.txt) credits PMXT under CC BY 4.0. Only `pmxt/v2/` is used. [Two clocks and schema](https://archive.pendulumflow.com/formats/v2). Paired price and size changes were reduced to cutoff observations.
- Polyflux Research (2026), [market catalogue](https://doi.org/10.57967/hf/11293), [fixed version](https://huggingface.co/datasets/ieshuaganocry/polymarket-onchain-trades/tree/fe905c1dc9b62a4ac9a7e22929940beb2114a2b1), CC BY 4.0 for the compilation. Matched ballot positions 2 and 8 to [winner markets](https://polymarket.com/event/farrer-by-election-winner) 1389568 and 1389572 respectively. Use the lower market ID of the first unrestricted pair. The offline rebuild pins this mapping and the two asset fingerprints. The historical catalogue cannot certify that the question never changed.

**Counting protocol.** Start with the last pre-close edition. Treat `Created` as local AEST (UTC+10). Stop at the first non-ordinary votes. At the previous eligible edition, forecast each point with a first preference count but no two-candidate count. Score each point at its first positive two-candidate count. In the separate group task, lock the first available forecast of *all* pending places, weighted by their first counts. Evaluate it once on the next newly reporting group, including unexpected places. Never substitute the actual list in the forecast. Media editions can lag internal updates. Their order establishes what this particular series contained, without proving a speed advantage.

The remaining volume estimate uses known first counts at pending places plus a scaled historical volume for unseen places and votes outside the listed places. Scale by the current to historical first-count ratio at reporting places, adding 10,000 votes to both sides and bounding the ratio to 0.50–1.25. These are modeling choices. No final counts enter forecasts.

**Panel layout.** Errors and shares are fractions.

- `named` and `batches` store one row per scored release. Columns are number of scoring units, realized votes, simple MAE, local MAE and, for named places, split MAE. The group is one unit in `batches`. Each stored error already weights places by realized votes within that release.
- `decisions` contains edition number, decision seconds since 08:00 UTC (generation plus 60 seconds), running share, estimated remaining share, required remaining share, estimated counted fraction, decision quote and quote one second later. `final_share` is only a scoring label.
- A quote contains YES and NO asks in mills, source age in milliseconds and two optional size observations, YES then NO. Size means [complete five-share lots capped at 47, source age in milliseconds]. Null denotes missing evidence. A recorded zero is less than one lot. The same latest source millisecond must give compatible quotes on both assets. Treat size changes as absolute. At a given price the latest uncontradicted quantity and timestamp must agree with the complementary side. Both times precede the cut and the oldest source time allowed is 60 seconds earlier. Source and recorder time do not measure a trader’s own latency.

**Optional rebuild with your own permitted copies.** The standard example needs no downloads. For the reconstruction use Python 3.12 and PyArrow 21. Put the following files, without subfolders, in one dedicated `INPUT` directory.

1. From the AEC tally room’s Media feed archive, host `mediafeedarchive.aec.gov.au`, folder `/31633/Detailed/Verbose/`, take `aec-mediafeed-Detailed-Verbose-31633-YYYYMMDDhhmmss.zip` from `20260509175948` through `20260509235951` inclusive (241 editions), and `20260603090110` for the final share. The code checks the SHA-256 of the concatenated raw SHA-256 digests in edition order, and the terminal file separately.
2. From the V2 mirror, take `polymarket_orderbook_2026-05-09T09.parquet` and `polymarket_orderbook_2026-05-09T10.parquet`. These hours cover every decision, the 60-second lookback and the arrival checks. The code verifies both complete digests and reads the row groups containing the pair. It only reconstructs the quote test.

```sh
python3 -m research.rebuild_farrer INPUT > rebuilt-farrer.json
cmp rebuilt-farrer.json research/data/farrer.json
```

## Seoul turnout

[Case study](../../docs/seoul.md) · [Regional panel](seoul.csv) · [Replay](../seoul.py) · [Tally rebuild](../rebuild_seoul.py) · [Book audit](../rebuild_seoul_book.py)

The panel, derived quote observations and figure are shared under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit the sources below, keep the licence link and indicate further changes. The articles are linked for factual verification. The licence does not cover their text or the exchange's contract wording. No endorsement is implied.

### Which figures were available?

All times in this section are Korea Standard Time, UTC+9. This is a retrospective sensitivity check. The market and result were known when the examples and bounds were chosen. The sources cannot establish when a specific trader received the news or the quotes.

| Election | Advance day one at 17:00 | Final used with this reading |
|---|---|---|
| 2014 | [3.82%](https://www.headlinejeju.co.kr/news/articleView.html?idxno=211435) | [58.6%](https://mediahub.seoul.go.kr/archives/2004067) |
| 2018 | [6.99%](https://www.yna.co.kr/view/AKR20180608142300001) | [59.9%](https://mediahub.seoul.go.kr/archives/2004067) |
| 2022 | [9.02%](https://www.segye.com/newsView/20220527516819) | [53.2%](https://www.seoul.co.kr/news/politics/local1/2022/06/01/20220601500143) |
| 2026 | [9.93%](https://www.yna.co.kr/view/AKR20260529143500001) | Scoring only, from the final tally |

The 2014 early value has a single source here. Using a conflicting [58.3% final](https://www.ohmynews.com/NWS_Web/View/at_pg.aspx?CNTN_CD=A0001999859) drops the three-point estimate to 36.79%, below the hurdle. The city summary and election counts support 58.6%. Substituting the three more precise historical final rates reconstructed from the files below gives 37.43%. The [sensitivity test](../../tests/test_seoul.py) keeps the earlier readings fixed.

* **29 May 2026.** [GDELT's 09:45 UTC translation file](https://data.gdeltproject.org/gdeltv2/20260529094500.translation.gkg.csv.zip), one-based line 2818, identifies the first day, 17:00 and Seoul 9.93. The unit on the city figure is implied by context. See also [Newsis](https://nwww.newsis.com/view/NISX20260529_0003649662). Use 10:00 UTC, the later edge of the 15-minute interval, plus 60 seconds. This proxy can be stale even at the start of the replay.
* **3 June 2026.** Chinese Wikipedia contributors, [revision 92931296](https://zh.wikipedia.org/wiki/Special:PermanentLink/92931296), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Check page 9431978 in the [Wikimedia history archive](https://dumps.wikimedia.org/other/mediawiki_content_history/zhwiki/2026-12-01/xml/7z/zhwiki-2026-12-01-p9317557p9441987.xml.7z). Revision 92931230 lacks the value. The 12:03:37 revision pairs Seoul 23.84% with national 23.51% in the advance table. Revision 92931310 retains both. Use only the two-day Seoul figure after 60 or 300 seconds. This dated secondary record cannot establish a May release time. The two cutoffs are alternatives for the same signal.

### Finding both price switches

For each set of May projections, two lie inside the band and one lies below. Let the four positive distances from the two interior projections to the two boundaries be d, the distance from the lower projection to 60 be b, and φ be the standard normal density. Up to a common positive factor the derivative of the band probability at width s is

`b φ(b/s) − (b+5) φ((b+5)/s) − Σ d φ(d/s)`.

Here every d is at most b and their sum exceeds b. Hence the derivative is negative. Bisection finds one crossing per price threshold. This argument is specific to these projections. Using full precision, the extra YES purchase occurs on the interval from the old YES crossing (inclusive) to the new one (exclusive). The change from NO to waiting excludes the old NO crossing and includes the new one.

### Geography and scoring

National Election Commission of Korea, via the public data portal. [2014](https://www.data.go.kr/data/15048207/fileData.do) · [2018](https://www.data.go.kr/data/15048208/fileData.do) · [2022](https://www.data.go.kr/data/15101509/fileData.do) · [2026](https://www.data.go.kr/data/15162288/fileData.do). The four file pages list unrestricted use. Versions and source checks were reviewed on 19 December 2026 UTC. Only regional ratios are included.

For each mayoral or provincial governor contest sum eligible voters over disjoint categories, excluding subtotal rows. `advance_pct` uses the in-area and out-of-area advance allocations. `final_pct` uses votes cast including invalid ballots. Both are percentages of the electorate. Real-time announcements can use different revisions or definitions. The two-day historical forecasts use file ratios rounded to eight decimal places. The 2026 Seoul decision uses the dated 23.84%, never the later file precision. Regional scores substitute final-file advance allocations for missing contemporary releases. They test transfer across elections and do not establish local trading opportunities.

Use `original` boundaries for 2018 and 2022. In the 2026 comparison pool the older Jeonnam and Gwangju counts before division to match the joint constituency in the 2026 file. Reassign Gunwi from North Gyeongsang to Daegu following the [2023 change](https://law.go.kr/lsInfoP.do?lsiSeq=247229&viewCls=lsRvsDocInfoR). These three replacements per historical year are `aligned`. All other regions retain their original ratios. The panel contains 67 original and nine realigned rows. Never sum across both sets.

For May, `regional_floor` uses only 2022 forecasts of non-Seoul turnout. In each region square the positive part of each of the two most favorable forecast errors, sum and divide by four. One factor of two averages the donors and the other leaves the 2018 loss at zero. Take the square root of the mean over regions. With only the 6% minimum in 2022 and the earlier two-day caps, the floor is 3.839 points. Dropping Gwangju weakens it to 3.015, which no longer rules out the narrow switch. Adding the 2018 first-day ceiling restores the bound in the article.

For June, use **one error per region** from the mean forecast at the two-day stage. Average squares over non-Seoul regions within each old date, then take the square root of the equally weighted 2018 and 2022 mean squares. Applying this width to one center avoids injecting the between-scenario variation a second time. Each annual comparison shares a common voting environment. The effective number of election dates is very small.

### What reweighting can fix

Count scenarios in five bands split at 50%, 55%, 60% and 65%, assigning ties to the upper band. The multiclass Brier score is the sum of squared errors over all bands. A distribution missing the truth and using `k` bands scores at least `1 + 1/k`. The missed band costs one, and equal mass on the remaining support minimizes its squared norm. Allow a perfect forecast everywhere else.

In 2022 twelve misses had one occupied band and four had two. In 2026 seven misses had two. Even these favorable annual floors, 1.875 and 0.700, average **1.2875**. A frozen distribution counting each region's earlier final rates directly scored **1.2133**. A one-donor 2018 check, reported separately, favored the update.

Giving every band positive mass changes the problem. Mix weight `w` on the forecast with `1−w` on an equal five-way distribution. The Brier score changes from 0.8 by `2w(0.2 − mean probability on truth) + w² mean squared distance from uniform`. Equal date weights give `w/9 + 71w²/144`, positive for every `0 < w ≤ 1`. On 2026 alone weights below 4/7 and above zero help. These are retrospective diagnostics. Equal mass on unequal bands is just a baseline.

### Market and quote evidence

- Polyflux Research (2026), [catalogue](https://doi.org/10.57967/hf/11293), [fixed version](https://huggingface.co/datasets/ieshuaganocry/polymarket-onchain-trades/tree/fe905c1dc9b62a4ac9a7e22929940beb2114a2b1), CC BY 4.0 for the compilation. Matched the five [Seoul markets](https://polymarket.com/event/2026-seoul-mayoral-election-turnout), IDs 2358040–2358044, to ordered bands. Only the fourth pair, 2358043, enters the price example. Assume ordinary resolution and a dollar payout. Catalogue outcomes agree with the tally. A later catalogue cannot prove unchanged terms or continuous order acceptance.
- [PMXT](https://archive.pmxt.dev/) via PendulumFlow's V2 mirror for [29 May](https://huggingface.co/datasets/phobia76/pmxt-l2-dump/tree/8d6dc5dd6c5acec12cd89934fdbbb8b82351293b/hours/2026/05/29) and [3 June](https://huggingface.co/datasets/phobia76/pmxt-l2-dump/tree/8d6dc5dd6c5acec12cd89934fdbbb8b82351293b/hours/2026/06/03). Only the `pmxt/v2/` prefix under the [CC BY 4.0 licence](https://huggingface.co/datasets/phobia76/polymarket-l2-orderbook-archive/blob/15d37b9e29886b5168061326f7442134dcf09c98/LICENSE.txt). [V2 schema](https://archive.pendulumflow.com/formats/v2) · [fixed file index](https://huggingface.co/datasets/phobia76/polymarket-l2-orderbook-archive/blob/15d37b9e29886b5168061326f7442134dcf09c98/pmxt/v2/FILE_INDEX.tsv). Reduced book messages to seven spot checks and four intervals of qualifying YES offers. No raw messages are distributed.

Require source and recorded receipt times strictly before each cutoff. Measure age from source time. In May replay both assets from the 18:56:02.020 image across the UTC hour boundary, check changes against displayed prices and verify mirrored depth. For June only the last 60 seconds of price changes enter the top-of-book comparison. Require consistent complementary prices and matching size evidence on the mirrored side. Missing size remains unknown. None of these checks proves continuity or priority.

Check at decision and one second later. The limit is the decision offer. For the initial strict comparison require a full image with subsequent updates, fresh prices and evidence of five shares on both sides, all price and relevant size ages at most 30 seconds. The relaxed comparison allows top quotes and checks capacity only on the chosen side. At 12:08:37 NO was 63¢, then 61¢ at arrival. Conditional net on five shares would be −$3.09758 or +$1.90242. Do not add it to the earlier June example. The fee formula is a stress assumption. [Fee documentation](https://docs.polymarket.com/trading/fees) and the [changelog](https://docs.polymarket.com/changelog) cannot establish the fee for these historical orders. The 2¢ buffer is excluded from costs.

The four-minute extension holds both May estimates fixed. Every integer second from 19:01:00 through 19:04:59 is a possible decision. Also check 19:05:00 for the last arrival. Ranges in `MAY_RUNS` exclude the right endpoint. The NO side fails the relaxed quantity check throughout. A failed attempt ends the path. At a 32¢ ask, the lowest eligible price, YES must exceed 34.8704%. Applying the same crossing calculation gives 3.083737 and 3.382072 points. Only the interval between these cutoffs, including the first and excluding the second, has an updated purchase without a corresponding purchase on the old reading. All eligible first attempts in this comparison still have capacity evidence one second later. Both forecasts get the same observation schedule. Neither pays for information or for waiting.

### The cost of waiting

Consider the two observed prices as a hypothetical choice. Use the same probability p for both policies. The two costs per share are 0.348976 now and 0.328704 later. A certain immediate purchase earns p − 0.348976 in expectation. Under independence, waiting earns g × (p − 0.328704) where g is the expected fraction of the five shares bought later. With p = 0.374232085, the break-even fraction is **0.554736**. At the historical 5.38-point width both trades have negative expected profit.

Dependence matters. Let X be the fraction bought later and Y the zero-or-one payoff. Then max(0, p + g − 1) ≤ E[XY] ≤ min(p, g), since 0 ≤ X,Y ≤ 1. Subtract g × 0.328704 from these bounds. Waiting beats a certain immediate purchase for every joint distribution only above g = 0.969802, rounded. At g = 0.60, a drop of just 0.344 percentage points in the chance of winning conditional on a full fill would reverse the comparison in the all-or-none example. Those are stress scenarios with the benefit of hindsight about the possible prices.

### Optional offline rebuild

The example itself uses the Python standard library. To regenerate the CSV, put each unmodified government file in `INPUT` named solely by its numeric page ID, for example `15048207`. Keep the original bytes even when removing the extension.

```sh
python3 -m research.rebuild_seoul INPUT > rebuilt-seoul.csv
cmp rebuilt-seoul.csv research/data/seoul.csv
```

To verify quotes separately, use PyArrow 21 and the three V2 Parquet files named `polymarket_orderbook_2026-<hour>.parquet` with `05-29T09`, `05-29T10` and `06-03T03` in UTC. Their SHA-256 values are pinned to the index. The verifier checks whole local files and reads zero-based row groups 49, 50 and 51 respectively. The underlying audit accessed selected column ranges and footers. It did not download the full three files.

```sh
python3 -m research.rebuild_seoul_book INPUT
```

## Election offers

[Study](../../docs/waiting.md) · [Scheduled hours](waiting_hours.csv) · [Aggregate cells](waiting.csv) · [Reconstruction](../rebuild_waiting.py) · [Book rules](../waiting_book.py)

PMXT collected the [Polymarket V2 order book](https://archive.pmxt.dev/Polymarket/v2). Use the [fixed phobia76 mirror](https://huggingface.co/datasets/phobia76/pmxt-l2-dump/tree/8d6dc5dd6c5acec12cd89934fdbbb8b82351293b) and Polyflux Research (2026), [Polymarket on-chain trades, 2022–2026](https://doi.org/10.57967/hf/11293), [catalogue revision](https://huggingface.co/datasets/ieshuaganocry/polymarket-onchain-trades/tree/fe905c1dc9b62a4ac9a7e22929940beb2114a2b1). Only the catalogue is needed from the latter. Both sources identify [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) for the relevant data or compilation. Retain the credits, licence and change notices. This study matches directions, aligns times, expires price and size, constructs alternative attempts, aggregates cost components and plots their differences. No original messages or market text are included.

### Verify or rebuild

The report needs only Python and `waiting.csv`. For the optional rebuild, use Python 3.12 and PyArrow 21. Put the pinned [markets_full.parquet](https://huggingface.co/datasets/ieshuaganocry/polymarket-onchain-trades/resolve/fe905c1dc9b62a4ac9a7e22929940beb2114a2b1/markets_full.parquet) and hourly files in one folder. The mirror uses `hours/YYYY/MM/DD/polymarket_orderbook_YYYY-MM-DDTHH.parquet` in UTC. Retain just the filenames locally. Full inputs total 8.60 GB. The reader checks whole-file SHA-256 values and does no downloading. To save space, try [just the Korea hour](https://huggingface.co/datasets/phobia76/pmxt-l2-dump/resolve/8d6dc5dd6c5acec12cd89934fdbbb8b82351293b/hours/2026/06/03/polymarket_orderbook_2026-06-03T09.parquet) with the catalogue.

```sh
python3 -m research.rebuild_waiting INPUT --clock KR > korea.csv
awk -F, 'NR == 1 || $3 == "KR"' research/data/waiting.csv | cmp - korea.csv
python3 -m research.rebuild_waiting INPUT > all-hours.csv
cmp all-hours.csv research/data/waiting.csv
```

The first panel fills gaps in an earlier primary-election sample. Require binary Yes/No contracts in the listed events, creation before midnight UTC on the local date and a matching catalogue end date. For the challenge and Swiss reference, take up to 32 binary contracts per listed event by ascending numeric ID, created before the chosen hour. Keep placeholders and topics without usable quotes. All 986 IDs are distinct. The event lists were fixed before these comparisons, with prior knowledge from other election studies. The 8 August catalogue may omit delisted contracts or changes to wording. No volume, winner or subsequent quote is required. The samples overlap in calendar time. Treat the second as a change of elections, with no claim of chronological or random sampling.

### Why these hours?

Scheduled anchors can differ from actual extensions, first news, voting results or settlement. Sources checked 19 December 2026.

| Clock | 2026 local date and time | Evidence and scope |
|---|---|---|
| LA | May 16, 20:00 CDT | [Louisiana](https://www.sos.la.gov/elections-voting/voting-on-election-day-faqs) Senate primaries. Exclude [suspended House primaries](https://gov.louisiana.gov/news/5093). |
| OK | June 16, 19:00 CDT | [Oklahoma State Election Board](https://oklahoma.gov/elections/newsroom/2026/june/state-election-board-offers-tips-and-reminders-ahead-of-june-16-.html) |
| GU / VI | August 1, 20:00 ChST / 19:00 AST | [Guam](https://gec.guam.gov/2024-election-dates/) and [US Virgin Islands](https://vivote.gov/wp-content/uploads/2026/07/PW071326_ELECTION_SYSTEMS_OF_THE_VI_PRIMARY_ELECTION_2026_1631297_VIDN_P_G052_V1c.pdf) count as one local date. |
| TN | August 6, 19:00 CDT | [Tennessee, Central time](https://www.nashville.gov/sites/default/files/2026-06/Sample_Ballot_August_6_2026_State_Fed_Prim_Cty_Gen_Oak_Hill.pdf?ct=1781625299) |
| HI | August 8, 19:00 HST | [Hawaiʻi ballot deadline](https://elections.hawaii.gov/voter-service-centers-and-%20places-of-deposit/) |
| NJ | April 16, 20:00 EDT | [New Jersey CD 11](https://www.nj.gov/state/elections/assets/pdf/chrons/2026-chron-special-general-election.pdf), [hours](https://www.nj.gov/state/elections/vote-faq.shtml) |
| VA | April 21, 19:00 EDT | [Virginia amendment](https://www.elections.virginia.gov/election-law/proposed-amendment-for-april-2026-special-election/), [hours](https://law.lis.virginia.gov/vacode/title24.2/chapter6/section24.2-603/). Separate legal resolution risk. |
| ES | May 17, 20:00 CEST | [Andalusia](https://www.juntadeandalucia.es/boja/2026/505/1), [Article 84](https://www.boe.es/buscar/act.php?id=BOE-A-1985-11672) |
| ET | June 1, 18:00 EAT | Ethiopia, [election commission records](https://nebe.org.et/am/news-archive) and [ordinary hours, Article 49](https://nebe.org.et/sites/default/files/Ethiopian-Electoral-Proclamtion-No-1162.pdf) |
| CA1 | June 2, 20:00 PDT | [California CD 1](https://www.sos.ca.gov/elections/prior-elections/special-elections/2026-cd1), [hours](https://www.sos.ca.gov/elections/frequently-asked-questions). The winner contract may outlast this vote. |
| KR | June 3, 18:00 KST | [Korean NEC](https://www.nec.go.kr/site/nec/ex/bbs/View.do?cbIdx=1084&bcIdx=294445), [schedule](https://www.nec.go.kr/common/board/Download.do?bcIdx=294445&cbIdx=1084&streFileNm=b7498932-8ad9-487c-ac6d-37b420175dc0.pdf). Fifteen local chief executive races outside Seoul. |
| CH | June 14, 12:00 CEST | [Swiss proposals](https://www.admin.ch/fr/votation-populaire-du-14-juin-2026). [Geneva close](https://www.ge.ch/votations/20260614/doc/Brochure-FALC.pdf) and [publication restriction, Article 5](https://www.fedlex.admin.ch/filestore/fedlex.data.admin.ch/eli/cc/1978/712_712_712/20220701/fr/pdf-a/fedlex-data-admin-ch-eli-cc-1978-712_712_712-20220701-fr-pdf-a.pdf). Reference only. |
| SK | July 4, 22:00 CEST | [Slovak referendum](https://static.slov-lex.sk/static/SK/ZZ/2026/60/20260421.html), [Section 20](https://static.slov-lex.sk/static/SK/ZZ/2014/180/20260601.html) |
| PE | July 13, 19:00 ADT | [Prince Edward Island, District 16](https://www.electionspei.ca/sites/test.electionspei.ca/files/District16ByElection_0.pdf), [hours](https://www.electionspei.ca/provincial-election-by-elections/voter-information) |
| UKN | July 16, 22:00 BST | [Norfolk commissioner](https://www.norfolk-pcc.gov.uk/key-information/pcc-elections/), [local calendar](https://www.breckland.gov.uk/article/25545/Elections-2026), [poll hours](https://www.gov.uk/how-to-vote/voting-in-person) |
| MB | July 21, 20:00 CDT | [Manitoba, The Pas–Kameesak](https://www.electionsmanitoba.ca/downloads/NewsReleases/NR06_Election_Day_ThePasKameesak_EN.pdf) |
| GA | July 28, 19:00 EDT | [Georgia CD 13](https://sos.ga.gov/news/call-special-election-congressional-district-13), [hours](https://georgia.gov/vote-in-person-election-day). Another potential runoff. |

### Reconstructing the decision

Begin each hour empty. Filter both clocks before each query and work back by source millisecond. Require complementary Yes and No changes with matching transformed top prices. Discard ambiguous groups. Never carry size through a reset or a change away from that price. A quantity must have a consistent, positive update on both tokens at the same millisecond. Repeated updates do not add size. The earlier offer for the jump test needs only a price. The replay makes no claim about the queue, partial execution, deeper levels, impact or order acceptance.

Each nonempty cell has a sample, local date, clock, check, group and policy. Missing cells have no eligible starts. Use `waiting_hours.csv` to keep empty clocks. `attempts` counts delayed submissions. Subtract `both`, `now_only` and `later_only` from starts to recover neither. `cheaper` counts strictly cheaper delayed arrivals among common purchases. `common_price` sums five times the immediate minus delayed price in dollars. `common_curve` uses the same difference in p(1−p). `missed` and `extra` measure improvements from the initial offer for immediate-only and delayed-only arrivals. Write C, M, E for each price component plus the fee coefficient times its curve. With net edge e in **dollars per share**, the total waiting advantage in five-share equivalents is

`C − M + E + 5e × (later_only − now_only)`.

The valuation is fixed within a replay. Changing the fee with fixed e resets that valuation across runs. The CLI shows an algebraic tie when waiting sacrifices volume. It can lie outside the feasible range. The separate intentions need not be jointly fundable or consistent with a single valuation of both sides.

| Check | Change to the one-second, five-share base |
|---|---|
| `new` / `recent` | Require a size timestamp strictly after the attempt / cut both ages to five seconds. |
| `both` / `first` | Require positive opposite size too / take the first eligible start per contract and direction before grouping. |
| `instant` / `slow` | Check arrival at zero / five seconds. |
| `limit` | Keep one-second eligibility but charge the submitted limit to both policies. |
| `dollar` | Require at least $1 at the limit for initial and delayed submissions. |
| `depth20` / `depth100` | Require 20 / 100 displayed shares at each check, still report per five shares. |

The reconstruction uses $0.0001 price units and millionths of a share. The fee and size checks are scenarios. See the current [fee formula](https://docs.polymarket.com/trading/fees), [book minimum in shares](https://docs.polymarket.com/trading/place-orders) and [catalogue minimum in USDC](https://docs.polymarket.com/market-data/market-details). The catalogue shows `order_min_size = 5` for all 986 contracts. That snapshot cannot establish the constraints on a particular historical order. A $5 notional floor would exclude every five-share start in this band.

### Offers without a verified quantity

[This companion check](../../docs/waiting.md#what-if-the-price-is-visible-but-size-is-unknown) starts at the same scheduled times. Each row in [waiting_size.csv](waiting_size.csv) retains one hour, including hours with no qualifying offers. In the 5–90¢ band, `ready`, `short` and `unknown` are disjoint. The first two require positive size evidence at or above five shares and below five shares respectively. No quantity proof puts an offer in `unknown`. Zero-size updates clear evidence.

From `unknown`, try once at the first verified five-share offer within the initial ceiling at seconds 1 through 55. `tries` counts attempts, `shown` checks the submitted limit and quantity a second later, `new` also requires a later size timestamp, and `slow` repeats the arrival check at five seconds using the same trigger. The `discount_` and `wider_` pairs rerun the search with a ceiling 2¢ lower or 1¢ higher. A trigger can change when the ceiling changes. Neither a trigger nor an arrival establishes execution. Use the same files, versions and attribution as above.

```sh
python3 -m research.waiting_size
python3 -m research.waiting_size --by-hour
python3 -m research.rebuild_waiting INPUT --clock KR --size > korea-size.csv
awk -F, 'NR == 1 || $3 == "KR"' research/data/waiting_size.csv | cmp - korea-size.csv
python3 -m research.rebuild_waiting INPUT --size > all-sizes.csv
cmp all-sizes.csv research/data/waiting_size.csv
```

### First price breaks

[Study](../../docs/price-breaks.md) · [Derived panel](price_breaks.csv) · [Rebuild](../rebuild_price_breaks.py)

The panel uses the same [PMXT V2 and Polyflux Research sources, fixed revisions and attribution](#election-offers) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes include comparing two snapshot rules, selecting first signals, calculating quote differences, simulating alternative entry and exit checks and attaching binary price proxies. Retain the attribution and licence and identify further changes. No endorsement is implied.

Use the same input folder and dependencies as [above](#verify-or-rebuild). The reference hour is unnecessary. For a small check, use the catalogue and [Oklahoma hour](https://huggingface.co/datasets/phobia76/pmxt-l2-dump/resolve/8d6dc5dd6c5acec12cd89934fdbbb8b82351293b/hours/2026/06/17/polymarket_orderbook_2026-06-17T00.parquet).

```sh
python3 -m research.rebuild_price_breaks INPUT --clock OK > ok-breaks.csv
awk -F, 'NR == 1 || $2 == "OK"' research/data/price_breaks.csv | cmp - ok-breaks.csv
python3 -m research.rebuild_price_breaks INPUT > breaks.csv
cmp breaks.csv research/data/price_breaks.csv
```

The three panels use the same hours. In `reset`, every full book or tick change invalidates prior evidence. In `fixed`, replay those original decisions using [checked snapshots](../waiting_snapshots.py). In `rescan`, repeat signal selection with the same checks. Both tokens' nonempty bids and asks must match after complementing and swapping sides, at every price. Reject a duplicate level inside a ladder, a crossed book, conflicting snapshots, a tick change or disagreement with any visible change in the same millisecond. A changed level needs both tokens. A deletion must refer to an absent level. Accepted snapshots replace all earlier size evidence. When there is no snapshot, the original top-price rules still apply.

Keep only the first qualifying second per event, breaking ties by larger excess over cost, lower numerical market ID, then Yes. Each selected event appears once per panel and delivery assumption. `second` is relative to the UTC hour. `side` is 0 for Yes, 1 for No. `lag` is the delivery delay in seconds. Bid and ask changes from signal to 60 seconds later use $0.0001 units. A blank means no valid mark. `attempted` describes the wait decision. Now always tries.

`now` and `wait` are five-share debits including the scenario fee. Zero means arrival failed the test. The `_update` flags indicate qualifying arrivals whose size evidence has a source timestamp strictly after submission. `sale` is the five-share net receipt from a single exit check for whichever paths entered, zero if unavailable. `endpoint` uses the selected side of a closed [1,0] or [0,1] price pair and stays blank otherwise. It cannot establish a withdrawal or actual settlement. Unknowns span zero through one dollar a share. Bounds here vary each distinct question independently across events and share one outcome between the two policies.

The report sums dollars across intentions. Its date column first averages within each date, then across all 16 dates including those without a trigger. No pooled bankroll is assumed. The five-share example ignores additional order minimums, partial fills, routing and market impact. See [order-size caveats](#reconstructing-the-decision).

## US primary arrival clocks

[Study](../../docs/arrival-clocks.md) · [Schedule](arrival_hours.csv) · [Decisions](arrival_cases.csv) · [Fixed times](arrival_grid.csv) · [Rebuild](../rebuild_arrivals.py)

The [Election offers](#election-offers) PMXT V2, phobia76 and Polyflux credits, CC BY 4.0 terms and revisions apply here. The changes include a US calendar, time filters, pairing two token ladders, selection of first drops, alternative order checks and closed binary endpoint matching. The CSVs contain derived observations and counts. No source order book is redistributed.

The calendar fixes ten primary dates and the following 01 and 02 UTC hours. For each date take catalogue event slugs ending in `-primary-winner` with an optional numeric suffix. Match the end date, a creation timestamp before 00 UTC on the election date and binary Yes/No token IDs. Use the listed event IDs and candidate counts for the replay. No volume or final payment filter selects events. The retrospective catalogue cannot establish which questions were visible to users then.

`arrival_cases.csv` has one first decision per event, hour and reader, repeated for the two delivery lags in seconds. `side` is 0 for Yes and 1 for No. `second` counts from the UTC hour. `ask` is the initial offer. `now` and `wait` record eligible arrival asks, all in $0.0001 units. Zero in an arrival column counts as no purchase. The delayed buyer may also have chosen to skip. `paid` is the selected side of the catalogue's closed, resolved [0,1] or [1,0] pair. Question identifiers, event membership and direction matter. This is a payment proxy, without actual proceeds or payment timing.

- `observed` checks both timestamps and matching ladders as in [First price breaks](#first-price-breaks).
- `recheck` freezes the observed orders. Only a reviewer assessing delivery may use source timestamps regardless of receipt within the scheduled hour. An observation is still too late if its source timestamp equals or exceeds delivery.
- `reset` discards prior evidence at each snapshot. `early` deliberately assigns receipt at source time, including when selecting the opportunity.
- `arrival_grid.csv` compares observed and early, using one-second delivery. `snapshots` counts token records, `late` counts receipt gaps above 30 seconds. `both` means the same start is available under both clocks. `changed` counts a difference in the pair of Now and Wait eligibility flags among those starts. The last four columns count which independent changes in receipt time reproduce the early result. `jointly` catches cases neither single change reproduces.

### Rebuild the US sample

Use the [file layout above](#verify-or-rebuild) with the 20 scheduled PMXT hours (9,145,583,062 bytes) and Polyflux catalogue (525,438,325 bytes). The program checks the source hashes, works one hour at a time and writes two files to a new directory. No network access is used.

```sh
python3 -m research.rebuild_arrivals INPUT rebuilt
cmp rebuilt/arrival_cases.csv research/data/arrival_cases.csv
cmp rebuilt/arrival_grid.csv research/data/arrival_grid.csv
```

Run `python3 -m research.arrivals` without those large files to reproduce the summaries. The same [order minimum and execution caveats](#reconstructing-the-decision) apply.

## Choosing when to buy

[Study](../../docs/timing.md) · [History hours](arrival_hours.csv) · [Test hours](timing_hours.csv) · [Day and feature cells](timing_cells.csv) · [Rebuild](../rebuild_timing.py)

PMXT collected the [Polymarket V2 archive](https://archive.pmxt.dev/Polymarket/v2). The [phobia76 backup](https://huggingface.co/datasets/phobia76/pmxt-l2-dump/tree/8d6dc5dd6c5acec12cd89934fdbbb8b82351293b) and Polyflux Research (2026), [Polymarket on-chain trades, 2022–2026](https://doi.org/10.57967/hf/11293) ([catalogue only](https://huggingface.co/datasets/ieshuaganocry/polymarket-onchain-trades/tree/fe905c1dc9b62a4ac9a7e22929940beb2114a2b1)) identify [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) for these data or the compilation. Changes include filtering the calendar, matching tokens, imposing quantity and delay checks, grouping public observations by decision features and summing hypothetical price improvements. Preserve these credits and change notices. No raw messages or question text are included.

History uses the 20 [arrival hours](#us-primary-arrival-clocks), including a date with no usable starts. The separate test schedule adds 12 hours across six locations and five local dates. Each location uses the second and third hours relative to a scheduled reference hour. The timing is scheduled. Final poll closure and news receipt can differ.

| Local date | Reference UTC | Scope |
|---|---|---|
| May 16 | May 17, 01 | [Louisiana](https://www.sos.la.gov/elections-voting/voting-on-election-day-faqs), Senate only after the [House primary suspension](https://gov.louisiana.gov/news/5093) |
| June 16 | June 17, 00 | [Oklahoma](https://oklahoma.gov/elections/newsroom/2026/june/state-election-board-offers-tips-and-reminders-ahead-of-june-16-.html) |
| August 1 | August 1, 10 | [Guam](https://gec.guam.gov/2024-election-dates/) |
| August 1 | August 1, 23 | [US Virgin Islands](https://vivote.gov/wp-content/uploads/2026/07/PW071326_ELECTION_SYSTEMS_OF_THE_VI_PRIMARY_ELECTION_2026_1631297_VIDN_P_G052_V1c.pdf) |
| August 6 | August 7, 00 | [Tennessee](https://www.nashville.gov/sites/default/files/2026-06/Sample_Ballot_August_6_2026_State_Fed_Prim_Cty_Gen_Oak_Hill.pdf?ct=1781625299), page 8, Central time anchor |
| August 8 | August 9, 05 | [Hawaii](https://elections.hawaii.gov/voter-service-centers-and-%20places-of-deposit/) |

Use the listed primary-winner events and the same date and creation filters as the history sample. The new panel covers 23 events and 416 binary questions, each checked in two hours. Repeated times are dependent. The archive and retrospective catalogue can miss messages and contracts. The code tests book eligibility without minimum dollar checks, price impact or a queue model.

In `timing_cells.csv`, `band` codes the three price bands as 0, 1 and 2. `older` and `slow` are binary. The four disjoint counts are `both`, `now_only`, `wait_only` and `neither`. The cheaper and dearer counts compare Wait with Now within `both`. Savings sum each action's improvements over the initial all-in ask, in units of $0.0000000001 for one share per start. Failed checks add zero. The schedules preserve dates without starts.

For the optional offline rebuild use [the same layout](#verify-or-rebuild), Python 3.12 and PyArrow 21. The test hours add 5,473,433,479 bytes to the 20 history hours and catalogue. The standard-library report needs only the bundled CSVs.

```sh
python3 -m research.rebuild_timing INPUT timing_cells.csv
cmp timing_cells.csv research/data/timing_cells.csv
```

### Why waiting failed

[Misses](timing_misses.csv) uses only the twelve test hours and the same catalogue, credits and licence as [the timing comparison](#choosing-when-to-buy). Each row counts starts and the subset where only Now passed. The five remaining columns partition that subset. A high ask exceeds the original limit before sending or the refreshed one at arrival. Expiry means the first failed check lacked usable evidence and the entire delayed path passes if the earliest acceptable observation stays fixed at start minus 30 seconds. This permits evidence up to 35 seconds old at send and 36 at arrival. Other failures remain unresolved. No check may use a message received at or after that check.

`shift_seconds=150` moves all eleven decisions in each hour by half a grid interval. These dates overlap the first grid. The diagnostic was designed after examining the original comparison and does not change the rule or scores.

```sh
python3 -m research.rebuild_misses INPUT timing_misses.csv
cmp timing_misses.csv research/data/timing_misses.csv
```

## Shifting the clock

[Timing offsets](timing_offsets.csv) uses the same twelve test hours, catalogue, credits and licence as [the five-date comparison](#choosing-when-to-buy). For each date and offset 0–299, check both sides every 300 seconds from second 300 plus the offset through second 3000 plus the offset. Keep rows with no eligible starts.

- `now_only` and `wait_only` count the starts where only one display check passed. `saving` is Wait's improvement over the initial all-in ask minus Now's improvement, summed in units of $0.0000000001 per share. Failed checks contribute zero to each path's improvement. Add the assumed edge times the excess count of Wait-only over Now-only starts to compare the two choices.
- `recent` counts starts with size evidence at most ten seconds old. The `recent_` fields repeat the comparison on those starts. The `fresh_` fields use the same starts and require a size timestamp strictly after the respective send time at delivery. Both rules choose Now elsewhere, so divide by **all** starts.
- `cheaper` counts lower asks for Wait when both passed. Only here do we test an exit. `exits` requires five shares on the bid at second 29 and again at second 30 at or above that bid. Both times are relative to the initial intent. `positive` requires proceeds at the second bid to exceed Wait's purchase cost after charging `0.04 p(1−p)` on each leg. This check assumes no impact or inventory transfer delay. It cannot tell us whether either order would have filled.

```sh
python3 -m research.offsets --rebuild INPUT timing_offsets.csv
cmp timing_offsets.csv research/data/timing_offsets.csv
```

## Changing the size window

[Timing cutoff](timing_cutoff.csv) uses the same twelve hours, credit and licence as [the offset study](#shifting-the-clock). Within one token and archive hour, compare consecutive whole seconds in the offset study's schedule. Match the two initial books before checking delivery. At the first start the ask size observation is at most `age` seconds old. At the second it is older than `age`. A bid has size support when the opposite ask shows at least five shares.

`lifetime` limits evidence age in seconds at every check. `lag` is the delay in seconds from either submission to its delivery check. `higher` and `lower` count pairs where the earlier Wait-minus-Now score was higher or lower. `change` sums the earlier score less the later one in units of $0.0000000001 per share with a one-cent net edge. Sum within each setting, multiply by 500 and divide by 10 billion and total pairs to get cents per five shares. Empty dates stay in the file. Here each pair carries equal weight.

```sh
python3 -m research.cutoff --rebuild INPUT timing_cutoff.csv
cmp timing_cutoff.csv research/data/timing_cutoff.csv
```

## Swiss federal votes

[Forecast comparison](../../docs/swiss.md) · [Daily counts](swiss.csv) · [Rebuild](../rebuild_swiss.py)

[Which outcomes occurred together?](../../docs/winners.md) · [Chart](../../docs/winners.svg). Both adapt the existing Swiss and [Czech](#czech-senate-runoffs) panels under their respective CC BY 4.0 attributions. The Swiss calculation uses symmetry within groups to score a particular set of successes.

Swissvotes (2026), *Swissvotes – die Datenbank der eidgenössischen Volksabstimmungen*, Année Politique Suisse, Universität Bern. [Dataset and licence](https://swissvotes.ch/page/dataset) · [CSV](https://swissvotes.ch/page/dataset/swissvotes_dataset.csv) · Swissvotes (2025), [codebook](https://swissvotes.ch/page/dataset/codebook-de.pdf), pp. 3–4, 13–14 and 34–35. The files retrieved on 18 and 20 December 2026 had the same digest. The codebook and licence were checked on 20 December. The source, adapted counts and [chart](../../docs/swiss.svg) are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Swissvotes did not endorse the analysis.

The study groups federal propositions by date, legal form, parliamentary advice and strength of support. The file has 213 groups on 115 dates. Each row counts proposals, legal adoptions and cases with a popular majority that failed the cantonal requirement. A group can contain just one proposal. Historical inputs and results come from a later compilation. Some aggregate initiative results were already known when this comparison was designed.

- From 391 propositions on 136 dates in 1980–2025, exclude 21 whole dates with direct counterproposals or tie-break questions. This removes 26 such entries and 46 other items. Keep mandatory and optional referendums and popular initiatives in the form of a drafted constitutional amendment.
- Use advice only when the date of final parliamentary action precedes the voting date by more than seven days. Require consistent recommendations from parliament and both chambers, a strict majority in that direction in each chamber and complete counts. Otherwise mark advice as `none` and support as `-`. Calculate the three support bands from the unrounded chamber shares.
- Check the legal outcome against popular and cantonal majorities. Optional referendums require the popular majority alone. The study stops if a retained outcome is missing or contradictory. There are no such cases in the selected release.
- The compiled CSV is UTF-8, dates are ISO calendar dates, and the file uses LF endings. SHA-256 is `0f11f59245e9c18a889553dddf32aba13845f134eb7d08267a9c1fe62e77f734`. The count table supports the published forecasts and scoring comparisons. Rechecking vote counts or using different band cutoffs requires the source.

To check the transformation with a compatible copy of the original CSV, run from the repository root.

```sh
python3 -m research.rebuild_swiss /path/to/swissvotes_dataset.csv | cmp - research/data/swiss.csv
```

The original file had SHA-256 `81b6291dadc75a27cb3186c14469709d7644869e5dc2b14cb9f990311786ea77`. The rebuild checks a narrower digest so that changes outside the study years and columns can be harmless. It uses the 15 columns in `FIELDS`, in original record order, tab-separated after CSV parsing, with LF after every row and no header. A change to the selected projection stops the rebuild. A matching projection does not date the release of an earlier version.

## UK by-elections

[retention.csv](retention.csv) supports the [fixed-weight comparison](../../docs/retention.md). Contains Parliamentary information licensed under the [Open Parliament Licence v3.0](https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/). This is an independent analysis. No endorsement is implied.

The [report timing study](../../docs/report-dates.md) and its [chart](../../docs/report-dates.svg) reuse these rows. Release dates are hypothetical.

The [shrinkage comparison](../../docs/shrinkage.md) uses the same dates and margins. Its [chart](../../docs/shrinkage.svg) shows losses relative to the uniform historical rate after smoothing.

The UK Parliament results pages for Parliaments [55](https://electionresults.parliament.uk/parliament-periods/55), [56](https://electionresults.parliament.uk/parliament-periods/56), [57](https://electionresults.parliament.uk/parliament-periods/57) and [58](https://electionresults.parliament.uk/parliament-periods/58) were checked on 20 December 2026. They list 21, 10, 5 and 23 Commons by-elections on 46 dates. Each election links to its predecessor in the same constituency. Every predecessor here is the opening general election of that Parliament. The [2010–15 calendar](https://www.parliament.uk/about/how/elections-and-voting/by-elections/by-elections-2010/) records that the earlier Oldham East and Saddleworth election was void. Exclude its by-election from training. This leaves 58 observations on 45 dates.

Each row gives the Parliament number, ISO by-election date, the opening margin as a fraction of valid votes rounded to 15 decimal places and a flag for a hold. Compare the winners’ parliamentary party identifiers, treating an independent as a different label. A missing link alone does not establish that a party was absent. For the one unresolved roster, check [Richmond Park’s declaration](https://www.kingston.gov.uk/ward-elections/2016-december-richmond-park-election-results). The council page was used to check the fact of non-entry. The file contains no council table or personal fields.

Two by-election tables needed further checks against [Commons Library briefing 7417](https://commonslibrary.parliament.uk/research-briefings/CBP-7417/). At [Sheffield, Brightside and Hillsborough](https://electionresults.parliament.uk/elections/3932), the leading row exceeded the total implied by the summary by 900 votes. At [Sleaford and North Hykeham](https://electionresults.parliament.uk/elections/3937), the rows fell short by 3,363 votes. Both winning parties were confirmed. The forecast uses the margin at the earlier general election. By-election vote counts do not enter the estimates.

The derived CSV is UTF-8 with LF endings. Its SHA-256 is `3df9dfbf2ebf52414d5b779c82a919eec54a2b1bb0f4d48853d44f2346cc8baa`. The replay verifies this digest. To check the transformation separately with compatible local English-language pages, name the index pages `term-55.html` through `term-58.html` and each result page after its numeric election ID, for example `3936.html`. The [optional reader](../rebuild_retention.py) checks the calendar, party comparisons, totals and the two specific row discrepancies. It makes no network requests.

```sh
LC_ALL=C python3 -m research.rebuild_retention INPUT_FOLDER | cmp - research/data/retention.csv
```

The source may change. Matching a derived file cannot date the original publication of an individual result.

## Czech Senate runoffs

[Run the comparison](../../docs/czech.md) · [Derived table](czech.csv) · [Local XML reader](../rebuild_czech.py) · [Chart](../../docs/czech.svg)

[Count distributions](../../docs/counts.md) · [Count chart](../../docs/counts.svg). These adaptations of the same Czech table compare independent races with a shared historical election under the attribution and licence below.

[Equal chances and winner lists](../../docs/exchangeability.md) · [Chart](../../docs/exchangeability.svg). This adaptation retains the 2016 void on the forecast roster and checks both completions under the same attribution and licence.

[Vote-share distributions](../../docs/share-shape.md) · [Prior and score chart](../../docs/share-shape.svg). The replay reconstructs the same leader’s runoff share from the stored threshold and lead, then compares additive and odds changes. The source and licence below apply.

[Rank certificates](rank_weights.csv) · [How to verify the bounds](../../docs/ranks.md). The coefficients were computed from this anonymous table by rounding both shares to whole percentages and retaining selected rank comparisons. The file contains signed integer multipliers for three retrospective bounds. It uses zero-based source and target positions after excluding the partial row. The void row keeps its position.

Statistical data © Český statistický úřad (ČSÚ) 2026. [Official open data](https://volby.gov.cz/opendata/senat_vse/senat_vse_opendata.htm) · [Terms of use](https://csu.gov.cz/podminky_pro_vyuzivani_a_dalsi_zverejnovani_statistickych_udaju_csu) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The anonymous table and chart are adaptations under CC BY 4.0. Changes include selecting elections, excluding direct wins, deriving two ratios, rounding, flagging exceptions, suppressing a void outcome and aggregating the scores. No endorsement is implied. The adaptations are supplied without warranty.

The [list of elections](https://volby.gov.cz/opendata/senat_vse/sedatumvoleb.xlsx) and the [XML format](https://volby.gov.cz/opendata/senat_vse/se_vysledky.xsd) were checked on 20 December 2026. Use the regular Senate elections every two years from 1996 through 2024, including [November 2004](https://csu.gov.cz/produkty/13-4211-04-2004-uvodni_poznamka_ii_). The reader lists all 15 archive keys and SHA-256 digests. The keys identify files. They can differ from the first day of voting. Every selected XML file was generated on 14 September 2026. It combines both rounds.

**Selection.** Check the district rotation, candidate numbers, votes and district totals. The first election covers 81 districts. Each subsequent one covers 27. Exclude 19 outright wins across 459 contests using [the first-round majority rule](https://csu.gov.cz/legislativa-a-metody-prepoctu-volby-do-senatu). For the remaining 440, keep the same two candidate numbers across rounds. The CSV contains no names, district identifiers, candidate numbers or vote counts.

**Columns.** Within each year, sort by the first-round leader’s share of the top two, `lead`. If the same candidate’s share in the runoff is y, store `threshold = 0.5 + lead − y`. A win means `lead > threshold`. A new share above this threshold also wins after applying the old change in share. The order of all the compared values was verified before and after rounding to six decimal places. Each comparison in the replay uses exact fractions. The file is ASCII with LF endings. SHA-256 is `13db1e50c2a572912e150fd2a16897c024ab26a4d50776f27f44a59e3dd8a730`.

**Exceptions.** The `note` column distinguishes three cases from ordinary races.

- `partial` marks a 1998 district with one unprocessed polling station in each round. Exclude it except in the partial-totals check.
- `void` retains the lead for a 2016 prediction but withholds the outcome from both training and scoring. The [Supreme Administrative Court announcement](https://www.nssoud.cz/aktualne/tiskove-zpravy/detail/ve-volebnim-obvodu-most-se-budou-opakovat-senatni-volby) covers both rounds in district 4. The rerun does not replace the original record.
- `disputed` marks three 2006 races. Tables 8 and 14 of the [2006](https://csu.gov.cz/produkty/volby-do-senatu-parlamentu-cr-n-3j5tlypbot), [2012](https://csu.gov.cz/produkty/volby-do-senatu-parlamentu-cr-2012-ilialfdayi), [2018](https://csu.gov.cz/produkty/volby-do-senatu-parlamentu-cr-2018) and [2020](https://csu.gov.cz/produkty/volby-do-senatu-parlamentu-cr-2020) publications agreed with the reconstructed shares in 102 of 105 runoffs. In 2006 the differences were in J32 and J182 of table 8 and J33 of table 14. J182 contained a decimal value in a count column. The district totals in tables 5 and 6 and the adjacent percentages support the XML values, which the main replay uses. These are checks within a single publisher. The tests also remove those races and refit.

**Optional rebuild.** For matching copies already on disk, place each file at `INPUT_FOLDER/YYYYMMDD/vysledky.xml` using the keys in [SOURCES](../rebuild_czech.py). The reader checks each file’s digest before parsing it. It makes no network requests.

```sh
python3 -m research.rebuild_czech INPUT_FOLDER | cmp - research/data/czech.csv
```

Two readers checked the source editions during the study. The portable reader above was checked using synthetic XML reconstructed from the exact proportions and coverage flags. A fresh end-to-end run of this reader on the original XML remains unverified. Versions issued after the event cannot establish what was known before each runoff.
