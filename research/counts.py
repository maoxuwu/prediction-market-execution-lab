"""How often do runoff leaders win together? Run with python -m research.counts."""

from argparse import ArgumentParser
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import accumulate
from math import lcm

from research.czech import elections, forecast, history, load, mean


@dataclass(frozen=True)
class Law:
    """Probabilities of 0, 1, ..., n successes, with equal weight on thresholds."""

    mass: tuple[F, ...]

    def __post_init__(self):
        if (len(self.mass) < 2 or sum(self.mass) != 1
                or any(type(x) not in (int, F) or x < 0 for x in self.mass)):
            raise ValueError("Need an exact count distribution")

    @property
    def tails(self):
        return tuple(1 - v for v in accumulate(self.mass[:-1]))

    @property
    def expected(self):
        return sum(self.tails)

    @property
    def variance(self):
        return sum(i * i * p for i, p in enumerate(self.mass)) - self.expected**2

    def at_least(self, r):
        if type(r) is not int or not 1 <= r < len(self.mass):
            raise ValueError("Threshold outside 1 to n")
        return self.tails[r - 1]

    def score(self, observed):
        if type(observed) is not int or not 0 <= observed < len(self.mass):
            raise ValueError("Count outside 0 to n")
        return mean((p - int(j < observed))**2 for j, p in enumerate(self.tails))


def probabilities(q):
    q = tuple(q)
    if not q or any(type(x) not in (int, F) or not 0 <= x <= 1 for x in q):
        raise ValueError("Supply a nonempty sequence of exact probabilities")
    return tuple(map(F, q))


def bounds(q, r):
    """Sharp for this threshold alone. Other thresholds may need different laws."""
    q = probabilities(q)
    if type(r) is not int or not 1 <= r <= len(q):
        raise ValueError("Threshold outside 1 to n")

    def cap(v, k):
        rest = sum(v)
        upper = F(1)
        for j, x in enumerate(sorted(v, reverse=True)[:k]):
            upper = min(upper, rest / (k - j))
            rest -= x
        return upper

    return 1 - cap(tuple(1 - v for v in q), len(q) - r + 1), cap(q, r)


