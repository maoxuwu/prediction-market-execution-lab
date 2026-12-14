# How much more could the book support?

Can a larger budget buy all the additional shares visible at a decision three seconds later? Can a model that only removes offers from the original book explain what the larger order would take? These questions test the information needed for a replay. They require no forecasts, winners or P&L.

The [Lucyd testnet example](clock.md) includes data and runs with the standard library. The second study below uses a separately obtained **Polymarket** archive. It has different assets, incentives and recording conventions. Keep the two samples separate.

## Run the external study

Use Python 3.12 and DuckDB 1.4.4 for the original environment. The main lab has no DuckDB dependency. Place the three unchanged files from [Zenodo v1.0.1](https://doi.org/10.5281/zenodo.22084977) outside this repository. The reader [verifies each file against a fixed SHA-256](../research/archive.py) before reading it.

* [updown_5m.parquet](https://zenodo.org/api/records/22084977/files/updown_5m.parquet/content)
* [updown_15m.parquet](https://zenodo.org/api/records/22084977/files/updown_15m.parquet/content)
* [updown_4h.parquet](https://zenodo.org/api/records/22084977/files/updown_4h.parquet/content)

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install duckdb==1.4.4
python -m unittest discover -s tests -p audit_parquet.py -v
python -m research.study /path/to/three-files
python -m research.study /path/to/three-files --json
```

Once the inputs and optional dependency are installed the study runs offline. No downloader, market connection or settlement column is used. It emits aggregate tables, with decimal numbers encoded as strings and undefined ratios as JSON null. Keep output outside the checkout.

## Schedule and exclusions

One observation per distinct market, regardless of update count or final result. Take Up at the recorded end minus 120 seconds. Select the most recent capture at or before that time, then repeat three seconds later. Each lookup must have age at most two seconds. A missing token, no prior capture, stale record, tied timestamp, malformed ladder, bad flag or crossed/locked market is unavailable. Select first and validate second. Do not search back past an invalid record. Keep a clean empty ask side as zero visible supply.

The publisher records changes, allows for dropped messages and describes a full refresh every minute. A missing recent record can mean an unchanged book. Capture time stands in for availability and cannot establish strategy receipt time. The archive has already selected resolved markets. A schedule defined relative to the recorded end describes a historical comparison. It is not proof that the same end time was always known in real time.

## Two requests and three tests

For a nonempty book set **L = min(1, best ask + 0.02)**. Let D be the sum of all ask sizes priced at or below L. At budget b request **q(b) = min(floor(D), floor(b / L))**. Request zero on an empty book. Size requests in whole shares and retain fractional displayed amounts, including remainders at partially consumed levels. This is why the study uses [a fractional sweep](../research/sweep.py) separate from the integer-only museum example.

Compare budgets 10 and 50 independently on copies of the *same* arrival book. Hold both requests and L fixed at decision. Take cheapest eligible offers first. Gross arithmetic excludes fees and uses independent allocations. No order changes another order's book. The two-cent cushion is part of the limit. Real order minimums, reserve rules, venue fees, queue and market impact are outside the experiment.

1. **Quantity.** E is q(50) − q(10). For E > 0, d is the additional quantity visible in the larger sweep. One d < E defeats universal retention. Report zero, partial and full cases. The mean of d/E gives each evaluable market equal weight. The ratio of sums gives each additional requested share equal weight. With K known expansions, N valid pairs among them and S the sum of their ratios, the missing-arrival bounds are S/K and (S + K − N)/K. Unknown decisions are outside K.
2. **Model support.** For each order compare the entire vector of prices and quantities taken. Prefix retention requires exactly the cheapest observed quantity of the decision asks. Separate-tier deletion permits each price to shrink independently, without a new price or additional size at any price. Empty takes fit both. Count failures on the small order, then large-order failures among small-compatible cases. One exclusion rejects universal support on that archive. The [finite study](identification.md) proves results conditional on these models.
3. **Cost.** If d > 0 the small order was fully covered. Let m be its last price. The extra gross cost C must satisfy **m × d ≤ C ≤ L × d**. A strict lower inequality rejects pricing every extra share at m. Report its frequency among positive increments and **100 × sum(C − m × d) / sum(d)** in cents per additional share. Crossing a bound or failing to recover both sweeps from the first q(50) eligible shares is a program error.

## Interpret the output

The locally fixed primary case is `settings.lag_3`. It was specified after reading source documentation and structural summaries, before computing order effects. This was not a public preregistration. The zero-lag control must retain every increment and fit both models, but price impact *across levels* can still make the marginal extrapolation wrong.

- `settings` also varies one parameter at a time. Lags 0, 1, 3 and 5 seconds, maximum age 0 or 5 seconds, cushion 0 or 0.05, lead 60 seconds, and Down instead of Up. Varying the cushion changes eligible demand and the sample. Down never doubles the market count.
- `same_markets_by_lag` uses the intersection of evaluable expansions. Check `observed_gap_us` for reused captures. The clock check at leads 105 through 135 seconds in five-second steps was added before computing effects because the refresh interval and the primary schedule are both multiples of one minute. `same_markets_by_clock` holds market identity fixed. There is no observed refresh phase.
- `by` and `without` show contract length, asset, UTC date, the decision-time split at 2026-08-23 00:00 UTC and leave-one-asset/day-out comparisons. The split is descriptive. These short, correlated samples do not warrant independent-message inference.
- `exploratory` was added **after** observing the first results. [Logging diagnostics](../research/logging.py) keep total eligible quantity, then reveal zero to three additional price levels after the small sweep, including any remainder at its last price. For known extra cost c so far and u unlogged shares, the interval is [c + last price × u, c + L × u]. Report zero-width counts and summed width per extra share. The zero-increment check raises L by three cents, capped at 1, holds requests fixed, then tests whether each still fits its own budget. This is a feasibility check, not a rescaled policy. Additional filters isolate fresh one-second observations and an exact three-second receipt gap.

## Source and usage

PolyOrderbooks (2026). *Polymarket Crypto Up/Down Order Books: 1-Second L2 Depth Across Three Contract Lengths*, v1.0.1. [Zenodo](https://doi.org/10.5281/zenodo.22084977) · [Publisher and licence](https://polyorderbooks.com/datasets) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The study selects clocks, validates levels, simulates sweeps and aggregates results. The publisher is independent of Polymarket. No endorsement or guarantee of accuracy is implied.

This repository supplies code and provenance for that archive. Before redistributing material, review the [source README](https://zenodo.org/api/records/22084977/files/README.md/content), [publisher terms](https://polyorderbooks.com/terms) and [venue terms](https://polymarket.com/tos) for the intended use and audience. No SIG records enter either study.
