"""Optional offline rebuild from the same six raw files used by repeat_fills."""

import argparse
import csv
from bisect import bisect_left
from collections import defaultdict
from fractions import Fraction
from itertools import groupby
from pathlib import Path

from .rebuild_fill_order import passive
from .rebuild_repeat_fills import DAYS, SOURCES, catalog, ingest
from .recovery import Decision, History, Second, CONTRACTS, SLOTS


def totals(legs):
    return sum(x[2] for x in legs), sum(x[3] for x in legs)


def measure(tape, day, market, race, *, history=False):
    """Input (second, active YES buy, shares, YES cash), sorted by time."""
    times = [t[0] for t in tape]
    if times != sorted(times):
        raise ValueError("Out-of-order block seconds")

    def window(left, right):
        return tape[bisect_left(times, left):bisect_left(times, right)]

    def buying(legs, yes):
        return totals([(t, active, q, u if yes else q - u)
                       for t, active, q, u in legs if active == yes])

    for m in SLOTS:
        cutoff = m - 10
        slow, fast = window(cutoff - 600, cutoff - 60), window(cutoff - 60, cutoff)
        q0, u0 = totals(slow)
        q1, u1 = totals(fast)
        if not q0 or not q1:
            continue
        change = Fraction(u1, q1) - Fraction(u0, q0)
        if abs(change) < Fraction(2, 100):
            continue
        yes = change < 0
        if not yes:
            u0, u1 = q0 - u0, q1 - u1
        line = (Fraction(u0, q0) + Fraction(u1, q1)) / 2

        future = [(t, active == yes, q, u if yes else q - u)
                  for t, active, q, u in window(m, m + 300)]
        purchases = [x for x in future if x[1]]
        sales = [x for x in future if not x[1]]
        sold_high = sum(q for _, _, q, u in sales if u * line.denominator >= q * line.numerator)
        decision = Decision(day, race, market, m, int(yes), q0, u0, q1, u1,
                            *totals(purchases), *totals(sales), sold_high)
        shared = []
        for t, items in groupby(future, key=lambda x: x[0]):
            legs = list(items)
            buy = totals([x for x in legs if x[1]])
            sell = totals([x for x in legs if not x[1]])
            if buy[0] and sell[0]:
                shared.append(Second(market, t, *buy, *sell))
        if history:
            yield decision, shared, History(market, m, *buying(slow, yes), *buying(fast, yes))
        else:
            yield decision, shared


def day_rows(db, day, *, history=False):
    """Match passive legs to each incoming summary before counting any volume."""
    assets = {asset: (market, yn) for asset, market, yn in
              db.sql("SELECT asset, market, yn FROM assets").fetchall()}
    events = dict(db.sql("""
        SELECT market, dense_rank() OVER (ORDER BY race)
          FROM markets WHERE day=?
    """, params=[day]).fetchall())
    if len(events) != CONTRACTS[day]:
        raise ValueError("Contract selection changed")
    rows = db.sql("""
        SELECT t, block_no, log_no, market, asset, if(buy, 'buy', 'sell'),
               id0, q, u, incoming, valid_id
          FROM tape JOIN assets USING (market,yn)
         ORDER BY block_no, log_no
    """).fetchall()
    tape = defaultdict(list)
    for leg in passive(rows):
        market, yes = assets[leg.token]
        active_buy = (leg.side == "sell") == bool(yes)
        value = leg.cash if yes else leg.quantity - leg.cash
        tape[market].append((leg.second, active_buy, leg.quantity, value))
    for market, race in sorted(events.items()):
        yield from measure(tape[market], day, market, race, history=history)


def write(rows, main, matched):
    windows, seconds = csv.writer(main, lineterminator="\n"), csv.writer(matched, lineterminator="\n")
    windows.writerow(Decision._fields)
    seconds.writerow(Second._fields)
    for row, pairs in rows:
        windows.writerow(row)
        seconds.writerows(pairs)


def write_history(rows, stream):
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(History._fields)
    writer.writerows(rows)


def main():
    import duckdb

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path, help="new directory for the output CSVs")
    parser.add_argument("--with-sides", action="store_true", help="also write historical buy totals")
    args = parser.parse_args()
    rows = []
    with duckdb.connect(config={"threads": 1, "autoinstall_known_extensions": False}) as db:
        catalog(db, args.folder / "markets.parquet")
        for day in DAYS:
            ingest(db, day, args.folder / SOURCES["partitions"][day]["file"])
            rows.extend(day_rows(db, day, history=args.with_sides))
    args.output.mkdir()
    with (args.output / "moves.csv").open("x", newline="", encoding="utf-8") as a, \
            (args.output / "paired_seconds.csv").open("x", newline="", encoding="utf-8") as b:
        write((row[:2] for row in rows), a, b)
    if args.with_sides:
        with (args.output / "past_sides.csv").open("x", newline="", encoding="utf-8") as f:
            write_history((row[2] for row in rows), f)


if __name__ == "__main__":
    main()
