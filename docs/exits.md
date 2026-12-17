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

Assume normal settlement and at most one YES. Two equal NO positions pay at least a dollar per pair, or two dollars if neither wins. If both can win, the floor disappears. A void needs separate treatment. Assume no [early conversion](https://docs.polymarket.com/concepts/negative-risk). Use an illustrative [fee](https://docs.polymarket.com/trading/fees) of `f(p) = 0.05 p (1 − p)` in dollars per share at each matched price. Historical rates and rounding remain unverified.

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

[Inspect the compact data, credits and reconstruction](../research/data/README.md#selling-or-covering-an-existing-no) · [Read the replay](../research/exits.py) · [Check the tests](../tests/test_exits.py)
