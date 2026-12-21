"""Equal win rates and equally likely winner lists are different assumptions."""

from argparse import ArgumentParser
from dataclasses import dataclass
from fractions import Fraction as F
from math import comb, prod

from research import counts, czech


@dataclass(frozen=True)
class Plan:
    q: tuple[F, ...]
    mean: tuple[F, ...]
    size: int
    required: F
    maximum: F
    contrast: tuple[F, ...]


@dataclass(frozen=True)
class Reading:
    year: int
    plan: Plan
    low: F
    high: F
    contrast: F


def prepare(probabilities):
    """Precompute every count and the exact equal-chance divisor using forecasts alone."""
    q = counts.probabilities(probabilities)
    if min(q) == 0 or max(q) == 1:
        raise ValueError("Use probabilities strictly between zero and one")
    n = len(q)
    coefficients, _ = counts.convolve(q)
    # Dividing by the constant coefficient converts the count polynomial
    # into the elementary symmetric sums of the odds.
    mean = tuple(F(v, coefficients[0] * comb(n, k)) for k, v in enumerate(coefficients))

    total = mean[n]
    # The optimal coin toss uses a prefix and its complement. See docs/complements.md.
    high = required = maximum = F(1)
    size = 0
    for k, p in enumerate(sorted(q, reverse=True), 1):
        high *= p / (1 - p)
        score = high / mean[k]
        other = (total / high) / mean[n - k]
        maximum = max(maximum, score)
        if (score + other) / 2 > required:
            size, required = k, (score + other) / 2

    # Give each end group the same total weight, even at ties.
    lo, hi = min(q), max(q)
    c = (hi - lo) / (min(hi, 1 - lo) + min(lo, 1 - hi))
    left, right = q.count(lo), q.count(hi)
    weights = tuple(c * (F(x == hi, right) - F(x == lo, left)) for x in q)
    return Plan(q, mean, size, required, maximum, weights)


def divisor(plan, common=None):
    """Largest expected score under equal marginal win probabilities."""
    if common is None:
        return plan.required
    if type(common) not in (int, F) or not 0 <= common <= 1:
        raise ValueError("Use an integer or Fraction from zero to one")
    return 1 + 2 * min(common, 1 - common) * (plan.required - 1)


def factors(plan, results):
    """Return score and contrast for a complete list."""
    y = tuple(results)
    if len(y) != len(plan.q) or any(type(v) is not int or v not in (0, 1) for v in y):
        raise ValueError("One binary result per forecast required")
    selected = prod((p / (1 - p) for p, v in zip(plan.q, y) if v), start=F(1))
    contrast = F(1) + sum(w for w, v in zip(plan.contrast, y) if v)
    return selected / plan.mean[sum(y)], contrast


def observe(year, plan, results):
    """The panel contains at most one void per election. Keep its forecast."""
    y = tuple(results)
    if y.count(None) > 1:
        raise ValueError("Only a single void is supported")
    fills = (0, 1) if None in y else (0,)
    values = [factors(plan, (fill if t is None else t for t in y)) for fill in fills]
    scores, contrasts = zip(*values)
    return Reading(year, plan, min(scores), max(scores), min(contrasts))


def replay(rows):
    past = []
    for year, group in czech.elections(rows):
        races = [r for r in group if r.note != "partial"]
        if len(past) >= 4:
            plan = prepare(czech.forecast(past, r.lead) for r in races)
            yield observe(year, plan, [r.won for r in races])
        past.append(czech.history(races))


def paths(readings):
    """Return the year and five cumulative products, each starting at one."""
    uniform = best_fill = adjusted = safe = contrast = F(1)
    for day in readings:
        uniform *= day.low
        best_fill *= day.high
        adjusted *= day.low / divisor(day.plan)
        safe *= day.low / day.plan.maximum
        contrast *= day.contrast
        yield day.year, uniform, best_fill, adjusted, safe, contrast


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--svg", action="store_true", help="Print the chart as SVG")
    args = parser.parse_args()
    readings = list(replay(czech.load()))
    series = list(paths(readings))
    if args.svg:
        from research.exchange_chart import chart
        print(chart(series))
        return
    print("Year   n   k*   Exact divisor   Score low   Score high   Contrast")
    for day in readings:
        plan = day.plan
        print(f"{day.year}  {len(plan.q):2}  {plan.size:3}  {float(plan.required):14.4f}"
              f"  {float(day.low):10.4f}  {float(day.high):11.4f}  {float(day.contrast):9.4f}")
    print("Cumulative values")
    labels = ("Uniform lists", "Uniform, other fill", "Equal chances",
              "Rescaled by maximum", "Contrast")
    for name, value in zip(labels, series[-1][1:], strict=True):
        print(f"{name:22} {float(value):.12g}")


if __name__ == "__main__":
    main()
