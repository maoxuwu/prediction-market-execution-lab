# The price of waiting five seconds

On the first sharp drop in each of 30 US primary events, waiting saved a total of **3.57 cents** where both buyers saw enough size at delivery. The larger difference came from eight offers only the immediate buyer could still see within the limit. Six of those directions later paid in the catalogue.

That's a difficult trade to assess at the time. **What would I expect the contract to pay specifically when I cannot buy it five seconds later?** A good estimate for all 30 opportunities could still be wrong for those eight.

[Run the analysis](../research/arrivals.py) · [Inputs and attribution](../research/data/README.md#us-primary-arrival-clocks) · [Rebuild](../research/rebuild_arrivals.py) · [Tests](../tests/test_arrivals.py) · [Earlier election study](price-breaks.md)

```sh
python3 -m research.arrivals
```

## Start with the same buyer

Carry the [first price break](price-breaks.md#what-the-buyer-can-know) rule into a different panel. Use ten US primary dates from May to August 2026. For each date scan the following 01 and 02 UTC hours independently, from second 300 through 3,300. These are fixed windows. Local polls may still be open. The calendar covers 160 events and 3,226 binary questions, including quiet ones. Seven dates produce a trigger.

Look once a second for five shares at 5–90¢ where the midpoint 30 seconds ago exceeds the current ask including fees by at least 2¢. The old midpoint can be stale. It supplies a reproducible trigger. Valuation still needs an independent forecast. Take the first decision per event across both hours, even if it fails. Break ties by largest gap, lowest market ID, then Yes.

- **Now** submits at that ask. **Wait** checks once five seconds later and submits at the new ask only if still eligible and no dearer. Both are hypothetical buyers.
- At delivery one second after each submission, require five shares at the limit or better. Score the displayed arrival ask plus a scenario fee of `0.04 × p × (1 − p)` per share. Use only messages with both source and receipt times strictly before each check. Price and size observations expire after 30 seconds. Match both tokens on full snapshots.
- For each eligible purchase, subtract the full five-share bill from five times the direction's closed binary payment proxy. Cash earns zero. These comparisons sum separate decisions without a common bankroll. Displayed liquidity can disappear, and an order could be rejected or partially filled.

## Trace the difference

| One try per event | Decisions | Wait minus Now, total |
|---|---:|---:|
| Both eligible, 15 same price and 2 cheaper after waiting | 17 | +$0.0357 |
| Now only, six paid | 8 | −$9.7411 |
| Wait only, one paid | 1 | +$3.7635 |
| Neither | 4 | $0 |
| **All** | **30** | **−$5.9419** |

When both qualify, the payment cancels. For the other nine, the change in exposure matters. Suppose each one-sided purchase had the same **conditional** expected profit per share. The break-even edge for Now would be only `$0.0356898 / (7 × 5)`, about **0.10¢ per share**. Different conditional win rates break this shortcut. The realized six of eight cannot supply those probabilities in advance.

## A second try changes the question

| One-second delivery | Decisions | Now | Wait | Difference |
|---|---:|---:|---:|---:|
| First per event | 30 | −$0.26 | −$6.21 | −$5.94 |
| First per event **each hour** | 38 | −$12.21 | −$12.09 | +$0.12 |

Differences use unrounded values. In the second hour of May 12's US sample, market 704090 added **+$4.02** to the difference. Only Wait could buy No at 19¢. In the June 2 sample, market 904317 added **+$1.85** when only Now bought No at 36¢ and the direction lost. Two repeat decisions account for most of the reversal. Both strategies lost more money when allowed to retry.

With a five-second delivery delay for **both** buyers, the first-per-event difference shrinks to −$0.058 in total. Average decisions within each date and then weight all ten dates equally, including three zeros, and the difference is **+$0.039 per decision**. The choice of unit matters even with fixed orders.

## Keep the orders fixed and review the arrivals

The buyer cannot set a limit using a message that arrives late. A reviewer can ask a different question. If we include late messages **only to assess delivery**, does a quote still pass? Keep every order and skipped attempt unchanged. Require the source timestamp to precede delivery as before, but allow its receipt at any time in that hour.

Four of 30 decisions change. Now loses two qualifying arrivals and gains one. Wait gains one. The total difference moves from **−$5.94 to −$5.45**. Consider [market 904316](../research/data/arrival_cases.csv) in the June 2 sample. Times below are UTC on June 3.

| Time | What the replay can establish |
|---|---|
| 01:05:48.000 | The buyer sees enough No shares at 21¢ and sets a 21¢ limit. |
| 01:05:49.000 | The received book still passes that limit at delivery. |
| 01:06:00.026 | An update with source time **01:05:48.935** shows a 29¢ ask. |

The update carries a source time 65 milliseconds before delivery but was recorded more than 11 seconds after delivery. It can challenge the original assessment. The buyer could not have used it to pick a different limit.

This audit also erases the gain from retrying. With one attempt per hour, Wait minus Now moves from **+$0.12 to −$3.20**. With five-second delivery and one attempt per event, it goes from **−$0.06 to +$3.92**. In the latter case Now loses $8.32 and Wait loses $4.39. Skipping still beats both.

## What if we only had the source timestamp?

Set receipt time equal to source time as a deliberately invalid decision clock. To isolate timing from the price trigger, compare both sides of every scheduled question at five-minute intervals. Of 141,944 scheduled checks, the observed reader admits 936 and the altered one 1,032. They share 921. The altered reader adds 111, loses 15 and changes which buyer qualifies in **116 of the shared checks**.

Which data arrived late? Of 14,638 snapshot records, 2,382 have a receipt gap above 30 seconds. Of the 116 differences, 111 can be reproduced by moving price changes earlier but cannot be reproduced by moving snapshots alone. Two require moving snapshots instead. For three, either change suffices. These counts come from [separate replays](../research/data/arrival_grid.csv). The two counts of 111 describe different sets.

Resetting evidence at every snapshot instead also changes the level of reported earnings. Now goes from −$0.265 to +$1.592 as three shared losing purchases disappear. Neither archive convention tells us what an actual order would have received. The collector's clock measures its view. It cannot certify the matching engine's state.

The same dates have been used to develop execution checks. The catalogue is retrospective, observations cluster within races and the largest effects come from a few events. This is a sensitivity analysis. It offers no reliable rule to always act, always wait or even enter.

[Could earlier elections tell this buyer when to wait?](timing.md)
