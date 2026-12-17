"""Two NO offers, two fixed limits. Replay archive observations without assuming fills."""

import argparse
import csv
import json
from bisect import bisect_right
from collections import Counter, defaultdict
from typing import NamedTuple

from .offers import DATA, Quote, check, valid_order

AGE = 1000  # inclusive, on an integer millisecond clock
CAP = 980  # mills per pair
LOT = 50


class Window(NamedTuple):
    day: str
    event: str
    stop: int
    fresh_ms: int
    depth_ms: int
    sized_ms: int
    cheap_ms: int
    cheap_depth_ms: int
    joint_ms: int
    episodes: int
    start: int
    end: int


def floor_mills(a, b, x, y):
    """Lowest gross P&L across A only, B only or neither winning. Known fills only."""
    check(all(type(i) is int and 0 < i < 1000 for i in (a, b)), "Invalid price")
    check(all(type(i) is int and i >= 0 for i in (x, y)), "Unknown or invalid fill")
    return 1000 * min(x, y) - a * x - b * y


def at(path, now):
    i = bisect_right(path, now, key=lambda q: q.ms)
    return path[i - 1] if i else None


def leg(q, now, limit, shares):
    if q is None or not 0 < q.bid < q.ask < 1000 or not 0 <= now - q.ms <= AGE:
        return "unknown"
    if q.ask > limit:
        return "higher"
    if q.size_ms < 0 or not 0 <= now - q.size_ms <= AGE:
        return "unknown"
    return "shown" if q.size >= shares * 100 else "short"


class Pair(NamedTuple):
    window: Window
    a: tuple[Quote, ...]
    b: tuple[Quote, ...]

    def limits(self):
        return self.a[0].ask, self.b[0].ask

    def inspect(self, delay, shares=LOT):
        valid_order(shares, delay)
        check(delay <= AGE, "Delay outside saved path")
        now = self.window.start + delay
        if now >= self.window.stop:
            return "censored", "censored"
        return tuple(
            leg(at(path, now), now, cap, shares)
            for path, cap in zip((self.a, self.b), self.limits())
        )


def records(path, columns):
    with path.open(encoding="utf-8", newline="") as stream:
        rows = csv.reader(stream)
        check(next(rows, []) == list(columns), "Unexpected columns")
        for row in rows:
            check(len(row) == len(columns), "Wrong row length")
            yield row


def load(directory=DATA):
    windows = {}
    for d, event, *numbers in records(directory / "pair_windows.csv", Window._fields):
        w = Window(d, event, *map(int, numbers))
        check(event and event not in windows, "Missing or duplicate event")
        check(
            0 <= w.joint_ms <= min(w.sized_ms, w.cheap_depth_ms)
            and w.cheap_depth_ms <= w.cheap_ms
            and w.sized_ms + w.cheap_depth_ms - w.joint_ms <= w.depth_ms
            and w.depth_ms + w.cheap_ms - w.cheap_depth_ms
            <= w.fresh_ms
            <= w.stop
            <= 18_000_000,
            "Inconsistent durations",
        )
        if w.joint_ms:
            check(
                0 < w.episodes <= w.joint_ms
                and 0 <= w.start < w.end <= w.stop
                and w.end - w.start <= w.joint_ms,
                "Invalid first interval",
            )
        else:
            check(w.episodes == 0 and w.start == w.end == -1, "Spurious episode")
        windows[event] = w
    expected = json.loads((directory / "pair_sources.json").read_text())["events"]
    check(dict(Counter(w.day for w in windows.values())) == expected, "Missing events")
    paths = defaultdict(list)
    for event, side, *numbers in records(
        directory / "pair_quotes.csv", ("event", "leg", *Quote._fields)
    ):
        check(event in windows and side in ("A", "B"), "Invalid quote key")
        w = windows[event]
        q = Quote(*map(int, numbers))
        path = paths[event, side]
        check(
            w.episodes and 0 <= q.ms < w.stop and q.ms <= w.start + AGE, "Out of range"
        )
        check(
            (w.start < q.ms and path[-1].ms < q.ms) if path else q.ms <= w.start,
            "Invalid quote sequence",
        )
        check(q.bid == q.ask == -1 or 0 <= q.bid < q.ask <= 1000, "Bad spread")
        check(
            (q.size == 0 and q.size_ms == -1)
            or (0 < q.ask < 1000 and 0 <= q.size_ms <= q.ms and q.size > 0),
            "Bad depth",
        )
        path.append(q)
    pairs = []
    for event, w in windows.items():
        if w.episodes:
            pair = Pair(w, tuple(paths[event, "A"]), tuple(paths[event, "B"]))
            check(
                pair.a
                and pair.b
                and max(pair.a[0].ms, pair.b[0].ms) == w.start
                and sum(pair.limits()) <= CAP
                and pair.inspect(0) == ("shown", "shown"),
                "Unconfirmed trigger",
            )
            pairs.append(pair)
    return list(windows.values()), pairs


def dollars(mills):
    whole, fraction = divmod(abs(mills), 1000)
    return f"{'-' if mills < 0 else '+'}{whole}.{fraction:03d}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--delay-ms", type=int, default=250)
    parser.add_argument("--shares", type=int, default=LOT)
    args = parser.parse_args()
    if not 0 <= args.delay_ms <= AGE or args.shares <= 0:
        parser.error("Use 0 to 1000 ms and positive shares")
    windows, pairs = load()
    print(
        f"{len(windows)} races, {sum(w.cheap_ms > 0 for w in windows)} at or below 98c,"
        f" {len(pairs)} with 50 per side ({sum(w.joint_ms for w in windows)} race-ms)."
    )
    low = sum(w.cheap_ms for w in windows)
    known = sum(w.cheap_depth_ms for w in windows)
    large = sum(w.joint_ms for w in windows)
    print(
        f"At or below 98c for {low} race-ms. Depth unknown {low - known}, below target {known - large}, enough {large}."
    )
    n = args.shares
    print(
        f"Recheck {n} per side after {args.delay_ms} ms at original limits. Display only."
    )
    count = 0
    for p in pairs:
        w = p.window
        a, b = p.limits()
        x, y = p.inspect(args.delay_ms, n)
        count += x == y == "shown"
        print(f"{w.event}  {w.end - w.start} ms  A {a / 10:g}c {x}  B {b / 10:g}c {y}")
    print(f"Both shown at recheck {count}/{len(pairs)}.")
    print(
        "Hypothetical gross floors in dollars given at most one YES and fills at limits."
    )
    for p in pairs:
        a, b = p.limits()
        print(
            f"{p.window.event}  both {dollars(floor_mills(a, b, n, n))}"
            f"  A alone {dollars(floor_mills(a, b, n, 0))}  B alone {dollars(floor_mills(a, b, 0, n))}"
        )


if __name__ == "__main__":
    main()
