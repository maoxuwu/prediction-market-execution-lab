"""Conditional permutations for a forecast that learns from earlier voting days."""

from argparse import ArgumentParser
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from math import comb, lcm, prod

from research import swiss


@dataclass(frozen=True)
class Day:
    sizes: tuple[int, ...]
    wins: tuple[int, ...]

    def __post_init__(self):
        if not self.sizes or len(self.sizes) != len(self.wins):
            raise ValueError("Give each group a count and an outcome total")
        if any(type(x) is not int for x in self.sizes + self.wins):
            raise ValueError("Counts must be integers")
        if sum(self.sizes) <= 0 or any(not 0 <= k <= n for n, k in zip(self.sizes, self.wins)):
            raise ValueError("Inconsistent counts")


def voting_days(cells):
    """Forget parliamentary advice. Summarise each form just once per date."""
    groups = ("mandatory", "optional", "initiative")
    buckets = defaultdict(lambda: [[0, 0] for _ in groups])
    for cell in cells:
        if not 1980 <= cell.day.year <= 2025:
            raise ValueError("Use dates in the published interval")
        pair = buckets[cell.day][groups.index(cell.form)]
        pair[0] += cell.proposals
        pair[1] += cell.adopted
    training, test = [], []
    previous = None
    for date, rows in sorted(buckets.items()):
        if date.year >= 2010 and previous and (date - previous).days <= 7:
            raise ValueError("This replay requires all earlier days to have matured")
        n, k = zip(*rows)
        (training if date.year < 2010 else test).append(Day(n, k))
        previous = date
    return training, test


def options(day):
    """All group allocations of the observed total, weighted by distinct subsets."""
    total = sum(day.wins)
    for values in product(*(range(n + 1) for n in day.sizes)):
        if sum(values) == total:
            yield values, prod(comb(n, k) for n, k in zip(day.sizes, values))


@dataclass(frozen=True)
class Calendar:
    # A unit is one past day's share. All arithmetic in loss() is integral.
    initial: tuple
    stages: tuple
    weights: tuple
    constant: int
    denominator: int

    @property
    def assignments(self):
        return self.constant * prod(map(sum, self.weights))

    def loss(self, path, *, refit=True):
        """Return the numerator of the equal-day mean squared error."""
        if len(path) != len(self.weights) or any(
                type(i) is not int or not 0 <= i < len(w) for i, w in zip(path, self.weights)):
            raise ValueError("Expected one choice per variable day")
        choices = (0, *path)
        state = list(self.initial)
        value = 0
        for slot, outcomes, parts in self.stages:
            wins = outcomes[choices[slot]]
            for i, n, den, factor, unit in parts:
                yes = wins[i]
                value += factor * (yes * (den - state[i])**2 + (n - yes) * state[i]**2)
                observed = outcomes[0][i]
                state[i] += (yes if refit else observed) * unit
        return value


