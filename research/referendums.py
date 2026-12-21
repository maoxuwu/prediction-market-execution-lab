"""How well do probabilities separate mandatory and optional referendums?"""

from argparse import ArgumentParser
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product
from math import comb, prod

from research import swiss
from research.reshuffle import Day, voting_days


@dataclass(frozen=True)
class Scores:
    # The average forecast uses the split model's own daily mean for referendums.
    pooled: F
    average: F
    split: F

    @property
    def gain(self):
        return self.average - self.split


@dataclass(frozen=True)
class Distribution:
    observed: Scores
    counts: Counter
    constant: int
    choices: tuple
    paths: int
    joint_days: int

    @property
    def assignments(self):
        return self.constant * sum(self.counts.values())

    def tail(self, cutoff):
        hits = sum(n for gain, n in self.counts.items() if gain >= cutoff)
        return F(hits, sum(self.counts.values()))


def replay(training, test):
    """Learn from the new history. Use one observation per active group and day."""
    if not test:
        raise ValueError("Empty evaluation")
    days = [2] * 4
    sums = [F(1)] * 4
    losses = [F(0)] * 3
    for t, day in enumerate([*training, *test]):
        if len(day.sizes) != 3:
            raise ValueError("Expected mandatory, optional and initiative counts")
        n, m, r = day.sizes
        if t >= len(training):
            a, b, c, p = (s / k for s, k in zip(sums, days))
            center = (n * a + m * b) / (n + m) if n + m else p
            for i, forecasts in enumerate(((p, p, c), (center, center, c), (a, b, c))):
                total = sum(swiss.brier_sum(q, size, wins)
                            for q, size, wins in zip(forecasts, day.sizes, day.wins))
                losses[i] += total / (n + m + r)
        i, j, k = day.wins
        for g, (size, wins) in enumerate(((n, i), (m, j), (r, k), (n + m, i + j))):
            if size:
                sums[g] += F(wins, size)
                days[g] += 1
    return Scores(*(x / len(test) for x in losses))


def allocations(day):
    """Change referendum outcomes only. Every initiative keeps its result."""
    n, m, _ = day.sizes
    i, j, k = day.wins
    total = i + j
    for h in range(max(0, total - m), min(n, total) + 1):
        mass = comb(n, h) * comb(m, total - h)
        yield Day(day.sizes, (h, total - h, k)), mass


def distribution(training, test):
    """Enumerate small conditional experiments. Save the constant multiplicity."""
    observed = replay(training, test)
    constant = 1
    variable = {}
    for i, day in enumerate(test):
        options = list(allocations(day))
        if len(options) == 1:
            constant *= options[0][1]
        else:
            variable[i] = options
    paths = prod(map(len, variable.values()))
    if paths > 10_000:
        raise ValueError("This example is for small conditional problems")
    counts = Counter()
    for changes in product(*variable.values()):
        alternative = list(test)
        mass = 1
        for i, (row, weight) in zip(variable, changes):
            alternative[i] = row
            mass *= weight
        counts[replay(training, alternative).gain] += mass
    choices = tuple(sum(w for row, w in v) for v in variable.values())
    joint = sum(n > 0 and m > 0 for n, m, _ in (d.sizes for d in test))
    return Distribution(observed, counts, constant, choices, paths, joint)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--svg", action="store_true", help="Print the exact distribution as SVG")
    parser.add_argument("--table", action="store_true", help="List gains and assignment counts")
    args = parser.parse_args()
    training, test = voting_days(swiss.load())
    d = distribution(training, test)
    if args.svg:
        from research.referendums_chart import chart
        print(chart(d))
        return
    print(f"{len(test)} dates, both types on {d.joint_days}, outcomes can move on {len(d.choices)}")
    print(f"Choices {d.choices}, grouped paths {d.paths}, other multiplicity {d.constant}")
    print(f"{d.assignments:,} assignments")
    for k, loss in (("pooled", d.observed.pooled), ("average", d.observed.average),
                    ("split", d.observed.split)):
        print(f"{k:8s}  {float(loss):.9f} Brier loss")
    print(f"Within-day gain {float(d.observed.gain):+.9f}")
    print(f"Inclusive right tail {d.tail(d.observed.gain)}, smallest possible {d.tail(max(d.counts))}")
    if args.table:
        print("Gain           Count   Full count")
        for x, n in sorted(d.counts.items()):
            print(f"{float(x):+.9f}  {n:5}   {n*d.constant:10}")


if __name__ == "__main__":
    main()
