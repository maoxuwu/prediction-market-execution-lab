"""Can all the forecasts for subsets come from one distribution?"""

from argparse import ArgumentParser
from dataclasses import dataclass
from datetime import date
from fractions import Fraction as F
from itertools import combinations
from math import comb, log, log1p, prod

from research import swiss
from research.reshuffle import voting_days


def masses(p, pair, triple):
    """Probability of each *particular* outcome with 0, 1, 2 or 3 successes.

    All three events have probability p. Each pair has the same intersection.
    A negative result exposes inconsistent inputs. Never clip it to zero.
    """
    if not all(0 <= x <= 1 for x in (p, pair, triple)):
        raise ValueError("Expected three probabilities")
    return (1 - 3*p + 3*pair - triple, p - 2*pair + triple, pair - triple, triple)


def example():
    p = F(7, 8)
    return p, (p**2 + p)/2, (3*p**3 + p)/4


def together(groups):
    """Probability all succeed under a common fair sign.

    Each group supplies its size, marginal and response to that sign.
    """
    groups = tuple(groups)
    if not groups or any(type(n) is not int or n < 1 or not 0 <= q <= 1
                         or not 0 <= c <= 1 for n, q, c in groups):
        raise ValueError("Expected positive sizes, probabilities and responses in [0,1]")
    return sum(prod((q + sign*c*min(q, 1-q))**n for n, q, c in groups)
               for sign in (-1, 1)) / F(2)


@dataclass(frozen=True)
class Forecast:
    day: date
    independent: F
    shared: F
    hit: bool

    @property
    def gain(self):
        return (self.hit - self.independent)**2 - (self.hit - self.shared)**2

    @property
    def ratio(self):
        if self.hit:
            return self.shared / self.independent
        return (1 - self.shared) / (1 - self.independent)


@dataclass(frozen=True)
class Score:
    count: int
    brier: F
    likelihood_ratio: F

    @property
    def log_gain(self):
        r = self.likelihood_ratio
        if F(1, 2) <= r <= 2:
            return log1p(float(r - 1)) / self.count
        return (log(r.numerator) - log(r.denominator)) / self.count

    @property
    def better(self):
        return self.brier > 0 and self.likelihood_ratio > 1


def replay(cells, skip=()):
    """Use all earlier eligible days. Score only dates with both groups."""
    cells = list(cells)
    training, test = voting_days(cells)
    dates = sorted({c.day for c in cells})
    rows = []
    s = t = F(1)
    k = h = 2
    for day, counts in zip(dates, training + test, strict=True):
        if day in skip:
            continue
        a, b, n = counts.sizes
        m = a + b
        if day.year >= 2010 and m and n:
            p, r = s / k, t / h
            base = p**m * r**n
            joint = together(((m, p, F(1, 32)), (n, r, F(5, 8))))
        i, j, passed = counts.wins
        if day.year >= 2010 and m and n:
            rows.append(Forecast(day, base, joint, i+j == m and passed == 0))
        if m:
            s += F(i+j, m)
            k += 1
        if n:
            t += F(n-passed, n)
            h += 1
    return rows


def score(rows):
    if not rows:
        raise ValueError("No dates to score")
    return Score(len(rows), sum(r.gain for r in rows) / len(rows),
                 prod(r.ratio for r in rows))


def stress(cells, rows, remove):
    """First hold predictions fixed, then rebuild after dropping the same dates."""
    if remove not in (1, 2) or remove >= len(rows):
        raise ValueError("Omit one or two dates and leave at least one")
    for drop in combinations([r.day for r in rows], remove):
        fixed = score([r for r in rows if r.day not in drop])
        refit = score(replay(cells, drop))
        yield drop, fixed, refit


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_mutually_exclusive_group()
    commands.add_argument("--table", action="store_true", help="show every deletion")
    commands.add_argument("--svg", action="store_true", help="print the figure")
    args = parser.parse_args()
    cells = swiss.load()
    rows = replay(cells)
    pairs = list(stress(cells, rows, 2))
    result = score(rows)
    if args.svg:
        from research.joint_chart import chart
        print(chart(result, pairs))
        return
    p, q, h = example()
    print(f"Marginal {p}, pair {q}, triple {h}")
    for j, mass in enumerate(masses(p, q, h)):
        print(f"  hits {j}   patterns {comb(3, j)}   probability per pattern {mass}")
    print(f"{len(rows)} dates, {sum(r.hit for r in rows)} hits")
    print(f"Mean Brier gain {float(result.brier):+.9f}, log {result.log_gain:+.9f}")
    for k, trials in ((1, list(stress(cells, rows, 1))), (2, pairs)):
        print(f"Omit {k} of {len(rows)} dates, {len(trials)} cases")
        for j, mode in ((1, "fixed"), (2, "refit")):
            lost = sum(not t[j].better for t in trials)
            print(f"  {mode}   {lost} cases fail to improve both scores")
        for drop, fixed, refit in trials:
            if args.table or not (fixed.better and refit.better):
                label = " ".join(d.isoformat() for d in drop)
                print(f"  {label}  Brier / log gains   "
                      f"fixed {float(fixed.brier):+.9f} {fixed.log_gain:+.9f}   "
                      f"refit {float(refit.brier):+.9f} {refit.log_gain:+.9f}")


if __name__ == "__main__":
    main()
