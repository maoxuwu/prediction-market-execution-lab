"""Does new turnout information change the side? See docs/seoul.md. No orders."""

import csv
from bisect import bisect_right
from decimal import Decimal as D
from math import erfc, isfinite, sqrt
from pathlib import Path
from statistics import mean
from typing import NamedTuple

from research.italy import GUARD, SHARES, cost

DATA = Path(__file__).with_name("data") / "seoul.csv"
YEARS = (2014, 2018, 2022, 2026)
SEOUL = "서울특별시"
REALIGNED = {"전남광주통합특별시", "경상북도", "대구광역시"}
CUTS = (50, 55, 60, 65)
# Percentage points. Day one at 17:00 and reported final, in chronological order.
DAY_ONE = ((3.82, 58.6), (6.99, 59.9), (9.02, 53.2))
MAY_READING, JUNE_READING = 9.93, 23.84


def project(early, history):
    """Transfer the turnout rate among people who had yet to vote at the same stage."""
    if not history or not 0 <= early <= 100:
        raise ValueError("missing history or invalid signal")
    rates = []
    for h, f in history:
        if not 0 <= h <= f <= 100 or h == 100:
            raise ValueError("invalid historical turnout")
        rates.append(early + (100 - early) * (f - h) / (100 - h))
    return rates


def band(x):
    if not 0 <= x <= 100:
        raise ValueError("invalid turnout")
    return bisect_right(CUTS, x)


def value(points, width=0):
    """Probability of [60,65). A zero width counts the scenarios in this band."""
    if not points or not isfinite(width) or width < 0:
        raise ValueError("invalid spread")
    bins = list(map(band, points))
    if not width:
        return bins.count(3) / len(points)

    def mass(x):
        a, b = ((cut - x) / (sqrt(2) * width) for cut in (60, 65))
        if a > 0:
            return (erfc(a) - erfc(b)) / 2
        return (erfc(-b) - erfc(-a)) / 2

    return mean(map(mass, points))


def crossing(points, threshold):
    """Width at indifference. Check a sufficient condition for this particular mixture."""
    inside = [x for x in points if 60 < x < 65]
    below = [60 - x for x in points if x < 60]
    distances = [d for x in inside for d in (x - 60, 65 - x)]
    if (
        len(points) != 3
        or len(inside) != 2
        or len(below) != 1
        or not max(distances) <= below[0] < sum(distances)
    ):
        raise ValueError("monotonicity not established")
    lo, hi = 0.0, 50.0
    if not value(points, hi) < threshold < value(points, lo):
        raise ValueError("no bracket")
    for _ in range(60):
        mid = (lo + hi) / 2
        if value(points, mid) > threshold:
            lo = mid
        else:
            hi = mid
    return hi


def day_one_width():
    # A 2018 forecast has one donor. A 2022 forecast has two. Give each election equal weight.
    return sqrt(
        mean(
            mean((x - final) ** 2 for x in project(h, DAY_ONE[:j]))
            for j, (h, final) in enumerate(DAY_ONE)
            if j
        )
    )


class Quote(NamedTuple):
    yes: int  # offers in mills
    no: int
    age: int  # price age in milliseconds
    yes_age: int | None  # age of observed five-share capacity
    no_age: int | None
    depth: bool  # reconstructed from a full image


# Decision, plus 1s, plus 5s (May only). Separate snapshots of one contract.
MAY = (
    Quote(340, 740, 11407, 28040, 297980, True),
    Quote(340, 740, 12407, 29040, 298980, True),
    Quote(340, 740, 2190, 33040, 302980, True),
)
JUNE = (Quote(500, 600, 2509, None, 11774, False), Quote(500, 600, 686, None, 12774, False))
LATER = (Quote(490, 630, 475, 6953, 475, False), Quote(490, 610, 278, 7953, 656, False))


def choose(p, quote, pad=GUARD):
    p = D(str(p))
    if not p.is_finite() or not 0 <= p <= 1 or not 0 <= pad <= 1 or quote.yes + quote.no <= 1000:
        raise ValueError("probability, guard or crossed book")
    yes, no = cost(quote.yes), cost(quote.no)
    if p > yes + pad:
        return "YES"
    if 1 - p > no + pad:
        return "NO"
    return "wait"


