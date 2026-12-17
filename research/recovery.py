"""Whose price recovered? Offline analysis of Polymarket election trades."""

import csv
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
from statistics import mean
from typing import NamedTuple

DATA = Path(__file__).with_name("data")
CONTRACTS = {"2026-08-04": 170, "2026-08-11": 105, "2026-08-18": 143,
             "2026-09-08": 37, "2026-11-03": 1056}
SLOTS = range(900, 17100, 300)


class Decision(NamedTuple):
    day: str
    race: int
    market: int
    start: int
    yes: int
    slow_q: int
    slow_u: int
    fast_q: int
    fast_u: int
    buy_q: int
    buy_u: int
    sell_q: int
    sell_u: int
    sell_at_line_or_higher_q: int

    @property
    def line(self):
        return (Fraction(self.slow_u, self.slow_q) + Fraction(self.fast_u, self.fast_q)) / 2


class Second(NamedTuple):
    market: int
    time: int
    buy_q: int
    buy_u: int
    sell_q: int
    sell_u: int


def prices(row):
    return Fraction(row.buy_u, row.buy_q), Fraction(row.sell_u, row.sell_q)


def read(path, record):
    with path.open(encoding="utf-8", newline="") as f:
        rows = csv.reader(f)
        if tuple(next(rows, [])) != record._fields:
            raise ValueError("Unexpected CSV schema")
        for cells in rows:
            if len(cells) != len(record._fields):
                raise ValueError("Wrong column count")
            yield record(*(text if name == "day" else int(text)
                           for name, text in zip(record._fields, cells)))


def valid(q, u):
    return 0 < u < q or q == u == 0


def load(folder=DATA):
    windows = {}
    labels = {}
    for x in read(folder / "moves.csv", Decision):
        key = (x.market, x.start)
        if not (x.day in CONTRACTS and 0 < x.race <= CONTRACTS[x.day]
                and 0 < x.market <= sum(CONTRACTS.values()) and x.yes in (0, 1)
                and x.start in SLOTS and key not in windows
                and labels.setdefault(x.market, (x.day, x.race)) == (x.day, x.race)
                and 0 < x.slow_u < x.slow_q and 0 < x.fast_u < x.fast_q
                and Fraction(x.slow_u, x.slow_q) - Fraction(x.fast_u, x.fast_q) >= Fraction(1, 50)
                and valid(x.buy_q, x.buy_u) and valid(x.sell_q, x.sell_u)
                and 0 <= x.sell_at_line_or_higher_q <= x.sell_q):
            raise ValueError("Invalid or duplicate decision")
        if x.sell_q:
            # A weighted mean on or above the line requires at least one qualifying leg.
            filled = x.sell_at_line_or_higher_q
            if (filled == 0 and Fraction(x.sell_u, x.sell_q) >= x.line
                    or filled * x.line > x.sell_u):
                raise ValueError("Impossible sale volume at the recovery threshold")
        windows[key] = x
    paired = defaultdict(list)
    seen = set()
    for s in read(folder / "paired_seconds.csv", Second):
        key = (s.market, s.time // 300 * 300)
        if not (key in windows and s[:2] not in seen and 0 < s.buy_u < s.buy_q and 0 < s.sell_u < s.sell_q):
            raise ValueError("Unmatched, invalid or duplicate second")
        paired[key].append(s)
        seen.add(s[:2])
    for key, seconds in paired.items():
        x = windows[key]
        for side in ("buy", "sell"):
            q = getattr(x, side + "_q") - sum(getattr(s, side + "_q") for s in seconds)
            u = getattr(x, side + "_u") - sum(getattr(s, side + "_u") for s in seconds)
            if not valid(q, u):
                raise ValueError("Shared seconds cannot reconcile to the five-minute totals")
    if {x.day for x in windows.values()} != set(CONTRACTS):
        raise ValueError("Missing election day")
    return [(x, paired[key]) for key, x in windows.items()]


def classify(window, shared=()):
    """Two marks using the same threshold. With shared seconds, give each second equal weight."""
    if shared:
        buy, sell = map(mean, zip(*(prices(s) for s in shared)))
    else:
        buy, sell = prices(window)
    return int(buy >= window.line), int(sell >= window.line)


def report(rows):
    counts = Counter()
    gaps = defaultdict(list)
    for x, shared in rows:
        counts["moves"] += 1
        if not (x.buy_q and x.sell_q):
            name = "buy_only" if x.buy_q else "sell_only" if x.sell_q else "silent"
            counts[name] += 1
            continue
        counts["two_sides"] += 1
        b, s = classify(x)
        all_price = Fraction(x.buy_u + x.sell_u, x.buy_q + x.sell_q)
        counts["buy"] += b
        counts["sell"] += s
        counts["pooled"] += all_price >= x.line
        counts["buy_above_only"] += b > s
        counts["sell_above_only"] += s > b
        counts["mean_not_sale"] += all_price >= x.line and not s
        counts["no_sale"] += all_price >= x.line and x.sell_at_line_or_higher_q == 0
        if shared:
            paired_b, paired_s = classify(x, shared)
            counts["matched"] += 1
            counts["raw_buy"] += b
            counts["raw_sell"] += s
            counts["paired_buy"] += paired_b
            counts["paired_sell"] += paired_s
            gaps[x.day, x.race].append(paired_b - paired_s)
    counts["events"] = len(gaps)
    counts["event_gap"] = mean(mean(v) for v in gaps.values()) if gaps else None
    return counts


def main():
    data = load()
    print("Election    Slots Moves Both   Buy Mixed Sell   Common  Whole B/S  Matched B/S")
    for day, n in CONTRACTS.items():
        a = report([pair for pair in data if pair[0].day == day])
        print(f"{day} {n * len(SLOTS):6} {a['moves']:5} {a['two_sides']:4}"
              f" {a['buy']:5} {a['pooled']:5} {a['sell']:4} {a['matched']:8}"
              f" {a['raw_buy']:6}/{a['raw_sell']:<4} {a['paired_buy']:6}/{a['paired_sell']:<4}")
        print(f"  Mixed recovered but sell average did not: {a['mean_not_sale']}."
              f" No sale leg reached the line in {a['no_sale']}.")
        if a["events"]:
            print(f"  Matched buy minus sell, equal weight per event ({a['events']}): {100 * a['event_gap']:+.2f} pp")


if __name__ == "__main__":
    main()
