# Should a buyer wait for a better offer?

In the [Seoul replay](seoul.md), an older forecast could buy two cents cheaper after 21 seconds. That example had a second chance. **What is the cost of waiting when the second chance never comes?**

In both election samples, a two-cent discount appeared more often after an offer jumped than at other wide spreads. Would a buyer with a **2.5¢ net edge per share** benefit from waiting? In a replay with one second of delay, waiting added **10.51¢** per intended five-share purchase in the first sample and cost **1.10¢** in the second. Every purchase the two policies had in common was cheaper after waiting in that second sample. Missed purchases changed the answer.

[Calculation](../research/waiting.py) · [Inputs and reconstruction](../research/data/README.md#election-offers) · [Tests](../tests/test_waiting.py) · [Back to the lab](../README.md)

```sh
python3 -m research.waiting
python3 -m research.waiting --by-hour
python3 -m research.waiting --edge 5 --fee .05
python3 -m research.waiting --check depth100
python3 -m research.waiting_size
```

## Decide before seeing the next price

Take the first hour after each scheduled election clock on Polymarket. At minutes 5, 10, …, 55, ask about buying each side separately. Require an offer from 5¢ to 90¢ and evidence of five shares at that price. A **jump** means a spread of at least 2¢ and an offer at least 2¢ above its level 30 seconds earlier. Compare it to the remaining spreads of at least 2¢ with a known earlier price. Narrow and unknown cases stay in the overall totals.

- **Now** tries once at the current offer.
- **Wait** checks each second through second 55. It tries once at the first offer at least 2¢ cheaper with enough size.
- **Deadline** follows Wait. Only if no attempt has been made may it try at second 55 at or below the original price.

Each attempt uses the offer seen at submission as its limit. One second later, check again for enough size at an offer no higher than that limit. Charge the later offer if it qualifies. A failed attempt ends the path. Both the source and recorder timestamps must precede each check. Price and size expire separately after 30 seconds. No qualifying arrival means zero purchase in the calculation. We cannot observe fills or how a real order would have changed the book.

## What did the jump predict?

| Sample | Scheduled side checks | Eligible | Wait qualifies after a jump | Wait qualifies at other wide spreads |
|---|---:|---:|---:|---:|
| US primaries, 5 dates | 9,152 | 144 | 8 / 16 | 16 / 116 |
| Other elections, 11 dates | 12,496 | 150 | 4 / 11 | 16 / 117 |

Only **four** primary dates and **two** challenge dates contribute jumps. Ten of the eleven challenge observations come from South Korea. Within that hour the contrast is 3/10 against 16/106. California supplies one jump and no wide control. Switzerland has a different clock and stays separate. These are repeated checks with shared news and possibly the same traders. A pooled fraction has limited evidence behind it.

The target itself moves. A 40¢ offer that jumps to 45¢ can fall to 43¢, count as a success and still cost more than it did 30 seconds ago. This comparison cannot identify a temporary liquidity shock or tell who was informed.

## What if the price is visible but size is unknown?

The 294 eligible checks above all start with evidence of five shares. Another **403** had an offer in range but no verifiable quantity. The archive never confirmed a positive quantity below five at those scheduled checks. A missing quantity could reflect a gap in our evidence even when a large order was available.

For this separate group, keep a ceiling at the original offer. Check every second for up to 55 seconds. At the first offer within the ceiling with five shares visible, try once at that offer. If the original price was 50¢ and the first verified offer is 47¢, an arrival at 49¢ fails. The submitted limit was 47¢.

| Sample | Unknown size | Tried | Still qualified after 1s | Also had a new size observation | Qualified after 5s instead |
|---|---:|---:|---:|---:|---:|
| US primaries | 237 | 57 | 52 | 6 | 45 |
| Other elections | 166 | 69 | 56 | 15 | 55 |

The one-second check has **108** qualifying arrivals. Only **21** have another supporting quantity observation strictly after submission. The original evidence can remain valid for up to 30 seconds. A second observation does not tell us who could have traded those shares.

Require a 2¢ discount as well as size and only 12 and 6 arrivals qualify at one second. Allow a 1¢ higher ceiling and the counts are 53 and 62. South Korea accounts for all six additional cases in the second sample on net. These are separate one-attempt policies, so a looser ceiling can trigger earlier and miss a later opportunity.

For a buyer who knows the size, waiting risks losing a purchase. For a buyer who only sees a price, the first question is whether any purchase can be supported by the record. There is no verified immediate cost in this group against which to measure savings.

[Counts by hour](../research/data/waiting_size.csv) · [Decision rule](../research/waiting_size.py) · [Boundary tests](../tests/test_waiting_size.py)

## Put a price on missing the trade

Assume the buyer already has a valuation. At the initial offer, let it exceed the cost including fees by **2.5¢ per share**. Keep that valuation fixed through the window. The scenario charges `p + 0.04p(1−p)` dollars per share. This isolates timing. The study has no evidence that the buyer actually has that edge.

| Wait versus Now after a jump | Both | Now only | Wait only | Neither | Wait minus Now per start |
|---|---:|---:|---:|---:|---:|
| Primaries | 7 | 7 | 1 | 1 | +10.51¢ |
| Challenge | 3 | 6 | 1 | 1 | −1.10¢ |

In the challenge, Wait saves $0.204 across the three common purchases. On its one additional purchase it gets another $0.300 of price improvement relative to the initial offer. But it misses a net five opportunities, each worth an assumed $0.125. The balance is **−$0.1215 across 11 starts**. The code also accounts for any improvement on purchases available only to Now.

![At a given edge the value of waiting falls as missed purchases become more costly. The break-even edges are 8.10 cents for the primaries and 2.01 cents for the challenge.](waiting.svg)

These crossing points describe the pooled histories. A higher edge raises the cost of missing a purchase. A lower edge can also mean the best action is to pass. A pairwise ranking cannot establish that either action beats cash.

## What breaks the result?

- **Allow a fallback.** On jumps, Deadline beats Now by 16.53¢ in the primaries. It adds one qualifying purchase to Wait in the challenge, bringing the difference from Now to just **+0.03¢** per start. Across *all* eligible checks, Wait trails Now by 5.45¢ and 8.62¢ respectively. Deadline trails by 0.42¢ and 4.61¢.
- **Change one observation.** One Hawaiʻi start contributes $1.36 of the $1.68 primary advantage. Removing it leaves +2.12¢ per remaining start.
- **Change arrival time.** In a California special election the offer moved from 75.2¢ to 2¢ and then 1.9¢ at successive checks. With zero delay, waiting saves $3.69 on five shares. With one second of delay, Now also gets the 2¢ offer in the replay. Waiting then saves about half a cent. The full challenge moves from +34.97¢ to −1.10¢. The initial bid was just 0.2¢. Assuming a valuation above that very wide offer is an extreme stress.
- **Require more shares.** For 20 shares the primary and challenge retain 11 and 9 jumps. The differences per five shares are +0.48¢ and +3.92¢. For 100 shares just 6 and 3 remain, at −4.92¢ and −12.50¢. Both the initial sample and the later opportunity change.
- **Require a new size observation after submission.** Neither sample retains a single common purchase. An unchanged display could still be available. Its age matters to the strength of the evidence.

The [first price break study](price-breaks.md) follows the same hours in the opposite direction. After an offer drops, how much of the saving comes from avoiding a purchase, and can a buyer sell the rebound?

There is a deeper assumption behind the price comparison. The asset might be cheaper because new information has reduced its value. A buyer who updates the valuation should recheck it when the offer falls. To measure that effect, hold the candidate, direction and decision clock fixed, then compare a frozen forecast with one using only the new information available at that clock. The [Colombia study](runoff.md) shows why such a control matters.
