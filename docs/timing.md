# Can a buyer tell when to wait?

A buyer willing to pay the current ask has two reasons to act now. The offer could vanish, and the shares that disappear could be the most valuable ones. In this replay, an attempt to predict the right time **missed nine of the eleven cheaper purchases**.

[Run the comparison](../research/timing.py) · [Inspect the 91 cells](../research/data/timing_cells.csv) · [Inputs and rebuild](../research/data/README.md#choosing-when-to-buy) · [Tests](../tests/test_timing.py)

```sh
python3 -m research.timing
python3 -m research.timing --edge-bp 50
python3 -m research.timing --history-check
```

The default assumes that the buyer values one share 1¢ above the initial ask including fees. Try 50 basis points for half a cent. The experiment takes the desire to buy as given. It cannot tell whether the buyer was right about the election.

## Make the choice before the next update

The [first-drop study](arrival-clocks.md) starts with a price move. Here the clock sets the starting points every five minutes. Use two scheduled hours per region, minutes 5 through 55 inclusive. Check both sides of every question. Require five shares offered at 5–90¢ and price and quantity evidence at most 30 seconds old. Source and receipt times must both precede each check.

**Now** sends at that ask. **Wait** checks again in five seconds and sends at the refreshed ask only if it still qualifies and has not risen. One second after each submission, check for five shares at the limit or better. Charge that displayed ask plus `0.04 × p × (1 − p)` per share. An unsuccessful attempt contributes zero. A successful display check cannot establish a fill.

Let `e` be the buyer's edge over the initial all-in ask. In one attempt the value per share is `e + saving` if the offer passes, where the saving is measured from the initial all-in ask. A better price on arrival can help either buyer.

**Example.** Before May 16, the history panel had just 37 eligible starts. Summing one share per start, Wait saved 11.92¢ more than Now. Five starts passed only for Now and none passed only for Wait. With a 1¢ edge, the pooled forecast for Wait is `(11.92 − 5 × 1) / 37 = +0.187¢` per share. That rule chose to wait in all 18 May 16 starts. Only Now passed six times. Wait saw a lower price once.

## Does the current book help?

For each test date use only **strictly earlier dates** from a separate ten-date history panel. The five test dates never enter training. Keep a second forecast grouped by three things observable at the decision.

- Initial ask below 20¢, from 20¢ to below 70¢, or at least 70¢.
- Whether the last usable size observation is more than ten seconds old.
- Whether at least five distinct source timestamps are represented in the last minute of received price changes and at least 20% have a delay over one second. Use the largest observed delay per timestamp.

The forecast averages the historical difference in value per share in that group, adding the weight of 25 observations at the pooled mean. Wait only if the forecast is positive. Missing history and ties choose Now. These inputs, the five-second wait, the shrinkage weight and the 1¢ scenario were fixed before scoring the new windows. Related archives had already been studied.

| Rule | Chose Wait | Caught a cheaper purchase | Passed | Scenario value, cents per five-share intent |
|---|---:|---:|---:|---:|
| Now | 0 | 0 | 141 | 3.783 |
| Wait | 144 | 11 | 115 | 3.305 |
| Pooled history | 18 | 1 | 135 | 3.455 |
| History by group | 42 | 2 | 133 | 3.433 |

Average within date first, then across five dates. August 8 contributes zero. Removing any one date still leaves the grouped rule behind Now. With half a cent of assumed edge, it pulls ahead, but removing June 16 reverses that comparison.

## Would one earlier election date change the decision?

At the 1¢ edge, the grouped rule recommended waiting 42 times. **One training date, May 19, accounts for 23 reversals among the 24 Wait decisions we could check.** For each test date, drop one earlier active date at a time from both the group and the pooled estimate. Recompute the choice before looking at the test price. The earliest 18 Wait decisions had only one active date to learn from. Dropping it would just trigger the default, so report them separately.

| Original choice | Starts with at least two earlier dates | Switched at least once | Distinct test date and group combinations that switched |
|---|---:|---:|---:|
| Wait | 24 | 24 | 4 of 4 |
| Now | 102 | 38 | 4 of 15 |

For example, offers at 70¢ or more with recent size evidence and no delay flag led to 12 waits on June 16 and 10 on August 1. In that group on May 19, waiting saved an extra 38.57¢ across 44 starts at one share per start and missed three more buys than it gained. Remove that day and all 22 later choices switch to Now. The same start can switch under several omissions. The table counts it once.

This retrospective check measures dependence on the training sample. The 24 starts share just four forecasts. Neither the number of starts nor a stable choice guarantees an execution advantage.

## Why the average can mislead

Of 144 starts, **115** passed both checks, **26** passed only for Now, none passed only for Wait and **3** passed neither. Of the 115 shared purchases, 104 had the same price. The remaining eleven saved $1.3211242 across five shares each. At 1¢ per share the other 26 cost Wait $1.30 in missed value. The pooled advantage of waiting was just over **two cents in total**.

Ten price improvements came on June 16, which supplied 74 starts. Give each start the same weight and the two fixed rules tie at **1.016¢** of assumed edge. Give each date the same weight and they tie at **0.431¢**. Both are retrospective sensitivity checks. Neither was available to the buyer.

## Did the offer disappear, or did the evidence expire?

Suppose the latest size update was 27 seconds old at the start. With no more messages, Now can still verify it on arrival at age 28. Wait sees a 32-second-old observation when it is time to send. The researcher's 30-second cutoff alone can produce a miss.

For each Now-only start, the audit checks for an ask above the applicable limit, either at the five-second check or on arrival one second later. It then keeps the earliest acceptable source time fixed at 30 seconds before the start. Each check still uses only messages already received. An expiry counts only if this change lets Wait pass **both** checks.

| Decision grid | Starts | Only Now passed | Ask above limit | Explained by expiry | Other |
|---|---:|---:|---:|---:|---:|
| Original | 144 | 26 | 12 | 12 | 2 |
| Same hours, 150 seconds later at each start | 139 | 34 | 12 | 20 | 2 |

On the original grid, seven price failures occurred before sending and five on arrival, where the refreshed limit can be lower. Ten expiries occurred before sending and two on arrival. An older observation cannot establish that the shares were still there. The original scores stand. The second grid checks sensitivity to the clock on the same election dates.

[Daily counts](../research/data/timing_misses.csv) · [Rebuild the diagnostic](../research/rebuild_misses.py)

## Would starting a second later change the answer?

On the same five test dates, shift the clock by each whole second from 0 to 299. Keep **ten** checks per hour, starting at minute five plus the shift. This drops the last check of the original grid to give each offset the same schedule length. Reuse the 1¢ net edge and average within each date, giving empty dates zero.

| Timing choice | Mean vs Now, ¢ per five | Median | Offsets ahead |
|---|---:|---:|---:|
| Always wait five seconds | +0.044 | −0.181 | 107 / 300 |
| Wait only when size evidence is at most ten seconds old | +0.307 | +0.092 | 200 / 300 |
| Same rule, require new size evidence after sending on both paths | −0.005 | −0.044 | 122 / 300 |

A few large savings pull the first mean above zero. The second rule uses information the buyer had. It was chosen for this comparison after the original results were known. Its advantage disappears when both paths need a new size observation. These offsets share messages and election dates.

**Could the buyer sell at a profit?** Across 37,159 overlapping starts, Wait had a lower ask than Now on 2,970 occasions when both passed. Only 1,077 also showed a five-share bid 29 seconds after the initial decision and a bid at least as good for five shares one second later. At those displayed prices, none covered the delayed purchase and both fees. The remaining 1,893 have no verified exit in this check. This says little about holding to settlement.

Run `python3 -m research.offsets` or change the assumed edge with `--edge-bp 200`. [Counts and assumptions](../research/data/README.md#shifting-the-clock) · [Code](../research/offsets.py) · [Tests](../tests/test_offsets.py)

## Does the cutoff move with the replay?

A buyer waits five seconds and delivery takes one more. If the replay accepts size observations for 30 seconds, a quote already 24 seconds old can just make it to delivery. Start one second later and the same evidence expires. This can happen even on a book with no new messages.

Match adjacent starts with the same side, bid, ask, displayed ask size, size timestamp and five-share bid availability. At each start score Wait minus Now for five shares with a 1¢ edge per share. The table shows the **earlier score minus the later score**, averaged across pairs. A positive value means waiting looks worse one second later.

| Age crossed | Pairs | 30s window, 1s delay | Change one setting | Same pairs after change |
|---|---:|---:|---|---:|
| 10s | 1,230 | −0.110¢ | Shorten window to 16s | +3.813¢ |
| 20s | 836 | −0.054¢ | Increase delay to 5s | +3.499¢ |
| 24s | 750 | +4.056¢ | Increase delay to 5s | −0.015¢ |

**Among the ages tested, the largest drop follows the evidence rule.** Increasing the delay moves it from 24 to 20 seconds. A large drop can even be created at ten seconds by changing the window alone. This retrospective check uses overlapping observations. It cannot tell us when orders left the book or when a trader should act.

Run `python3 -m research.cutoff`. [Matched counts](../research/data/README.md#changing-the-size-window) · [Code](../research/cutoff.py) · [Tests](../tests/test_cutoff.py)

## What if the buyer's valuation is wrong?

The strongest assumption is that the valuation stays fixed even conditional on losing the offer. Consider a hypothetical group where 20% of starts pass only for Now and 3% only for Wait. Suppose the chance of a $1 payout is one percentage point above the original estimate for the first set and one point below it for the second. Even if the other states offset this change to preserve the overall estimate, Wait loses another `(0.20 + 0.03) × 1¢ = 0.23¢` per share relative to Now. News can change both the probability of winning and the likelihood of finding the shares.

These are separate hypothetical purchases, sometimes on opposite sides of one question. They need not share a coherent valuation or a bankroll. No election outcomes enter the forecast or the score. A useful next test would record, before each attempt, an independent valuation and which news version the buyer had actually received.
