"""Do repeat purchases identify adverse fills? Offline, standard library only."""

import argparse
import csv
from collections import defaultdict
from fractions import Fraction
from pathlib import Path
from typing import NamedTuple

DATA = Path(__file__).with_name("data") / "repeat_fills.csv"
UNIT = 1_000_000
GENERAL = "2026-11-03"


class Cell(NamedTuple):
    day: str
    texas: int
    cent: int
    repeated: int
    down: int
    orders: int
    later: int
    shares: int
    principal: int
    payout: int
    fees: int
    remaining50: int


def cells(path=DATA):
    seen = set()
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        if tuple(next(reader, ())) != Cell._fields:
            raise ValueError("Unexpected header")
        for day, *fields in reader:
            if len(fields) != len(Cell._fields) - 1:
                raise ValueError("Missing or extra fields")
            c = Cell(day, *map(int, fields))
            if not (
                c[:5] not in seen and min(c[1:]) >= 0
                and c.texas <= 1 and (not c.texas or day == GENERAL)
                and c.repeated <= 1 and c.down <= 1 and c.cent < 100
                and c.orders > 0 and c.later <= c.orders
                and bool(c.later) == bool(c.shares) == bool(c.principal)
                and max(c.payout, c.principal, c.remaining50) <= c.shares
                and c.remaining50 <= 50 * UNIT * c.later
                and (c.later or not c.fees)
            ):
                raise ValueError(f"Inconsistent cell at line {reader.line_num}")
            seen.add(c[:5])
            yield c


def compare(rows, rule="repeated"):
    """Match alarm counts within date and entry-price cent. Positive values favour removal."""
    if rule not in ("repeated", "down"):
        raise ValueError(rule)
    buckets = defaultdict(list)
    for c in rows:
        buckets[c.day, c.cent].append(c)
    if not buckets:
        raise ValueError("Empty comparison")
    result = defaultdict(int)
    for group in buckets.values():
        selected = [c for c in group if getattr(c, rule)]
        n = sum(c.orders for c in group)
        a = sum(c.orders for c in selected)
        p = Fraction(a, n)
        volume = sum(c.shares for c in group)
        removed = sum(c.shares for c in selected)
        v = Fraction(removed, volume) if volume else 0
        loss = sum(c.principal - c.payout for c in group)
        avoided = sum(c.principal - c.payout for c in selected)
        hits = sum(c.later for c in group)
        result["orders"] += n
        result["alerts"] += a
        result["later"] += hits
        result["flagged_later"] += sum(c.later for c in selected)
        result["matched_later"] += p * hits
        result["quantity"] += volume
        result["flagged_quantity"] += removed
        result["capped"] += sum(c.remaining50 for c in group)
        result["flagged_capped"] += sum(c.remaining50 for c in selected)
        result["cost"] += sum(c.principal for c in selected)
        result["payout"] += sum(c.payout for c in selected)
        result["saved"] += avoided
        result["with_fees"] += avoided + sum(c.fees for c in selected)
        result["random"] += p * loss
        result["volume_term"] += (v - p) * loss
        result["same_quantity"] += avoided - v * loss
    return dict(result)


def pct(n, d):
    return f"{100 * float(n / d):.2f}%" if d else "n/a"


def dollars(v):
    return f"{float(v / UNIT):+,.2f}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exclude-texas", action="store_true", help="Omit November Texas races and refit the comparisons")
    args = parser.parse_args()
    data = [c for c in cells() if not (args.exclude_texas and c.texas)]
    print("Repeat in (0, 25) seconds. Later purchases in (40, 900] seconds.")
    print("Election     flagged / orders     hits    hit rate    matched rate    avoided loss ($)")
    for key in [*sorted({c.day for c in data}), "Combined"]:
        result = compare(data if key == "Combined" else [c for c in data if c.day == key])
        alerts = result["alerts"]
        print(f"{key:<12} {alerts:>6} / {result['orders']:<7} "
              f"{result['flagged_later']:>5}   {pct(result['flagged_later'], alerts):>7} "
              f"{pct(result['matched_later'], alerts):>14} {dollars(result['saved']):>18}")

    totals = compare(data)
    print(f"Later orders flagged: {totals['flagged_later']:,} / {totals['later']:,}")
    print("Share coverage, observed and first 50 per order:",
          pct(totals["flagged_quantity"], totals["quantity"]), pct(totals["flagged_capped"], totals["capped"]))
    for field, description in (
        ("with_fees", "Avoided loss including recorded fees"),
        ("random", "Matched equal-count benchmark"),
        ("volume_term", "Additional volume effect"),
        ("same_quantity", "Same-quantity remainder"),
    ):
        print(description, dollars(totals[field]))
    declines = compare(data, "down")
    print(f"Later after a drop of at least 2 cents: {declines['flagged_later']:,} / {declines['alerts']:,}")


if __name__ == "__main__":
    main()
