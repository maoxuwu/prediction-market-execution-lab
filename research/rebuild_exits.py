"""Reconstruct the held-NO comparison with the same fixed universe as rebuild_pairs."""

import csv
import json
from collections import defaultdict
from heapq import merge
from itertools import groupby

from .exits import AGE, DELAYS, DEPTH_AGE, HEADER, TARGET, UNIT, Book, check, value
from .rebuild_offers import create_tape, states, ticks


def trigger(held, other):
    # A mirrored YES ask establishes the bid for the held NO.
    latest = [None, None]
    changes = merge(
        ((q.ms, 0, q) for q in states(held, 1)),
        ((q.ms, 1, q) for q in states(other, 0)),
    )
    for t, updates in groupby(changes, key=lambda x: x[0]):
        for _, leg, q in updates:
            latest[leg] = q
        if all(
            q
            and 0 < q.bid < q.ask < 1000
            and q.size >= TARGET
            and 0 <= q.size_ms <= q.ms
            and t - q.size_ms <= AGE
            for q in latest
        ):
            a, b = latest
            if value(b.ask, True) - value(1000 - a.ask, False) >= UNIT:
                return t
    return -1


def snapshot(ticks, now, buy):
    """Keep recent matched sizes behind an improving top, never behind a worse one."""
    recent = {}
    ms = bid = ask = -1
    for t, batch in groupby(ticks, key=lambda x: x[0]):
        if t > now:
            break
        tops = [set(), set()]
        sizes = defaultdict(lambda: [set(), set()])
        for _, y, kind, side, p, n, b, a in batch:
            if kind == "book":
                recent.clear()
                continue
            if y:
                b, a, p = 1000 - a, 1000 - b, 1000 - p
            tops[y].add((b, a))
            if ((side == "SELL") != bool(y)) == buy:
                sizes[p][y].add(n)

        if len(tops[0]) != 1 or tops[0] != tops[1]:
            ms = bid = ask = -1
            recent.clear()
            continue
        bid, ask = next(iter(tops[0]))
        if not 0 <= bid < ask <= 1000:
            ms = bid = ask = -1
            recent.clear()
            continue
        ms = t
        for p, (left, right) in sizes.items():
            if left == right and min(left) > 0:
                recent[p] = (p, min(left), t)
            else:
                recent.pop(p, None)
        for p in list(recent):
            if (buy and p < ask) or (not buy and p > bid):
                del recent[p]
    return Book(ms, bid, ask, tuple(sorted(recent.values(), reverse=not buy)))


def position(event, leg, stop, held, other):
    start = trigger(held, other)
    if start < 0:
        yield event, leg, -1, -1, "", ""
        return
    check(start + max(DELAYS) < stop, "Recheck exceeds archived window")
    paths = [
        [x for x in ticks if start - DEPTH_AGE <= x[0] <= start + max(DELAYS)]
        for ticks in (held, other)
    ]
    for delay in DELAYS:
        now = start + delay
        books = []
        for buy, updates in zip((False, True), paths):
            window = (x for x in updates if x[0] >= now - DEPTH_AGE)
            books.append(json.dumps(snapshot(window, now, buy), separators=(",", ":")))
        yield event, leg, start, delay, *books


def partition(db, path, day, pairs):
    create_tape(db, path, day)
    for d, event, a, b, stop in pairs:
        if d == day:
            x, y = ticks(db, a, stop), ticks(db, b, stop)
            yield from position(event, "A", stop, x, y)
            yield from position(event, "B", stop, y, x)


def write(rows, output):
    output.mkdir()
    with (output / "exits.csv").open("x", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(HEADER)
        writer.writerows(rows)
