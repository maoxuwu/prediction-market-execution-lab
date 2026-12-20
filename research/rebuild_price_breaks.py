"""Offline rebuild of the first price break per scheduled election event."""

import argparse
import csv
import sys
from decimal import Decimal
from pathlib import Path

from research import rebuild_waiting as source
from research.price_breaks import HEADER, LAGS
from research.waiting import LOT
from research.waiting_snapshots import checked, reset, snapshot
from research.waiting_book import Book, MIN_SIZE, ONE


def net(price, selling=False):
    """Dollars per share. Fee is a scenario for either transaction."""
    p = Decimal(price) / ONE
    fee = Decimal("0.04") * p * (1 - p)
    return p - fee if selling else p + fee


def ready(offer):
    return offer and 500 <= offer.ask <= 9000 and offer.enough()


def first(events, labels, combine=reset):
    """Keep the first signal per event, regardless of later quote or outcome coverage."""
    starts = {}
    for market, rows in events.items():
        event = labels[market]
        book = Book(rows, combine)
        last = starts[event][0] if event in starts else 3300
        for second in range(300, last + 1):
            cut = second * 1000
            for side, quote in enumerate(book.at(cut)):
                if not ready(quote):
                    continue
                old = book.at(cut - 30_000)[side]
                if old is None:
                    continue
                edge = Decimal(old.bid + old.ask) / (2 * ONE) - net(quote.ask)
                candidate = (second, -edge, market, side)
                if edge >= Decimal("0.02") and (event not in starts or candidate < starts[event]):
                    starts[event] = candidate
            if event in starts and second == starts[event][0]:
                break
    return starts


def purchase(book, cut, side, cap, lag):
    quote = book.at(cut + lag * 1000)[side]
    if quote and quote.ask <= cap and quote.enough():
        return LOT * net(quote.ask), int(quote.stamp > cut)
    return 0, 0


def observations(events, starts, combine=reset):
    for event, (second, _, market, side) in sorted(starts.items()):
        book = Book(events[market], combine)
        cut = second * 1000
        q = book.at(cut)[side]
        delayed = book.at(cut + 5000)[side]
        wait = bool(ready(delayed) and delayed.ask <= q.ask)
        end = book.at(cut + 60_000)[side]
        db = end.bid - q.bid if end else ""
        da = end.ask - q.ask if end else ""
        for lag in LAGS:
            a = purchase(book, cut, side, q.ask, lag)
            b = purchase(book, cut + 5000, side, delayed.ask, lag) if wait else (0, 0)
            sale = 0
            if (a[0] or b[0]) and end and (end.opposite or 0) >= MIN_SIZE:
                later = book.at(cut + (60 + lag) * 1000)[side]
                if later and later.bid >= end.bid and (later.opposite or 0) >= MIN_SIZE:
                    sale = LOT * net(later.bid, selling=True)
            yield event, market, side, second, lag, db, da, int(wait), *a, *b, sale


def outcomes(catalogue, selected):
    """Read the frozen catalogue only for scoring, after entry and exit checks."""
    result = {}
    fields = ["market_id", "outcomes", "closed", "outcome_prices"]
    for batch in source.selected(catalogue, selected, "market_id", fields):
        for row in batch.to_pylist():
            key = row["market_id"]
            if row["outcomes"] != ["Yes", "No"] or key in result:
                raise ValueError("ambiguous catalogue")
            pair = tuple(map(Decimal, row["outcome_prices"] or ()))
            result[key] = pair if row["closed"] and pair in ((0, 1), (1, 0)) else ("", "")
    if result.keys() != selected:
        raise ValueError("missing market")
    return result


def rebuild(folder, hours, writer):
    path = folder / "markets_full.parquet"
    roster = source.catalog(path, hours)
    labels = {int(r["market_id"]): event for event, group in roster.items() for r in group}
    rows = []
    for hour in hours:
        file = folder / f"polymarket_orderbook_{hour['utc']}.parquet"
        messages = source.read_hour(file, roster, hour, snapshot)
        baseline = first(messages, labels)
        revised = first(messages, labels, checked)
        for name, starts, match in [("reset", baseline, reset), ("fixed", baseline, checked),
                                    ("rescan", revised, checked)]:
            rows.extend((name, hour["clock"], *r) for r in observations(messages, starts, match))
    result = outcomes(path, {str(r[3]) for r in rows})
    writer.writerow(HEADER)
    for row in rows:
        writer.writerow((*row, result[str(row[3])][row[4]]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--clock", help="one non-reference hour in waiting_hours.csv")
    args = parser.parse_args()
    with source.INDEX.open(encoding="utf-8", newline="") as f:
        hours = [r for r in csv.DictReader(f) if r["sample"] != "reference"
                 and (not args.clock or r["clock"] == args.clock)]
    if not hours:
        parser.error("no matching hours")
    rebuild(args.folder, hours, csv.writer(sys.stdout, lineterminator="\n"))


if __name__ == "__main__":
    main()
