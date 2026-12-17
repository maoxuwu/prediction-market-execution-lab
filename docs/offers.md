# Could I buy at the price of that trade?

[The resting bid](withdrawals.md) · [Data and reconstruction](../research/data/README.md#one-cent-offers)

A seller just traded at 1¢. If I wait a second, can I buy 50 shares that cheaply? A resting bid could have absorbed the sale. As a new buyer I need somebody **still offering** shares. Those are two different sides of the book.

In 13 election tokens with a reported sale at 1¢ or below, the best ask a second later confirmed 50 shares at the **reported price or better in zero cases**. Twelve asks were higher and one observation was inconclusive. One of the twelve still met a flat 1¢ budget. In New York's 13th district, token 409 printed at 0.1¢ and the later ask was 0.5¢.

## Start two clocks

Take the [June bid sample](withdrawals.md). In the first five UTC hours of the following day, before recorded settlement, look for two separate events on each token.

- **Sale** starts at the first `last_trade_price` message marked SELL at or below 1¢.
- **Offer** starts at the first consistent best ask at or below 1¢. Size is checked later.

Of 80 directions, 15 had no book partition. Among the 65 covered directions in 24 races, 11 triggered both clocks, two only the sale, two only the offer and 50 neither. The clocks need not start on the same move. Both Nevada sales came without a penny ask. The two Colorado governor offers below came without such a sale on their respective tokens.

The table uses **a 1¢ cap throughout**, a minimum of 50 shares at the best ask and an inclusive one-second age limit on both price and size. Unknown observations stay in the denominator.

| Elapsed | Shown after sale | Unknown | Shown after offer | Unknown |
| --- | ---: | ---: | ---: | ---: |
| 250 ms | 0/13 | 2 | 6/13 | 3 |
| 1 s | 1/13 | 2 | 7/13 | 3 |
| 5 s | 0/13 | 8 | 2/13 | 9 |
| 35 s | 1/13 | 5 | 1/13 | 10 |

Even on the same eleven tokens, one second gives 1 versus 6. This comparison measures how much the **choice of trigger** matters. It gives the offer clock an obvious mechanical advantage. Four of those six still rely on the size message at the trigger itself. Reduce the age limit from 1,000 to 999 ms and the full offer count falls from 7 to 3. No orders needed to move for that change.

## A price can outlast the size

Two claims tied to the same [Colorado primary](https://polymarket.com/event/colorado-governor-republican-primary-winner) show why it pays to keep two timestamps. Both first showed an ask of 1¢ on July 1 UTC.

| Token | First low ask | Last explicit size ≥50 before the first break | First break | First higher ask |
| --- | --- | --- | --- | --- |
| Marx YES (433) | 04:48:08.298 | 3,352.50 at +8.970 s | 16.50 at +11.848 s | +16.317 s |
| Kirkmeyer NO (434) | 04:48:11.615 | 725.53 at +7 ms | Higher ask at +44 ms | +44 ms |

A buyer looking at Marx YES after 12 seconds still sees a penny price. The displayed size is too small. Neither row establishes continuous availability between messages. Both are inside a [scheduled maintenance window](https://status.polymarket.com/cmr106wum01lo0ko6g4tsrcn7). The two Nevada reports also overlap [scheduled maintenance](https://status.polymarket.com/cmq6y39dm00ngqooxyno3394q). The notices alone cannot tell us whether a particular order would have been accepted.

## Change the assumptions

Run at the repository root with Python 3.10+. Each row gives the id from [bids.csv](../research/data/bids.csv), the last observed ask, and separate ages for the quote and size when available.

```sh
python3 -m research.offers
python3 -m research.offers --same-price
python3 -m research.offers --max-age-ms 999
python3 -m research.offers --delay-ms 12000
python3 -m research.offers --shares 100
```

This is a retrospective measurement exercise using [pmxt](https://archive.pmxt.dev/Polymarket/v2) data normalized by [Joseph3222](https://huggingface.co/datasets/Joseph3222/polymarket-orderbook). The question came from inspecting Colorado. Each list covers just seven races. A shown order can be gone before arrival. A missing update can leave a real order unconfirmed. The replay cannot establish fills, traders' information or returns.

[Next question](pair-windows.md) · If a trade needs two offers, how long can I see enough on both sides?
