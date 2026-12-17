"""Compare ten shares of each of two YES contracts with a one-winner assumption."""

import argparse
import csv
from collections import Counter, defaultdict
from dataclasses import dataclass, fields
from decimal import Decimal
from pathlib import Path

DATA = Path(__file__).with_name("data") / "shortlist.csv"
LOT = 10


@dataclass(frozen=True)
class Basket:
    day: str
    race: int
    second: int
    visible: int
    cost: Decimal
    winners: int
    warning: int
    recheck: str

    @property
    def event(self):
        return self.day, self.race

    @property
    def pnl(self):
        return self.winners * LOT - self.cost


def read(path=DATA):
    with path.open(encoding="utf-8", newline="") as f:
        data = csv.reader(f)
        if next(data, []) != [attr.name for attr in fields(Basket)]:
            raise ValueError("Unexpected basket columns")
        result = []
        seen = set()
        for day, race, t, n, cost, winners, flag, later in data:
            b = Basket(day, int(race), int(t), int(n), Decimal(cost), int(winners), int(flag), later)
            key = b.event, b.second
            if (key in seen or b.race <= 0 or b.second not in range(900, 17100, 300)
                    or b.visible < 2 or not b.cost.is_finite() or not 2 <= b.cost < LOT
                    or b.winners not in (0, 1, 2) or b.warning not in (0, 1)
                    or later not in ("both", "one", "none", "missing")):
                raise ValueError(f"Invalid or repeated basket {key}")
            result.append(b)
            seen.add(key)
    return result


def first(baskets):
    earliest = {}
    for b in sorted(baskets, key=lambda row: (row.day, row.second, row.race)):
        earliest.setdefault(b.event, b)
    return list(earliest.values())


def scenarios(rows):
    start = first(rows)
    return {
        "First": start,
        "Skip flagged first": [b for b in start if not b.warning],
        "First unflagged": first(b for b in rows if not b.warning),
        "Every check": rows,
    }


def totals(baskets):
    counts = Counter(b.recheck for b in baskets)
    cost = sum((b.cost for b in baskets), Decimal(0))
    assumed = LOT * len(baskets) - cost
    correction = LOT * sum(b.winners - 1 for b in baskets)
    return (len(baskets), cost, assumed, correction, assumed + correction,
            *(counts[k] for k in ("both", "one", "none", "missing")))


def weighting(rows):
    """Mean dollars per basket under three weighting rules."""
    events = defaultdict(list)
    for b in rows:
        events[b.event].append(b.pnl)
    if not events:
        raise ValueError("No observations")
    start = sum(b.pnl for b in first(rows)) / len(events)
    equal = sum(sum(gains) / len(gains) for gains in events.values()) / len(events)
    every = sum(b.pnl for b in rows) / len(rows)
    return start, equal, every


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    rows = read()
    parser.add_argument("--omit", choices=sorted({b.day for b in rows}), help="Drop one election date")
    omit = parser.parse_args().omit
    chosen = [b for b in rows if b.day != omit]
    print("Ten YES on each name. Static replay, dollars. Last four columns recheck at +1 minute.")
    print("Selection              N      Cost    One wins    Change       Net   Both One None Unknown")
    for label, sample in scenarios(chosen).items():
        n, cost, assumed, delta, net, both, one, none, missing = totals(sample)
        print(f"{label:20} {n:3} {cost:9.2f} {assumed:11.2f} {delta:9} {net:9.2f}"
              f" {both:6} {one:3} {none:4} {missing:7}")
    a, b, c = weighting(chosen)
    print(f"Mean per basket    first {a:+.2f}, equal race {b:+.2f}, every check {c:+.2f}")


if __name__ == "__main__":
    main()