def outcome(side, decision, arrival, *, strict=True):
    """Conditional five-share net in (YES wins, NO wins) order. None if evidence fails."""
    if side == "wait":
        return None
    i = ("YES", "NO").index(side)
    for q in (decision, arrival):
        if q.yes + q.no <= 1000 or not (0 < q.yes < 1000 and 0 < q.no < 1000):
            raise ValueError("invalid offers")
        if not 0 < q.age <= 30000 or (strict and not q.depth):
            return None
        for k in (0, 1) if strict else (i,):
            age = q.yes_age if k == 0 else q.no_age
            if age is None or not q.age <= age <= 30000:
                return None
    if arrival[i] > decision[i]:
        return None
    return tuple(SHARES * (int(j == i) - cost(arrival[i])) for j in (0, 1))


# Half-open ranges of seconds after 19:01 with five fresh YES shares.
# There is no eligible NO offer over the same interval. The archive audit tests both.
MAY_RUNS = ((0, 2, 340), (20, 21, 330), (21, 51, 320), (60, 90, 320))


def available(second):
    """One-sided screen at integer seconds, inclusive of the last possible arrival."""
    if type(second) is not int or not 0 <= second <= 240:
        raise ValueError("outside the four-minute replay")
    return next((a for start, stop, a in MAY_RUNS if start <= second < stop), None)


def first_attempt(p, seconds=240):
    """Stop at the first eligible decision, including a failed arrival. One second in transit."""
    p = D(str(p))
    if not p.is_finite() or not 0 <= p <= 1 or type(seconds) is not int or not 1 <= seconds <= 240:
        raise ValueError("probability or horizon")
    for t in range(seconds):
        a = available(t)
        if a is not None and p > cost(a) + GUARD:
            arrival = available(t + 1)
            debit = SHARES * cost(arrival) if arrival is not None and arrival <= a else None
            return t, a, debit
    return None


def load():
    rows = {}
    with DATA.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            key = int(r["year"]), r["area"], r["basis"]
            if key in rows:
                raise ValueError("duplicate area")
            rows[key] = (float(r["advance_pct"]), float(r["final_pct"]))
    return rows


def history(rows, year, area):
    # Use comparison-year boundaries. The 2026 fold alone needs the realigned histories.
    def earlier(y):
        if year == 2026 and area in REALIGNED:
            return rows[y, area, "aligned"]
        return rows[y, area, "original"]

    return [earlier(y) for y in YEARS if y < year]


def loss(points, truth):
    """The best possible reweighting may peek at truth but cannot add a missing bin."""
    if not points:
        raise ValueError("no scenarios")
    bins = list(map(band, points))
    hit = band(truth)
    probs = [bins.count(i) / len(bins) for i in range(5)]
    score = sum((p - int(i == hit)) ** 2 for i, p in enumerate(probs))
    best = 0 if hit in bins else 1 + 1 / len(set(bins))
    return score, best, probs[hit]


class Fold(NamedTuple):
    n: int
    mae: float
    frozen_mae: float
    mse: float
    score: float
    floor: float
    frozen_score: float
    missed: int
    right_mean_zero: int
    mass: float


def fold(rows, year):
    errors = []
    for (y, area, basis), observation in rows.items():
        if y != year or area == SEOUL or basis != "original":
            continue
        early, truth = observation
        old = history(rows, year, area)
        points = project(early, old)
        fixed = [f for h, f in old]
        score, best, mass = loss(points, truth)
        error = mean(points) - truth
        errors.append(
            (
                abs(error),
                abs(mean(fixed) - truth),
                error**2,
                score,
                best,
                loss(fixed, truth)[0],
                mass == 0,
                mass == 0 and band(mean(points)) == band(truth),
                mass,
            )
        )
    if len(errors) != (15 if year == 2026 else 16):
        raise ValueError("incomplete comparison")
    absolute, frozen, squared, scores, floors, controls, misses, holes, hits = zip(*errors)
    return Fold(
        len(errors),
        mean(absolute),
        mean(frozen),
        mean(squared),
        mean(scores),
        mean(floors),
        mean(controls),
        sum(misses),
        sum(holes),
        mean(hits),
    )


def regional_floor(rows, cap_2018=100):
    """Conservative bound on the two-date RMS. Discard the entire 2018 squared loss.

    In 2022, use 6% as a lower bound. Each earlier regional reading may be as
    high as its complete two-day rate. Optionally add a 2018 first-day ceiling.
    """
    terms = {}
    for year, area, basis in rows:
        if year != 2022 or basis != "original" or area == SEOUL:
            continue
        actual = rows[year, area, basis][1]
        a, (h, f) = history(rows, year, area)
        low = project(6.0, [a, (min(h, cap_2018), f)])
        terms[area] = sum(max(0, x - actual) ** 2 for x in low) / 4
    if len(terms) != 16:
        raise ValueError("incomplete regions")
    return sqrt(mean(terms.values())), sqrt((sum(terms.values()) - max(terms.values())) / 15)


