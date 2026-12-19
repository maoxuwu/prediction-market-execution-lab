# Would a 97.3¢ bid have been in the way?

[One-cent bids](cent-bids.md) · [What changed in Colombia?](runoff.md) · [Sources and rebuild](../research/data/README.md#italian-referendum) · [Tests](../tests/test_italy.py)

One order bought **12,873.52 YES shares at an average of 1.73¢** on an [Italian referendum](https://polymarket.com/event/italy-nordio-reform-referendum-passes). Its last price was about **3¢**. A trader willing to bid 97.3¢ for NO would care about that difference.

The trade was real. The competing bids below are hypothetical. I chose this episode after seeing the sweep. This is a test of how an execution argument can fail, with one outcome and no estimate of frequency.

```sh
python3 -m research.italy
```

## One order, two ways to match

A YES buyer can take an existing YES offer. A YES buyer and a NO buyer can also fund a $1 pair together. For the second route, someone bidding 97¢ for NO can face someone paying 3¢ for YES. A sell offer of YES at 3¢ is also economically equivalent to a 97¢ NO bid. Count each match once.

On 23 March 2026 at 15:57:31 UTC, a Polygon block recorded 37 matches in this purchase. A 38th log records the aggregate. Adding it as another execution would double the quantity. Nine of the matches were above **2¢** in YES terms. A screen on average price would miss all nine.

| NO equivalent | Resting NO buys | Resting YES sells | Combined shares | Displayed NO bid depth after |
| ---: | ---: | ---: | ---: | ---: |
| 98.0¢ | 2,833.87 | 536.10 | 3,369.97 | 0 |
| 97.9¢ | 200 | 0 | 200 | 0 |
| 97.2¢ | 0 | 43.83 | 43.83 | 0 |
| 97.1¢ | 200 | 0 | 200 | 0 |
| 97.0¢ | 200 | 933.926665 | 1,133.926665 | 654.77 |

The [15 price levels](../research/data/italy.json) provide a separate check. Replaying the archived depth changes from the preceding snapshot reconstructs the next image on both tokens. All 15 reductions line up with the economic matches to within **0.003335 shares in total**. The two tokens describe the same liquidity.

At 97¢ the flow reached the price, with 654.77 shares still visible. An order at the back could easily have missed. At 97.3¢, 1,377.756665 shares traded strictly below the bid in NO terms. Even restricting the comparison to resting NO buyers leaves 400 shares. That is evidence of price competition for five hypothetical shares, conditional on price priority, a valid resting order and unchanged opposing interest. We cannot tell if our bid would have filled.

## What would the count have justified?

The votes concern the [constitutional referendum](https://www.cortedicassazione.it/resources/cms/documents/MOD._40_REF.pdf). The contract paid NO. I kept that outcome out of the estimates. The first nonzero version in the selected [count mirror](https://github.com/ondata/referendum-download) was pushed at 15:35:14 UTC, 95 minutes after polls closed. This clock says when the mirror changed. TV, official feeds and other traders could have been earlier.

The 15:35:14 release supplies a forecast. The book failed the consistency screen at the first decision, so that opportunity stays unknown. Two decisions have prices. Both are conditional on the clock assumption below.

Consider the 15:46:48 update. With the estimated ballots left, YES needed **60.51%** of them. A regional projection put that share at **47.65%**. These are vote shares. To estimate the probability of winning, assume the remaining share is a normal variable centred on the projection, with a standard deviation of five percentage points, truncated to [0, 1]. Its probability of exceeding 60.51% is **0.503%**. The width is an assumption and matters much more than the number of decimals.

Wait 60 seconds. Look only at messages strictly earlier than one second before the decision. Bid for five NO shares, at least 1¢ below the best bid, in the 90–99¢ range. Choose the highest allowed price with more than 2¢ of expected surplus per share. Charge the stress cost `0.04 × price × (1 − price)`. Check that the bid is below the ask at the assumed one-second arrival. This check can disqualify a simulated resting order. The later ask plays no part in selecting the price.

Why wait for a seller? At the first priced arrival the NO ask was **99.1¢**. Even with a certain win, the most an immediate buyer could earn under this cost assumption was **0.8643¢** per share. At the regional estimate it was **0.3610¢**. Neither clears the 2¢ hurdle.

| Decision at 15:47:48 UTC | Estimated YES chance | Whole-cent bid | Tenth-cent bid | Flow strictly below the finer bid |
| --- | ---: | ---: | ---: | ---: |
| Project remaining votes by region | 0.503% | 97¢ | 97.3¢ | 1,377.76 |
| Apply the domestic share so far | 0.267% | 97¢ | 97.6¢ | 1,377.76 |
| Keep the preceding regional estimate | 6.218% | 91¢ | 91.4¢ | 0 |
| Use the market midpoint | 0.950% | 96¢ | 96.9¢ | 0 |

A 98¢ bid cannot clear the strict 2¢ hurdle even with perfect foresight and zero fees. A 97¢ bid is only touched. **The price grid changes the opportunity.** The simpler count reaches it too. Tenth-cent prices occur in the archive. The replay does not establish that the venue would have accepted our order.

One order occupies the only slot for ten minutes. The block time falls 582 seconds after the assumed arrival, 18 seconds before expiry. A one-minute lifetime misses. The 15:52:03 update cannot claim the same opportunity again. Remove the earlier decision, and the regional and simple estimates both bid 97.8¢ at the next one. Even the midpoint would bid 97.2¢. Widen the assumed uncertainty to ten percentage points and the regional rule misses the sweep.

**There is a clock problem.** In all 16,028 market records for the selected hour, the field documented as receipt precedes the field documented as source time. Requiring clean clocks leaves no usable records. The example orders by the later field, breaking ties with the earlier field and then file order. The depth change is stamped 15:57:27.670, 3.33 seconds before block time. That difference does not measure trading latency. No queue position, cancellation race or actual order arrival can be recovered.

## The probability that matters once someone trades with you

At 97.3¢ the all-in cost is $0.97405084 per share. Five shares earn **$0.12975** if NO wins and lose **$4.87025** if YES wins. No fill pays zero. One loss consumes roughly 37.5 wins.

Suppose a full fill is λ times as likely when YES eventually wins as when NO wins. With prior YES probability p, the probability of loss **given a fill** is

```text
p × λ / (1 − p + p × λ).
```

Under the regional estimate, λ of **1.183** consumes the cushion above 2¢. A full fill only needs to be about 18% more likely in losing scenarios to invalidate this order under the stated rule. At **5.266**, expected profit given a full fill reaches zero. These are thresholds. A single sweep cannot tell us λ. Partial fills would also require conditioning on size.

The next test needs preselected elections, both outcomes, the bids that received no flow, and receipt and order records that can separate a missed opportunity from an adverse fill. This example supports a narrower conclusion. Finer pricing can matter, and an apparent advantage over the midpoint can survive without a sophisticated vote model.

[Farrer by-election](farrer.md) · Holding the votes and quotes fixed, a wider error distribution flips the side.
