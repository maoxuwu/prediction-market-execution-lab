"""Does position in a match predict whether a filled order trades again?

Run with python -m research.fill_order. The table contains counts, never account
identifiers. The optional raw reader supplies a single UTC day of passive legs.
"""
import argparse
import csv
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import NamedTuple

DATA = Path(__file__).with_name("data") / "fill_order.csv"
WINDOW = 900


class Leg(NamedTuple):
    second: int
    block: int
    index: int
    summary: int
    token: str
    side: str
    order: str
    quantity: int
    cash: int


class Counts(NamedTuple):
    day: str
    side: str
    grouping: str
    orders: int
    alone: int
    off_grid: int
    earlier: int
    last: int
    earlier_1_2: int
    earlier_3_900: int
    earlier_11_900: int
    last_11_900: int
    earlier_41_900: int
    last_41_900: int
    paired_groups: int
    paired_earlier: int
    paired_earlier_11_900: int
    paired_last_11_900: int


def price_level(cash, quantity):
    """Nearest tenth of a cent, with at most one microdollar of rounding."""
    if not 0 < cash < quantity:
        raise ValueError("Expected positive collateral below the payout")
    level = (2_000 * cash + quantity) // (2 * quantity)
    return level, abs(1_000 * cash - quantity * level) <= 1_000


def summarize(day, legs, grouping="match"):
    """Classify once per order, using only the first full second for position."""
    if grouping not in ("match", "second"):
        raise ValueError(grouping)
    groups = defaultdict(list)
    starts = {}
    seconds = defaultdict(set)
    uncertain = set()
    previous = None
    for leg in sorted(legs, key=lambda x: (x.block, x.index)):
        if not (0 <= leg.second < 86400 and 0 <= leg.index < leg.summary
                and leg.side in ("buy", "sell") and leg.token and leg.order):
            raise ValueError("Invalid passive leg")
        if previous and ((previous.block, previous.index) == (leg.block, leg.index)
                         or previous.second > leg.second
                         or (previous.block == leg.block and previous.second != leg.second)):
            raise ValueError("Duplicate or inconsistent chain position")
        previous = leg
        level, aligned = price_level(leg.cash, leg.quantity)
        key = (leg.block, leg.summary) if grouping == "match" else leg.second
        group = (leg.token, leg.side, key, level)
        groups[group].append(leg.order)
        if not aligned:
            uncertain.add(group)
        t = seconds[leg.order]
        if t and starts[leg.order][1][:2] != group[:2]:
            raise ValueError("Order changed token or side")
        # Overwrite only in the first second. Later fills must never relabel the order.
        if not t or leg.second == starts[leg.order][0]:
            starts[leg.order] = (leg.second, group)
        t.add(leg.second)

    counts = {"buy": Counter(), "sell": Counter()}
    comparable = defaultdict(dict)
    shared = {g for g, members in groups.items() if len(set(members)) > 1}
    for order, (start, group) in starts.items():
        if start >= 86400 - WINDOW:
            continue
        c = counts[group[1]]
        c["orders"] += 1
        members = groups[group]
        if group in uncertain:
            c["off_grid"] += 1
        elif group not in shared:
            c["alone"] += 1
        else:
            position = "last" if order == members[-1] else "earlier"
            c[position] += 1
            delays = [t - start for t in seconds[order] if start < t <= start + WINDOW]
            if position == "earlier":
                c["earlier_1_2"] += any(t <= 2 for t in delays)
                c["earlier_3_900"] += any(t >= 3 for t in delays)
            latest = max(delays, default=0)
            c[position + "_11_900"] += latest >= 11
            c[position + "_41_900"] += latest >= 41
            comparable[group][order] = latest >= 11

    # A counterparty may have first traded earlier in the day. Only pair
    # orders that actually take their starting label from this same group.
    for group, hits in comparable.items():
        last = groups[group][-1]
        if last in hits and len(hits) > 1:
            c = counts[group[1]]
            c["paired_groups"] += 1
            c["paired_earlier"] += len(hits) - 1
            c["paired_earlier_11_900"] += sum(hits.values()) - hits[last]
            c["paired_last_11_900"] += hits[last]
    return [Counts(day, side, grouping, *(c[f] for f in Counts._fields[3:])) for side, c in counts.items()]


def load(path=DATA):
    rows = []
    seen = set()
    denominators = {}
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        if tuple(next(reader, ())) != Counts._fields:
            raise ValueError("Unexpected header")
        for day, side, grouping, *values in reader:
            r = Counts(day, side, grouping, *map(int, values))
            n = denominators.setdefault((day, side), r.orders)
            if not (
                r.orders == n and date.fromisoformat(day).isoformat() == day
                and r[:3] not in seen and side in ("buy", "sell") and grouping in ("match", "second")
                and min(r[3:]) >= 0 and r.alone + r.off_grid + r.earlier + r.last == r.orders
                and r.earlier_41_900 <= r.earlier_11_900 <= r.earlier_3_900 <= r.earlier
                and r.earlier_1_2 <= r.earlier and r.last_41_900 <= r.last_11_900 <= r.last
                and r.paired_groups <= min(r.paired_earlier, r.last) and r.paired_earlier <= r.earlier
                and r.paired_last_11_900 <= min(r.paired_groups, r.last_11_900)
                and r.paired_earlier_11_900 <= min(r.paired_earlier, r.earlier_11_900)
            ):
                raise ValueError(f"Inconsistent counts at line {reader.line_num}")
            rows.append(r)
            seen.add(r[:3])
    if len(rows) != 20 or len({r.day for r in rows}) != 5:
        raise ValueError("Expected five dates, two sides and both group definitions")
    return rows


def show(label, rows):
    total = Counts(label, "", "", *map(sum, zip(*(r[3:] for r in rows))))
    print(f"{label:<11} {total.orders:>7,} {total.earlier:>8,} {total.earlier_1_2:>6,}"
          f" {total.earlier_3_900:>7,} {total.earlier_11_900:>7,} {total.last_11_900:>6,}/{total.last:,}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--side", choices=("buy", "sell"), default="buy")
    parser.add_argument("--group", choices=("match", "second"), default="match")
    args = parser.parse_args()
    rows = [r for r in load() if (r.side, r.grouping) == (args.side, args.group)]
    print(f"Passive {args.side} orders grouped by {args.group}. Delays in block seconds.")
    print("The three delay columns after Earlier refer to orders before the last.")
    print("                 All  Earlier   +1–2  +3–900 +11–900    Last +11–900")
    for r in rows:
        show(r.day, [r])
    show("Total", rows)
    print("Groups with both positions represented, +11 to +900 seconds")
    for name, denom in (("earlier", "paired_earlier"), ("last", "paired_groups")):
        n = sum(getattr(r, denom) for r in rows)
        hits = sum(getattr(r, "paired_" + name + "_11_900") for r in rows)
        print(f"  {name:<8} {hits:,} / {n:,}")


if __name__ == "__main__":
    main()
