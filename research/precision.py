"""How many forecasts and which score comparisons survive rounded reports?"""

import argparse
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product
from math import lcm

from .czech import HALF, History, Race, annual, elections, forecast, load, mean, replay


@dataclass(frozen=True)
class Report:
    year: int
    first: int
    second: int | None
    won: int | None
    note: str = "ordinary"


def display(v, scale):
    """Shares in units of 1/scale, with ties rounded up."""
    return int(scale * v + HALF)


def possible(v, radius, scale):
    first = display(v - radius, scale)
    last = display(v + radius, scale)
    return range(first, last + 1)


def reports(rows, scale):
    """Cover rounding uncertainty in the public six-decimal table."""
    if type(scale) is not int or scale not in (100, 1000):
        raise ValueError("Use whole percentages or one decimal place")
    menus = []
    for r in rows:
        if r.note == "partial":
            continue
        first = possible(r.lead, F(1, 2_000_000), scale)
        if r.won is None:
            second = [None]
        else:
            y = HALF + r.lead - r.threshold
            second = possible(y, F(1, 1_000_000), scale)
        menus.append([Report(r.year, a, b, r.won, r.note) for a, b in product(first, second)])
    yield from product(*menus)


def ends(mark, scale, side):
    """Keep strict endpoints just inside their cells on an eight-tick grid."""
    if type(scale) is not int or scale not in (100, 1000):
        raise ValueError("Invalid scale")
    if type(mark) is not int or not 0 <= mark <= scale:
        raise ValueError("Invalid printed share or scale")
    if side is not None and (type(side) is not int or side not in (0, 1)):
        raise ValueError("Invalid printed share or outcome")
    low = max(0, 8 * mark - 4)
    high = min(8 * scale, 8 * mark + 3)
    if side == 0:
        high = min(high, 4 * scale - 1)
    else:
        low = max(low, 4 * scale + 1)
        if side is None:
            high = min(high, 8 * scale - 1)
    if low > high:
        raise ValueError("Share inconsistent with first place or runoff result")
    return low, high


def cutoffs(group, scale):
    low, high = [], []
    wins = 0
    for r in group:
        if (r.second is None) != (r.won is None):
            raise ValueError("Outcome and runoff share must be present together")
        if r.won is None:
            continue
        a, b = ends(r.first, scale, None)
        c, d = ends(r.second, scale, r.won)
        low.append(4 * scale + a - d)
        high.append(4 * scale + b - c)
        wins += r.won
    return History(tuple(sorted(low)), wins), History(tuple(sorted(high)), wins)


def ranges(cards, scale):
    """Each target can reach its own extremes, possibly with different histories."""
    smaller, larger = [], []
    for year, group in elections(cards):
        if len(smaller) >= 4:
            h = forecast(smaller)
            frozen = []
            for r in group:
                x, y = ends(r.first, scale, None)
                frozen.append((forecast(larger, x), forecast(smaller, y), h))
            yield year, [(a, b, h, r.won) for (a, b, h), r in zip(frozen, group, strict=True)]
        low, high = cutoffs(group, scale)
        smaller.append(low)
        larger.append(high)


def summary(cards, scale):
    totals = []
    scored = fixed = 0
    for year, group in ranges(cards, scale):
        day = []
        for low, high, h, z in group:
            if z is None:
                continue
            scored += 1
            fixed += low == high
            worst = low if z else high
            best = high if z else low
            day.append(tuple((q - z) ** 2 - (h - z) ** 2 for q in (best, worst)))
        totals.append(tuple(map(mean, zip(*day))))
    lower, upper = map(mean, zip(*totals))
    return scored, fixed, lower, upper


def contrast(rows):
    return mean(r.change for r in annual(replay(rows)))


