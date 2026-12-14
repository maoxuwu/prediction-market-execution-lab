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
