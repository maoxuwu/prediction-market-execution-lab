# From passive quotes to event-driven execution

My initial question in the Susquehanna Predictions Cup was whether a small automated trader could capture a displayed spread. I started with passive quotes on a simulated exchange and ended up spending much more time on three questions: what counted as a fill, which claims really offset each other, and what information was available when an order could actually reach the book.

This is my account of the competition. The strategy examples use independently invented inputs. The separate [clock study](clock.md) uses archived Lucyd testnet quotes and the [depth study](archive.md) takes a separately published external archive. None can verify the historical trades or measure the competition strategy's profitability.

## A print at my price

A passive order can be resting while someone else trades at a compatible price. The matching queue can put other orders ahead of mine. I kept quote acknowledgements, terminal order states and confirmed fills separate, then compared the time my quotes were resting with public activity. That changed the question from “was there a spread?” to “what evidence shows my order earned it?” Without queue-position evidence, the defensible answer for an expired, unfilled order is zero executed size.

After the competition I compared the two bids on the same question at the same time across [ten primary nights on Polymarket](thin-bids.md). A smaller displayed queue traded at its price slightly less often. When it did trade, the same match more often reached a lower price.

## What would have to happen for my bid to fill?

I studied how to get a small order filled near the best bid. That left a different trade largely untested. An urgent sale can reach a bid several levels down if better bids are withdrawn or exhausted. Three choices matter here. Where do I join the queue? Would I leave the bid up during news? How much could I afford if several related bids filled together?

Consider 100 hypothetical contracts that pay a dollar or zero. I give each a 60% chance of paying out, post a bid for three shares at 40¢ in each market and allow 0.5¢ per filled share for costs. I hold to settlement. Exactly 60 contracts pay out in each scenario.

| Shares filled per winning / losing contract | Shares bought | Shares paying out | Net per share bought |
| --- | ---: | ---: | ---: |
| 1 / 1 | 100 | 60 | +19.50¢ |
| 1 / 2 | 140 | 60 | +2.36¢ |
| 1 / 3 | 180 | 60 | −7.17¢ |

In the last row I pay \$72.90 and collect \$60. My forecast gets the overall frequency right, yet only a third of the shares I buy pay out. This is the risk of **adverse selection**. A seller might know more than I do. The arithmetic alone cannot tell me why they traded.

I would compare a bid at the best price, a deeper bid and sitting out at the same decision times, with the same cash limit. I would keep unfilled orders in the comparison and measure both the value at settlement and how much could be sold sooner. A trade below my proposed bid is evidence of selling pressure. To estimate my own fill I would also need to know when my order arrived, how much was ahead of it and whether it was still resting.

After the competition I [followed a single election trade through five prices](cent-bids.md) on Polymarket. I could see which bids it reached. To ask how a new bid might have fared, I compared two assumptions about queue position and checked the result on later elections.

## Buying the other side

Paired trades made the cost of an incomplete hedge visible. It matters whether the contracts cover every allowed outcome, whether both legs fit in one wallet and whether the second book still exists after the first fill. Two party-labelled election contracts can have different settlement criteria. A smaller request on the second leg can leave exposure even if both orders fill completely. Compare the [single-contract example](../README.md#run-the-experiment) with [two separate NO contracts](experiments.md#when-two-nos-are-a-hedge).

I measured inventory in units from the date of entry. A long-held unit that had never sold still occupied capital. Dropping it from the sample would make the apparent turnover faster. Recording normal exits, repairs and unsold inventory separately made this visible. I kept time spent offline in elapsed holding time because capital remained tied up throughout.

## What changed on election night

I compared external forecasts, market references and result reports with the exchange's own contract definitions and available depth. The important timestamp was when a specific version reached the strategy. An earlier timestamp inside a report tells a different story if the report arrived after the quote moved. Revised totals also needed their own history. I treated a second download of the same release as a repeated observation.

I initially thought small purchases meant that the quote had moved or too little was left to buy. Replaying a result-following entry changed my view. I used the local book received just before the order. At the best price it still offered several times the quantity purchased, and the account had cash available. The spending limit for that race set the order size. Later entries also drew on a cumulative strategy budget. Holding the sequence of books fixed and varying each limit separately showed how raising one limit could leave the other binding.

Other decisions faced different constraints. On an external price move, the local ask could already have moved beyond the rule's entry price by the time of confirmation. When I examined how much of a large directional holding I could close, the first price level covered only a fraction of it. An early exit also gave up a possible settlement payment. The account had enough cash for the purchases that followed at their observed prices and sizes even without the proceeds from those exits.

One change that affected entries was separating an external result report from a tradable quote. An external venue could stop quoting after settlement while a related local contract still traded. An early filter discarded the result along with the empty quote. The system checked the race, party and direction and recorded differences in settlement terms. Winning an election and taking office, for example, need not have the same outcome. The result was evidence to consider alongside the local book. For exits from result-following inventory the system separately checked FIFO cost and allowed for a fee before placing the offset.

The [public decision replay](decision-replay.md) uses a new fictional sequence of events to illustrate the budget comparison and a disappearing quote. Its outputs describe the example's assumptions.

## What I would test next

The first historical budget replay used the books for entries that actually traded. That selected sample cannot establish the value of relaxing a limit across the entire strategy. The [new synthetic study](identification.md) keeps even a candidate for which the baseline requests nothing. It shows why an unknown arrival book must be distinguished from an observed empty book.

The [external studies](clock.md) take a first step. They schedule one decision per round, separate the decision from arrival and test whether the original offers could explain the later price vector. A single exclusion defeats that model on the observed path. A test of strategy profitability would still need a genuine holdout, all candidate signals, a shared account and a credible execution model.

For the repricing rule I would compare confirmation delays on a held-out set of events. That requires a book at each proposed decision time. I would report how often such a book exists and how much the wallet could buy at its displayed prices. Where an intermediate book is missing, a later price cannot establish what an earlier order could have bought.

The competition system used persistent order records and account reconciliation to operate in a simulated venue. This public edition reconstructs selected methods offline. The competition account, historical competition feed, operational service and participant portfolios remain outside the repository. [Competition rules, section 14](https://predictionscup.com/rules/)