def _evenly_spaced(q):
    """Return weighted binary outcomes with counts bracketing the mean.

    Give item i a consecutive interval of length q[i]. Mark hits at u plus
    each integer. One uniform offset u selects floor or ceil of sum(q) hits.
    """
    ends = (F(),) + tuple(accumulate(q))
    phases = sorted({p % 1 for p in ends} | {F(1)})
    for a, b in zip(phases, phases[1:]):
        u = (a + b) / 2
        hits = tuple((y - u) // 1 - (x - u) // 1 for x, y in zip(ends, ends[1:]))
        yield b - a, hits


def witness(q, r, *, upper=True):
    """A joint law attaining one endpoint. Each pair is (mass, binary outcomes)."""
    q = probabilities(q)
    _, high = bounds(q, r)
    if not upper:
        opposite = tuple(1 - p for p in q)
        samples = witness(opposite, len(q) - r + 1)
        return tuple((w, tuple(1 - bit for bit in z)) for w, z in samples)
    if high in (0, 1):
        return tuple(_evenly_spaced(q))

    # On a hit, make all items with q > high succeed. The remainder
    # contribute exactly enough successes to reach r. Off the hit only
    # those first items can succeed, so fewer than r will do so.
    hit = tuple(min(F(1), p / high) for p in q)
    miss = tuple(max(F(), (p - high) / (1 - high)) for p in q)
    return tuple((prob * w, z) for prob, probs in ((high, hit), (1 - high, miss))
                 for w, z in _evenly_spaced(probs))


def convolve(q):
    """Integer coefficients of the success-count polynomial, then its scale."""
    out = [1]
    for p in q:
        b = p.numerator
        a = p.denominator - b
        out = [a * u + b * v for u, v in zip(out + [0], [0] + out)]
    return out, sum(out)


def mixture(rows):
    terms = [convolve(row) for row in rows]
    unit = lcm(*(d for _, d in terms))
    total = [0] * len(terms[0][0])
    for vals, d in terms:
        total = [v + (unit // d) * x for v, x in zip(total, vals, strict=True)]
    return Law(tuple(F(v, unit * len(terms)) for v in total))


@dataclass(frozen=True)
class Forecast:
    q: tuple[F, ...]
    independent: Law
    shared: Law
    historical: Law

    @property
    def models(self):
        return self.independent, self.shared, self.historical


def issue(past, leads):
    """No outcome or later validity flag in the interface.

    Return the full forecast and every possible single deletion. Entry i + 1
    excludes the leader at zero-based index i in the supplied order.
    """
    k = len(past)
    if k < 4 or len(leads) < 2 or any(day.gaps for day in past):
        raise ValueError("Need four complete histories and at least two current races")
    leads = probabilities(leads)
    if not all(F(1, 2) < x < 1 for x in leads):
        raise ValueError("Require a unique leader among two finalists")
    q = tuple(forecast(past, x) for x in leads)
    rate = forecast(past)
    conditional = [
        tuple((1 + k * day.count(x) / len(day.cuts)) / (k + 2) for x in leads)
        for day in past
    ]
    if tuple(map(mean, zip(*conditional))) != q:
        raise ArithmeticError("Marginal mismatch")

    def branch(omit):
        def keep(v):
            return tuple(p for j, p in enumerate(v) if j != omit)

        u = keep(q)
        return Forecast(u, mixture([u]), mixture([keep(g) for g in conditional]),
                        mixture([(rate,) * len(u)]))

    return tuple(branch(i) for i in range(-1, len(q)))


@dataclass(frozen=True)
class TestDate:
    year: int
    forecast: Forecast
    observed: int

    @property
    def n(self):
        return len(self.forecast.q)

    @property
    def losses(self):
        return tuple(m.score(self.observed) for m in self.forecast.models)

    @property
    def majority(self):
        r = self.n // 2 + 1
        return tuple((m.at_least(r) - int(self.observed >= r))**2
                     for m in self.forecast.models)


def settle(year, choices, outcomes):
    if len(outcomes) + 1 != len(choices) or any(
            x is not None and (type(x) is not int or x not in (0, 1)) for x in outcomes):
        raise ValueError("Need one binary or void outcome per original race")
    missing = [i + 1 for i, x in enumerate(outcomes) if x is None]
    if len(missing) > 1:
        raise ValueError("Only one void was allowed for")
    selected = choices[missing[0] if missing else 0]
    return TestDate(year, selected, sum(x for x in outcomes if x is not None))


def replay(rows):
    past, results = [], []
    for year, group in elections(rows):
        races = [r for r in group if r.note != "partial"]
        if len(past) >= 4:
            choices = issue(past, [r.lead for r in races])
            results.append(settle(year, choices, [r.won for r in races]))
        past.append(history(races))
    return tuple(results)


def averages(dates):
    return (tuple(map(mean, zip(*(d.losses for d in dates)))),
            tuple(map(mean, zip(*(d.majority for d in dates)))))


def table(dates):
    print("Year   Won     Mean      Independent    Shared    Historical")
    for row in dates:
        a, b, c = row.losses
        print(f"{row.year}  {row.observed:2}/{row.n}  "
              f"{float(row.forecast.shared.expected):7.3f}         "
              f"{float(a):.6f}  {float(b):.6f}    {float(c):.6f}")
    scores, majority = averages(dates)
    for label, values in [("All thresholds", scores), ("Strict majority", majority)]:
        a, b, c = map(float, values)
        print(f"{label:<29}{a:.6f}  {b:.6f}    {c:.6f}")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, help="Inspect one test election")
    parser.add_argument("--at-least", type=int, help="Number of winners, default majority")
    parser.add_argument("--svg", action="store_true", help="Recreate the comparison figure")
    args = parser.parse_args()
    if args.at_least is not None and args.year is None:
        parser.error("--at-least requires --year")
    if args.svg and args.year is not None:
        parser.error("--svg uses all dates")
    dates = replay(load())
    if args.svg:
        from research.count_chart import chart
        print(chart(dates), end="")
    elif args.year is None:
        table(dates)
    else:
        row = next((d for d in dates if d.year == args.year), None)
        if row is None:
            parser.error("Choose an even year from 2004 to 2024")
        r = row.n // 2 + 1 if args.at_least is None else args.at_least
        if not 1 <= r <= row.n:
            parser.error(f"Choose a threshold from 1 to {row.n}")
        print(f"{row.year}   At least {r} winners in {row.n} runoffs")
        for name, dist in zip(("Independent", "Shared", "Historical"), row.forecast.models):
            print(f"{name:<12} {float(dist.at_least(r)):.4%}")
        lo, hi = bounds(row.forecast.q, r)
        print(f"With the lead model's marginals only   {float(lo):.4%} to {float(hi):.4%}")
        print(f"Observed winners   {row.observed}")


if __name__ == "__main__":
    main()
