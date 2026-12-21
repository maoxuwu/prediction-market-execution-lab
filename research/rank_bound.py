"""A checkable upper bound when whole percentages and rank comparisons survive."""

from collections import Counter, defaultdict
from itertools import groupby
from math import lcm

from .precision import ranges
from .rank_flow import maximize


def intervals(card):
    """Infimum and supremum in half-percentage points. Equality matters in replay."""
    low = max(100, 2 * card.first - 1)
    high = min(200, 2 * card.first + 1)
    if low >= high or (card.second is None) != (card.won is None):
        raise ValueError("Invalid first round or missing result")
    if card.won is None:
        return (low, high), None
    left = max(100 if card.won else 0, 2 * card.second - 1)
    right = min(200 if card.won else 100, 2 * card.second + 1)
    if left >= right:
        raise ValueError("No compatible runoff")
    return (low, high), (left, right)


def comparisons(cards, cap, *, initial=False):
    """Adjacent pairs in the supplied rank list. Only first-round ranks and reports enter."""
    if cap is not None and (type(cap) is not int or cap < 0):
        raise ValueError("Use a nonnegative integer comparison cap")
    result = []
    for k, (_, group) in enumerate(groupby(range(len(cards)), key=lambda i: cards[i].year)):
        rows = list(group)
        if any(cards[i].first > cards[j].first for i, j in zip(rows, rows[1:])):
            raise ValueError("Rank list conflicts with printed first round")
        ties = [list(g) for _, g in groupby(rows, key=lambda i: cards[i].first)]
        ties.sort(key=lambda g: (-len(g), cards[g[0]].first))
        pairs = [(i, j) for g in ties for i, j in zip(g, g[1:])]
        if k < 4:
            if initial:
                result.extend(pairs)
        else:
            result.extend(pairs[:cap])
    return result


def ceiling(cards, order, ticks, prices, *, omit=None):
    """Maximize an upper estimate. Return its value and historical misses."""
    from fractions import Fraction as F

    if not (type(ticks) is int and ticks > 0):
        raise ValueError("Bad multiplier scale")
    counts = Counter(c.year for c in cards if c.won is not None)
    age = {year: k for k, year in enumerate(sorted(counts))}
    tests = [year for year in age if age[year] >= 4 and year != omit]
    if not tests:
        raise ValueError("Need a test election after four eligible dates")
    common = lcm(*counts.values())
    scale = common * lcm(*(age[y] + 2 for y in tests))
    unit = lcm(ticks, scale**2 * len(tests) * common)
    forecasts = iter(row for _, day in ranges(cards, 100) for row in day)
    base = 0
    gain, imply, costs = [], set(), []
    miss, events, bounds = {}, {}, {}
    left = dict(prices)

    def node():
        gain.append(0)
        return len(gain) - 1

    def at(key, cut):
        # Bit for value >= cut. Outside the interval this is a constant.
        a, b = bounds[key]
        if cut <= a:
            return True
        if cut >= b:
            return False
        if (key, cut) not in events:
            events[key, cut] = node()
        return events[key, cut]

    def require(u, v):
        if u is False or v is True:
            return
        if u is True or v is False:
            raise ArithmeticError("Empty display interval")
        imply.add((u, v))

    def reward(u, amount):
        nonlocal base
        if u is True:
            base += amount
        elif u is not False:
            gain[u] += amount

    # X is the first-round share and T is the historical cutoff. X - T
    # lies between the two runoff limits minus 100.
    for i, c in enumerate(cards):
        (a, b), runoff = intervals(c)
        bounds['X', i] = (a, b)
        if runoff is None:
            continue
        low, high = runoff
        x, t = ('X', i), ('T', i)
        first, last = 100 + a - high, 100 + b - low
        bounds[t] = (first, last)
        for k in range(first + 1, last):
            require(at(t, k + 1), at(t, k))
            require(at(t, k), at(x, k + low - 100))
            require(at(x, k + high - 100), at(t, k))

    for j, target in enumerate(cards):
        if age[target.year] < 4:
            continue
        lo, hi, h, z = next(forecasts)
        if z is None or target.year == omit:
            continue
        weight = unit // (scale**2 * len(tests) * counts[target.year])
        if any((p * scale).denominator != 1 for p in (lo, hi, h)):
            raise ArithmeticError("Insufficient scale")
        low, high, baseline = (int(p * scale) for p in (lo, hi, h))
        base += weight * ((high - z * scale)**2 - (baseline - z * scale)**2)
        a, b = bounds['X', j]
        parts = []
        for i, old in enumerate(cards):
            if old.year >= target.year or old.won is None:
                continue
            t = ('T', i)
            first, last = bounds[t]
            if last <= a or b <= first:
                continue
            bit = miss[i, j] = node()
            require(at(t, b), bit)
            require(bit, at(t, a))

            # For the cut at the printed centre, the binary quantity
            # miss + [X >= cut] - [T >= cut] is either zero or one.
            if (i, j) in left:
                price = left.pop((i, j)) * (unit // ticks)
                cut = 2 * target.first
                base -= min(0, price)
                reward(bit, price)
                reward(at(('X', j), cut), price)
                reward(at(t, cut), -price)

            mass = scale // (counts[old.year] * (age[target.year] + 2))
            gain[bit] += weight * mass * (2 * z * scale - low - high)
            costs.extend((u, bit, weight * mass * v) for u, v in parts)
            parts.append((bit, mass))
        if sum(m for _, m in parts) != high - low:
            raise ArithmeticError("Comparison weights changed")
    if left:
        raise ValueError("Certificate names a nonvariable comparison")

    # Carry order across a void row, which has a lead but no scored misses.
    predecessors = defaultdict(set)
    for i, j in sorted(order):
        if not i < j or (cards[i].year, cards[i].first) != (cards[j].year, cards[j].first):
            raise ValueError("Invalid within-cell order")
        predecessors[j].update({i}, predecessors[i])
        mid = 2 * cards[i].first
        require(at(('X', i), mid), at(('X', j), mid))
    for (i, j), bit in miss.items():
        for k in predecessors[j]:
            if (i, k) in miss:
                require(bit, miss[i, k])

    value, assignment = maximize(gain, imply, costs)
    if any(assignment[i] and not assignment[j] for i, j in imply):
        raise ArithmeticError("Order violation")
    return F(base + value, unit), {pair: assignment[node] for pair, node in miss.items()}
