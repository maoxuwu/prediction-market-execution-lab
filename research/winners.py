"""Split the score for an exact set of winners into count and identities."""

import argparse
from collections import defaultdict
from dataclasses import dataclass
from datetime import timedelta
from fractions import Fraction as F
from itertools import permutations
from math import factorial, lcm, log, prod

from research import counts, czech, swiss


@dataclass(frozen=True)
class Mass:
    """Two probabilities from one forecast for a scored vector."""

    exact: F
    count: F

    def __post_init__(self):
        if (any(type(x) not in (int, F) for x in (self.exact, self.count))
                or not 0 <= self.exact <= self.count <= 1):
            raise ValueError("An exact outcome is a subset of its count")

    @property
    def given(self):
        if not self.count:
            raise ValueError("Cannot condition on an impossible count")
        return F(self.exact) / self.count


@dataclass(frozen=True)
class Day:
    label: str
    n: int
    independent: Mass
    alternative: Mass

    def change(self):
        """Alternative minus independent, in nats per race or proposal."""
        base, alt = self.independent, self.alternative
        if not (base.exact and alt.exact and self.n > 0):
            raise ValueError("Positive probabilities and a nonempty day required")
        ratios = (base.count / alt.count, base.given / alt.given, base.exact / alt.exact)
        if ratios[0] * ratios[1] != ratios[2]:
            raise ArithmeticError("Probability factorization failed")
        return tuple(log(x) / self.n for x in ratios)


def blend(weights, components):
    """Mix first. Conditioning changes the weights of the components."""
    if (not weights or any(type(x) not in (int, F) for x in weights)
            or min(weights) < 0 or sum(weights) != 1):
        raise ValueError("Invalid mixture")
    pairs = list(zip(weights, components, strict=True))
    return Mass(sum(w * m.exact for w, m in pairs), sum(w * m.count for w, m in pairs))


def validate(q, y):
    if (not q or len(q) != len(y) or any(type(p) is not F or not 0 < p < 1 for p in q)
            or any(type(b) is not int or b not in (0, 1) for b in y)):
        raise ValueError("Supply exact interior probabilities and one binary result per item")


def independent(q, y):
    validate(q, y)
    coeffs, scale = counts.convolve(q)
    joint = prod(p if b else 1 - p for p, b in zip(q, y, strict=True))
    return Mass(joint, F(coeffs[sum(y)], scale))


def runoff_forecast(past, leads):
    """Each row selects one earlier election for the entire current field."""
    k = len(past)
    if k < 4 or any(day.gaps for day in past):
        raise ValueError("Need four complete earlier elections")
    return tuple(tuple((1 + k * day.count(x) / len(day.cuts)) / (k + 2)
                       for x in leads) for day in past)


def score_runoff(year, rows, outcomes):
    # A void is integrated out. Sum both values in every product component
    # by omitting the factor. Keep the original distribution over elections.
    if outcomes.count(None) > 1 or not rows or any(len(r) != len(outcomes) for r in rows):
        raise ValueError("Unexpected missingness")
    keep = [i for i, b in enumerate(outcomes) if b is not None]
    y = tuple(outcomes[i] for i in keep)
    rows = [tuple(row[i] for i in keep) for row in rows]
    q = tuple(map(czech.mean, zip(*rows, strict=True)))
    shared = blend((F(1, len(rows)),) * len(rows), [independent(r, y) for r in rows])
    return Day(str(year), len(y), independent(q, y), shared)


def runoff_days():
    past = []
    for year, group in czech.elections(czech.load()):
        races = [r for r in group if r.note != "partial"]
        if len(past) >= 4:
            rows = runoff_forecast(past, [r.lead for r in races])
            yield score_runoff(year, rows, [r.won for r in races])
        past.append(czech.history(races))


def components(q, y):
    """Independent, common uniform draw, and intervals in random order."""
    validate(q, y)
    n, s = len(q), sum(y)
    if n > 5:
        raise ValueError("Exact permutation replay is limited to five proposals")
    lo = max((p for p, b in zip(q, y) if not b), default=F(0))
    hi = min((p for p, b in zip(q, y) if b), default=F(1))
    tails = [F(1), *sorted(q, reverse=True), F(0)]
    common = Mass(max(F(0), hi - lo), tails[s] - tails[s + 1])
    exact = F(0)
    for order in permutations(range(n)):
        lengths = [q[j] for j in order]
        target = tuple(y[j] for j in order)
        exact += sum(w for w, hits in counts._evenly_spaced(lengths) if hits == target)
    # The number of hits is floor(sum(q)) or ceil(sum(q)).
    spread = Mass(exact / factorial(n), max(F(0), 1 - abs(sum(q) - s)))
    return independent(q, y), common, spread


def update(poly, likelihoods):
    """Multiply a polynomial in three weights by one day's likelihood."""
    if (len(likelihoods) != 3 or any(type(x) not in (int, F) for x in likelihoods)
            or not 0 <= min(likelihoods) <= max(likelihoods) <= 1 or max(likelihoods) == 0):
        raise ValueError("Invalid likelihoods")
    if len(set(likelihoods)) == 1:
        return poly
    scale = lcm(*(x.denominator for x in likelihoods))
    out = defaultdict(int)
    for powers, c in poly.items():
        for i, x in enumerate(likelihoods):
            if x:
                new = list(powers)
                new[i] += 1
                out[tuple(new)] += c * int(x * scale)
    return dict(out)


