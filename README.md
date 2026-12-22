# Prediction Market Execution Lab

[![Offline tests](https://github.com/maoxuwu/prediction-market-execution-lab/actions/workflows/tests.yml/badge.svg)](https://github.com/maoxuwu/prediction-market-execution-lab/actions/workflows/tests.yml)

In the **2026 Susquehanna (SIG) Predictions Cup**, I set the strategy and risk limits for a Python system that traded simulated election markets.

Why had I bought so few shares in one race on election night? I suspected latency or a thin book. In the last snapshot I received before submission, the best ask showed several times the quantity I bought. My own spending cap for that race set the order size.

[Competition retrospective](docs/retrospective.md) · [Two-leg trades](docs/experiments.md#when-two-nos-are-a-hedge) · [Order recovery](docs/experiments.md#when-the-reply-goes-missing) · [My role and use of AI](#where-the-questions-came-from)

## Post-competition research

**[Read the full study · From information to execution](docs/information-value.md)**

**When does new information change a trade?** In a [replay of Colombia’s presidential runoff](docs/runoff.md), the strategy made **11 purchases** on one winner contract and finished **+\$6.10**. Freezing the forecast before the first vote report reproduced all 11 purchases, including the partial fill, at exactly the same cost.

At 21:15 UTC the position could still have lost \$82.41. At 21:28 the lower of the two possible net payoffs had risen to +\$9.52. The first usable tally entered this model at **21:39**, eleven minutes later.

![The lower of the two possible net payoffs on one winner contract went from minus 82.41 dollars at 21:15 to plus 9.52 at 21:28, before the first usable count.](docs/runoff.svg)

[Chart sources and licence](research/data/README.md#colombia-runoff) · [Replay code](research/runoff.py) · [Tests](tests/test_runoff.py)

Across **seven contracts on the same election**, vote updates improved on frozen polls but trailed the market midpoint on Brier loss. At the lower fee, frozen polls lost **\$53.67** and the original update rule lost **\$48.86**. Keeping the last valid count through bad edits reduced the loss by another **\$0.96**. All the savings came from buying fewer shares in two losing margin brackets. One common order has unknown arrival depth and is excluded from both figures. Cash returned zero.

These are hypothetical orders against archived depth. The figures above use the lower of two [fee scenarios](docs/runoff.md#what-an-order-means-here). A displayed quote cannot establish a fill.

Run from the repository root with Python 3.10+ and the standard library. The examples use bundled inputs and need no account or network.

```sh
python3 -m research.runoff_attribution
python3 -m research.runoff
python3 -m unittest discover -s tests -v
```

### Three decisions worth checking

| Decision | What changes the answer? |
| --- | --- |
| [Raise the spending cap](docs/identification.md) | Two synthetic markets give identical original fills. A higher cap changes net value by **−0.02** credits in one and **+0.47** in the other. The original log omits prices beyond the last share bought. |
| [Cancel a 2¢ bid](docs/withdrawals.md) | In four held-back June windows, cancelling avoided 14 of 16 losing bids but missed two winners in one race. Leaving the bids in place earned **\$40.93 more** in the replay, before fees and rebates. |
| [Wait five seconds](docs/arrival-clocks.md) | With one second for delivery, waiting lost **\$5.94 more** than acting immediately across 30 events. Looking only at the 17 where both buyers qualified shows a saving of **3.57¢ in total**. |

The [budget replay](docs/decision-replay.md) uses invented inputs. A [sale that reached 1¢](docs/cent-bids.md) and a [2¢ order in Missouri](docs/resting-bids.md) show why order size and queue position matter to a passive buyer.

[Timing error](#can-a-timestamp-change-an-order) · [Budget arithmetic](#can-two-arrival-books-reverse-the-result) · [Two-leg example](#run-the-experiment) · [Full experiment index](#questions-you-can-reproduce)

## Where the questions came from

I entered the **2026 Susquehanna Predictions Cup** as an individual. I chose the strategy objectives and risk boundaries and reviewed the outcomes. AI coding agents contributed substantially to implementation, testing, analysis, monitoring and operation of the simulated system. I used them again to build and check this post-competition lab.

The [project retrospective](docs/retrospective.md) explains how passive quoting, paired orders and event-driven entries led to these questions. The external book studies were designed after the competition. They do not measure competition performance. The repository contains no competition records or trading connection. [Official competition](https://predictionscup.com/rules/)

## Can a timestamp change an order?

<details>
<summary>How a 954-millisecond error changes the request from 46 shares to 51</summary>

```sh
python3 -m research.clock
```

![At a fixed budget of 10 the last available quote gives a request for 46 shares. An observation from 954 milliseconds later gives 51.](docs/clock.svg)

In this BTC round the best ask was 0.1950. Reserving the limit price, two cents above that ask, allowed 46 shares. A later quote lowered the ask to 0.1725. **Rounding receipt times down to seconds** and using the last quote labelled with the decision second brings that later quote into the past.

On 1 December 2026 this deliberately flawed replay selected a future quote in **64 of 96** scheduled decisions. For outcome A, at least one request size changed in **37 of 85** rounds with usable decisions on both clocks. These are archived [Lucyd testnet](https://lucyd.trade/data) observations. The orders are hypothetical.

With the clock fixed, 73 rounds allowed a larger request. Three seconds later, 59 of those rounds had a recent enough book. Only **41 of 59** still showed the entire increment within the original limit.

One week later, the same timing error changed sizes in **43 of 77** comparable decisions. Run `python3 -m research.clock --day 2026-12-08` to inspect the replication.

[Check the timestamps and the 3-second depth test](docs/clock.md) · [Derived panel and CC BY 4.0 attribution](research/data/README.md) · [Repeat the depth test on a separate Polymarket archive](docs/archive.md)

</details>

## Can two arrival books reverse the result?

<details>
<summary>One spending cap, two books and the same original order log</summary>

Even a perfectly timed log can leave the answer ambiguous. Two fictional markets produce identical original orders, fills and total available sizes, yet give opposite answers to raising the spending cap.

```sh
python3 -m marketlab.bounds
```

Four fictional museum trials share an 11-credit budget. The original rule spends at most 6 per trial. On the second trial, Otter, it buys six shares at 0.68. Ten shares were available. How much would the other four have cost?

| Otter asks at arrival | Original net | Fills with a 14-credit trial cap | New net | Change |
| --- | ---: | --- | ---: | ---: |
| 6 at 0.68 and 4 at 0.82 | 3.19 | 0 / 10 / 3 / 1 | 3.17 | −0.02 |
| 9 at 0.68 and 1 at 0.82 | 3.19 | 0 / 10 / 4 / 0 | 3.66 | +0.47 |

Both rows have the same eligible sizes, **0 / 10 / 5 / 3**, and the same original fills, **0 / 6 / 5 / 3**. The extra cost in the first row leaves too little cash to request a fourth share in the next trial. Net assumes every purchase pays one credit, with 0.02 in fees per share. All inputs are invented.

[Work through the arithmetic and test what to record](docs/identification.md) · [See the original four budget rules](docs/decision-replay.md)

For a different execution problem, run `python3 -m marketlab.paired`. A second order for two shares fills completely. A separate scenario asks for eight and fills only two. Both leave six shares exposed. Follow the [lost reply, ledger rebuild and four possible settlements](docs/experiments.md#when-two-nos-are-a-hedge).

</details>

## Run the experiment

<details>
<summary>Vary the quantity available for the second leg of a paired order</summary>

The original example isolates the second leg on **one binary contract**. The wallet starts with 12. Five YES/NO pairs meet the marginal cost limit of 1, for a planned debit of **4.48** including fees of 0.01 per share. The sixth pair would cost 1.04. After buying five YES at 0.36, vary how many NO shares remain at 0.51.

```sh
python3 -m marketlab.demo
python3 -m marketlab.demo --second-leg-depth 0
python3 -m marketlab.demo --second-leg-depth 5
python3 -m unittest discover -s tests -v
```

| Second-leg depth | Residual holding | Realised P&L after offsets | Total P&L if YES wins | Total P&L if NO wins |
| ---: | --- | ---: | ---: | ---: |
| 0 | 5 YES | 0.00 | +3.15 | −1.85 |
| 2 | 3 YES | +0.22 | +2.11 | −0.89 |
| 5 | Flat | +0.55 | +0.55 | +0.55 |

At depth two, two pairs redeem for 2. They cost 1.78, so realised profit is 0.22. The remaining three YES shares have FIFO cost 1.11. At depth five, all NO shares become available at 0.51, improving on the initial plan.

</details>

## Questions you can reproduce

<details>
<summary>Execution, order recovery and decision timing</summary>

| Question | Run from the repository root | Inspect |
| --- | --- | --- |
| Did a new vote report change the order? | `python3 -m research.runoff` | [A minute-by-minute comparison](docs/runoff.md) |
| Did an earlier warning change the purchase? | `python3 -m research.withdrawals` | [Withdrawal timing and queue priority](docs/withdrawals.md) |
| Which ten quiet markets should I watch? | `python3 -m research.watchlist` | [What a same-race alert displaces](docs/watchlist.md) |
| Did the replay see a future quote? | `python3 -m research.clock --json` | [Both token labels and five delays](docs/clock.md) |
| Which spending limit constrained each request? | `python3 -m marketlab.replay` | [Cash, reservation and arrival](docs/decision-replay.md) |
| Could the same log support opposite rankings? | `python3 -m marketlab.bounds` | [Worked examples](docs/identification.md) |
| Which extra observations resolve the ambiguity? | `python3 -m marketlab.recording` | [Full enumeration, slower](docs/identification.md#what-to-record) |
| Which report version was visible? | `python3 -m unittest discover -s tests -p test_evidence.py` | [Point-in-time query](marketlab/evidence.py) |
| How much acquisition cost stayed tied up? | `python3 -m marketlab.cohorts` | [FIFO and the denominator](docs/experiments.md#the-denominator-in-an-exit-rate) |
| Can a missing reply be resolved without a retry? | `python3 -m marketlab.recovery_demo` | [SQLite journal](docs/experiments.md#when-the-reply-goes-missing) |
| What if the two NO contracts settle differently? | `python3 -m marketlab.paired` | [Rebuild and repair](marketlab/paired.py) |
| Can earlier elections tell me when to wait? | `python3 -m research.timing` | [A test on five more dates](docs/timing.md) |

</details>

<details>
<summary>Election forecasting, scoring and dependence</summary>

| Question | Run from the repository root | Inspect |
| --- | --- | --- |
| Can scores improve despite underestimating every election? | `python3 -m research.czech` | [283 Czech Senate runoffs](docs/czech.md) |
| Can rounding change which forecast wins? | `python3 -m research.precision` | [Two histories with the same whole percentages](docs/precision.md) |
| Can the order of tied shares settle the score? | `python3 -m research.ranks` | [Eight checks or nine?](docs/ranks.md) |
| Do the same district odds imply the same chance of a majority? | `python3 -m research.counts` | [How many leaders win together?](docs/counts.md) |
| Can predicting the total get easier while picking the winners gets harder? | `python3 -m research.winners` | [How many won, and which ones?](docs/winners.md) |
| Can a win probability tell you the chance of a 20-point margin? | `python3 -m research.share_shape --example` | [Two vote-share distributions](docs/share-shape.md) |
| Would a smaller weight on the election margin help? | `python3 -m research.retention` | [38 UK by-elections](docs/retention.md) |
| Could late results change which forecast wins? | `python3 -m research.report_dates` | [One release date per report](docs/report-dates.md) |
| Did the forecast improve because it matched similar seats? | `python3 -m research.shrinkage` | [A control for shrinkage](docs/shrinkage.md) |
| If every leader has the same chance, is every winning list equally likely? | `python3 -m research.exchangeability` | [Which leaders win together?](docs/exchangeability.md) |
| How sensitive is the evidence to same-day dependence? | `python3 -m research.pairwise --refit` | [A limit on pairwise correlation](docs/pairwise.md) |
| Why can eleven straight improvements still fall short? | `python3 -m research.streak` | [An exact limit on evidence](docs/streak.md) |
| Can a small change in decision costs flip a ranking? | `python3 -m research.cost_shift` | [Two restrictions on costs](docs/cost-shift.md) |
| Can one result change the ranking of two probability caps? | `python3 -m research.caps` | [Rescoring and refitting](docs/caps.md) |
| What if the cost of a wrong call changes between elections? | `python3 -m research.cost_drift` | [One threshold or two](docs/cost-drift.md) |
| Did a stronger parliamentary majority help? | `python3 -m research.swiss` | [42 Swiss voting days](docs/swiss.md) |
| What should change when you shuffle yesterday’s result? | `python3 -m research.reshuffle` | [A seven-day permutation test](docs/reshuffle.md) |
| Do separate forecasts help distinguish two types of referendum? | `python3 -m research.referendums` | [Four dates out of 42](docs/referendums.md) |
| Can a set of plausible probabilities imply a negative chance? | `python3 -m research.joint` | [One outcome with a negative probability](docs/joint.md) |
| Can two smoothed forecasts leave zero for a possible outcome? | `python3 -m research.nested` | [A missing half-count](docs/nested.md) |
| Can one forecast protect four log scores? | `python3 -m research.one_forecast` | [Three votes, four ways to score them](docs/one-forecast.md) |
| How surprising was the first gap? | `python3 -m research.first_gap` | [One proposal or 22 voting dates?](docs/first-gap.md) |

</details>

All commands run offline. Journal examples use temporary databases. The [longer check](tests/audit_recording.py) compares both policies against independent integer-cent arithmetic and checks the published study tables. Run it separately with `python3 -m unittest discover -s tests -p audit_recording.py -v`.
