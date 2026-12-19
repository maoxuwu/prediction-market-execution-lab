# How accurate must the count be to choose a side?

At **09:09:49 UTC** in the Farrer by-election, a model using the latest local results put Michelle Milthorpe’s chance of winning at **0.28%**. NO looked cheap at 96.6¢. Keeping every vote and quote fixed, I doubled the assumed uncertainty about the remaining votes. The estimate rose to **8.29%**. Now YES looked cheap at 4.9¢.

This reversal matters more than the apparent profit. The first preference count helped predict individual polling places. Updating the seat forecast added **zero orders** over a frozen forecast in the base replay.

[Run the example](../research/farrer.py) · [Data, sources and rebuild](../research/data/README.md#farrer-by-election) · [Tests](../tests/test_farrer.py) · [Back to the lab](../README.md)

```sh
python3 -m research.farrer
```

![The chance of a YES payout rises with the assumed uncertainty. The price rule buys NO below a width of 6.20 points, waits through 9.43 points and buys YES above it.](farrer.svg)

## Three different predictions

On 9 May 2026, Australian election officials reported first preferences and a provisional count between two candidates, often at different times. When first preferences arrived earlier, they described the voters in a place whose second count was still pending. This created a way to test whether the next votes were predictable.

Call Milthorpe A and David Farley B. Let **simple** be A’s share of two-candidate votes reported across the seat so far. For a place with a first count, **split** gives A all her own first preferences and half the votes for candidates outside the pair. **Local** adjusts that estimate by the gap between simple and the weighted split estimate at places with both counts. The adjustment uses reported two-candidate volumes. Clamp the result to [0, 1].

| Predict before the next release | Simple | Local | What the model knows |
| --- | ---: | ---: | --- |
| Each of 59 named places across 33 releases | 10.090 pp | 2.445 pp | Its own first count |
| Next group to report, 34 releases | 8.440 pp | 7.204 pp | The pending list, with no advance knowledge of who reports next |
| Final share of the seat at 47 decision times | 6.689 pp | 6.055 pp | The same old count plus local estimates where available |

The first two rows measure mean absolute error weighted by actual newly reported votes, used only for scoring. The last averages across forecasts of **one** final result. A point (pp) is one percentage point of the vote.

Two checks limit the claim. The unadjusted split alone achieved **2.405 pp** on named places. Much of the signal came from knowing their first preferences. When every future group gets equal weight, the gain narrows to 8.238 versus 8.043 pp. Remove a single group and the ordering reverses in four of 34 deletions. The two tasks also cover different voters.

## From votes to the price of a payout

For places still awaiting a first count, use the running seat share. Weight reported first counts by size. Estimate unseen volume from the pre-count file and scale it by turnout so far. If A has `a` out of `v` counted votes and `R` more votes are expected, she needs a share above `0.5 + (0.5v − a) / R` of those remaining.

At 09:09:49, only **2.04%** of projected volume had been counted. The local model put the remaining share at **36.42%**, against **50.28%** needed. Model the remaining share as a single normal variable truncated to [0, 1], with that estimate as its pre-truncation center. The width is the standard deviation assumed **before** truncation. Whole places can differ together. Treating ballots as independent trials would hide this risk.

For an ask `q` in dollars, require a modeled chance of payout strictly greater than `q + 0.04q(1−q) + 0.02`. This includes a cost stress and a two-cent cushion. At these asks, a YES probability below **1.268624%** favors NO, above **7.086396%** favors YES. In between, including both boundaries, the rule waits. The chart illustrates the price test before any size check.

Neither width has been calibrated here. The pair was provisional. A different final pair, changed rules or a third candidate winning could break the mapping to [this winner contract](https://polymarket.com/event/farrer-by-election-winner). A 2% chance of an adverse mismatch, applied to each proposed payout, leaves **no order** after the size check.

## How seven attempts become zero

The historical count files record when they were generated. I add 60 seconds before looking at the book. Delivery to a trader is unknown. After three places and 300 two-candidate votes, there were 47 changed states before postal votes entered the count. Each model faces the same clock.

There was **no starting book image** in the decision window. A full-depth test is unavailable. A separate top-of-book test uses only paired YES and NO updates with matching exchange time, complementary prices and both source and receipt times strictly before the cut. Reported sizes can carry forward for 60 seconds unless contradicted. Both tokens describe the same liquidity.

1. **46** states had a recent pair of prices. At a five-point width **22** cleared the price test.
2. **15** of those lacked sufficient size evidence. The other **seven** supported attempts to buy five NO shares each, after requiring five shares on both sides at decision time.
3. Recheck the purchase side one second later. All seven pass if the earlier size remains available. Only two have a newer price message and **none** has a new size report at the purchase price in that second. Requiring new size produces zero assumed purchases.

The replay starts with $100, charges the original limit plus the stress, deducts consumed size at each price and holds to resolution. Missing checks add no position in this scenario. Each comparison starts over. No actual execution, queue position, or historical account access is assumed.

| Assumption | Conditional position | Net if YES | Net if NO |
| --- | ---: | ---: | ---: |
| Five-point width, carried size | 35 NO | −$33.86 | +$1.14 |
| Ten-point width, carried size | 25 YES | +$24.32 | −$0.68 |
| No fills | Flat | $0 | $0 |

A finished with [42,992 of 101,286 votes](https://results.aec.gov.au/31633/Website/HouseDivisionPage-31633-118.htm) in the final pair. The NO column applies under normal settlement. Choosing the width from this result would leak the answer.

## Did the moving forecast earn the difference?

At a five-point width the simple model, the first local probability held constant and the updated model all give the same price decisions and orders. Even the deliberately extreme diagnostic of treating the first quoted favorite as certain does the same.

In fact **any fixed YES probability from 0% up to, but excluding, 0.8836%** reproduces all 46 price decisions. Intersect each quote’s permitted probability range to get this interval. The binding 97¢ NO ask gives `1 − 0.97 − 0.04 × 0.97 × 0.03 − 0.02`. That quote lacked size. The interval describes the price screen, and the order list can stay unchanged beyond it.

A useful next test would estimate the uncertainty in the remaining share on separate elections, freeze it and measure **which orders change** on new dates. This count taught us something about individual places. It did not identify a gain from updating the trade.

[Compare a frozen forecast in Colombia](runoff.md) · [What a resting bid would have faced in Italy](referendum.md)

[Seoul turnout](seoul.md) · What historical evidence would justify paying 34¢?
