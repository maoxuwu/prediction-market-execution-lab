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
