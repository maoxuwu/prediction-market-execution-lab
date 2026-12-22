# From information to execution

**Did an independent forecast add value in Colombia’s presidential runoff?** On the winner contract for candidate A, a frozen poll forecast reproduces all 11 purchases and the same **+\$6.10**. Across seven contracts, updating the polls cuts the loss by **\$4.82**. Keeping the last valid count through bad edits saves another **\$0.96**. The strategy still loses **\$47.90** on orders with known arrival depth.

Those figures use the lower fee assumption and an observation error floor of one percentage point in the vote margin. This is a retrospective study of one election on 21 June 2026. All orders are hypothetical. The [original replay](runoff.md) had already exposed a bad edit before this comparison was designed.

[Replay rules](runoff.md#what-an-order-means-here) · [Source data and licences](../research/data/README.md#colombia-runoff) · [Code](../research/runoff_attribution.py) · [Tests](../tests/test_runoff_attribution.py) · [Back to the lab](../README.md)

```sh
python3 -m research.runoff_attribution
python3 -m unittest discover -s tests -p 'test_runoff*.py' -v
```

**[What breaks the result?](runoff-sensitivity.md)** With the last valid count, halving the error floor removes three late purchases on A. Across all seven contracts, giving the forecast half the weight and the midpoint the rest improves the score but deepens the simulated loss. Holding the pre-count orders fixed shows where most of the difference arose.

## What information could change a decision?

The model starts with six published poll rows and estimates the final vote margin from one cumulative count at a time. It uses no market prices. A and B denote the two candidates. The seven contracts cover a win by A, a win by B and five mutually exclusive margin outcomes under [ordinary settlement](runoff.md#from-an-edition-to-a-price). A won by about 0.97 percentage points. That pays A and the 0–5 point bracket, A0. A5, A10 and A15 start at leads of 5, 10 and 15 points. Bmargin pays if B wins.

Each policy sees the same archived order books at 120 one-minute decisions from 20:55 to 22:54 UTC. The three policies differ only in their handling of vote reports.

- **F · Frozen** keeps the pre-count estimate throughout.
- **R · Reset** uses the latest eligible edition. An inconsistent edition restores the poll estimate.
- **V · Last valid** keeps the most recent usable count through an invalid edit. It starts at the poll estimate and imposes no expiry on a valid count. Stale information is a risk.

The baseline admits an edit only if saved strictly before the decision time minus 30 seconds. The source is a [Wikipedia revision history](../research/data/README.md#colombia-runoff). Its clock cannot establish when the market or a particular trader first received the news.

## 1. Could the model improve the midpoint?

Compare squared probability errors against the same YES payoff on **645 of 840** possible contract-minutes. An available YES quote qualifies even if the strategy skips. The midpoint is a forecast benchmark. Orders face the ask. The row average gives frequently quoted contracts more weight. The contract average first averages within a contract, then gives each contract one seventh.

| Weighting | F | R | V | Midpoint | R raw weight | V raw weight |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Row | 0.137337 | 0.072437 | 0.070117 | 0.033800 | −0.209096 | −0.225595 |
| Contract | 0.121794 | 0.066176 | 0.064219 | 0.029333 | −0.210886 | −0.225516 |

Lower Brier loss is better. Both updates improve on frozen polls. A worse standalone forecast could still help if its errors offset the market’s. To check, fit one weight across the panel **after settlement**. For midpoint `m`, forecast `q` and payout `y`, the blend is `m + λ(q − m)`. Minimising its squared error gives the raw weight `mean[(q − m)(y − m)] / mean[(q − m)²]`, using the same weighting in both means. Restricting λ to [0, 1] gives **zero model weight** in all four fits. No fitted weight enters a trade.

**One bracket matters.** Repeat the fit seven times, leaving out one contract at a time. Only omitting A0 makes the fitted weights positive. They rise to 15.78% for R and 16.36% for V by row, or 6.64% and 6.89% by contract. Even then, the best reduction in Brier loss versus the remaining midpoints is under 0.00037. V beats the midpoint on A5 alone, 0.03683 versus 0.05108, but trails badly on A0, 0.29398 versus 0.12601. Both brackets belong in the comparison.

These are overlapping claims on one result. A15 and A10 have only 61 and 42 quoted YES minutes out of 120, both below the original 80% coverage threshold. The scores measure this path. They cannot establish calibration across elections or a generally efficient market.

## 2. Which orders changed?

On A alone, at the original error floor, the entire path matches F under every delay below, including the partial fill at the lower fee. Had trading stopped at 21:28, both ordinary outcomes would already have paid more than the position cost, eleven minutes before the first usable count. The position still risked losing \$82.41 at 21:15. The [first five orders](runoff.md#a-profitable-path-before-the-first-update) show how the risk changed.

In the seven-contract replay at 30 seconds, R and V give different valuations in just two minutes. At **22:19** both skip. At **22:23** a bad edit resets R’s probability for A5, a 5–10 point win, from about 0.02% to 25.24%. R requests 50 A5 YES. V requests 50 Bmargin YES.

At **22:24** the correction is visible. The estimates agree again. R buys Bmargin YES at the same cost as V a minute earlier. V skips. Its last attempt on that token was only 60 seconds ago, inside the 600-second cooldown. Its latest full snapshot also predates the assumed arrival of that attempt by 143.812 seconds.

Re-rank the offers at 22:24 on V’s history, holding every earlier order fixed. The exceptions apply for that minute only. Both fees give the same choices.

| Exception | Applied to Bmargin YES alone | Applied to all tokens |
| --- | --- | --- |
| Neither | skip | skip |
| Snapshot | skip | skip |
| Cooldown | skip | A NO |
| Both | Bmargin YES | A NO |

Relaxing both rules makes Bmargin YES eligible. Applying the same exception everywhere admits a better-ranked A NO. Explaining why **one token** failed the checks and why **the entire minute** passed without a purchase requires two different comparisons.

## 3. What did the changes earn?

Each run starts with \$1,000 shared across its seven contracts. Each minute the best eligible net edge must exceed 2¢. A limit order requests 50 shares and takes available depth up to its limit. At time `t`, the decision uses book messages received strictly before `t − 1s`. Arrival uses messages received strictly before `t + 1s`. The fee per share at price `p` dollars is `c × p × (1 − p)`. An unresolved order keeps its full reserve.

Vary only the news delay and rerun each path from the start. The last two columns give **attempts / known net dollars** after fees. Brier loss uses the same 645 rows. Holding cash earns zero.

| News lag | Rule | Brier | c = 0.01 | c = 0.04 |
| --- | --- | ---: | ---: | ---: |
| Fixed | F | 0.137337 | 65 / −53.67467 | 64 / −67.99387 |
| 30 s | R | 0.072437 | 61 / −48.85648 | 60 / −63.03259 |
| 30 s | V | 0.070117 | 60 / −47.89716 | 59 / −62.04531 |
| 90 s | R | 0.073607 | 61 / −48.95744 | 60 / −63.13643 |
| 90 s | V | 0.071288 | 60 / −47.89716 | 59 / −62.04531 |
| 300 s | R | 0.077458 | 61 / −50.34223 | 60 / −64.56409 |
| 300 s | V | 0.075138 | 60 / −49.38291 | 59 / −63.57681 |

Increasing the delay from 30 to 90 seconds raises V’s forecast error. V makes exactly the same orders, while R changes its orders. At 300 seconds V’s path changes too. All seven-contract paths lose money in both fee scenarios. The cash limit never binds here. Even after all spending and reserves, more than \$460 remains in each run.

**One missing arrival.** Every seven-contract path attempts the same 50 A10 YES at 21:27 with a 10¢ limit. The arrival book is missing. The table excludes its unknown debit and payout. The reserve is \$5.125 or \$5.50. A10 lost, so subtracting the reserve gives a conservative lower bound for that uncertainty alone. For V at 30 seconds and the lower fee this puts net value between −\$53.02216 and −\$47.89716, rounded to five decimals. Using the same hypothetical fill across policies cancels this uncertainty in differences. Other displayed quantities could also have vanished before execution.

## What would reverse the result?

At 30 seconds, V holds **189.47 fewer A5 YES and 100 fewer A15 YES** than F. Both brackets lost. At the lower fee V spends \$4.11 less on A5 and \$1.67 less on A15. The timing, size and prices of purchases can all change. Every other token matches in both known quantity and total outlay. V saves \$5.78 or \$5.95 for the same realised payout. R holds 50 more A5 YES than V and spends an extra \$0.96 or \$0.99.

Keep the order paths fixed and change only the payout. With the lower fee, V minus F goes from **+\$5.78** in A0 to **−\$183.69** in A5. Under the higher fee it goes from **+\$5.95** to **−\$183.52**. These are exposures of the same positions. A different count could also have changed the market and the orders.

Even knowing the chances of A winning and of A0 paying would leave a gap. Given the same fill for the unresolved order, the expected difference in dollars on these fixed positions is

```text
E[V − F] = savings − 189.47 × P(A5) − 100 × P(A15)
savings  = 5.77751525 at c = 0.01 or 5.948561 at c = 0.04
```

For an invented example, put 60% on A0 and 20% on B winning. Put the remaining 20% on A10 and V leads at both fees. Move that 20% to A5 and V trails at both fees. A’s win probability stays at 80%. The distribution of the winning margin determines the value of those shares.

## How far does this travel?

In [Farrer](farrer.md), better forecasts for individual polling places added no orders in the base replay. In [Seoul](seoul.md), a turnout update brought a purchase forward by 21 seconds, from 32¢ to 34¢. Those studies use different signals, clocks and execution assumptions. Each date needs a common set of quotes for scoring and a separate account of missing prices. Giving every minute equal weight would let the most frequently quoted event dominate. Giving each date equal weight would still mix a single terminal claim with seven overlapping contracts. A weight fitted on one date needs to earn its place on another.

The evidence here supports a narrow claim. The vote updates improved on the polls and reduced a loss under these replay rules. The original winner-contract profit required no update. A fresh test would have to freeze the markets, forecast, fallback, delay and execution rules before an independent election, record receipt times and retain every skip and unresolved attempt. The comparisons would still need both a frozen forecast and cash.
