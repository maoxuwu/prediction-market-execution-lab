"""Could a scheduled review precede a recorded 2-cent purchase? Offline only."""

import argparse
import csv
from collections import Counter, defaultdict
from datetime import date
from fractions import Fraction
from pathlib import Path
from typing import NamedTuple

from .withdrawals import DATA, UNIT

BUFFER = 5_000  # milliseconds on each client clock
CASE = 55  # one Missouri order in this extract


class Purchase(NamedTuple):
    side: int
    day: str
    market: str
    yes: int
    pays: int
    stop: int
    order: int
    block: int
    log: int
    second: int
    maker_ms: int
    incoming_ms: int
    requested: int
    bought: int
    opposite: int


def records(path: Path, schema: str):
    with path.open(encoding="utf-8", newline="") as f:
        rows = csv.reader(f)
        header = schema.split()
        if next(rows, []) != header:
            raise ValueError(f"Check header in {path.name}")
        for row in rows:
            if len(row) != len(header):
                raise ValueError(f"Incomplete record in {path.name}")
            yield row


def load(directory: Path = DATA):
    fills = []
    sides, orders = {}, {}
    volumes = Counter()
    for row in records(directory / "partials.csv", " ".join(Purchase._fields)):
        r = Purchase(int(row[0]), *row[1:3], *map(int, row[3:]))
        date.fromisoformat(r.day)
        terms = r.side, r.maker_ms, r.requested
        volumes[r.order] += r.bought
        if (
            min(r.side, r.order, r.block, r.bought) <= 0 or r.log < 0 or not r.market
            or any(v not in (0, 1) for v in (r.pays, r.yes, r.opposite))
            or not 0 <= r.second < r.stop <= 18_000
            or r.incoming_ms <= 0 or max(r.incoming_ms, r.maker_ms) > r.second * 1000
            or (fills and (r.block, r.log) <= (fills[-1].block, fills[-1].log))
            or sides.setdefault(r.side, r[1:6]) != r[1:6]
            or orders.setdefault(r.order, terms) != terms
            or volumes[r.order] > r.requested or r.bought % 50 or r.requested % 50
        ):
            raise ValueError("Inconsistent purchase, order or timestamp")
        fills.append(r)
    tape = defaultdict(list)
    for row in records(directory / "review_seconds.csv", "side second volume cost"):
        i, s, q, u = map(int, row)
        if (i not in sides or not -930 <= s < sides[i][-1] or not 0 < u < q
                or (tape[i] and s <= tape[i][-1][0])):
            raise ValueError("Inconsistent trade second")
        tape[i].append((s, q, u))
    if not fills or tape.keys() != sides.keys():
        raise ValueError("Incomplete review sample")
    return fills, dict(tape)


def intervals(tape: list[tuple[int, int, int]], stop: int):
    """Integer review seconds with a price below 20 cents. Both intervals are half-open."""
    for i, (s, volume, cost) in enumerate(tape):
        if 5 * cost >= volume:
            continue
        # s is eligible for [s+31, s+931). A newer second can replace it sooner.
        start = max(0, s + 31)
        end = min(stop, s + 931)
        if i + 1 < len(tape):
            end = min(end, tape[i + 1][0] + 31)
        if start < end:
            yield start, end


def first_review(windows, period: int, offset: int) -> int | None:
    """First scheduled hit in milliseconds, from the midnight after the listed date."""
    if type(period) is not int or type(offset) is not int or not 0 <= offset < period:
        raise ValueError("Require a positive period and an offset in [0, period)")
    for start, end in windows:
        t = start + (offset - start) % period
        if t < end:
            return t * 1000
    return None


def action(r: Purchase, t: int | None, delay_ms: int) -> str:
    """Retain boundary cases. These comparisons cannot establish a cancellation."""
    if type(delay_ms) is not int or delay_ms < 0:
        raise ValueError("Use a nonnegative integer delay")
    if t is None or r.incoming_ms < r.maker_ms:
        return "keep"
    if t < r.maker_ms - BUFFER:
        return "skip"
    if r.maker_ms + BUFFER < t and t + delay_ms < r.incoming_ms - BUFFER:
        return "pull"
    return "keep"


def exposure(fills, schedule, delay_ms):
    totals = Counter()
    for r in fills:
        how = action(r, schedule[r.side], delay_ms)
        totals[how] += r.bought
        if how == "keep":
            totals["paying"] += r.bought * r.pays
            totals["gross"] += r.bought * r.pays - r.bought // 50
    return totals


