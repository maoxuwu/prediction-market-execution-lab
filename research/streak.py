"""How likely can a prescribed sequence be if extra calls have no expected saving?"""

from argparse import ArgumentParser
from dataclasses import dataclass
from fractions import Fraction as F

from research.czech import elections, load, replay


THRESHOLD = F(3, 4)


def mass(n, hits, t=THRESHOLD):
    """Greatest possible probability of one string when E[sum of hits] <= n*t."""
    if type(n) is not int or type(hits) is not int or not 0 <= hits <= n:
        raise ValueError("Invalid counts")
    if type(t) is not F or not 0 < t < 1:
        raise ValueError("Use an exact threshold inside (0, 1)")
    return min(F(1), n * t / hits) if hits else F(1)


@dataclass(frozen=True)
class Date:
    year: int
    hits: int
    misses: int
    unknown: int

    @property
    def n(self):
        return self.hits + self.misses + self.unknown

    def probability(self, fill):
        """The observed-only calculation omits the unknown from both counts."""
        if fill is None:
            return mass(self.n - self.unknown, self.hits)
        if type(fill) is not int or fill not in (0, 1):
            raise ValueError("Expected a binary completion or None")
        return mass(self.n, self.hits + fill * self.unknown)


def dates(predictions):
    """The one-direction calculation applies only if the old calls are all negative."""
    grouped = []
    for year, rows in elections(predictions):
        if any(p.h > THRESHOLD for p in rows):
            raise ValueError("A positive historical call needs a different calculation")
        outcomes = [p.won for p in rows if p.q > THRESHOLD]
        if any(y not in (0, 1, None) for y in outcomes):
            raise ValueError("Invalid outcome")
        grouped.append(Date(year, outcomes.count(1), outcomes.count(0), outcomes.count(None)))
    if not grouped:
        raise ValueError("No forecasts")
    return grouped


@dataclass(frozen=True)
class Ceiling:
    year: int
    missing_loss: F
    missing_win: F
    observed: F
    perfect: F


def ceilings(rows):
    """Inverse path masses. These are pathwise upper bounds for any valid evidence value."""
    a = b = c = d = F(1)
    for day in rows:
        a /= day.probability(0)
        b /= day.probability(1)
        c /= day.probability(None)
        d /= mass(day.n, day.n)
        yield Ceiling(day.year, a, b, c, d)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--svg", action="store_true", help="Print the historical chart")
    rows = dates(replay(load()))
    history = list(ceilings(rows))
    if parser.parse_args().svg:
        from research.streak_chart import chart
        print(chart(history))
        return
    print("Extra win calls at a threshold of 3/4. Cumulative ceilings on evidence.")
    print("Year  Hits  Misses  Void   Void loss   Void win   Omit void   All correct")
    for day, r in zip(rows, history, strict=True):
        print(f"{r.year}  {day.hits:4d}  {day.misses:6d}  {day.unknown:4d}"
              f"  {float(r.missing_loss):10.4f}  {float(r.missing_win):9.4f}"
              f"  {float(r.observed):10.4f}  {float(r.perfect):12.4f}")
    print(f"Smallest of the two final maximum path masses = {1 / history[-1].missing_win}")


if __name__ == "__main__":
    main()
