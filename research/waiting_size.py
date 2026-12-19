"""When a price has no verifiable size, how often does evidence arrive later?"""

import argparse
import csv
from collections import Counter
from pathlib import Path
from typing import NamedTuple

from research.waiting_book import Book, MIN_SIZE

DATA = Path(__file__).with_name("data") / "waiting_size.csv"
COUNTS = ("ready", "short", "unknown", "tries", "shown", "new", "slow",
          "discount_tries", "discount_shown", "wider_tries", "wider_shown")
HEADER = ("sample", "date", "clock", *COUNTS)


class Trial(NamedTuple):
    second: int | None = None
    shown: bool = False
    fresh: bool = False
    slow: bool = False


def attempt(grid, cut, change=0):
    """Check once per second. Keep the trigger fixed across the three arrival tests."""
    if grid[0] is None or grid[0].size is not None:
        raise ValueError("requires an offer with unknown size")
    cap = grid[0].ask + change  # price units of $0.0001
    for second in range(1, 56):
        quote = grid[second]
        if quote is None or quote.ask > cap or not quote.enough():
            continue

        def qualifies(q):
            # Pay at most the trigger offer, even if the cap was more generous.
            return q is not None and q.ask <= quote.ask and q.enough()

        arrival = grid[second + 1]
        shown = qualifies(arrival)
        fresh = shown and arrival.stamp is not None and arrival.stamp > cut + second * 1000
        return Trial(second, shown, fresh, qualifies(grid[second + 5]))
    return Trial()


def count_hour(events):
    counts = Counter()
    for rows in events.values():
        book = Book(rows)
        for cut in range(300_000, 3_300_001, 300_000):
            start = book.at(cut)
            for side, q in enumerate(start):
                if q is None or not 500 <= q.ask <= 9000:
                    continue
                if q.size is not None:
                    counts["ready" if q.size >= MIN_SIZE else "short"] += 1
                    continue
                counts["unknown"] += 1
                grid = [q] + [book.at(cut + s * 1000)[side] for s in range(1, 61)]
                for prefix, change in (("", 0), ("discount_", -200), ("wider_", 100)):
                    result = attempt(grid, cut, change)
                    counts[prefix + "tries"] += result.second is not None
                    counts[prefix + "shown"] += result.shown
                    if not prefix:
                        counts["new"] += result.fresh
                        counts["slow"] += result.slow
    return counts


def load(path=DATA):
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != list(HEADER):
            raise ValueError("unexpected size columns")
        seen = set()
        for row in reader:
            key = row["clock"]
            if not key or key in seen or None in row or not all(row[k] for k in HEADER):
                raise ValueError("missing or duplicate size record")
            seen.add(key)
            n = Counter({k: int(row[k]) for k in COUNTS})
            if min(n.values()) < 0 or not (
                n["discount_tries"] <= n["tries"] <= n["wider_tries"] <= n["unknown"]
                and n["new"] <= n["shown"] <= n["tries"]
                and n["slow"] <= n["tries"]
                and n["discount_shown"] <= n["discount_tries"]
                and n["wider_shown"] <= n["wider_tries"]
            ):
                raise ValueError("inconsistent cohort counts")
            yield row["sample"], key, n


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--by-hour", action="store_true")
    args = parser.parse_args()
    totals = {}
    for sample, clock, counts in load():
        totals.setdefault(clock if args.by_hour else sample, Counter()).update(counts)
    print("group", *COUNTS)
    for name, counts in totals.items():
        print(name, *(counts[k] for k in COUNTS))


if __name__ == "__main__":
    main()