def counterexample(cards):
    """Search *after* seeing outcomes, then verify one shared history via replay."""
    scored = [r for r in cards if r.won is not None]
    sizes = Counter(r.year for r in scored)
    dates = sorted(sizes)
    k = {year: i for i, year in enumerate(dates)}

    # Use odd ticks for both x and y. Every threshold is even, so no equality here.
    def grid(mark, side):
        a, b = ends(mark, 100, side)
        return range(a | 1, b + 1, 2)

    xs = [grid(r.first, None) for r in scored]
    ys = [grid(r.second, r.won) for r in scored]
    x = [a[0] if r.won else a[-1] for a, r in zip(xs, scored, strict=True)]
    y = [a[len(a) // 2] for a in ys]
    cuts = [400 + u - v for u, v in zip(x, y, strict=True)]
    # Integer numerators for q keep comparisons of alternative moves exact.
    unit = lcm(*sizes.values())
    scale = unit * lcm(*range(2, len(dates) + 2))
    start = [scale // (k[r.year] + 2) for r in scored]
    past = [[j for j, s in enumerate(scored) if s.year < r.year] for r in scored]
    weight = [unit // sizes[r.year] for r in scored]

    def probability(i, lead):
        return start[i] + sum(start[i] // sizes[scored[j].year]
                              for j in past[i] if lead > cuts[j])

    def error(i, score):
        if k[scored[i].year] < 4:
            return 0
        return weight[i] * (score - scale * scored[i].won) ** 2

    scores = [probability(i, v) for i, v in enumerate(x)]
    order = sorted(range(len(scored)), key=lambda i: (
        scored[i].year, scored[i].first, scored[i].second, scored[i].won), reverse=True)
    # A witness suffices. These three passes do not certify a global maximum.
    for _ in range(3):
        for i in order:
            # Only later leads between the extreme thresholds can change their score.
            lo, hi = 400 + xs[i][0] - ys[i][-1], 400 + xs[i][-1] - ys[i][0]
            affected = [j for j, r in enumerate(scored)
                        if r.year > scored[i].year and lo < x[j] < hi]

            def bump(j, threshold):
                step = start[j] // sizes[scored[i].year]
                return step * ((x[j] > threshold) - (x[j] > cuts[i]))

            def gain(a, b):
                own = error(i, probability(i, a)) - error(i, scores[i])
                future = sum(error(j, scores[j] + bump(j, 400 + a - b)) - error(j, scores[j])
                             for j in affected)
                return own + future

            delta, a, b = max((gain(a, b), a, b) for a, b in product(xs[i], ys[i]))
            if delta > 0:
                for j in affected:
                    scores[j] += bump(j, 400 + a - b)
                x[i], y[i], cuts[i] = a, b, 400 + a - b
                scores[i] = probability(i, a)
    if any(score != probability(i, x[i]) for i, score in enumerate(scores)):
        raise ArithmeticError("Stale forecast after changing a historical share")

    alternatives = iter(zip(x, y, strict=True))
    rows = []
    for r in cards:
        if r.won is None:
            a = grid(r.first, None)[0]
            rows.append(Race(r.year, F(a, 800), None, "void"))
        else:
            a, b = next(alternatives)
            rows.append(Race(r.year, F(a, 800), F(400 + a - b, 800), r.note))
    verify(cards, rows)
    return rows


def verify(cards, rows):
    for r, s in zip(cards, rows, strict=True):
        if (r.year, r.note, r.first, r.won) != (s.year, s.note, display(s.lead, 100), s.won):
            raise ValueError("Different first-round report, source status or result")
        second = None if s.won is None else display(HALF + s.lead - s.threshold, 100)
        if second != r.second:
            raise ValueError("Different runoff report")


@dataclass(frozen=True)
class Bounds:
    variants: int
    n: int
    unique: int
    lower: F
    upper: F


def envelope(rows, scale):
    panel = [summary(cards, scale) for cards in reports(rows, scale)]
    n, fixed = panel[0][:2]
    if any(r[:2] != (n, fixed) for r in panel):
        raise ArithmeticError("Coverage or uniqueness varies by report")
    return Bounds(len(panel), n, fixed, min(r[2] for r in panel), max(r[3] for r in panel))


def study(rows=None, *, periods=False):
    if rows is None:
        rows = load()
    whole, = reports(rows, 100)
    original = contrast(rows)
    other_rows = counterexample(whole)
    alternative = contrast(other_rows)
    result = original, alternative, envelope(rows, 100), envelope(rows, 1000)
    if not periods:
        return result

    def split(history):
        scores = annual(replay(history))
        return tuple(mean(r.change for r in group) for group in (scores[:5], scores[5:]))

    return result, split(rows), split(other_rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--svg", action="store_true", help="Print the precision chart")
    args = parser.parse_args()
    result, archive_parts, alternative_parts = study(periods=True)
    original, alternative, whole, tenth = result
    if args.svg:
        from .precision_chart import chart
        print(chart(original, alternative, whole, tenth))
        return
    print("Change in Brier loss, lead model minus historical rate")
    print(f"Archived calculation   {float(original):+.8f}")
    print(f"Same whole percentages {float(alternative):+.8f}")
    print("                       2004–2012     2014–2024")
    for label, parts in [("Archive", archive_parts), ("Alternative", alternative_parts)]:
        print(f"{label:20} {float(parts[0]):+.8f}   {float(parts[1]):+.8f}")
    print("Decimals   Possible reports   Unique forecasts   Loss bounds")
    for digits, row in enumerate((whole, tenth)):
        print(f"{digits:8}   {row.variants:16}   {row.unique:5} / {row.n:<9}"
              f"  {float(row.lower):+.8f} to {float(row.upper):+.8f}")


if __name__ == "__main__":
    main()
