"""How much can the cost of a wrong call vary between two periods?"""

from argparse import ArgumentParser
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product

from research.caps import fit
from research.czech import load


ZERO, ONE = F(0), F(1)
CASES = ((F(1, 2), F(1, 2)), (F(53, 100), F(53, 100)),
         (F(1, 2), F(53, 100)), (F(53, 100), F(1, 2)))


@dataclass(frozen=True)
class Interval:
    """A contribution to full-sample loss on [left, right)."""
    left: F
    right: F
    slope: F
    intercept: F

    def value(self, t):
        return self.slope * t + self.intercept


def curve(days, total):
    """Sum daily loss differences, scaled by the full number of elections."""
    if not days or len(days) > total:
        raise ValueError("Require a nonempty period within the sample")
    jumps = defaultdict(lambda: [ZERO, ZERO])
    for day in days:
        n = len(day.valid(0))
        if not n:
            raise ValueError("Every scored election needs a valid result")
        for q, r, y in zip(day.forecasts[0], day.forecasts[3], day.outcomes, strict=True):
            if not 0 <= q <= r <= 1:
                raise ValueError("Only upward changes are allowed")
            if y is None or q == r:
                continue
            w = F(1, n * total)
            for t, delta in ((q, w), (r, -w)):
                jumps[t][0] += delta
                jumps[t][1] -= y * delta
    pieces = []
    left = m = b = ZERO
    for t, (dm, db) in sorted(jumps.items()):
        if not (dm or db):
            continue
        if t > left:
            pieces.append(Interval(left, t, m, b))
        m, b = m + dm, b + db
        left = t
    if m or b:
        raise ArithmeticError("Unclosed interval")
    if left < 1:
        pieces.append(Interval(left, ONE, ZERO, ZERO))
    return tuple(pieces)


def loss(pieces, t):
    if not 0 <= t <= 1:
        raise ValueError("Expected a threshold in [0, 1]")
    if t == 1:
        return ZERO
    return next(p.value(t) for p in pieces if p.left <= t < p.right)


def supremum(pieces):
    # Include the point t = 1, where neither forecast calls a win.
    return max(ZERO, max(p.value(p.right) for p in pieces))


def infimum(first, second):
    """Infimum of |x-y| for a strictly positive sum. None if impossible."""
    best = None
    for a, b in product(first, second):
        if a.right > b.right:
            a, b = b, a
        # Both slopes are nonnegative. At width w approach a.right and
        # min(b.right, a.right + w) simultaneously, both from below.
        limit = a.value(a.right)
        if limit + b.value(b.right) <= 0:
            continue
        gap = max(ZERO, b.left - a.right)
        if b.slope:
            gap = max(gap, -(limit + b.value(a.right)) / b.slope)
        if best is None or gap < best:
            best = gap
    return best


def permitted(first, second, width):
    """Supremum of the loss gap with threshold spread at most width."""
    if not 0 <= width <= 1:
        raise ValueError("Require a width in [0, 1]")
    best = ZERO
    for a, b in product(first, second):
        if a.right > b.right:
            a, b = b, a
        high = min(b.right, a.right + width)
        if b.left < high:
            best = max(best, a.value(a.right) + b.value(high))
    return best


def periods(days, split):
    if not 0 < split < len(days):
        raise ValueError("A split must give two nonempty periods")
    return curve(days[:split], len(days)), curve(days[split:], len(days))


def show(days):
    n = len(days)
    first, second = periods(days, 5)
    print("Brier difference", f"{float(sum(d.brier(3) - d.brier(0) for d in days) / n):+.9f}")
    print("Largest loss increase at a shared threshold", supremum(curve(days, n)))
    print("Elections with some increase", sum(supremum(curve([d], 1)) > 0 for d in days), "of", n)
    print("2004-12  2014-24     First      Second       Total")
    for x, y in (*CASES, (F(5159, 10000), F(5291, 10000))):
        a, b = loss(first, x), loss(second, y)
        print(f"{float(x):.4f}   {float(y):.4f}   {float(a):+.6f}   "
              f"{float(b):+.6f}   {float(a+b):+.6f}")
    for j in range(1, n):
        gap = infimum(*periods(days, j))
        answer = "impossible" if gap is None else f"{float(gap):.9f}"
        print(f"Split after {days[j-1].year}, infimum {answer}")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--svg", action="store_true", help="Print the chart instead")
    args = parser.parse_args()
    days = fit(load())
    if args.svg:
        from research.cost_drift_chart import chart
        print(chart(*periods(days, 5)))
    else:
        show(days)


if __name__ == "__main__":
    main()
