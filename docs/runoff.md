# Did the vote count change the trade?

A rule that updated its forecast during Colombia’s 21 June 2026 runoff finished **$6.10 ahead** on one winner contract in a displayed-depth replay. I removed the entire live count and ran it again. The frozen forecast made **the same 11 purchases**, down to the partial quantity and cost.

The useful test was to ask which decision changed because of an update. Across seven contracts, only one choice changed when I delayed the news feed by one minute at the point of decision. In that minute the vote totals stayed the same. The displayed percentages had changed to 100% and 0%.

[Run the calculation](../research/runoff.py) · [Inputs, credits and rebuild](../research/data/README.md#colombia-runoff) · [Tests](../tests/test_runoff.py) · [Back to the lab](../README.md)

```sh
python3 -m research.runoff
```

[Follow the full paths](information-value.md) · What changes if a bad edit leaves the last valid estimate in place? Compare three news delays, two fee scenarios and all five ordinary margin outcomes.

[Change the error floor](runoff-sensitivity.md) · The 11 purchases match under the original assumptions. A smaller allowance for count error changes the late orders.

This is a retrospective case study. It uses a real archived book and dated public edits. Every order is hypothetical. The estimates use no market prices.

## A profitable path before the first update

A denotes Abelardo de la Espriella, B denotes Iván Cepeda. Start at 20:55 UTC, five minutes before the scheduled poll close. Consider the YES and NO tokens of **one** [winner contract](https://polymarket.com/event/colombia-presidential-election) for A. Use the lower of the two fee scenarios below.

![The lower of the two conditional payoffs falls to minus $82.41, then reaches plus $9.52 at 21:28. The first usable tally enters at 21:39.](runoff.svg)

| UTC | Purchase at assumed arrival | Cumulative outlay | Net if A wins | Net if B wins |
| --- | ---: | ---: | ---: | ---: |
| 20:55 | 50 YES at 81¢ | $40.58 | +$9.42 | −$40.58 |
| 21:05 | 50 YES at 80¢ | $80.66 | +$19.34 | −$80.66 |
| 21:15 | 2.13 YES at 82¢ | $82.41 | +$19.72 | −$82.41 |
| 21:18 | 50 NO at 10¢ | $87.45 | +$14.68 | −$37.45 |
| 21:28 | 50 NO at 6¢ | $90.48 | +$11.65 | +$9.52 |

By the fifth order the position contained 100 complete pairs plus 2.13 YES. At a dollar per pair those pairs alone covered the $90.48 spent. The market had moved far enough for a fixed forecast to switch sides. **At 21:15 the second leg was still entirely in the future.** The $82.41 downside then is why this sequence cannot justify a risk-free strategy at entry. Compare [two NO contracts with different payouts](experiments.md#when-two-nos-are-a-hedge).

The rule continued to buy NO. At the end it held 102.13 YES and 400 NO at a total cost of $96.03378788. A won, so the known conditional net was $102.13 − $96.03378788. Remove just the second purchase, hold every later purchase fixed, and that net becomes **−$3.82**. This sensitivity holds the later policy choices fixed.

The YES midpoint was 80.5¢ at 20:55 and 97.5¢ at 21:38. The [first eligible English count](https://en.wikipedia.org/w/index.php?oldid=1360501948) entered at **21:39**, shifting the estimate from 84.48¢ to 83.39¢. A separate rerun starting flat at 21:39 lost $5.05. This start was chosen after seeing the path to isolate the early purchases. Earlier information could have arrived through other channels.

## How much room did the forecast have to move?

A frozen 84.48% estimate produced the same purchases. Was that a coincidence at one particular value? I looked for **every constant probability** of an A win that reproduced all 120 decisions, including the minutes when the rule did nothing.

| Fee coefficient | Constant probabilities giving the identical path | First difference one tick below | First difference one tick above |
| ---: | --- | --- | --- |
| 0.01 | 84.1476% < p < 87.9100% | 21:15 skips a YES | 21:18 skips a NO |
| 0.04 | 83.6156% < p ≤ 84.5904% | 20:55 skips a YES | 21:15 adds a YES |

At 21:15 the YES ask was 82¢. With coefficient 0.01, the fee per share was $0.001476. The rule needed **more than** two cents of net edge. A probability of exactly 0.841476 therefore skips a purchase made by the updated rule. At 0.04 the hurdle rises to 0.845904 and the updated rule skips too. Matching that skip makes the second upper endpoint inclusive.

```sh
python3 -m research.runoff_interval
```

The [search](../research/runoff_interval.py) compares paths at their **first different decision**. Up to that point both accounts have the same money, previous attempts and cooldowns. As p rises, a fixed-size choice can move only from NO towards YES, possibly through a skip. That ordering lets us find both endpoints by binary search on the policy’s 12-decimal grid. Later positions could diverge arbitrarily. A [test case](../tests/test_runoff_interval.py) shows how the matching interval can be empty.

**Size changes the question.** Consider just the first YES ask, with fee-inclusive cost c = $0.811539. For an isolated $100 stake and certain execution at c, maximising [expected log wealth](https://onlinelibrary.wiley.com/doi/10.1002/j.1538-7305.1956.tb03809.x) gives `100 × (p − c) / (c × (1 − c))` shares before limits. At 84.2% and 87.8%, rounding down gives 19 and 43 shares. Yet both probabilities produce the same eleven purchases under the original 50-share rule. The interval tells us what that particular rule can distinguish.

## What changed when the latest minute was removed?

I compared two choices **before** looking at the arrival book. Both use the same new quote, available cash and cooldowns. One sees the current edition. The other sees the edition eligible one minute ago. Only the first advances the account. This isolates the immediate choice from the effect of having taken different actions earlier.

| Seven-contract choice at a changed input | Minutes at fee coefficient 0.01 |
| --- | ---: |
| Both skip | 12 |
| Same order | 9 |
| Different order | 1 |
| Only one buys | 0 |

The 22 changes include first availability, new totals, progress-only edits, invalidations and corrections. There were nine distinct usable two-candidate totals. The other 98 minutes had no change of input. The same single switch occurred at coefficient 0.04.

- The [22:22:10 edit](https://en.wikipedia.org/w/index.php?oldid=1360508836) changed percentages to 100 and 0 while preserving both tallies. The [correction](https://en.wikipedia.org/w/index.php?oldid=1360508908) was saved at 22:22:49. At the 22:23 decision the 30-second news delay admits only the first of those edits.
- The consistency check invalidated that edition. Returning to the poll prior raised the estimated probability of an A win by 5–10 points from about 0.02% to 25.24%. The rule bought that bracket. The one-minute-old version chose B in the margin market. Both lost. The first cost about $0.25 less for 50 shares.
- This exposes a weakness in the fallback rule. A malformed report can **create a new position** even with an unchanged count. A safer design would retain the last validated observation with an age limit or suspend new exposure. Either requires its own evaluation.

This one-minute comparison is a follow-up diagnostic. A completely frozen poll forecast is a different control. It accumulates its own order history throughout the evening.

## Forecast accuracy and conditional value

I chose a national runoff with a dated public count history and archived two-sided depth. I included both available winner contracts and the five priced outcomes of the [runoff margin market](https://polymarket.com/event/colombia-presidential-election-runoff-margin-of-victory-20260604201910879). This was the first case selected under those criteria in this study. The one-contract result was the primary case. The seven-contract panel shares one outcome and includes economically overlapping claims.

Each score averages `(probability − payout)²` on identical available YES rows. Smaller is better. Minutes share one settlement, so the row count measures coverage.

| Universe | Paired rows | Frozen polls | Updated | YES midpoint |
| --- | ---: | ---: | ---: | ---: |
| A | 115 / 120 | 0.02410 | 0.01900 | **0.00720** |
| All seven | 645 / 840 | 0.13734 | 0.07244 | **0.03380** |

The update improved on the prior and trailed the midpoint. A15 and A10 supplied 61 and 42 usable minutes, respectively. Both missed the study’s 80% per-contract coverage threshold. These figures cannot establish calibration across elections.

| Universe | Fee coefficient | Updated / frozen attempts | Identical | Updated net | Frozen net |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 0.01 | 11 / 11 | 11 | +$6.10 | +$6.10 |
| A | 0.04 | 10 / 10 | 10 | +$4.86 | +$4.86 |
| All seven | 0.01 | 61 / 65 | 58 | −$48.86 | −$53.67 |
| All seven | 0.04 | 60 / 64 | 57 | −$63.03 | −$67.99 |

Both full paths have one common unresolved arrival at 21:27 for A10 YES. The table excludes its unknown payoff and cost. Cash stays reserved. With the observed outcome and the lower rate the updated path lies between **−$53.98 and −$48.86** if that order alone is uncertain. A missing arrival for a losing token can only worsen this conditional result. Uncertainty over the other fills is much greater. Doing nothing returns zero.

The seven-contract improvement of $4.82 came from spending less on losing tickets. Hold quantities fixed and change just the winning margin to 5–10 points. Updated minus frozen becomes **−$134.65**. These are payoff exposures under two possible outcomes of the same order paths. They do not describe how prices would have evolved under a different count.

## From an edition to a price

1. In the [18:55 UTC poll edition](https://en.wikipedia.org/w/index.php?oldid=1360480811), compute `(A − B) / (A + B)` for each of six June rows. Use their median, 0.08114, as the prior mean for the final signed two-candidate margin. The last fieldwork group occupies two rows. The prior standard deviation is 0.08.
2. At each minute use the latest English edition saved strictly before the minute minus 30 seconds. Require two positive counts and percentages, progress in (0, 1] and agreement within half a percentage point after normalising the two shares. A failed edition resets the estimate to the prior. Save time is a possible publication clock. It does not establish first publication of official figures or individual receipt.
3. Let `d` be the current two-candidate margin, `r` the reported progress fraction and `n` the combined count. Assume observation variance `v = [0.20(1 − r)]² + 0.01² + 1/n`. Set `w = 0.08² / (0.08² + v)`. The new normal has mean `prior + w(d − prior)` and variance `(1 − w) × 0.08²`. Recalculate from the original prior and one cumulative report each time. The variance floor, reporting-order allowance and prior width are judgement calls. A biased order of reporting can move the mean as well.
4. Truncate to [−1, 1]. Positive mass prices A. Assume 3% of valid votes are blank to convert the margin to points of all valid votes. Integrate across 0, 5, 10 and 15 points. A0, A5, A10 and A15 start at those boundaries. A negative margin pays B and Bmargin. The model prices normal, timely resolution. Ties, an invalid election and a delayed resolution can invoke other terms. The residual Other contract had no verified paired book and is outside the trading set.
5. The [final count reported from form E-26](https://www.canalcapital.gov.co/actualidad/escrutinio-cne-declara-presidente-electo-abelardo-de-la-espriella/) gave A a lead of 251,854 out of 26,095,504 valid votes including blanks, about 0.97 points. I use A and A0 for economic scoring. The standalone winner payoff is a proxy based on that result. The example cannot authenticate a particular account’s redemption.

## What an order means here

Every minute from 20:55 to 22:54 UTC read only book messages received strictly before `t − 1s`. Require the latest reconstructed state to be valid and updated in the previous 60 seconds. A snapshot can be older. Require a new full snapshot after the last attempt’s arrival on that token and a ten-minute gap. Both controls start with $1,000 each. Each policy shares its cash across contracts.

Rank eligible YES and NO tokens by `value − ask − c × ask × (1 − ask)`. Take the best only above 2¢. Round the probability once to 12 decimal places before taking complements. Resolve ties by market ID then YES first. Otherwise, tiny rounding differences can choose which cooldown starts. Repeated exposure through equivalent tokens remains possible.

Request 50 shares. Round the ask up to a whole cent for the limit, restricted to 2–99¢. Reserve `50 × (limit + c/4)`. Walk the displayed asks strictly before `t + 1s` up to the limit and cancel any residual. Charge the [fee scenario](https://docs.polymarket.com/trading/fees) on each assumed level using its price and quantity, without per-order rounding. The coefficients 0.01 and 0.04 multiply `p(1 − p)`, so a 50¢ share costs 0.25¢ or 1¢ in modelled fees. Historical order-specific charges remain uncertain.

There is no recycling through redemption, sale or merging. The archived recorder is one observer. A resting quote could be cancelled, filled by someone else, or inaccessible at submission. The replay cannot certify order acceptance, persistent displayed size, exchange state at arrival or what the next book would have looked like after our trade.

**What would change the conclusion?** On a new election day, record independently timestamped releases and contemporaneous book receipts. Compare the same choice with and without each release, then replay the complete paths. Count trades gained and displaced, missing arrivals, and losses when the second leg never arrives. A signal needs to improve the decisions that carry money.

[Another election, another decision](referendum.md) · Would a resting bid have competed with a later sweep in Italy?

[Farrer by-election](farrer.md) · Did better predictions for individual polling places change a single order?

[Seoul turnout](seoul.md) · Would one new reading have changed the side?

[Waiting for a better offer](waiting.md) · How much do missed purchases cost?