def weights(poly):
    """Mean of the three weights after observing the completed days."""
    numerators = [0, 0, 0]
    for powers, c in poly.items():
        # Integral on a uniform simplex. The degree is common to all terms.
        mass = c * prod(map(factorial, powers))
        for i, degree in enumerate(powers):
            numerators[i] += (degree + 1) * mass
    return tuple(F(value, sum(numerators)) for value in numerators)


def ballot_days(cells):
    cells = tuple(cells)
    groups = defaultdict(list)
    for cell in cells:
        groups[cell.day].append(cell)
    poly, waiting = {(0, 0, 0): 1}, []
    for day, batch in sorted(groups.items()):
        if day.year < 2010:
            continue
        cutoff = day - timedelta(days=7)
        while waiting and waiting[0][0] < cutoff:
            poly = update(poly, waiting.pop(0)[1])
        w = weights(poly)
        past = [c for c in cells if c.day < cutoff]
        prior = [swiss.counts(past, level, True) for level in (1, 2, 3)]
        q = []
        for c in batch:
            p = swiss.forecast((c.form, c.advice, c.support), prior)["advice"]
            q.extend([p] * c.proposals)
        # Within each cell all probabilities agree. Any placement of the
        # successes has the same mass under all three permutation-invariant laws.
        y = tuple(int(i < c.adopted) for c in batch for i in range(c.proposals))
        laws = components(q, y)
        yield Day(day.isoformat(), len(y), laws[0], blend(w, laws))
        waiting.append((day, tuple(m.exact for m in laws)))


def average(days):
    changes = [day.change() for day in days]
    return tuple(sum(values) / len(days) for values in zip(*changes, strict=True))


def example():
    a = independent((F(1, 2), F(1, 2)), (1, 0))
    b = independent((F(1, 4), F(3, 4)), (1, 0))
    m = blend((F(1, 2), F(1, 2)), (a, b))
    return m, (a.given + b.given) / 2


def chart(cz, ch):
    """Emit the explanatory figure without external plotting libraries."""
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="514" '
        'viewBox="0 0 1000 514" role="img" aria-labelledby="title description">',
        '<title id="title">How much did the count and the identities contribute?</title>',
        '<desc id="description">Change from independent forecasts in log loss per item. '
        'The count improves and the identities worsen in the Czech replay. '
        'The signs reverse for Swiss ballots.</desc>',
        '<rect width="1000" height="514" rx="14" fill="#faf9f5"/>',
        '<g font-family="Helvetica,Arial,sans-serif" fill="#142d3e">',
    ]

    def text(x, y, label, size=17, weight=400, anchor="start", color="#142d3e"):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                     f'text-anchor="{anchor}" fill="{color}">{label}</text>')

    text(32, 45, "Two ways to change the score", 29, 700)
    text(32, 77, "Change in log loss per item from independence, averaged over voting dates", 19)
    axis, scale = 620, 11900
    text(285, 116, "Lower loss", 16, 700, color="#086753")
    text(858, 116, "Higher loss", 16, 700, "end", "#a23b22")
    for tick in range(-3, 3):
        x = axis + tick * scale // 100
        stroke = "#263f4a" if tick == 0 else "#d7dcd9"
        parts.append(f'<path d="M{x} 134 V445" stroke="{stroke}" stroke-width="1.5"/>')
        text(x, 469, f"{tick / 100:+.2f}" if tick else "0", 15, anchor="middle")
    for top, rows, country in ((148, cz, "Czech runoffs"), (307, ch, "Swiss votes")):
        text(32, top, f"{country} · {len(rows)} dates", 18, 700)
        for i, (name, value) in enumerate(zip(("How many", "Which ones", "Combined"), average(rows))):
            y = top + 36 * (i + 1)
            ink = "#086753" if value < 0 else "#a23b22"
            weight = 700 if i == 2 else 400
            text(48, y + 6, name, 17, weight)
            width = abs(value) * scale
            x = axis - width if value < 0 else axis
            parts.append(f'<rect x="{x:.2f}" y="{y-10}" width="{width:.2f}" '
                         f'height="20" rx="2" fill="{ink}"/>')
            text(968, y + 6, f"{value:+.6f}", 18, weight, "end", ink)
    parts.append('<path d="M32 278 H968" stroke="#afbbb9" stroke-width="1"/>')
    text(32, 498, "Adapted from ČSÚ © 2026 and Swissvotes, Année Politique Suisse, Universität Bern · CC BY 4.0", 14)
    parts.append("</g></svg>")
    return "\n".join(parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--daily", action="store_true", help="show each scored date")
    parser.add_argument("--svg", action="store_true", help="print the score chart")
    args = parser.parse_args()
    if args.svg:
        print(chart(list(runoff_days()), list(ballot_days(swiss.load()))))
        return
    m, naive = example()
    print(f"Two races | P(10) = {m.exact}, P(one) = {m.count}, P(10 | one) = {m.given}")
    print(f"Averaging conditional probabilities first gives {naive}.")
    print("Change in log loss per item | dates weighted equally | lower is better")
    print(f"{'Sample':14} {'Dates':>5} {'Items':>5} {'Count':>11} {'Which':>11} {'Joint':>11}")
    for label, days in (("Czech", list(runoff_days())), ("Swiss", list(ballot_days(swiss.load())))):
        def line(name, rows):
            values = " ".join(f"{x:+11.6f}" for x in average(rows))
            print(f"{name:14} {len(rows):5} {sum(row.n for row in rows):5} {values}")

        line(label, days)
        if args.daily:
            for d in days:
                line(d.label, [d])


if __name__ == "__main__":
    main()