def prepare(training, test):
    """Scale the exact Brier losses to one common denominator for every path."""
    if not test:
        raise ValueError("Empty evaluation")
    days = [*training, *test]
    groups = len(days[0].sizes)
    if any(len(row.sizes) != groups for row in days):
        raise ValueError("Give absent groups size zero")
    unit = lcm(*(n for row in days for n in row.sizes if n))
    counts = [2] * groups
    initial = [unit] * groups
    for row in training:
        for i, n in enumerate(row.sizes):
            if n:
                counts[i] += 1
                initial[i] += row.wins[i] * (unit // n)
    stages, weights = [], []
    scale = constant = 1
    for row in test:
        choices = sorted(options(row), key=lambda pair: pair[0] != row.wins)
        allocations, multiplicity = zip(*choices)
        if len(choices) == 1:
            constant *= multiplicity[0]
            slot = 0
        else:
            weights.append(multiplicity)
            slot = len(weights)
        parts = []
        for i, n in enumerate(row.sizes):
            if n:
                den = unit * counts[i]
                divisor = sum(row.sizes) * den**2
                scale = lcm(scale, divisor)
                parts.append((i, n, den, divisor, unit // n))
                counts[i] += 1
        stages.append((slot, allocations, parts))
    scaled = tuple((slot, choices, tuple((i, n, den, scale // d, step)
                                        for i, n, den, d, step in parts))
                   for slot, choices, parts in stages)
    return Calendar(tuple(initial), scaled, tuple(weights), constant, scale * len(test))


def effects(calendar, refit):
    """Rescore single and paired changes to recover the exact quadratic loss."""
    zero = [0] * len(calendar.weights)
    original = calendar.loss(zero)

    def difference(*edits):
        path = zero.copy()
        for index, choice in edits:
            path[index] = choice
        return calendar.loss(path, refit=refit) - original

    single = [[difference((i, a)) for a in range(len(w))]
              for i, w in enumerate(calendar.weights)]
    pairs = {}
    for i, u in enumerate(single):
        for j, v in enumerate(single[:i]):
            # Rows correspond to choices on day i, columns to choices on day j.
            pairs[i, j] = [[difference((i, a), (j, b)) - x - y if a and b and refit else 0
                            for b, y in enumerate(v)] for a, x in enumerate(u)]
    return single, pairs


@dataclass(frozen=True)
class Tail:
    better: int
    equal: int
    total: int

    @property
    def fraction(self):
        return Fraction(self.better + self.equal, self.total)


def count(calendar, *, refit=True):
    """Count paths with lower or equal loss, including the observed path."""
    single, pairs = effects(calendar, refit)
    # Reorder the summation only. Every forecast was made in calendar order.
    order = sorted(range(len(single)), key=lambda i: max(single[i]) - min(single[i]),
                   reverse=True)
    tables = {}
    for i, x in enumerate(order):
        for j in range(i + 1, len(order)):
            y = order[j]
            tables[i, j] = pairs[x, y] if x > y else list(zip(*pairs[y, x]))
    weights = [calendar.weights[i] for i in order]
    n = len(order)
    mass = [prod(map(sum, weights[i:])) for i in range(n + 1)]
    # Bound all unassigned pair costs by optimising each remaining edge separately.
    low = [0] * (n + 1)
    high = [0] * (n + 1)
    for i in reversed(range(n)):
        low[i] = low[i + 1] + sum(min(map(min, tables[i, j])) for j in range(i + 1, n))
        high[i] = high[i + 1] + sum(max(map(max, tables[i, j])) for j in range(i + 1, n))

    def visit(i, cost, rows):
        worst = cost + high[i] + sum(map(max, rows))
        best = cost + low[i] + sum(map(min, rows))
        if best > 0:
            return 0, 0
        if worst < 0:
            return mass[i], 0
        if best == worst == 0:
            return 0, mass[i]
        less = tied = 0
        for a, weight in enumerate(weights[i]):
            # This choice turns every incident pair into a one-day contribution.
            rest = [[x + y for x, y in zip(row, tables[i, j][a])]
                    for j, row in enumerate(rows[1:], i + 1)]
            b, e = visit(i + 1, cost + rows[0][a], rest)
            less += weight * b
            tied += weight * e
        return less, tied

    better, equal = visit(0, 0, [single[i] for i in order])
    return Tail(better * calendar.constant, equal * calendar.constant, calendar.assignments)


OBSERVED = "AAAAAAB"
REORDERED = "ABAAAAA"


def toy(sequence):
    if not sequence or set(sequence) - {"A", "B"}:
        raise ValueError("Use A or B on each day")
    return [Day((1, 1), (1, 0) if token == "A" else (0, 1)) for token in sequence]


def probabilities(sequence):
    toy(sequence)
    return tuple(Fraction(1 + sequence[:i].count("A"), i + 2)
                 for i in range(len(sequence)))


def example_loss(sequence, *, frozen=False):
    toy(sequence)
    if len(sequence) != len(OBSERVED):
        raise ValueError("This example uses seven days")
    predictions = probabilities(OBSERVED if frozen else sequence)
    return sum((p - (x == "A"))**2 for x, p in zip(sequence, predictions)) / len(sequence)


def report(title, calendar):
    print(title)
    observed = calendar.loss([0] * len(calendar.weights))
    print(f"Observed Brier loss  {float(Fraction(observed, calendar.denominator)):.9f}")
    for mode, flag in (("Refit", True), ("Frozen", False)):
        t = count(calendar, refit=flag)
        print(f"{mode:7}  ({t.better} + {t.equal} tied) / {t.total}"
              f"  =  {float(t.fraction):.10g}")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--svg", action="store_true", help="Print the seven-day figure")
    if parser.parse_args().svg:
        from research.reshuffle_chart import chart
        print(chart())
        return
    report("Seven days, one winner each day", prepare([], toy(OBSERVED)))
    for sequence in (OBSERVED, REORDERED):
        print(f"{sequence}    refit {float(example_loss(sequence)):.6f}"
              f"    frozen {float(example_loss(sequence, frozen=True)):.6f}")
    training, test = voting_days(swiss.load())
    panel = prepare(training, test)
    print()
    report(f"Swiss votes 2010-2025, {len(test)} dates, {len(panel.weights)} variable dates", panel)
    print(f"Grouped paths  {prod(map(len, panel.weights)):,}")


if __name__ == "__main__":
    main()
