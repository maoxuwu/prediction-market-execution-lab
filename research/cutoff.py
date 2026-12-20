"""Does the apparent cost of one more second move with the replay's age limit?"""

import argparse
import csv
from collections import Counter
from pathlib import Path

from research.arrivals import table
from research.rebuild_arrivals import orders, source
from research.rebuild_price_breaks import ready
from research.rebuild_timing import outcome
from research.timing import BP, HOURS, SCALE
from research.waiting import LOT
from research.waiting_book import Book, MIN_SIZE
from research.waiting_snapshots import checked, snapshot

DATA = HOURS.with_name("timing_cutoff.csv")
FIELDS = "date age lifetime lag pairs higher lower change".split()
# At 10s tighten the evidence window. At 20s and 24s change only the delay.
CASES = ((10, 30, 1), (10, 16, 1), (20, 30, 1), (20, 30, 5), (24, 30, 1), (24, 30, 5))


class Window:
    def __init__(self, book, lifetime):
        self.book = book
        self.ms = 1000 * lifetime

    def at(self, cut):
        return self.book.at(cut, age=self.ms)


def advantage(window, second, side, lag):
    """Wait minus Now per share, in 1e-10 dollars. Assume a 1-cent net edge."""
    trade = orders(window, second, side, lag)
    if trade is None:
        raise ValueError("ineligible start in matched pair")
    _, _, _, now_only, wait_only, _, now_saved, wait_saved = outcome(*trade)
    return wait_saved - now_saved + 100 * BP * (wait_only - now_only)


def signature(q):
    return q.bid, q.ask, q.size, q.stamp, (q.opposite or 0) >= MIN_SIZE


def collect(book, cells):
    """Match using only the two starting states. Score both choices at each start."""
    previous = (None, None)
    for second in range(300, 3300):
        current = book.at(second * 1000)
        for side, (a, b) in enumerate(zip(previous, current)):
            if not ready(a) or not ready(b) or signature(a) != signature(b):
                continue
            age_ms = second * 1000 - b.stamp
            for age, lifetime, lag in CASES:
                if age_ms - 1000 <= age * 1000 < age_ms:
                    view = Window(book, lifetime)
                    before = advantage(view, second - 1, side, lag)
                    after = advantage(view, second, side, lag)
                    cells[age, lifetime, lag].update(
                        pairs=1, higher=int(before > after), lower=int(before < after),
                        change=before - after)
        previous = current


def rebuild(folder, output):
    with HOURS.open(encoding="utf-8", newline="") as f:
        hours = list(csv.DictReader(f))
    catalog = source.catalog(folder / "markets_full.parquet", hours)
    dates = {h["date"]: {case: Counter() for case in CASES} for h in hours}
    for h in hours:
        path = folder / f"polymarket_orderbook_{h['utc']}.parquet"
        for rows in source.read_hour(path, catalog, h, snapshot).values():
            collect(Book(rows, checked), dates[h["date"]])
    with output.open("x", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(FIELDS)
        for day, cells in sorted(dates.items()):
            for case, cell in cells.items():
                writer.writerow([day, *case, *(cell[k] for k in FIELDS[4:])])


def totals(path=DATA):
    with HOURS.open(encoding="utf-8", newline="") as f:
        days = {r["date"] for r in csv.DictReader(f)}
    expected = {(d, *case) for d in days for case in CASES}
    sums = {case: Counter() for case in CASES}
    sizes = {}
    for r in table(path, FIELDS):
        case = tuple(int(r[k]) for k in FIELDS[1:4])
        key = r["date"], *case
        n, up, down, change = (int(r[k]) for k in FIELDS[4:])
        if (key not in expected or min(n, up, down) < 0 or up + down > n
                or sizes.setdefault(key[:2], n) != n
                or (change > 0 and not up) or (change < 0 and not down)):
            raise ValueError("inconsistent matched pairs")
        expected.remove(key)
        sums[case].update(pairs=n, higher=up, lower=down, change=change)
    if expected:
        raise ValueError("missing date or case")
    return sums


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", type=Path, nargs=2, metavar=("INPUT", "OUTPUT"))
    args = parser.parse_args()
    if args.rebuild:
        rebuild(*args.rebuild)
        return
    print("Wait advantage before minus after, cents per five shares. Display checks only.")
    for (age, lifetime, lag), row in totals().items():
        n = row["pairs"]
        mean = f"{100 * LOT * row['change'] / (SCALE * n):+.3f}" if n else "unavailable"
        print(f"Cross {age}s, lifetime {lifetime}s, delay {lag}s: {mean} ({n} pairs)")


if __name__ == "__main__":
    main()
