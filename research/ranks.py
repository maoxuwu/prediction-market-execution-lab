"""Verify a worst-case history, then score it using the original forecast code."""

import argparse
import csv
from fractions import Fraction as F
from pathlib import Path

from .czech import HALF, Race, annual, load, mean, replay
from .precision import display, reports
from .rank_bound import ceiling, comparisons, intervals


def witness(cards, order, misses):
    """Find a single strict realization of the optimizer's comparison signs."""
    n = len(cards)
    # Rows 0..n-1 are X, rows n..2n-1 are T, and the final node is the origin.
    zero = 2 * n
    scale = zero + 2
    edges = []

    def between(i, j, a, b):
        # a < value[j] - value[i] < b. Demand positive clearance here.
        edges.append((i, j, b * scale - 1))
        edges.append((j, i, -a * scale - 1))

    for i, card in enumerate(cards):
        lead, result = intervals(card)
        between(zero, i, *lead)
        if result is not None:
            between(i + n, i, result[0] - 100, result[1] - 100)
    edges.extend((j, i, -1) for i, j in order)
    for (i, j), failed in misses.items():
        edges.append((i + n, j, -1) if failed else (j, i + n, -1))

    heights = [0] * (zero + 1)
    for _ in heights:
        changed = False
        for a, b, cap in edges:
            if heights[b] > heights[a] + cap:
                heights[b] = heights[a] + cap
                changed = True
        if not changed:
            break
    else:
        raise ValueError("No strict witness for this pattern")

    def point(i):
        return F(heights[i] - heights[zero], scale * 200)

    path = []
    for i, card in enumerate(cards):
        x, t = point(i), None if card.won is None else point(i + n)
        actual = Race(card.year, x, t, card.note)
        if display(x, 100) != card.first or actual.won != card.won:
            raise ArithmeticError("First report or outcome changed")
        if t is not None and display(HALF + x - t, 100) != card.second:
            raise ArithmeticError("Runoff report changed")
        path.append(actual)
    if any(path[i].lead >= path[j].lead for i, j in order):
        raise ArithmeticError("Lost a rank comparison")
    return path


def weights(rows, case):
    found = {}
    for label, i, j, value in rows:
        if label != case:
            continue
        pair = int(i), int(j)
        if pair in found or not int(value):
            raise ValueError("Duplicate or zero multiplier")
        found[pair] = int(value)
    if not found:
        raise ValueError("Unknown case")
    return found


CASES = (
    ("full", None, 10**13),
    ("nine", 9, 10**16),
    ("eight", 8, 10**17),
)


def audit(rows, table):
    kept = [r for r in rows if r.note != "partial"]
    for a, b in zip(kept, kept[1:]):
        if a.year > b.year or (a.year == b.year and b.lead - a.lead <= F(1, 1_000_000)):
            raise ValueError("The first-round order is ambiguous")
    cards, = reports(kept, 100)
    for case, cap, ticks in CASES:
        edges = comparisons(cards, cap, initial=cap is None)
        bound, misses = ceiling(cards, edges, ticks, weights(table, case))
        # In the limited cases the upper bound uses no training-date ranks.
        # Require the witness to satisfy even those additional comparisons.
        path = witness(cards, comparisons(cards, cap, initial=True), misses)
        scores = annual(replay(path))
        actual = mean(s.change for s in scores)
        if bound != actual:
            raise ArithmeticError("Upper bound and feasible score disagree")
        yield case, len(comparisons(cards, cap)), actual


def certificate():
    file = Path(__file__).with_name("data") / "rank_weights.csv"
    with file.open(encoding="ascii", newline="") as stream:
        rows = csv.reader(stream)
        if next(rows) != ["case", "source", "target", "units"]:
            raise ValueError("Unexpected columns")
        return list(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--svg", action="store_true", help="Print the verified chart")
    args = parser.parse_args()
    results = list(audit(load(), certificate()))
    if args.svg:
        from .rank_chart import chart
        print(chart(results), end="")
    else:
        for name, count, gap in results:
            print(f"{name:5}  {count:3} test-date pairs  {float(gap):+.12f}")
