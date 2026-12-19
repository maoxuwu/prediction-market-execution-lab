"""Do local vote forecasts change the order? One historical seat and two payout scenarios."""

import json
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal as D
from math import fsum
from pathlib import Path
from typing import NamedTuple

from research.italy import GUARD, SHARES, cost, probability

SOURCE = Path(__file__).with_name("data") / "farrer.json"
YES, NO = 0, 1


class Top(NamedTuple):
    offers: tuple[int, int]
    age_ms: int
    lots: tuple

    def capacity(self, side, spent):
        info = self.lots[side]
        if info is None:
            return None
        return max(0, info[0] - spent[side, self.offers[side]])


def quote(row):
    if row is None:
        return None
    y, n, age, *lots = row
    if (
        any(type(x) is not int for x in (y, n, age))
        or len(lots) != 2
        or not (0 < y < 1000 and 0 < n < 1000 and y + n > 1000 and 0 < age <= 60000)
    ):
        raise ValueError("invalid or stale paired quote")
    for info in lots:
        if info is not None and (
            len(info) != 2
            or any(type(x) is not int for x in info)
            or not 0 <= info[0] <= 47
            or not age <= info[1] <= 60000
        ):
            raise ValueError("invalid size evidence")
    return Top((y, n), age, tuple(tuple(q) if q is not None else None for q in lots))


@dataclass(frozen=True)
class Decision:
    version: int
    second: int
    simple: float
    local: float
    needed: float
    counted_fraction: float
    book: Top | None
    arrival: Top | None


def load():
    data = json.loads(SOURCE.read_bytes())
    steps = [Decision(*r[:6], quote(r[6]), quote(r[7])) for r in data["decisions"]]
    if any(s.second + 1 >= t.second or s.version >= t.version for s, t in zip(steps, steps[1:])):
        raise ValueError("overlapping decisions")
    return steps, data


def mae(rows, weighted=True):
    weights = [r[1] if weighted else 1 for r in rows]
    return [
        fsum(w * loss for w, loss in zip(weights, column)) / sum(weights)
        for column in list(zip(*rows))[2:]
    ]


def prices(steps, method, sd=0.05):
    """Hold the decision clock fixed. Both frozen forecasts use information at their first cut."""
    first = None
    for s in steps:
        if method == "direction":
            if first is None and s.book:
                yes, no = s.book.offers
                first = D(1 if yes > no else 0 if no > yes else ".5")
            yield first
            continue
        if method not in ("dynamic", "simple", "frozen"):
            raise ValueError("unknown method")
        current = probability(s.simple if method == "simple" else s.local, s.needed, sd)
        if first is None:
            first = current
        yield first if method == "frozen" else current


def choose(book, p, epsilon=D(0)):
    """Strict two-cent cushion after the cost stress and a worst-case settlement mismatch."""
    if book is None:
        return None
    if not 0 <= p <= 1 or not 0 <= epsilon <= 1:
        raise ValueError("probability")
    for side, win in enumerate((p, 1 - p)):
        if (1 - epsilon) * win > cost(book.offers[side]) + GUARD:
            return side
    return None


def replay(steps, values, epsilon=D(0), require_update=False):
    debit = D(0)
    used = Counter()
    buys = Counter()
    tally = Counter()
    picks = []
    orders = []
    for s, p in zip(steps, values, strict=True):
        side = choose(s.book, p, epsilon)
        picks.append(side)
        if s.book is None:
            continue
        tally["priced"] += 1
        if side is None:
            continue
        tally["edge"] += 1
        capacity = [s.book.capacity(i, used) for i in (YES, NO)]
        if 0 in capacity:
            continue
        if None in capacity:
            tally["unknown size"] += 1
            continue
        limit = s.book.offers[side]
        charge = SHARES * cost(limit)
        if debit + charge > 100:
            continue
        orders.append((s.version, side, limit))
        # Only now is the second observation available. A missing check adds no exposure here.
        t = s.arrival
        if not t or t.offers[side] > limit or not t.capacity(side, used):
            continue
        tally["recent price"] += int(t.age_ms <= 1000)
        new = t.lots[side][1] <= 1000
        tally["recent size"] += int(new)
        if require_update and not new:
            continue
        tally["conditional"] += 1
        used[side, t.offers[side]] += 1
        buys[side] += SHARES
        debit += charge
    return picks, orders, tally, (buys[YES] - debit, buys[NO] - debit)


def constant_bounds(steps, picks):
    """Intersect price-only decisions. Track strict endpoints. Return None for an empty set."""
    lo, hi = D(0), D(1)
    left = right = False
    for s, side in zip(steps, picks, strict=True):
        if not s.book:
            continue
        y = cost(s.book.offers[YES]) + GUARD
        n = 1 - cost(s.book.offers[NO]) - GUARD
        if side != NO:
            x = y if side == YES else n
            if x >= lo:
                left, lo = (x == lo and left) or side == YES, x
        if side != YES:
            x = n if side == NO else y
            if x <= hi:
                right, hi = (x == hi and right) or side == NO, x
    if lo > hi or (lo == hi and (left or right)):
        return None
    return lo, hi, left, right


def main():
    steps, data = load()
    for name in ("named", "batches"):
        rows = data[name]
        metrics = " / ".join(f"{v:.3%}" for v in mae(rows))
        print(
            f"{name} · {len(rows)} releases · MAE weighted by votes · simple / local"
            + (" / split" if name == "named" else "")
            + f" = {metrics}"
        )
    for method in ("dynamic", "simple", "frozen", "direction"):
        picks, orders, tally, (yes, no) = replay(steps, prices(steps, method))
        print(
            f"{method} · {tally['priced']} priced · {tally['edge']} pass on price · "
            f"{len(orders)} attempts · {tally['recent size']} with fresh size at arrival · "
            f"scenario P&L if YES {yes:+.6f}, NO {no:+.6f}"
        )
        if method == "dynamic":
            lo, hi, left, right = constant_bounds(steps, picks)
            print(
                f"Matching fixed YES probabilities {'(' if left else '['}{lo:.6%}, "
                f"{hi:.6%}{')' if right else ']'}"
            )
    for label, sd, options in (
        ("10 pp width", 0.1, {}),
        ("2% mismatch risk", 0.05, {"epsilon": D(".02")}),
        ("require a new size", 0.05, {"require_update": True}),
    ):
        _, orders, tally, (yes, no) = replay(steps, prices(steps, "dynamic", sd), **options)
        print(
            f"{label} · {len(orders)} attempts · {tally['conditional']} assumed buys · "
            f"if YES {yes:+.6f}, NO {no:+.6f}"
        )
    print("Each comparison uses the same election. There is no proof of fills.")


if __name__ == "__main__":
    main()
