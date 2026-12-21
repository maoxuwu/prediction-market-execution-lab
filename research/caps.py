"""Can one result change the ranking of two probability caps?"""

from argparse import ArgumentParser
from dataclasses import dataclass, replace
from fractions import Fraction as F
from functools import lru_cache
from math import inf, log

from research.czech import elections, load, mean, replay


ONE = F(1)
NAMES = ("Lead", "Floor", "Cap at 1", "Smoothed cap")


def translate(values, target, cap):
    """Raise all values by a common shift subject to a cap and a target sum."""
    if not values or not 0 < cap <= 1 or any(x < 0 or x > cap for x in values):
        raise ValueError("Require probabilities at or below the cap")
    remaining = F(target) - sum(values)
    if remaining < 0 or target > len(values) * cap:
        raise ValueError("Target outside the attainable range")
    # Walk the knots in ascending order of available headroom.
    for n, room in zip(range(len(values), 0, -1), sorted(cap - x for x in values), strict=True):
        delta = remaining / n
        if delta <= room:
            result = tuple(min(cap, x + delta) for x in values)
            if sum(result) != target:
                raise ArithmeticError("Mean changed")
            return result
        remaining -= room
    raise ArithmeticError("No feasible shift")


@lru_cache(maxsize=1024)
def issue(q, h, k):
    """Only the two sets of forecasts and the number of training dates enter."""
    if type(k) is not int or k < 4:
        raise ValueError("Four training elections required")
    cap = F(k + 1, k + 2)
    if not 0 < h <= cap or any(x <= 0 or x > cap for x in q):
        raise ValueError("Forecasts outside the smoothed support")
    floor = tuple(max(h, x) for x in q)
    total = sum(floor)
    return q, floor, translate(q, total, ONE), translate(q, total, cap)


@dataclass(frozen=True)
class Batch:
    year: int
    forecasts: tuple[tuple[F, ...], ...]
    outcomes: tuple[int | None, ...]

    def valid(self, column):
        return [(x, t) for x, t in zip(self.forecasts[column], self.outcomes, strict=True)
                if t is not None]

    def brier(self, column):
        return mean((x - t) ** 2 for x, t in self.valid(column))

    def log_loss(self, column):
        probabilities = [x if t else 1 - x for x, t in self.valid(column)]
        return -sum(log(p) for p in probabilities) / len(probabilities) if all(probabilities) else inf

    def difference(self, labels=None):
        return difference(self.forecasts[2], self.forecasts[3],
                          self.outcomes if labels is None else labels)


@lru_cache(maxsize=2048)
def difference(first, second, labels):
    return mean((a - b) * (a + b - 2 * z)
                for a, b, z in zip(first, second, labels, strict=True) if z is not None)


def fit(rows):
    days = []
    for k, (year, batch) in enumerate(elections(replay(rows)), start=4):
        h, = {x.h for x in batch}
        issued = issue(tuple(x.q for x in batch), h, k)
        days.append(Batch(year, issued, tuple(x.won for x in batch)))
    return tuple(days)


def variants(rows):
    """Revisit the two archive decisions separately, with chronological refits."""
    partial = [replace(r, note="ordinary") if r.note == "partial" else r for r in rows]
    clean = [r for r in rows if r.note != "disputed"]
    return fit(partial), fit(clean)


def gap(days):
    return mean(row.difference() for row in days)


@dataclass(frozen=True)
class Change:
    year: int
    score_only: F
    refit: F
    training_only: F
    infinite: bool


def reflect(row, perturbation=F()):
    """Invert the final two-person share. Hold the first-round share fixed."""
    if row.threshold is None or row.note == "partial":
        raise ValueError("Use a valid training or scoring record")
    changed = replace(row, threshold=2 * row.lead - row.threshold + perturbation)
    if changed.won == row.won:
        raise ValueError("The outcome must switch")
    return changed


def experiment(rows, old, i, perturbation=F()):
    changed = list(rows)
    changed[i] = reflect(rows[i], perturbation)
    new = fit(changed)
    frozen, later = [], []
    for prior, revised in zip(old, new, strict=True):
        if prior.year != revised.year:
            raise ArithmeticError("Coverage changed")
        if prior.year <= rows[i].year and prior.forecasts != revised.forecasts:
            raise ArithmeticError("A result leaked into its forecast")
        if prior.year != rows[i].year and prior.outcomes != revised.outcomes:
            raise ArithmeticError("An unrelated outcome changed")
        frozen.append(prior.difference(revised.outcomes))
        later.append(revised.difference(prior.outcomes))
    result = Change(rows[i].year, mean(frozen), gap(new), mean(later),
                    any(p == 1 and not z for day in new for p, z in day.valid(2)))
    if result.refit + gap(old) != result.score_only + result.training_only:
        raise ArithmeticError("Direct and later effects do not add up")
    return result


def stress(rows, days):
    return [experiment(rows, days, i) for i, row in enumerate(rows)
            if row.note not in ("partial", "void")]


def close_calls(rows, days):
    # Six-place x and threshold g give at most 0.000002 error in x_new - (2*x - g).
    tests = {d.year for d in days}
    for i, row in enumerate(rows):
        if row.note in ("partial", "void"):
            continue
        threshold = reflect(row).threshold
        for future in rows:
            if future.year in tests and future.year > row.year:
                if abs(future.lead - threshold) <= F(2, 10**6):
                    yield i, future.year, future.lead - threshold


def reversals(base, values):
    return sum(base * x < 0 for x in values)


def show(days, changes):
    print("Brier and negative natural log loss, equal election weights")
    print("Rule                 Brier      Log    Issued at 1    Scored at 1")
    for j, name in enumerate(NAMES):
        brier = float(mean(b.brier(j) for b in days))
        log_loss = sum(b.log_loss(j) for b in days) / len(days)
        issued = sum(b.forecasts[j].count(1) for b in days)
        scored = sum(x == 1 for b in days for x, _ in b.valid(j))
        print(f"{name:<17} {brier:8.6f} {log_loss:8.6f} {issued:14} {scored:14}")
    base = gap(days)
    print(f"Cap at 1 minus smoothed cap, Brier difference {float(base):+.9f}")
    print(f"One reflected result at a time, {len(changes)} cases")
    for title, values in (("Scoring only", [t.score_only for t in changes]),
                          ("Training only", [t.training_only for t in changes]),
                          ("Score and refit", [t.refit for t in changes])):
        print(f"{title:<18} {float(min(values)):+.9f} to {float(max(values)):+.9f}"
              f"    {reversals(base, values):3} reversals")
    print("Infinite log loss after refitting", sum(c.infinite for c in changes))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--svg", action="store_true", help="Print the chart instead")
    args = parser.parse_args()
    rows = load()
    days = fit(rows)
    changes = stress(rows, days)
    if args.svg:
        from research.caps_chart import chart
        print(chart(gap(days), changes))
    else:
        show(days, changes)
        incomplete, reduced = variants(rows)
        print(f"Use the partial totals instead        {float(gap(incomplete)):+.9f}")
        print(f"Omit the three disputed contests     {float(gap(reduced)):+.9f}")
        for i, year, distance in close_calls(rows, days):
            if distance:
                raise ArithmeticError("Check the new rounding bounds")
            extremes = [experiment(rows, days, i, F(sign, 10**9)).refit for sign in (-1, 1)]
            print(f"{rows[i].year} to {year}, reflected tie, two sides",
                  *(f"{float(t):+.9f}" for t in extremes))


if __name__ == "__main__":
    main()
