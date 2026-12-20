"""Can a fixed blend improve Brier loss on UK by-election dates?"""

import argparse
import csv
import hashlib
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from itertools import groupby
from math import fsum, isfinite
from pathlib import Path
from statistics import fmean

DATA = Path(__file__).parent / "data" / "retention.csv"
DIGEST = "3df9dfbf2ebf52414d5b779c82a919eec54a2b1bb0f4d48853d44f2346cc8baa"
# A post-election roster check, only used in the two explicit sensitivities.
NO_ENTRY = date(2016, 12, 1)


@dataclass(frozen=True)
class Seat:
    parliament: int
    day: date
    margin: float
    held: int

    def __post_init__(self):
        if not 0 < self.margin <= 1 or self.held not in (0, 1):
            raise ValueError("Invalid margin or outcome")


@dataclass(frozen=True)
class Prediction:
    seat: Seat
    prior_days: int
    base: float
    weighted: float


@dataclass(frozen=True)
class Loss:
    days: int
    seats: int
    base: float
    weighted: float
    linear: float
    quadratic: float

    def change(self, weight):
        """Squared loss of the blend minus squared loss of the baseline."""
        if not 0 <= weight <= 1:
            raise ValueError("Blend weight must be in [0, 1]")
        return weight * (self.linear + weight * self.quadratic)


def load(path=DATA):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("The derived input changed")
    reader = csv.DictReader(raw.decode("utf-8").splitlines())
    if reader.fieldnames != ["parliament", "date", "margin", "held"]:
        raise ValueError("Unexpected columns")
    rows = []
    for r in reader:
        seat = Seat(int(r["parliament"]), date.fromisoformat(r["date"]),
                    float(r["margin"]), int(r["held"]))
        rows.append(seat)
    if Counter(s.parliament for s in rows) != {55: 20, 56: 10, 57: 5, 58: 23}:
        raise ValueError("Unexpected coverage")
    if sum(s.day == NO_ENTRY for s in rows) != 1:
        raise ValueError("The roster sensitivity requires one unique date")
    return rows


def forecast(history, margin):
    """At most one unit per date before reweighting by the margin kernel."""
    history = tuple(history)
    sizes = Counter(s.day for s in history)
    n = len(sizes)
    if n < 8:
        raise ValueError("Need at least eight earlier dates")
    if not 0 < margin <= 1:
        raise ValueError("Margin must be a fraction in (0, 1]")
    base = (1 + fsum(s.held / sizes[s.day] for s in history)) / (n + 2)
    mass = [1 / (sizes[s.day] * (1 + ((margin - s.margin) / .10) ** 2))
            for s in history]
    hits = fsum(w * s.held for w, s in zip(mass, history, strict=True))
    weighted = (1 + n * hits / fsum(mass)) / (n + 2)
    return n, base, weighted


def replay(rows, roster="ignore"):
    """Rebuild history before each poll. Every eligible date counts once."""
    rows = sorted(rows, key=lambda r: (r.day, r.margin))
    if roster not in ("ignore", "target", "refit"):
        raise ValueError("Unknown treatment of non-entry")
    predictions = []
    for day, group in groupby(rows, key=lambda r: r.day):
        batch = list(group)
        if len({r.parliament for r in batch}) != 1:
            raise ValueError("One date spans two parliaments")
        if batch[0].parliament <= 55:
            continue
        history = [r for r in rows if (day - r.day).days > 14
                   and not (roster == "refit" and r.day == NO_ENTRY)]
        for seat in batch:
            n, b, p = forecast(history, seat.margin)
            if roster != "ignore" and day == NO_ENTRY:
                b = p = 0.
            predictions.append(Prediction(seat, n, b, p))
    return predictions


def score(predictions):
    dates = defaultdict(list)
    for row in predictions:
        if not all(isfinite(v) and 0 <= v <= 1 for v in (row.base, row.weighted)):
            raise ValueError("Invalid probability")
        y = row.seat.held
        shift = row.weighted - row.base
        dates[row.seat.day].append(((row.base - y) ** 2, (row.weighted - y) ** 2,
                                    2 * (row.base - y) * shift, shift ** 2))
    if not dates:
        raise ValueError("Empty scoring set")
    by_day = [tuple(map(fmean, zip(*values))) for values in dates.values()]
    return Loss(len(dates), sum(map(len, dates.values())), *map(fmean, zip(*by_day)))


def leave_one_day(predictions):
    """Remove the day's score. All later probabilities remain fixed."""
    predictions = tuple(predictions)
    days = sorted({r.seat.day for r in predictions})
    return {day: score([r for r in predictions if r.seat.day != day]) for day in days}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weight", type=float, default=.25,
                        help="fraction assigned to the weighted forecast (0 to 1)")
    parser.add_argument("--daily", action="store_true", help="list original daily losses")
    args = parser.parse_args()
    if not 0 <= args.weight <= 1:
        parser.error("weight must be between 0 and 1")
    rows = load()
    print(f"Margin weight {args.weight:.2%}. Negative changes favour the blend.")
    print("Roster     Dates  Seats     Base   Margin       L         Q      Blend change")
    for scenario in ("ignore", "target", "refit"):
        pred = replay(rows, scenario)
        s = score(pred)
        print(f"{scenario:9} {s.days:5} {s.seats:6} {s.base:8.6f} {s.weighted:8.6f}"
              f" {s.linear:+.6f} {s.quadratic:+.6f}  {s.change(args.weight):+.8f}")
        omitted = leave_one_day(pred)
        negatives = sum(v.linear < 0 for v in omitted.values())
        reversals = [str(day) for day, v in omitted.items() if v.change(1) < 0]
        result = (f"Margin beats base after omitting {', '.join(reversals)}."
                  if reversals else "No single date reverses the endpoint ranking.")
        print(f"  {negatives} omissions give a negative slope. {result}")
    if args.daily:
        print("Date        Seats      Base    Margin    Change")
        for day, batch in groupby(replay(rows), key=lambda r: r.seat.day):
            s = score(list(batch))
            print(f"{day}  {s.seats:5}  {s.base:.6f}  {s.weighted:.6f}  {s.change(1):+.6f}")


if __name__ == "__main__":
    main()
