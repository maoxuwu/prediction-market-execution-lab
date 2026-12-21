"""Compare two runoff share forecasts with two different, moment-matched priors."""

import argparse
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from math import lcm

from . import czech

HALF = F(1, 2)
SCALE = 10**18
EPS = F(1, 2_000_000)

# (half-width in percentage points, weight) for uniforms centred at 50%.
PEAK = ((50, F(1, 4)), (4, F(3, 5)), (44, F(3, 20)))
SHELF = ((50, F(1, 4)), (20, F(3, 4)))
PRIORS = (PEAK, SHELF)


def clip(x):
    return min(F(1), max(F(0), x))


def odds(x, first, second):
    """Apply the historical multiplier to the odds of a top-two vote share."""
    left = x * second * (1 - first)
    right = (1 - x) * first * (1 - second)
    return left / (left + right)


def grid(x):
    return (x.numerator * SCALE) // x.denominator


def intervals(prior):
    if not prior or sum(w for _, w in prior) != 1:
        raise ValueError("Prior weights must sum to one")
    for width, weight in prior:
        if type(width) is not int or not 0 < width <= 50 or type(weight) is not F or weight <= 0:
            raise ValueError("Need positive integral widths up to 50 and positive rational weights")
        r = F(width, 100)
        yield HALF - r, HALF + r, weight


def variance(prior):
    return sum(w * (b - a)**2 / 12 for a, b, w in intervals(prior))


@dataclass(frozen=True)
class Forecast:
    unit: int
    atoms: tuple[tuple[F, int], ...]

    @property
    def total(self):
        return 2 * self.unit + sum(w for _, w in self.atoms)

    def above(self, prior, cutoff=HALF):
        """Strict exceedance. The example and historical panel have no tie at half."""
        if not 0 <= cutoff <= 1:
            raise ValueError("Cutoff must be in [0, 1]")
        continuous = sum(w * clip((b - cutoff) / (b - a)) for a, b, w in intervals(prior))
        return (sum(w for p, w in self.atoms if p > cutoff) + 2 * self.unit * continuous) / self.total

    def moments(self, prior):
        total = self.total
        mean = (self.unit + sum(w * x for x, w in self.atoms)) / total
        second = (2 * self.unit * (variance(prior) + HALF**2)
                  + sum(w * x**2 for x, w in self.atoms)) / total
        return mean, second - mean**2


def issue(past, x, *, rounded=False):
    """Accept only earlier valid pairs and one first-round lead. Do not pass its result."""
    if len(past) < 4 or not all(past) or type(x) is not F or not HALF < x < 1:
        raise ValueError("Need four nonempty dates and an interior leading share")
    size = lcm(*map(len, past))
    shifts, ratios = [], []
    error = 0
    for day in past:
        weight = size // len(day)
        for a, b in day:
            if type(a) is not F or type(b) is not F or not HALF < a < 1 or not 0 <= b <= 1:
                raise ValueError("Invalid historical pair")
            shifted = clip(x + b - a)
            ratio = odds(x, a, b)
            shifts.append((shifted, weight))
            ratios.append((ratio, weight))
            if rounded:
                if x + EPS >= 1 or a + EPS >= 1:
                    raise ValueError("Rounding interval touches a singular endpoint")
                lo = odds(x - EPS, a + EPS, clip(b - 2 * EPS))
                hi = odds(x + EPS, a - EPS, clip(b + 2 * EPS))
                move = max(ratio - lo, hi - ratio)
                # Round the transport bound up, without multiplying huge denominators.
                error += weight * (-grid(-move) + grid(2 * EPS))
    pair = Forecast(size, tuple(shifts)), Forecast(size, tuple(ratios))
    radius = F(2 * error, SCALE * pair[0].total) + 4 * EPS * int(rounded) + F(6, SCALE)
    return pair, radius


@lru_cache(maxsize=8)
def changes(prior):
    """Changes in the prior density on an integer position scale."""
    parts = [(grid(a), grid(b), w / (b - a)) for a, b, w in intervals(prior)]
    unit = lcm(*(s.denominator for _, _, s in parts))
    slopes = Counter({0: 0, SCALE: 0})
    for a, b, slope in parts:
        slopes[a] += int(unit * slope)
        slopes[b] -= int(unit * slope)
    return unit, dict(slopes)


