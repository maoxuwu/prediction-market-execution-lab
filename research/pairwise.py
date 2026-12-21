"""How much dependence between districts can an equal-chance test allow?"""

from argparse import ArgumentParser
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import accumulate
from math import comb

from research import counts, czech


@dataclass(frozen=True)
class Plan:
    weights: tuple[F, ...]
    variance: F


@dataclass(frozen=True)
class Reading:
    cap: F
    values: tuple[F, ...]

    @property
    def peak(self):
        return max(self.values)


def variance(weights, cap):
    """Upper bound under equal marginal probabilities and |correlation| <= cap."""
    return ((1 - cap) * sum(w * w for w in weights)
            + cap * sum(map(abs, weights)) ** 2) / 4


def plan(probabilities, cap):
    """Find the two cutoffs by increasing the number of active positions."""
    q = counts.probabilities(probabilities)
    if type(cap) not in (F, int) or not 0 <= cap <= 1:
        raise ValueError("Use a rational correlation limit between zero and one")
    cap = F(cap)
    low, high = min(q), max(q)
    if low == high:
        return Plan((F(),) * len(q), F())
    if cap == 1:
        # Divide each extreme group's total weight equally among its members.
        w = tuple((high - low) * (F(x == high, q.count(high)) - F(x == low, q.count(low)))
                  for x in q)
    else:
        ordered = sorted(q)
        bottom = list(accumulate(ordered, initial=F()))
        top = list(accumulate(reversed(ordered), initial=F()))
        left = right = 1
        while True:
            # Remove equal amounts from the two ends. The distance between
            # cutoffs is 4 * cap / (1 - cap) times this common amount.
            gap = top[right] / right - bottom[left] / left
            amount = gap / (F(1, left) + F(1, right) + 4 * cap / (1 - cap))
            lo = (bottom[left] + amount) / left
            hi = (top[right] - amount) / right
            if left + right == len(q):
                break
            if ordered[left] < lo:
                left += 1
            elif ordered[-right - 1] > hi:
                right += 1
            else:
                break
        w = tuple(4 * (x - min(hi, max(lo, x))) / (1 - cap) for x in q)
    return Plan(w, variance(w, cap))


def factor(prepared, results):
    """Retain a void position. Use the less favourable completion for it."""
    y = tuple(results)
    if (len(y) != len(prepared.weights) or y.count(None) > 1
            or any(v is not None and (type(v) is not int or v not in (0, 1)) for v in y)):
        raise ValueError("Expected one binary result per position with at most one void")
    value = 1 + sum(min(w, 0) if v is None else v * w for w, v in zip(prepared.weights, y))
    return max(F(), value) ** 2 / (1 + prepared.variance)


def mixture(factors):
    """Integrate the product of (1-s + s*T) over the same s for all elections."""
    coefficients = [F(1)]
    for n, value in enumerate(factors, 1):
        if type(value) not in (int, F) or value < 0:
            raise ValueError("Need exact nonnegative factors")
        # Coefficient j multiplies s**j * (1 - s)**(n-j).
        coefficients = [x + y * value for x, y in zip(coefficients + [0], [0] + coefficients)]
        yield sum(c / comb(n, j) for j, c in enumerate(coefficients)) / (n + 1)


def elections(rows, omit=None):
    """Keep a four-election warm-up, including after omitting an entire year."""
    past = []
    for year, group in czech.elections(rows):
        if year == omit:
            continue
        races = [r for r in group if r.note != "partial"]
        if len(past) >= 4:
            forecasts = tuple(czech.forecast(past, r.lead) for r in races)
            yield year, forecasts, tuple(r.won for r in races)
        past.append(czech.history(races))


def evaluate(days, cap):
    def factors():
        for year, q, y in days:
            yield factor(plan(q, cap), y)
    values = tuple(mixture(factors()))
    if not values:
        raise ValueError("Need at least one test election")
    return Reading(F(cap), values)


def grid(days):
    days = tuple(days)
    return tuple(evaluate(days, F(i, 100)) for i in range(101))


def prefix(readings, threshold=160):
    """Stop at the first miss even if later factors rise again."""
    last = None
    for r in readings:
        if r.peak < threshold:
            break
        last = r.cap
    return last


def example():
    q = (0, F(1, 10), F(9, 10), 1)
    y = (0, 0, 0, 1)
    for cap in (F(), F(1, 2), F(2, 3), F(1)):
        daily = factor(plan(q, cap), y)
        yield cap, daily, tuple(mixture([daily] * 10))[-1]


def refits(rows, omitted):
    """Recompute for all fifteen omissions. Reuse the displayed 2020 grid."""
    return [(year, prefix(omitted if year == 2020 else grid(elections(rows, year))))
            for year in czech.YEARS]


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--svg", action="store_true", help="Print the chart as SVG")
    parser.add_argument("--refit", action="store_true", help="Omit each election and refit")
    args = parser.parse_args()
    rows = czech.load()
    full = grid(elections(rows))
    omitted = grid(elections(rows, 2020))
    if args.svg:
        from research.pairwise_chart import chart
        print(chart(full, omitted, refits(rows, omitted)))
        return
    print("Czech Senate    Final factor    Peak factor    Peak without 2020")
    for reading, shorter in zip(full, omitted):
        print(f"{float(reading.cap):12.2f} {float(reading.values[-1]):15.4f}"
              f" {float(reading.peak):14.4f} {float(shorter.peak):20.4f}")
    print("Last cap before first miss at 160")
    kept = prefix(full)
    print("All elections", f"{float(kept):.2f}" if kept is not None else "none")
    if args.refit:
        for year, cap in refits(rows, omitted):
            print("Without", year, f"{float(cap):.2f}" if cap is not None else "none")
    print("Four-position example")
    for cap, day, ten in example():
        print(f"{str(cap):>5} {str(day):>13} {float(ten):>10.2f}")


if __name__ == "__main__":
    main()
