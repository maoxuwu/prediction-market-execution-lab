# Sell the NO I hold or buy the other NO?

At 01:05:28.876 UTC on August 5, the two NO offers in Michigan's 13th District Democratic primary cost **100.5¢** together. A buyer starting from cash would pay more than the conditional minimum payout.

Suppose I already held 50 B NO. The bid for B NO was 97.3¢. Buying A NO at 2.5¢ would leave at least 97.5¢ per share at settlement after deducting the new purchase, before fees. **The spread on the position I already own changes the decision.** Selling releases cash now. Covering uses more cash.

## Replay the choice

Run these from the repository root with Python 3.10+.

```sh
python3 -m research.exits --event mi-13-democratic-primary-winner
python3 -m research.exits --top-only
python3 -m research.exits --delay-ms 1000
python3 -m research.exits --delay-ms 1000 --max-age-ms 2000
```

Use the same [56 primary races and two candidates per race](pair-windows.md). A and B rank first and second by prior volume-weighted YES price. Consider both starting positions separately. I did not reconstruct who held them or what they paid.

Assume normal settlement and at most one YES. Two equal NO positions pay at least a dollar per pair, or two dollars if neither wins. If both can win, the floor disappears. A void needs separate treatment. Assume no [early conversion](https://docs.polymarket.com/concepts/negative-risk). Use an illustrative [fee](https://docs.polymarket.com/trading/fees) of `f(p) = 0.05 p (1 − p)` in dollars per share at each matched price. The [fee check](#does-the-fee-model-change-the-choice) below tests a different rule against historical trade records.

With bid `b` on the holding and ask `a` on the other NO, compare two amounts per share.

- Sell now and receive `b − f(b)`.
- Buy the other NO and retain a conditional minimum of `1 − a − f(a)`.

Their difference, cover minus sale, is `(1 − a − b) × (1 − 0.05 (a − b))`. Before fees, this equals the two-ask discount to a dollar **plus the held contract's spread**. The original purchase cost cancels. Either choice could still lose money.

## What could I see a quarter second later?

Take the first instant per position with at least **0.1¢** of net improvement and 50 shares visible on both best levels, with quotes and sizes at most one second old. Of 112 hypothetical positions, 67 qualified across 41 races. In 60 of those 67, the two asks summed to more than a dollar.

Keep both original price limits. At each delay, count a route only if recent levels within its limit account for all 50 shares. Clip the last level. The last column averages only positions with both routes supported.

| Delay | Both | Sale only | Cover only | Neither | Cover minus sale |
|---|---:|---:|---:|---:|---:|
| 0 ms | 67 | 0 | 0 | 0 | +1.3327¢ |
| 250 ms | 52 | 5 | 6 | 4 | +1.0824¢ |
| 500 ms | 47 | 8 | 6 | 6 | +1.1531¢ |
| 1,000 ms | 15 | 34 | 10 | 8 | +1.3895¢ |

Two examples at 250 ms show why the best price alone can mislead.

- **Michigan 13, holding B NO.** Only 10 shares showed at 2.3¢. Another 45 showed at 2.4¢. Taking 10 and 40 gives a 2.38¢ average. After fees the conditional recovery is 97.504¢ versus 97.169¢ from selling.
- **Colorado Democratic governor primary, holding B NO.** The 83¢ sale bid improved. Selling 20 at 85¢ and 30 at 84¢ beats buying the other NO at 16¢. The difference flipped from +1.0335¢ to −0.4138¢.

Counting only the best level reduces 52 to 43. Requiring both initial amounts to reach one dollar (`--min-dollar`) leaves 45 of 58 at 250 ms. This is a sensitivity check. Actual [order constraints](https://docs.polymarket.com/trading/orders/create) can vary. At one second, merely allowing two-second-old evidence raises 15 to 51. An old size may have stayed there or disappeared. The archive cannot settle that question.

## How fragile is the comparison?

Covering looks better in **51 of 52** common cases across 38 races at 250 ms. Summing 50 shares per case adds **\$28.14** to the conditional floors while tying up **\$2,571.86** in new purchases and forgone sale proceeds. One missed cover can overwhelm the entire difference.

Suppose that Michigan cover gets a confirmed zero fill, with no fallback, while the hypothetical sale still fills. The old NO alone has a minimum payout of zero. Subtracting `50 × $0.97503833` from the sum takes it to **−\$20.61**. A [missing acknowledgement](experiments.md#when-the-reply-goes-missing) would leave the fill unresolved.

These are separate inventory scenarios. The sum compares minimum recoveries under assumptions about fills. It gives neither a portfolio return nor a probability of success. The common cases change with delay. Archive timestamps measure elapsed feed time. Local latency, queue priority, market impact and funding costs remain unknown.

## What happens to the holding when an order fails?

```sh
python3 -m research.exits --stress
python3 -m research.exits --stress --event mi-07-democratic-primary-winner
python3 -m research.exits --stress --delay-ms 1000
```

Keep all 67 positions. For this stress test assume a full fill wherever the archive supports one and a **confirmed zero fill** everywhere else. Make no second attempt. An unsuccessful order leaves the original NO in the account. A real gap in the archive tells us nothing conclusive about a fill.

Consider just the **A NO** position in Michigan 7 at 250 ms. Only 9.97 shares showed at the 2¢ sale limit. The other NO offered 25.2 shares at 97.7¢ and enough at 97.8¢ to finish. Including the assumed fee, buying 50 costs \$48.93. The failed seller still owns 50 A NO.

| Winner | Sale attempt, dollars | Cover attempt, dollars | Cover minus sale |
|---|---:|---:|---:|
| A | 0 | 1.07 | +1.07 |
| B | 50 | 1.07 | −48.93 |
| Someone else | 50 | 51.07 | +1.07 |

The cover raises the minimum by \$1.07, yet it can leave the holder **\$48.93 worse off**. To measure downside relative to selling, subtract the two recoveries under each *same* winner first, then take the smallest difference.

For each race, add its hypothetical positions before taking a minimum. Allow a separate winner in each race. Here are the totals in dollars, with the same fee and timing rules as above.

| Delay | Sum of separate floor differences | Difference of floors grouped by race | Worst difference under common results |
|---|---:|---:|---:|
| 0 ms | +44.65 | +44.65 | +44.65 |
| 250 ms | +86.65 | +86.65 | −213.35 |
| 500 ms | −6.46 | −6.46 | −206.46 |
| 1,000 ms | −594.56 | −194.56 | −744.56 |

At 250 ms the six cover-only positions are in six different races. Each missed sale can leave a winning NO worth \$50. That accounts for the entire \$300 gap between the last two columns. At one second even the first two columns diverge. For example, in the Colorado Republican governor primary both covers miss. The two original NOs together still pay at least \$50, although each in isolation can pay zero.

These are stress scenarios over a fixed list of positions. There is no claim that one trader held the list, could use every quote, or faced those fill outcomes. The calculation needs no probabilities or knowledge of the actual winners.

## When could the cash come back?

The cash comparison above stops before conversion. The [catalogue check](../research/data/README.md#checking-the-contract-groups) puts both candidates in the same negative-risk group in all 56 races. The [adapter](https://github.com/Polymarket/neg-risk-ctf-adapter/blob/f78b35b0863b4308a431ca307d06f49b2ea65e78/src/NegRiskAdapter.sol#L297-L322) can exchange two distinct NOs for one unit of collateral and YES on each remaining outcome, before conversion costs. The [collateral wrapper](https://github.com/Polymarket/ctf-exchange-v2/blob/ccc0596074f4dfd62c944fbca4de252893b82b4b/src/adapters/NegRiskCtfCollateralAdapter.sol) handles the proceeds. The cash commitment need only last until the proceeds are usable if conversion succeeds.

There is another order of operations. At zero conversion cost, converting B NO first yields A YES and the other remaining YES positions. Selling A YES at the complementary bid gives the same cash as buying A NO and converting the pair. The mirrored prices represent one pool of liquidity. Counting both would double it.

A [historical check of the adapter](../research/data/README.md#historical-conversion-fee) puts the **proportional conversion fee at zero in all 56 groups** before their observation windows. This is separate from the trading fee on the bid or ask. The check leaves actual conversions during these windows and the time to reuse proceeds unknown.

In Michigan, valuing the remaining YES at zero leaves just **16.76¢ across 50 shares** over a direct sale. A fixed cost of 25¢ for this conversion would erase that advantage. At 25¢ each, the 52 common cases together would retain \$15.14 of the \$28.14 difference, assuming every order and conversion completes. The fixed cost is a stress assumption.

[Inspect the compact data, credits and reconstruction](../research/data/README.md#selling-or-covering-an-existing-no) · [Read the replay](../research/exits.py) · [Check the tests](../tests/test_exits.py)

## Does the fee model change the choice?

At **250 ms**, repricing the same 52 paired routes changed the average edge of covering from **1.0824¢ to 1.0802¢ per share**. The largest change for one position was 0.0477¢. Losing the bid or the offer mattered much more here.

Why change the calculation? Take a deliberately wide example. One buyer takes 25 shares at 20¢ and another 25 at 80¢. At a coefficient of 0.04, applying the curve to each price gives a total fee of 32¢. Applying it once to the 50¢ average gives **50¢**. For a common principal before rounding, the difference is the coefficient times total shares times the quantity-weighted variance of the prices.

I checked the [five election mornings](repeat-fills.md) in the Polymarket V2 archive. For each incoming summary I compared the fee field with `0.04 × shares × p × (1 − p)`, using its own average price and rounding down to the nearest \$0.00001. **103,427 of 105,945** matched exactly. Calculating at each maker price, adding up and rounding once gave **91,511** exact matches.

- In 5,356 cases the principal reconciled exactly and the two unrounded estimates differed by more than \$0.0001. The recorded fee was closer to the average-price estimate in all 5,356. This comparison uses one incoming summary at a time. A larger order can span several summaries.
- With a zero builder field, 96,458 of 96,466 incoming fees matched. The other eight were lower by \$0.00001 each. All 2,510 fees above the estimate had a nonzero builder field. So did all 1,063 positive fee fields on 195,032 maker legs. [Builder fees](https://docs.polymarket.com/programs/builders/fees) can apply to both sides. A flag alone cannot tell us what a particular trader paid after rebates.

The [November 20 fee change](https://docs.polymarket.com/changelog/predictions) came after these observations. I selected the formula after inspecting earlier data, including August 4. This is a historical check on one set of markets. For the sensitivity test I kept all original triggers, limits and levels, then priced each full 50-share basket as one incoming match without extra charges. The fee sample cannot establish the terms or the number of matches for those hypothetical sales and covers.

Run `python3 -m research.match_fees` to check the [aggregate counts and all four delays](../research/data/README.md#fees-by-match).
