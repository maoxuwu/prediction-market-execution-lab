"""Rebuild day-by-feature cells from the 32 local hours and the pinned catalogue."""

import argparse
import csv
from collections import defaultdict
from pathlib import Path

from research.rebuild_arrivals import SCHEDULE, orders, source
from research.rebuild_price_breaks import net, ready
from research.timing import HEADER, HOURS, SCALE
from research.waiting_book import Book, Update
from research.waiting_snapshots import checked, snapshot


def slow(rows, cut):
    """Maximum observed delay per source timestamp in the last minute of receipts."""
    delays = {}
    for r in rows:
        if (isinstance(r, Update) and r.change and 0 <= r.time < cut
                and cut - 60000 <= r.receipt < cut):
            delays[r.time] = max(delays.get(r.time, 0), r.receipt - r.time)
    return len(delays) >= 5 and 5 * sum(x > 1000 for x in delays.values()) >= len(delays)


def bucket(ask, age, lagging):
    return int(ask >= 2000) + int(ask >= 7000), int(age > 10000), int(lagging)


def outcome(ask, now, wait):
    """Improvements over the initial offer, conditional on each delivery check."""
    def saved(price):
        return int((net(ask) - net(price)) * SCALE) if price else 0

    return (int(bool(now and wait)), int(0 < wait < now), int(0 < now < wait),
            int(bool(now and not wait)), int(bool(wait and not now)),
            int(not now and not wait), saved(now), saved(wait))


def collect(panel, day, messages, cells):
    for rows in messages.values():
        book = Book(rows, checked)
        for second in range(300, 3301, 300):
            cut = second * 1000
            lagging = None
            for side, q in enumerate(book.at(cut)):
                if not ready(q):
                    continue
                if lagging is None:
                    lagging = slow(rows, cut)
                features = bucket(q.ask, cut - q.stamp, lagging)
                values = outcome(*orders(book, second, side, 1))
                cell = cells[(panel, day, *features)]
                for i, value in enumerate(values):
                    cell[i] += value


def rebuild(folder, output):
    schedule = []
    for panel, path in (("history", SCHEDULE), ("test", HOURS)):
        with path.open(encoding="utf-8", newline="") as f:
            schedule.extend((panel, r) for r in csv.DictReader(f))
    catalog = source.catalog(folder / "markets_full.parquet", [hour for _, hour in schedule])
    cells = defaultdict(lambda: [0] * 8)
    for panel, hour in schedule:
        path = folder / f"polymarket_orderbook_{hour['utc']}.parquet"
        messages = source.read_hour(path, catalog, hour, snapshot)
        collect(panel, hour["date"], messages, cells)
        del messages
    with output.open("x", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(HEADER)
        for key, values in sorted(cells.items()):
            writer.writerow([*key, *values])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path, help="new CSV file")
    args = parser.parse_args()
    rebuild(args.folder, args.output)
