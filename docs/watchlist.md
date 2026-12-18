# Which quiet markets deserve a place on the screen?

A trade in another question about the same race is a plausible reason to look up. On seven US primary nights, a quiet question traded in the next ten seconds in **15 of 6,986** windows with that signal (0.215%) and **73 of 89,718** without it (0.081%). If I can watch ten questions at once, should I move every flagged question to the front?

On a ten-place watchlist, moving those questions up reduced the number of active windows covered from **64.67 to 39 out of 88** on average. With room for just one question it gained four on the recorded clock, then lost two when the input was a minute old.

![Ranking by own recency put 14.50 hits first and another 50.17 in positions 2 through 10. With peer priority the figures were 18.50 and 20.50.](watchlist.svg)

## Run the decision

```sh
python3 -m research.watchlist
python3 -m research.watchlist --lag 10
python3 -m research.watchlist --lag 60
```

Every five minutes, start with all questions with no qualifying trade in the previous 50 seconds. Choose a fresh list immediately, including quiet times when nothing happens. Each place costs one unit of attention, and unused places expire at the next check. A hit is a selected question with at least one archived match of one share or more on an incoming order in the next ten seconds, either direction.

- **Own recency** puts the most recently traded question first. Questions with no activity since UTC midnight tie for last.
- **Peers first** moves questions with a trade elsewhere in their race during those 50 seconds ahead of all others. Within each group use own recency.
- **Other race** uses the next race in that night's alphabetical event-slug order, wrapping at the end. It tests whether any active group could do as well. Races can share news.
- **Random** draws uniformly from the eligible questions at that check.

| Places per check | Random | Own recency | Peers first | Other race | Change vs own |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 0.36 | 14.50 | 18.50 | 13.50 | +4.00 |
| 5 | 1.80 | 45.50 | 28.50 | 26.00 | −17.00 |
| **10** | **3.61** | **64.67** | **39.00** | **37.00** | **−25.67** |
| 20 | 7.22 | 78.01 | 50.00 | 48.00 | −28.01 |
| 50 | 18.04 | 83.54 | 71.44 | 68.31 | −12.11 |

Each entry counts active question-windows covered over the same 378 checks. Fractions average over tied choices. If three questions tie for two places, each gets weight 2/3. The [panel](../research/data/quiet.csv) groups identical tapes, so a row representing ten questions gets ten chances. Breaking ties by file order could use future trades encoded in the grouping.

With no added delay, even giving one ranking the best possible tie breaks and the other the worst cannot reverse either comparison. At one place the ranges are 18–19 for peers and 14–15 for recency. At ten they are 39–39 and 64–65. These bounds describe just the recorded ties. They say nothing about uncertainty on a new night.

## What did the signal displace?

At ten places, inclusion probabilities changed at 212 of 378 checks. For each question subtract its old inclusion probability from its new one. On windows with a hit, the positive changes added 3.00 and the negative changes removed 28.67. The ten-place rule lost on five dates and tied on two. Dropping August 4, its worst night, still leaves a shortfall of 14.67.

Of 1,672.13 places reassigned in expectation, **1,390.13 went to questions with no earlier activity that night**. Those extra places caught zero hits. A busy race can lift many silent questions together. As a follow-up after seeing the result, I kept previously active questions ahead and applied peer priority within each group. That recovered most of the loss, reaching 62.33 hits. It still trailed own recency.

The one-place result is worth checking on new dates. Peers won on three nights and tied on four. Ten was the primary capacity. The other capacities were sensitivity checks. This comparison reused known dates and did not identify an optimal list size.

## What was visible?

The [earlier quiet-market study](quiet.md) used ten dates. Here the last seven match the evaluation period of an earlier probability exercise that needed three dates of history. These rankings need no fitting. The fixed roster comes from historical directories. Five-second bins follow settlement block time. At check `t`, eligibility and ranks use only bins strictly before the cutoff. The target is always `[t, t + 10s)`. Moving **all** inputs back changes who qualifies.

| Input age | Eligible windows | Active | Own at one | Peers at one | Own at ten | Peers at ten |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 s | 96,704 | 88 | 14.50 | 18.50 | 64.67 | 39.00 |
| 10 s | 96,724 | 95 | 16.83 | 19.00 | 72.17 | 42.00 |
| 60 s | 96,695 | 111 | 20.00 | 18.00 | 81.51 | 45.53 |

The four-hit gain prompted a follow-up check of input delays at one place. At 60 seconds, the best tie break for peers and the worst for recency both yield 19. The one-place advantage depends on the clock. Recency wins at ten places for all three input ages.

Compare columns within a row. Missing trades look like inactivity. Neither listing availability nor local receipt time is verified. The result concerns attention only. A recorded match cannot tell us whether a new bid would fill, whether the other trader knew more, or what an exit would cost.

[Implementation](../research/watchlist.py) · [Tests, including exhaustive tie cases](../tests/test_watchlist.py) · [Panel reconstruction](quiet.md#optional-archive-check)

The counts and chart adapt the [pinned sources](thin-bids.md#optional-source-check) by screening, ranking and aggregating. Time Seventeen's OrderFilled data and Polyflux Research's directory are credited under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The additional August directory is from SII-WANGZJ, Polymarket Data Contributors ([MIT notice](../research/data/market_catalog.LICENSE)). No endorsement or warranty is implied.
