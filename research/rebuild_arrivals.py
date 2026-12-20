"""Replay the US primary windows from local, hash-checked PMXT and Polyflux files."""

import argparse
import csv
from collections import Counter
from pathlib import Path

from research import rebuild_waiting as source
from research.rebuild_price_breaks import first, ready
from research.waiting_book import Book
from research.waiting_snapshots import Snapshot, checked, reset, snapshot

SCHEDULE = source.INDEX.with_name("arrival_hours.csv")
TRIALS = "clock reader event market side second lag ask now wait paid".split()
AUDIT = ("clock snapshots late both observed_only early_only changed "
         "changes_alone sheets_alone either jointly").split()


def orders(book, second, side, lag, delivery=None):
    """Price in 1/10,000 dollars or zero if eligibility cannot be shown."""
    if delivery is None:
        delivery = book

    def quote(offset):
        return book.at(1000 * (second + offset))[side]

    ask = quote(0)
    if not ready(ask):
        return None

    def attempt(offset):
        limit = quote(offset)
        if ready(limit) and limit.ask <= ask.ask:
            arrival = delivery.at(1000 * (second + offset + lag))[side]
            if arrival and arrival.enough() and arrival.ask <= limit.ask:
                return arrival.ask
        return 0

    return ask.ask, attempt(0), attempt(5)


def early(rows, kind="all"):
    """Deliberate leakage control. Only the designated messages arrive early."""
    for row in rows:
        if (kind == "all" or (kind == "sheet" and isinstance(row, Snapshot))
                or (kind == "change" and getattr(row, "change", False))):
            yield row._replace(receipt=row.time)
        else:
            yield row


def fixed_times(messages):
    """Count the same preassigned times, irrespective of signals or outcomes."""
    counts = Counter()
    for rows in messages.values():
        for r in rows:
            if isinstance(r, Snapshot):
                counts["snapshots"] += 1
                counts["late"] += int(r.receipt - r.time > 30_000)
        books = {k: Book(early(rows, k), checked) for k in ("actual", "all", "change", "sheet")}
        for t in range(300, 3301, 300):
            for side in (0, 1):
                def state(k):
                    path = orders(books[k], t, side, 1)
                    return None if path is None else tuple(map(bool, path[1:]))

                a, b = state("actual"), state("all")
                if a is None or b is None:
                    if a != b:
                        counts["observed_only" if b is None else "early_only"] += 1
                    continue
                counts["both"] += 1
                if a != b:
                    counts["changed"] += 1
                    c, s = state("change") == b, state("sheet") == b
                    reason = ("either" if c and s else "changes_alone" if c
                              else "sheets_alone" if s else "jointly")
                    counts[reason] += 1
    return [counts[k] for k in AUDIT[1:]]


def trials(clock, messages, labels):
    """Reselect the first break separately under each clock and book convention."""
    for reader, merge in [("observed", checked), ("reset", reset), ("early", checked)]:
        data = ({k: list(early(v)) for k, v in messages.items()}
                if reader == "early" else messages)
        starts = first(data, labels, merge)
        for event, (t, _, k, side) in sorted(starts.items(), key=lambda x: int(x[0])):
            book = Book(data[k], merge)
            views = [(reader, book)]
            if reader == "observed":
                # Let a reviewer see delayed reports, never the buyer setting the limit.
                views.append(("recheck", Book(early(data[k]), merge)))
            for name, delivery in views:
                for lag in (1, 5):
                    ask, now, wait = orders(book, t, side, lag, delivery)
                    yield clock, name, event, k, side, t, lag, ask, now, wait


def label(path, cases):
    """Stop if a closed binary payment proxy is missing. Never silently drop an intent."""
    keys = {str(r[3]) for r in cases}
    outcomes = {}
    columns = "market_id event_id closed uma_resolution_status outcomes outcome_prices".split()
    for block in source.selected(path, keys, "market_id", columns):
        for r in block.to_pylist():
            market = r["market_id"]
            if (market in outcomes or not r["closed"] or r["uma_resolution_status"] != "resolved"
                    or r["outcomes"] != ["Yes", "No"]
                    or r["outcome_prices"] not in (["0", "1"], ["1", "0"])):
                raise ValueError("cannot establish a closed binary endpoint")
            outcomes[market] = r["event_id"], r["outcome_prices"]
    for row in cases:
        event, pair = outcomes[str(row[3])]
        if event != row[2]:
            raise ValueError("event mismatch")
        yield (*row, pair[row[4]])


def rebuild(folder, dest):
    with SCHEDULE.open(encoding="utf-8", newline="") as f:
        hours = list(csv.DictReader(f))
    path = folder / "markets_full.parquet"
    events = source.catalog(path, hours)
    labels = {int(r["market_id"]): event for event, group in events.items() for r in group}
    grid, cases = [], []
    for hour in hours:
        file = folder / f"polymarket_orderbook_{hour['utc']}.parquet"
        data = source.read_hour(file, events, hour, snapshot)
        grid.append([hour["clock"], *fixed_times(data)])
        cases.extend(trials(hour["clock"], data, labels))
        del data
    export(dest, grid, list(label(path, cases)))


def export(dest, grid, cases):
    dest.mkdir()
    for name, header, rows in [("grid", AUDIT, grid), ("cases", TRIALS, cases)]:
        with (dest / f"arrival_{name}.csv").open("x", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(header)
            w.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("dest", type=Path, help="new directory for both CSVs")
    args = parser.parse_args()
    rebuild(args.folder, args.dest)


if __name__ == "__main__":
    main()