def score(forecast, y, prior):
    """Integrate squared CDF error. Positions are rounded down by less than 10^-18."""
    if type(y) is not F or not 0 <= y <= 1:
        raise ValueError("Need a rational result in [0, 1]")
    den = forecast.total
    unit, slopes = changes(prior)
    jumps = Counter()
    for p, w in forecast.atoms:
        jumps[grid(p)] += w
    jumps[grid(y)] -= den
    left = slope = residual = total = 0
    for x in sorted(set(slopes) | jumps.keys()):
        right_value = residual + (x - left) * slope
        # Mean square of a straight line with endpoint values u and v.
        total += (x - left) * (residual**2 + residual * right_value + right_value**2)
        residual = right_value + jumps[x] * unit * SCALE
        slope += 2 * forecast.unit * slopes.get(x, 0)
        left = x
    if slope or residual:
        raise ArithmeticError("CDF failed to end at one")
    return F(total, 3 * SCALE * (den * unit * SCALE)**2)


def gap(pair, y, prior):
    shifted, ratio = pair
    return score(ratio, y, prior) - score(shifted, y, prior)


def example():
    past = (((F(7, 10), F(7, 20)),),) * 4
    return issue(past, F(9, 10))[0], F(3, 5)


@dataclass(frozen=True)
class Election:
    year: int
    issued: int
    n: int
    peak: F
    shelf: F
    error: F


def replay(rows, *, drop_disputed=False):
    past = []
    totals = []
    for year, group in czech.elections(rows):
        current = [r for r in group if r.note != "partial"
                   and not (drop_disputed and r.note == "disputed")]
        batch = []
        if len(past) >= 4:
            batch = [issue(past, r.lead, rounded=True) for r in current]
        # Reveal the runoff only after issuing the complete batch.
        labels = [None if r.threshold is None else HALF + r.lead - r.threshold for r in current]
        if batch:
            live = [(pair, err, y) for (pair, err), y in zip(batch, labels, strict=True)
                    if y is not None]
            if live:
                averages = [czech.mean(gap(pair, y, p) for pair, _, y in live) for p in PRIORS]
                radius = czech.mean(err for _, err, _ in live)
                totals.append(Election(year, len(batch), len(live), *averages, radius))
        history = [(r.lead, y) for r, y in zip(current, labels, strict=True) if y is not None]
        if history:
            past.append(history)
    return totals


def overall(totals):
    return tuple(czech.mean(col) for col in zip(*[(d.peak, d.shelf, d.error) for d in totals]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--example", action="store_true", help="Show the one-race example")
    parser.add_argument("--drop-disputed", action="store_true", help="Remove three 2006 races and refit")
    parser.add_argument("--svg", action="store_true", help="Print the chart for the main replay")
    args = parser.parse_args()
    if args.example and (args.drop_disputed or args.svg) or args.svg and args.drop_disputed:
        parser.error("Choose one option at a time")
    if args.example:
        pair, y = example()
        print("Prior  P(win)  P(above 60%) by shift and odds  CRPS(odds) - CRPS(shift)")
        for label, prior in zip(("Peak", "Shelf"), PRIORS, strict=True):
            print(label, pair[0].above(prior), *(v.above(prior, y) for v in pair), gap(pair, y, prior))
        return
    dates = replay(czech.load(), drop_disputed=args.drop_disputed)
    if args.svg:
        from .shape_chart import chart
        print(chart(dates))
        return
    print("Year   Scored   Odds minus shift CRPS    Rounding radius")
    print("                Peak        Shelf")
    for d in dates:
        print(f"{d.year}   {d.n:>2}/{d.issued:<2}    {float(d.peak):+.8f} {float(d.shelf):+.8f}  {float(d.error):.8f}")
    print("Equal dates    ", *(f"{float(v):+.8f}" for v in overall(dates)))


if __name__ == "__main__":
    main()
