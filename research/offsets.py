"""Move the five-minute clock by every whole second. Offline display checks only."""

import argparse
import csv
from collections import Counter
from fractions import Fraction
from pathlib import Path
from statistics import mean, median

from research.arrivals import table
from research.rebuild_arrivals import orders, source
from research.rebuild_price_breaks import net, ready
from research.rebuild_timing import outcome
from research.timing import BP, HOURS, SCALE
from research.waiting import LOT
from research.waiting_book import Book, ONE
from research.waiting_snapshots import checked, snapshot

DATA = HOURS.with_name("timing_offsets.csv")
FIELDS = ("date offset starts now_only wait_only saving recent recent_now_only "
          "recent_wait_only recent_saving fresh_now_only fresh_wait_only fresh_saving "
          "cheaper exits positive").split()
RULES = {"": "Wait", "recent_": "Wait if size age <= 10s",
         "fresh_": "Same rule, require new size evidence for both routes"}


def exit_bid(book, second, side):
    """The opposite ask backs our bid. Recheck size and the sell limit one second later."""
    limit = book.at((second + 29) * 1000)[1 - side]
    if not limit or not limit.enough():
        return None
    arrival = book.at((second + 30) * 1000)[1 - side]
    if arrival and arrival.enough() and arrival.ask <= limit.ask:
        return ONE - arrival.ask
    return None


def add(cell, prefix, ask, now, wait):
    _, _, _, now_only, wait_only, _, saved_now, saved_wait = outcome(ask, now, wait)
    cell[prefix + "now_only"] += now_only
    cell[prefix + "wait_only"] += wait_only
    cell[prefix + "saving"] += saved_wait - saved_now


def renewed(book, side, sent, price):
    """A stricter delivery check. Reject a size update stamped at the send time."""
    if price and book.at(1000 * (sent + 1))[side].stamp > 1000 * sent:
        return price
    return 0


def collect(book, cells):
    # Ten checks per offset. The last group stays inside the same archive hour.
    for second in range(300, 3300):
        for side, quote in enumerate(book.at(second * 1000)):
            if not ready(quote):
                continue
            ask, now, wait = orders(book, second, side, 1)
            cell = cells[second % 300]
            cell["starts"] += 1
            add(cell, "", ask, now, wait)
            if second * 1000 - quote.stamp <= 10000:
                cell["recent"] += 1
                add(cell, "recent_", ask, now, wait)
                add(cell, "fresh_", ask, renewed(book, side, second, now),
                    renewed(book, side, second + 5, wait))
            if 0 < wait < now:
                cell["cheaper"] += 1
                bid = exit_bid(book, second, side)
                if bid is not None:
                    cell["exits"] += 1
                    cell["positive"] += net(bid, selling=True) > net(wait)


def rebuild(folder, output):
    with HOURS.open(encoding="utf-8", newline="") as f:
        hours = list(csv.DictReader(f))
    catalog = source.catalog(folder / "markets_full.parquet", hours)
    dates = {h["date"]: [Counter() for _ in range(300)] for h in hours}
    for h in hours:
        path = folder / f"polymarket_orderbook_{h['utc']}.parquet"
        for rows in source.read_hour(path, catalog, h, snapshot).values():
            collect(Book(rows, checked), dates[h["date"]])
    with output.open("x", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(FIELDS)
        for day, cells in sorted(dates.items()):
            for offset, cell in enumerate(cells):
                writer.writerow([day, offset, *(cell[k] for k in FIELDS[2:])])


def difference(cell, edge, prefix=""):
    """Cents per initial five-share intent. Untriggered starts still count."""
    extra = cell[prefix + "wait_only"] - cell[prefix + "now_only"]
    delta = cell[prefix + "saving"] + extra * edge * BP
    return Fraction(100 * LOT * delta, SCALE * max(1, cell["starts"]))


def validate(c):
    full, young = c["starts"], c["recent"]
    shared = full - c["now_only"] - c["wait_only"]
    old_now = c["now_only"] - c["recent_now_only"]
    old_wait = c["wait_only"] - c["recent_wait_only"]
    if (any(v < 0 for k, v in c.items() if not k.endswith("saving"))
            or not c["positive"] <= c["exits"] <= c["cheaper"] <= shared
            or min(old_now, old_wait) < 0 or old_now + old_wait > full - young):
        raise ValueError("inconsistent counts")
    for p in RULES:
        n = young if p else full
        if c[p + "now_only"] + c[p + "wait_only"] > n or abs(c[p + "saving"]) > n * SCALE:
            raise ValueError("inconsistent timing cell")


def report(edge=100, path=DATA):
    with HOURS.open(encoding="utf-8", newline="") as f:
        dates = {h["date"] for h in csv.DictReader(f)}
    missing = {(d, t) for d in dates for t in range(300)}
    values = {p: [0] * 300 for p in RULES}
    totals = Counter()
    for row in table(path, FIELDS):
        if None in row or None in row.values():
            raise ValueError("wrong field count")
        c = {k: int(row[k]) for k in FIELDS[2:]}
        t = int(row["offset"])
        key = row["date"], t
        if key not in missing:
            raise ValueError("unexpected or repeated date and offset")
        missing.remove(key)
        validate(c)
        totals.update(c)
        for p in values:
            values[p][t] += difference(c, edge, p) / len(dates)
    if missing:
        raise ValueError("missing date or offset")
    return values, totals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edge-bp", type=int, default=100, help="net edge per share, in bp of $1")
    parser.add_argument("--rebuild", type=Path, nargs=2, metavar=("INPUT", "OUTPUT"))
    args = parser.parse_args()
    if not 0 <= args.edge_bp <= 500:
        parser.error("expected an edge from 0 to 500 bp")
    if args.rebuild:
        rebuild(*args.rebuild)
        return
    values, counts = report(args.edge_bp)
    print("Cents vs Now per five shares, equal dates. Same hours across all offsets.")
    for p, name in RULES.items():
        v = values[p]
        print(f"{name}: mean {float(mean(v)):+.3f}, median {float(median(v)):+.3f}, "
              f"ahead {sum(x > 0 for x in v)}/300")
    print(f"Wait cheaper: {counts['cheaper']}. Sell check passed: {counts['exits']}. "
          f"Positive after both fees: {counts['positive']}. Displayed quotes only.")


if __name__ == "__main__":
    main()
