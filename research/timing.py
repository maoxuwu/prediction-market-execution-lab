"""Would an earlier election day have helped a buyer decide when to act?"""

import argparse
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from statistics import mean

from research.arrivals import table
from research.rebuild_arrivals import SCHEDULE
from research.waiting import LOT

HOURS = SCHEDULE.with_name("timing_hours.csv")
CELLS = SCHEDULE.with_name("timing_cells.csv")
HEADER = "panel date band older slow both cheaper dearer now_only wait_only neither now_saved wait_saved".split()
SCALE = 10**10  # exact fee-adjusted dollars per share
BP = SCALE // 10000
STRENGTH = 25


@dataclass(frozen=True)
class Cell:
    day: str
    features: tuple[int, int, int]
    both: int
    cheaper: int
    dearer: int
    now_only: int
    wait_only: int
    neither: int
    now_saved: int
    wait_saved: int

    @property
    def n(self):
        return self.both + self.now_only + self.wait_only + self.neither

    def value(self, wait, edge):
        count = self.both + (self.wait_only if wait else self.now_only)
        return count * edge * BP + (self.wait_saved if wait else self.now_saved)

    def difference(self, edge):
        return self.value(True, edge) - self.value(False, edge)


def load(path=CELLS):
    fields = "sample date utc clock events contracts sha256".split()
    dates = {p: {r["date"] for r in table(f, fields)}
             for p, f in (("history", SCHEDULE), ("test", HOURS))}
    if dates["history"] & dates["test"]:
        raise ValueError("overlapping dates")
    result = {"history": [], "test": []}
    seen = set()
    for row in table(path, HEADER):
        panel, day = row["panel"], row["date"]
        if panel not in dates or day not in dates[panel]:
            raise ValueError("unknown date")
        numbers = [int(row[k]) for k in HEADER[2:]]
        key = tuple(numbers[:3])
        r = Cell(day, key, *numbers[3:])
        if (min(numbers) < 0 or key[0] > 2 or max(key[1:]) > 1 or not r.n
                or r.cheaper + r.dearer > r.both or (day, key) in seen
                or r.now_saved > SCALE * (r.both + r.now_only)
                or r.wait_saved > SCALE * (r.both + r.wait_only)):
            raise ValueError("invalid or repeated cell")
        seen.add((day, key))
        result[panel].append(r)
    if [sum(r.n for r in result[p]) for p in ("history", "test")] != [936, 144]:
        raise ValueError("incomplete panel")
    return result["history"], result["test"], sorted(dates["test"])


def choose(history, day, features, edge):
    """Return two pre-trade wait flags. The current day's outcomes are never passed in."""
    prior = [r for r in history if r.day < day]
    if not prior:
        return False, False
    overall = Fraction(sum(r.difference(edge) for r in prior), sum(r.n for r in prior))
    local = sum(r.difference(edge) for r in prior if r.features == features)
    # Only the sign matters. The omitted denominator is local count + STRENGTH.
    return overall > 0, local + STRENGTH * overall > 0


def evaluate(history, test, days, edge):
    if type(edge) is not int or not 0 <= edge <= 500:
        raise ValueError("use 0 to 500 basis points")
    if not days or len(days) != len(set(days)) or any(r.day not in days for r in test):
        raise ValueError("inconsistent test calendar")
    if any(r.day in days for r in history):
        raise ValueError("test date in history")
    decisions = {(r.day, r.features): choose(history, r.day, r.features, edge) for r in test}
    totals = {k: Counter() for k in ("Now", "Wait", "Pooled", "By cell")}
    counts = Counter()
    for r in test:
        counts[r.day] += r.n
        answers = (False, True, *decisions[r.day, r.features])
        for a, wait in zip(totals.values(), answers, strict=True):
            a["wait"] += r.n * wait
            a["cheaper"] += r.cheaper * wait
            a["passed"] += r.both + (r.wait_only if wait else r.now_only)
            a[r.day] += LOT * r.value(wait, edge)
    for a in totals.values():
        a["usd"] = Fraction(sum(a[d] for d in days), SCALE)
        a["cents"] = mean(Fraction(100 * a[d], SCALE * (counts[d] or 1)) for d in days)
    return totals


def crossover(rows, equal_dates=False):
    """Edge per share, in cents, where always waiting ties always buying now."""
    sizes = Counter()
    for r in rows:
        sizes[r.day] += r.n
    weights = {k: Fraction(1, sizes[k] if equal_dates else 1) for k in sizes}
    savings = sum(weights[r.day] * r.difference(0) for r in rows)
    missed = sum(weights[r.day] * (r.now_only - r.wait_only) for r in rows)
    return 100 * savings / (SCALE * missed) if missed else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edge-bp", type=int, default=100, help="assumed edge in bp of $1 (0 to 500)")
    args = parser.parse_args()
    history, test, days = load()
    if not 0 <= args.edge_bp <= 500:
        parser.error("edge must be between 0 and 500 bp")
    totals = evaluate(history, test, days, args.edge_bp)
    print(f"Assumed edge per share: {args.edge_bp / 100:.2f} cents above the initial all-in ask")
    print("Dates        starts   both   cheaper   now only  wait only  neither")
    for day in days:
        rows = [r for r in test if r.day == day]
        counts = (sum(getattr(r, k) for r in rows)
                  for k in ("n", "both", "cheaper", "now_only", "wait_only", "neither"))
        print(day, "{:>8} {:>6} {:>9} {:>10} {:>10} {:>8}".format(*counts))
    print("\nRule       waited   saved   passed   scenario USD   equal-date c/intent")
    for name, r in totals.items():
        print(f"{name:<10} {r['wait']:>6} {r['cheaper']:>7} {r['passed']:>8}"
              f" {float(r['usd']):>14.4f} {float(r['cents']):>21.4f}")
    print("Saved counts cheaper common buys. Display checks only. No fills or payouts assumed.")
    for equal in (False, True):
        edge = crossover(test, equal)
        if edge is not None:
            weight = "per date" if equal else "per start"
            print(f"Now and Wait tie at {float(edge):.3f} cents per share ({weight}, retrospective).")


if __name__ == "__main__":
    main()
