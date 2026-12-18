"""Which constant winner probabilities give the entire updated order path?"""
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from functools import cache

from research import runoff

TICKS = 10**12  # The precision used by runoff.select before taking the complement.
GRID = range(TICKS + 1)
RANK = {"NO": -1, "skip": 0, "YES": 1}


@dataclass(frozen=True)
class Difference:
    second: int
    updated: str
    constant: str


def side(intent):
    return intent.key[1] if intent else "skip"


def compare(news, decisions, arrivals, rate, tick):
    """Replay to the first disagreement, when both accounts still have the same history."""
    if type(tick) is not int or tick not in GRID:
        raise ValueError("Expected an integer tick in [0, 10**12]")
    value = {"A": Decimal(tick) / TICKS}
    last = {}
    cash = Decimal(1000)
    for t, _, order, _, trade in runoff.compare_minutes(
            news, decisions, arrivals, rate, markets=("A",)):
        rival = runoff.select(t, decisions[t], value, last, cash, rate, markets=("A",))
        if rival != order:
            return Difference(t, side(order), side(rival))
        if trade is not None:
            last[order.key] = t
            cash -= order.reserve if trade.unknown else trade.cost + trade.fee
    return None


def interval(news, decisions, arrivals, rate):
    """Inclusive integer endpoints, or None if every fixed probability fails."""
    @cache
    def rank(tick):
        diff = compare(news, decisions, arrivals, rate, tick)
        if diff is None:
            return 0
        # At the first unequal action the fixed policy can only move NO → skip → YES
        # as its probability increases. Subsequent cash and cooldowns may diverge.
        return -1 if RANK[diff.constant] < RANK[diff.updated] else 1

    first = bisect_left(GRID, 0, key=rank)
    if first == len(GRID) or rank(first) != 0:
        return None
    return first, bisect_right(GRID, 0, lo=first, key=rank) - 1


def main():
    inputs = runoff.reports(), *runoff.books()
    for rate in (Decimal(".01"), Decimal(".04")):
        result = interval(*inputs, rate)
        if result is None:
            print(f"Fee coefficient {rate} · no constant probability matches")
            continue
        low, high = result
        print(f"Fee coefficient {rate} · [{low / TICKS:.12f}, {high / TICKS:.12f}]")
        for tick in (low - 1, high + 1):
            if tick in GRID:
                diff = compare(*inputs, rate, tick)
                when = datetime(2026, 6, 21, 21) + timedelta(seconds=diff.second)
                print(f"  {tick / TICKS:.12f} at {when:%H:%M} UTC · "
                      f"updated {diff.updated}, constant {diff.constant}")


if __name__ == "__main__":
    main()