def june_forecasts(rows):
    # The final 2026 file contributes neither the signal nor the scale.
    first, second = (fold(rows, year) for year in (2018, 2022))
    width = sqrt((first.mse + second.mse) / 2)
    old = history(rows, 2026, SEOUL)
    return width, project(old[-1][0], old), project(JUNE_READING, old)


def main():
    print("May 29 | 34c YES | probability and price test before size")
    for name, signal in [("repeat", DAY_ONE[-1][0]), ("update", MAY_READING)]:
        pts = project(signal, DAY_ONE)
        yes = crossing(pts, float(cost(MAY[0].yes) + GUARD))
        no = crossing(pts, float(1 - cost(MAY[0].no) - GUARD))
        print(f"{name:6}   wait between {yes:.6f} and {no:.6f} pp inclusive")
        for w in [0, 3, day_one_width(), 6.5]:
            p = value(pts, w)
            print(f"  {w:5.2f} pp  {p:7.3%}  {choose(p, MAY[0])}")
    print("May | ages in seconds, then first attempt if monitoring for four minutes")
    for t, q in zip([0, 1, 5], MAY):
        print(
            f"  +{t}s   price {q.age / 1000:.3f}   YES size {q.yes_age / 1000:.3f}"
            f"   NO size {q.no_age / 1000:.3f}"
        )
    for w in [3, day_one_width()]:
        for name, u in [("repeat", 9.02), ("update", MAY_READING)]:
            order = first_attempt(value(project(u, DAY_ONE), w))
            print(f"  {w:.2f} pp   {name}   ", end="")
            if order is None:
                print("wait")
            else:
                t, limit, debit = order
                print(f"+{t}s   limit {limit / 10:g}c   conditional debit {debit}")
    threshold = float(cost(320) + GUARD)
    for u in (DAY_ONE[-1][0], MAY_READING):
        edge = crossing(project(u, DAY_ONE), threshold)
        print(f"  {u:.2f}%   first YES attempt below {edge:.6f} pp")
    rows = load()
    print("Non-Seoul | regions grouped by election date | lower Brier is better")
    for cap in [100, 15]:
        pooled, drop = regional_floor(rows, cap)
        label = "Two-day caps" if cap == 100 else "Also cap 2018 at 15%"
        print(f"{label}   regional RMS floor {pooled:.4f} pp   weakest leave-one-out {drop:.4f}")
    width, repeat, update = june_forecasts(rows)
    folds = [fold(rows, y) for y in YEARS[1:]]
    _, second, last = folds
    for year, f in zip(YEARS[1:], folds):
        print(
            f"{year}   MAE {f.mae:.3f} pp (frozen {f.frozen_mae:.3f})   Brier {f.score:.4f}   "
            f"zero mass {f.missed}/{f.n} (right mean {f.right_mean_zero})"
        )
    print(
        f"2022 + 2026   support floor {(second.floor + last.floor) / 2:.4f}   "
        f"frozen {(second.frozen_score + last.frozen_score) / 2:.4f}"
    )
    observed = (second.score + last.score) / 2
    linear = 2 * (0.2 - (second.mass + last.mass) / 2)
    print(
        f"Uniform plus weight w on the forecast   0.8 + {linear:.6f}w + "
        f"{observed - 0.8 - linear:.6f}w^2"
    )
    print(f"June 3 | 50c YES, 60c NO | earlier regional RMS {width:.3f} pp")
    for name, pts in [("repeat", repeat), ("update", update)]:
        p = value(pts)
        q = value([mean(pts)], width)
        print(
            f"{name:6}  mean {mean(pts):.3f}%   discrete {p:.3%} {choose(p, JUNE[0])}   "
            f"smoothed {q:.3%} {choose(q, JUNE[0])}"
        )
    may_p = value(project(MAY_READING, DAY_ONE), 3)
    june_p = value([mean(update)], width)
    for label, model, pair in [
        ("May 3 pp", may_p, MAY),
        ("June RMS", june_p, JUNE),
        ("June RMS later", june_p, LATER),
    ]:
        side = choose(model, pair[0])

        def display(strict):
            result = outcome(side, *pair[:2], strict=strict)
            if result is None:
                return "skip"
            return " / ".join(f"{x:+f}" for x in result)

        print(
            f"{label} {side}   strict {display(True)}   one side if filled (YES / NO) {display(False)}"
        )


if __name__ == "__main__":
    main()
