"""Sell an existing NO or buy another NO? Compare displayed routes under fixed limits."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from typing import NamedTuple

from .pair_windows import AGE, DATA, LOT, check, records

DELAYS = (0, 250, 500, 1000)
DEPTH_AGE = 2000
UNIT = 20_000  # integer fee units per mill, with 5% * p * (1 - p)
TARGET = LOT * 100  # hundredths of a share
HEADER = ("event", "held", "start", "delay_ms", "sale", "cover")


def value(price, buy):
    """Per-share net sale or conditional payout less purchase, in fee units."""
    gross = 1000 - price if buy else price
    return gross * UNIT - price * (1000 - price)


class Book(NamedTuple):
    ms: int
    bid: int
    ask: int
    levels: tuple  # (price in mills, size in hundredths, update ms), best first

    def basket(self, now, buy, limit, age=AGE, top_only=False):
        """Return (mills, hundredths of a share) at each usable level, or None."""
        if (
            self.ms < 0
            or not 0 <= now - self.ms <= age
            or not 0 < self.bid < self.ask < 1000
        ):
            return None
        top = self.ask if buy else self.bid
        if not self.levels or self.levels[0][0] != top:
            return None
        parts = []
        remaining = TARGET
        for price, size, stamp in self.levels:
            outside = price > limit if buy else price < limit
            if outside or (top_only and price != top):
                break
            if not 0 <= stamp <= self.ms or not 0 <= now - stamp <= age:
                if price == top:
                    return None
                continue
            take = min(remaining, size)
            remaining -= take
            parts.append((price, take))
            if not remaining:
                return tuple(parts)
        return None

    def walk(self, now, buy, limit, age=AGE, top_only=False):
        """Return the displayed 50-share floor in cents/share, or missing evidence."""
        parts = self.basket(now, buy, limit, age, top_only)
        if parts is None:
            return None
        return sum(value(p, buy) * q for p, q in parts) / (TARGET * UNIT * 10)


def read_book(text, now, buy):
    data = json.loads(text)
    check(
        type(data) is list and len(data) == 4 and type(data[3]) is list,
        "Malformed book",
    )
    ms, bid, ask, levels = data
    check(all(type(n) is int for n in (ms, bid, ask)), "Non-integer quote")
    if ms == -1:
        check(bid == ask == -1 and levels == [], "Inconsistent missing book")
    else:
        check(0 <= ms <= now and 0 <= bid < ask <= 1000, "Invalid quote")
    previous = ask - 1 if buy else bid + 1
    for row in levels:
        check(type(row) is list and len(row) == 3, "Malformed level")
        p, size, stamp = row
        check(
            all(type(n) is int for n in (p, size, stamp))
            and 0 < p < 1000
            and size > 0
            and 0 <= stamp <= ms
            and now - stamp <= DEPTH_AGE
            and (p > previous if buy else p < previous),
            "Invalid depth",
        )
        previous = p
    return Book(ms, bid, ask, tuple(map(tuple, levels)))


def load(directory=DATA):
    windows = {}
    with (directory / "pair_windows.csv").open(encoding="utf-8", newline="") as stream:
        for w in csv.DictReader(stream):
            check(w["event"] and w["event"] not in windows, "Invalid event key")
            windows[w["event"]] = int(w["stop"])
    check(windows, "No markets")
    paths = defaultdict(dict)
    for event, held, start, lag, a, b in records(directory / "exits.csv", HEADER):
        key = event, held
        t, lag = int(start), int(lag)
        check(event in windows and held in ("A", "B"), "Unexpected position")
        path = paths[key]
        check(lag not in path, "Duplicate observation")
        if t == -1:
            check(lag == -1 and not a and not b, "Invalid absent trigger")
            path[lag] = None
            continue
        check(0 <= t <= t + lag < windows[event] and lag in DELAYS, "Invalid clock")
        path[lag] = t, read_book(a, t + lag, False), read_book(b, t + lag, True)
    check(len(paths) == 2 * len(windows), "Missing position")
    result = {}
    for key, path in paths.items():
        if set(path) == {-1}:
            continue
        check(set(path) == set(DELAYS), "Missing recheck")
        t, sell, buy = path[0]
        check(
            max(sell.ms, buy.ms) == t
            and all(r[0] == t for r in path.values())
            and sell.walk(t, False, sell.bid, AGE, True) is not None
            and buy.walk(t, True, buy.ask, AGE, True) is not None
            and value(buy.ask, True) - value(sell.bid, False) >= UNIT,
            "Unconfirmed trigger",
        )
        result[key] = path
    return result


def recheck(path, delay, age=AGE, top_only=False):
    check(type(delay) is int and delay in DELAYS, "Unsupported delay")
    check(type(age) is int and 0 <= age <= DEPTH_AGE, "Invalid evidence age")
    _, a, b = path[0]
    t, sell, buy = path[delay]
    return (
        sell.walk(t + delay, False, a.bid, age, top_only),
        buy.walk(t + delay, True, b.ask, age, top_only),
    )


def settlement_stress(routes):
    """Dollar totals if supported orders fill and every other order fills zero.

    One result per race. Each row starts with LOT shares of the indicated NO.
    The inputs are the two conditional floors in cents per share from recheck.
    """
    races = defaultdict(lambda: [[0.0, 0.0] for _ in range(3)])
    individual = 0.0
    for (event, held), (sale, cover) in routes.items():
        check(held in ("A", "B"), "Invalid holding")
        individual += (cover or 0) - (sale or 0)
        for winner, amounts in zip(("A", "B", "other"), races[event]):
            old_no = 0 if winner == held else 100
            amounts[0] += old_no if sale is None else sale
            # The first dollar of paired payout is already in the cover floor.
            amounts[1] += old_no if cover is None else cover + 100 * (winner == "other")

    floors = worst = 0.0
    for states in races.values():
        sold, covered = zip(*states)
        floors += min(covered) - min(sold)
        worst += min(c - s for s, c in states)
    return tuple(x * LOT / 100 for x in (individual, floors, worst))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--delay-ms", type=int, choices=DELAYS, default=250)
    parser.add_argument("--max-age-ms", type=int, default=AGE)
    parser.add_argument("--top-only", action="store_true")
    parser.add_argument(
        "--min-dollar",
        action="store_true",
        help="Require each gross initial amount to reach $1",
    )
    parser.add_argument("--event")
    parser.add_argument(
        "--stress",
        action="store_true",
        help="Assume a full fill when supported and zero otherwise. Hold residuals.",
    )
    args = parser.parse_args()
    if not 0 <= args.max_age_ms <= DEPTH_AGE:
        parser.error("Evidence age must be between 0 and 2000 ms.")
    paths = load()
    if args.min_dollar:
        paths = {
            k: v
            for k, v in paths.items()
            if min(v[0][1].bid, v[0][2].ask) * LOT >= 1000
        }
    if args.event:
        paths = {k: v for k, v in paths.items() if k[0] == args.event}
        if not paths:
            parser.error("No trigger for that event.")
    counts = Counter()
    both = []
    routes = {}
    for (event, held), path in paths.items():
        s, b = recheck(path, args.delay_ms, args.max_age_ms, args.top_only)
        counts[s is not None, b is not None] += 1
        routes[event, held] = s, b
        if s is not None and b is not None:
            both.append(b - s)
        if args.event:
            _, direct, hedge = path[0]
            print(f"{event}, holding {held} NO. Net cents per share.")
            print(
                f"Initial sale limit {direct.bid / 10:g}c, cover limit {hedge.ask / 10:g}c before fees."
            )
            for route, amount in (("Sell", s), ("Cover", b)):
                print(route, "unconfirmed" if amount is None else f"{amount:.5f}")
    print(f"{len(paths)} positions across {len({k[0] for k in paths})} races.")
    print(
        f"Both {len(both)}, sale only {counts[True, False]}, "
        f"cover only {counts[False, True]}, neither {counts[False, False]}."
    )
    if both:
        print(
            f"Mean cover minus sale on common observations is {sum(both) / len(both):+.4f}c/share."
        )
        change = LOT * sum(both) / 100
        print(f"Sum of differences between floors is ${change:,.2f}.")
        print(f"Combined cash tied up vs selling is ${LOT * len(both) - change:,.2f}.")
    if args.stress:
        separate, grouped, worst = settlement_stress(routes)
        print("All positions, cover minus sale in dollars. Assume full fills where shown,")
        print("confirmed zero elsewhere and no retry. Hold residuals to settlement.")
        print(f"Sum of individual floor differences {separate:+,.2f}.")
        print(f"Difference of floors after grouping by race {grouped:+,.2f}.")
        print(f"Worst difference under the same winner in each race {worst:+,.2f}.")
    print(
        "Historical displays only. The comparison assumes no early conversion and does not establish fills."
    )


if __name__ == "__main__":
    main()
