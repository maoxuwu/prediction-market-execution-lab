"""Check a displayed offer after a SELL report or a low quote. No network or orders."""

import argparse
import json
from bisect import bisect_right
from collections import Counter, defaultdict
from typing import NamedTuple

from .withdrawals import DATA, Bid, read_csv

SPAN = 35_000  # milliseconds
PENNY = 10  # mills per share


class Window(NamedTuple):
    stop: int
    changes: int
    min_ask: int
    sale: int
    sale_price: int
    offer: int


class Quote(NamedTuple):
    ms: int
    bid: int
    ask: int
    size_ms: int
    size: int  # lower bound in hundredths of a share at the last explicit update


def check(conditions, message):
    if not conditions:
        raise ValueError(message)


def valid_order(shares, age):
    check(type(shares) is int and shares > 0, "Use a positive integer share count")
    check(type(age) is int and age >= 0, "Use a nonnegative integer age in ms")


class Record(NamedTuple):
    window: Window
    quotes: tuple[Quote, ...]

    def inspect(self, trigger, delay, shares=50, age=1000, same_price=False):
        """Return the last observed state by the deadline and what it establishes."""
        valid_order(shares, age)
        check(trigger in ("sale", "offer"), "Unknown starting clock")
        check(type(same_price) is bool, "Use a boolean for same_price")
        check(type(delay) is int and 0 <= delay <= SPAN, "Delay outside saved interval")
        start = getattr(self.window, trigger)
        check(start >= 0, "Trigger absent")
        now = start + delay
        if now >= self.window.stop:
            return "censored", None
        i = bisect_right(self.quotes, now, key=lambda r: r.ms)
        if not i:
            return "unknown", None
        q = self.quotes[i - 1]
        cap = self.window.sale_price if same_price and trigger == "sale" else PENNY
        if q.bid < 0 or now - q.ms > age:
            return "unknown", q
        if q.ask == 1000:
            return "empty", q
        if q.ask > cap:
            return "higher", q
        if not q.bid or q.size_ms < 0 or now - q.size_ms > age:
            return "unknown", q
        return ("shown" if q.size >= shares * 100 else "short"), q


def load(directory=DATA):
    bids = dict(read_csv(directory / "bids.csv", Bid))
    records = {}
    for i, w in read_csv(directory / "offer_windows.csv", Window):
        check(i in bids and i not in records, "Bad window id")
        check(0 < w.stop <= 18_000_000 and w.changes > 0, "Bad coverage")
        check(-1 <= w.sale < w.stop and -1 <= w.offer < w.stop, "Bad trigger")
        check(
            w.sale_price == -1 if w.sale == -1 else 0 < w.sale_price <= PENNY,
            "Bad print",
        )
        check(0 < w.min_ask <= 1000 and (w.offer < 0 or w.min_ask <= PENNY), "Bad low")
        records[i] = w
    plan = json.loads((directory / "offer_sources.json").read_text())["roster"]
    check(
        len(plan) == len(records)
        and {i: s for i, _, s in plan} == {i: w.stop for i, w in records.items()},
        "Incomplete roster",
    )
    paths = defaultdict(list)
    for i, q in read_csv(directory / "offer_paths.csv", Quote):
        check(i in records and 0 <= q.ms < records[i].stop, "Quote outside window")
        check(not paths[i] or q.ms > paths[i][-1].ms, "Unordered quotes")
        check(q.bid == q.ask == -1 or 0 <= q.bid < q.ask <= 1000, "Invalid spread")
        check(
            (q.size_ms == -1 and q.size == 0)
            or (0 < q.ask < 1000 and 0 <= q.size_ms <= q.ms and q.size > 0),
            "Invalid size evidence",
        )
        paths[i].append(q)
    result = {}
    for i, w in records.items():
        path = Record(w, tuple(paths[i]))
        if w.offer >= 0:
            _, q = path.inspect("offer", 0)
            check(q and q.ms == w.offer and 0 < q.ask <= PENNY, "Missing initial offer")
        result[i] = path
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--delay-ms", type=int, default=1000)
    parser.add_argument("--max-age-ms", type=int, default=1000)
    parser.add_argument("--shares", type=int, default=50)
    parser.add_argument(
        "--same-price",
        action="store_true",
        help="Cap buys after a sale at its printed price",
    )
    args = parser.parse_args()
    if not 0 <= args.delay_ms <= SPAN or args.shares < 1 or args.max_age_ms < 0:
        parser.error("Use 0 to 35000 ms, positive shares and a nonnegative age")
    records = load()
    cap = "print price" if args.same_price else "1.0c"
    print(
        f"{len(records)} windows. {args.shares} shares at best ask. Delay {args.delay_ms} ms, age <= {args.max_age_ms} ms."
    )
    print(f"Sale cap {cap}. Offer cap 1.0c. Ages in ms. Display evidence only.")
    for trigger in ("sale", "offer"):
        counts = Counter()
        for i, record in records.items():
            start = getattr(record.window, trigger)
            if start < 0:
                continue
            status, quote = record.inspect(
                trigger, args.delay_ms, args.shares, args.max_age_ms, args.same_price
            )
            counts[status] += 1
            if quote is not None and 0 < quote.ask < 1000:
                evidence = (
                    f"ask {quote.ask / 10:.1f}c, age {start + args.delay_ms - quote.ms}"
                )
                if quote.bid == 0:
                    evidence += ", no bid"
                if quote.size:
                    size_age = start + args.delay_ms - quote.size_ms
                    evidence += (
                        f", last size {quote.size / 100:.2f}, size age {size_age}"
                    )
            else:
                evidence = "no usable quote"
            if trigger == "sale":
                evidence = f"print {record.window.sale_price / 10:.1f}c, {evidence}"
            print(f"{trigger:5} {i}  {status:8} {evidence}")
        print(
            f"{trigger}: {counts['shown']} shown / {sum(counts.values())} triggers, {dict(counts)}"
        )


if __name__ == "__main__":
    main()
