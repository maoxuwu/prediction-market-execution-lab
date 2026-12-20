"""Where did Wait fail when Now passed? Rebuild using the twelve test hours only."""

import argparse
import csv
from collections import Counter
from pathlib import Path

from research.rebuild_arrivals import orders, source
from research.rebuild_price_breaks import ready
from research.timing import HOURS
from research.waiting_book import Book
from research.waiting_snapshots import checked, snapshot

COUNTS = ("starts now_only high_at_send high_at_arrival expired_at_send "
          "expired_at_arrival other").split()


def explain(book, second, side, ask):
    """Classify one Now-only start. A higher ask is a price failure even without size."""
    start = 1000 * second
    limit = ask
    expired = None
    for stage, delay in (("send", 5000), ("arrival", 6000)):
        cut = start + delay
        q = book.at(cut)[side]
        if q and q.ask > limit:
            return "other" if expired else "high_at_" + stage
        if not (q and q.enough()):
            # Keep the lower bound at start - 30s. The upper bound stays strictly causal.
            expired = expired or "expired_at_" + stage
            q = book.at(cut, 30000 + delay)[side]
        if not q or not q.enough() or q.ask > limit:
            return "other"
        if stage == "send":
            if not ready(q):
                return "other"
            limit = q.ask
    if expired is None:
        raise ValueError("Wait passed both checks")
    return expired


def audit(messages, totals):
    for rows in messages.values():
        book = Book(rows, checked)
        for shift in (0, 150):
            counts = totals[shift]
            for second in range(300 + shift, 3301 + shift, 300):
                for side in (0, 1):
                    outcome = orders(book, second, side, 1)
                    if outcome is None:
                        continue
                    counts["starts"] += 1
                    ask, now, wait = outcome
                    if now and not wait:
                        counts["now_only"] += 1
                        counts[explain(book, second, side, ask)] += 1


def rebuild(folder, output):
    with HOURS.open(encoding="utf-8", newline="") as f:
        hours = list(csv.DictReader(f))
    catalog = source.catalog(folder / "markets_full.parquet", hours)
    results = {h["date"]: {0: Counter(), 150: Counter()} for h in hours}
    for hour in hours:
        path = folder / f"polymarket_orderbook_{hour['utc']}.parquet"
        audit(source.read_hour(path, catalog, hour, snapshot), results[hour["date"]])
    with output.open("x", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["date", "shift_seconds", *COUNTS])
        for day, shifts in sorted(results.items()):
            for shift, counts in shifts.items():
                writer.writerow([day, shift, *(counts[k] for k in COUNTS)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path, help="new CSV file")
    args = parser.parse_args()
    rebuild(args.folder, args.output)
