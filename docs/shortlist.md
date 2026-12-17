# Can both favourites lose?

At 00:20 UTC on 3 June 2026, the two highest eligible midpoints in a South Dakota primary belonged to Toby Doeden and Dusty Johnson. Their YES offers cost **51¢ + 43¢**. Buying ten of each would have cost $9.598 including modelled fees. Both paid zero.

The [market rules](https://polymarket.com/event/south-dakota-governor-republican-primary-winner) included a runoff. Larry Rhoden, third by midpoint, [won it on 28 July](https://www.sdsos.gov/elections-voting/upcoming-elections/general-information/2026%20Election%20Assets/Runoff/Reults%20for%20Runoff.pdf). At the quoted cost, the two names needed a combined win probability above 95.98% to break even. Rhoden alone had a 7.1¢ bid. That bid helps put the 4.02¢ discount in perspective. It cannot establish his probability.

## The name that disappeared

The rule picks the two highest YES midpoints among questions with consistent quotes on both tokens. Here are three successive checks in the archive.

| UTC | Eligible names | Two selected YES offers | Ten of each, with fees | Net at settlement |
|---|---:|---|---:|---:|
| 00:15 | 3 | Johnson 44¢ + Rhoden 13.9¢ | $5.9364 | +$4.0636 |
| 00:20 | 4 | Doeden 51¢ + Johnson 43¢ | $9.5980 | −$9.5980 |
| 00:25 | 4 | Doeden 51¢ + Johnson 44¢ | $9.6985 | −$9.6985 |

Doeden was already quoted at 00:15. His YES bid read 38¢. His NO ask of 57¢ implied a YES bid of 43¢. The consistency check removed him. **Both readings exceeded Rhoden’s 13.9¢ ask.** Dropping a questionable observation silently changed the bet.

At 00:20 a separate [message check](quote-audit.md) supported both selected prices, with direct size evidence on Johnson alone. Rhoden’s ask read 14¢ there versus 13¢ in the minute file. Either puts him third. The following check supported both selected prices and sizes. These are archive checks. There is no guarantee of simultaneous execution.

## What one check does to ten races

```sh
python3 -m research.shortlist
python3 -m research.shortlist --omit 2026-06-02
```

Both legs are assumed bought in full and held to resolution. “One wins” assumes every basket returns $10. Each time neither wins, subtract $10. No selected pair had two winning contracts.

| Selection | Baskets | One wins | Neither wins | Net |
|---|---:|---:|---:|---:|
| First qualifying pair per race | 10 | +$12.80 | 1 | +$2.80 |
| Skip the flagged first pair | 9 | +$8.74 | 1 | −$1.26 |
| Wait for the first unflagged pair | 10 | +$9.14 | 2 | −$10.86 |
| Every qualifying check | 55 | +$77.56 | 27 | −$192.44 |

I added the warning **after** seeing South Dakota. It flags a discarded question when its two individually valid books disagree and both readings of its YES bid exceed the second pick’s ask. For tied leaders use the higher ask. Only the 00:15 pair triggered it. This is a sensitivity check, with no evidence that the filter improves future returns.

Repeating the purchase changes two things. Using the first basket gives +$0.28 per basket. Average all checks within each race and weight races equally, and it becomes −$1.02. Weight every check equally and it becomes −$3.50. South Dakota supplies 25 of 55 checks. The last row assumes fresh capital each time and ignores price impact.

A minute after the ten first opportunities, **three** still showed both lots at or below the original limits. Six showed just one, and one showed neither. That is a second snapshot. See [how quickly a leg can disappear](pair-windows.md).

## Reproduce the selection

Starting from the [ten primary dates and quote filters](thin-bids.md#reconstruction), check 160 races 54 times each. At 6,386 checks fewer than two names qualified. A tie across the second-place cutoff excluded 20 more. Of 2,234 unique selections, 581 had combined asks below $1. Require ten displayed shares and $1 of principal per leg, with total cost strictly below $10 after a fee assumption of 0.04 × p × (1 − p) per share. This leaves 55. Never substitute a cheaper name to pass the limits. For two [different NO contracts](experiments.md#when-two-nos-are-a-hedge), the same price and size requirements yielded no eligible pairs on these selections.

The [table](../research/data/shortlist.csv) uses election date, race number within date, UTC seconds on the following day, eligible count, dollar cost, YES payouts, warning and the one-minute recheck. Missing either book makes that recheck unknown. Each payout uses a closed, binary result in the 8 August catalog. The 4% coefficient is a scenario. The [current fee schedule](https://docs.polymarket.com/trading/fees) can differ. The optional [reader](../research/rebuild_shortlist.py) fails on missing selected results.

```sh
python3 -m research.rebuild_shortlist /path/to/archives
```

Use DuckDB 1.4.4 and the [same pinned catalogs and ten minute files](thin-bids.md#optional-source-check). The order files are unnecessary here. I compared the reader against the retained quote columns and catalog projections for every selection and all 55 rows. That check reuses the original downloads. The message comparison above is a separate diagnostic.

Filtered, combined and aggregated from [Polyflux Research](https://huggingface.co/datasets/ieshuaganocry/polymarket-onchain-trades/tree/fe905c1dc9b62a4ac9a7e22929940beb2114a2b1) and [pmxt via Joseph3222](https://huggingface.co/datasets/Joseph3222/polymarket-orderbook/tree/efe472f1f00a62f2cab1fed2851da439d9c1fe11/orderbook_1min) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), with the August intersection from [SII-WANGZJ](https://huggingface.co/datasets/SII-WANGZJ/Polymarket_data/tree/6da535df1882daf4b28efac034e0a44ace8bbf69/2026-12-14) ([MIT notice](../research/data/market_catalog.LICENSE)). Checked 17 December 2026. No endorsement is implied.