def gross(fills):
    """Keep the purchased total fixed. Split gross value into a scale term and a mix term."""
    if not fills:
        return Fraction(0), Fraction(0)
    terms = {r.order: (r.requested, r.pays) for r in fills}
    desired = sum(q for q, y in terms.values())
    paid_if_full = sum(q * y for q, y in terms.values())
    bought = sum(r.bought for r in fills)
    paid = sum(r.bought * r.pays for r in fills)
    pro_rata = Fraction(bought * paid_if_full, desired)
    return pro_rata - bought // 50, paid - pro_rata


def display(order: list[Purchase], directory: Path = DATA):
    """Try to refute continuous display before the earliest incoming field."""
    if not order or any(r.order != CASE for r in order):
        raise ValueError("Use the single Missouri order")
    end = min(r.incoming_ms - r.maker_ms for r in order)
    amount = sum(r.bought for r in order)
    n = paired = gap = previous = last = 0
    minimum = tightest = None
    block_start = {}
    for r in order:
        field = r.incoming_ms - r.maker_ms
        block_start[r.block] = min(field, block_start.get(r.block, field))
    for row in records(directory / "missouri.csv", "elapsed_ms snapshot paired excess"):
        t, snap, both, extra = map(int, row)
        depth = order[0].requested + extra
        if t <= previous or min(depth, t) < 0 or snap not in (0, 1) or both not in (0, 1):
            raise ValueError("Invalid depth observation")
        if t < end:
            n += 1
            last = t
            paired += both
            gap = max(gap, t - previous)
            minimum = min(minimum, depth) if minimum is not None else depth
        # Exclude a whole block as soon as any of its incoming clocks could have arrived.
        remaining = sum(r.bought for r in order if block_start[r.block] > t + BUFFER)
        if remaining:
            room = depth - remaining
            tightest = room if tightest is None else min(tightest, room)
        previous = t
    if not n or tightest is None:
        raise ValueError("No observations before the first incoming order")
    return n, paired, minimum, minimum - amount, max(gap, end - last), tightest


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cancel-ms", type=int, default=5_000)
    args = cli.parse_args()
    delay = args.cancel_ms
    if delay < 0:
        cli.error("Use a nonnegative delay")
    fills, tape = load()
    stops = {r.side: r.stop for r in fills}
    windows = {i: list(intervals(rows, stops[i])) for i, rows in tape.items()}
    for name, june in (("June", True), ("July and August", False)):
        group = [r for r in fills if r.day.startswith("2026-06") == june]
        base, mix = gross(group)
        print(f"{name}, {len(group)} purchases across {len({r.order for r in group})} orders")
        print(f"  Proportional USD {float(base / UNIT):+.6f}, mix {float(mix / UNIT):+.6f}, "
              f"observed {float((base + mix) / UNIT):+.6f}")
    case = [r for r in fills if r.order == CASE]
    first = min(case, key=lambda r: r.incoming_ms)
    n, paired, low, room, gap, least = display(case)
    print(f"Missouri, {n} observations ({paired} paired), minimum {low / UNIT:.2f} shares")
    print(f"  Before the first incoming field, minimum excess {room / UNIT:.6f}, "
          f"longest gap {gap / 1000:.3f} s")
    print(f"  Through the last purchase, minimum excess over later blocks {least / UNIT:.6f}")
    after = 1000 * (min(r.second for r in case) + 30)
    print(f"  Beyond first block + 30 s + cancel delay + buffer: "
          f"{exposure(case, {first.side: after}, delay)['pull'] / UNIT:.6f} shares")
    for seconds in (300, 60):
        early = 0
        gross_values = []
        for phase in range(seconds):
            times = {i: first_review(w, seconds, phase) for i, w in windows.items()}
            early += action(first, times[first.side], delay) == "pull"
            gross_values.append(exposure(fills, times, delay)["gross"])
        print(f"Every {seconds} s, early on Missouri for {early}/{seconds} offsets. "
              f"All sides, retained USD {min(gross_values)/UNIT:+.6f} to {max(gross_values)/UNIT:+.6f}.")
    print("Gross at settlement. Only recorded purchases. No evidence of actual cancellation.")


if __name__ == "__main__":
    main()
