"""Evidence for one intended purchase. Prices in 1e-4 USD, sizes in 1e-6 shares."""

from bisect import bisect_left
from collections import defaultdict
from typing import NamedTuple

from research.waiting import CHECKS, LOT, compare

ONE = 10_000
MOVE = 200
MIN_SIZE = LOT * 1_000_000


class Update(NamedTuple):
    time: int  # venue and receipt in ms relative to the archive hour
    receipt: int
    yes: bool
    change: bool  # False denotes a book reset
    bid: int | None
    ask: int | None
    buy: bool | None
    price: int | None
    size: int | None


class Offer(NamedTuple):
    bid: int
    ask: int
    size: int | None
    stamp: int | None
    opposite: int | None

    def enough(self, both=False, quantity=MIN_SIZE):
        return (self.size or 0) >= quantity and (not both or bool(self.opposite))


def paired(rows):
    """One venue millisecond. A top can be known while its quantity is not."""
    tops = set()
    tokens = set()
    levels = {False: set(), True: set()}
    for row in rows:
        b, a, buy, price, size = row[4:]
        if (not row.change or None in row[4:] or not 0 < b < a < ONE
                or not 0 < price < ONE or size < 0):
            return None
        if not row.yes:
            b, a, buy, price = ONE - a, ONE - b, not buy, ONE - price
        tokens.add(row.yes)
        tops.add((b, a))
        if price == (b if buy else a):
            levels[buy].add((row.yes, size))
    if len(tokens) != 2 or len(tops) != 1:
        return None
    return tops.pop(), levels


def confirmed(changes):
    if len(changes) == 2:
        (first, a), (second, b) = changes
        if first != second and a == b and a > 0:
            return a
    return None


class Book:
    def __init__(self, events, combine=paired):
        self.combine = combine
        self.events = defaultdict(list)
        for event in events:
            if event.time >= 0:
                self.events[event.time].append(event)
        self.times = sorted(self.events)

    def at(self, cut, age=30_000):
        """Scan the visible prefix backwards. Never look through a reset or changed top."""
        top = None
        amounts = {}
        i = bisect_left(self.times, cut)
        for index in range(i - 1, -1, -1):
            t = self.times[index]
            if t < cut - age:
                break
            visible = [r for r in self.events[t] if r.receipt < cut]
            if not visible:
                continue
            pair = self.combine(visible)
            if pair is None:
                break
            prices, levels = pair
            if top is None:
                top = prices
            for buy, column in ((True, 0), (False, 1)):
                if buy in amounts:
                    continue
                if top[column] != prices[column]:
                    amounts[buy] = None, None
                elif levels[buy]:
                    qty = confirmed(levels[buy])
                    amounts[buy] = (qty, t) if qty else (None, None)
            if len(amounts) == 2:
                break
        if top is None:
            return None, None
        b, a = top
        yes, sy = amounts.get(False, (None, None))
        no, sn = amounts.get(True, (None, None))
        return Offer(b, a, yes, sy, no), Offer(ONE-a, ONE-b, no, sn, yes)


def bucket(current, previous):
    if current.ask - current.bid < MOVE:
        return "narrow"
    if previous is None:
        return "unknown"
    return "jump" if current.ask - previous.ask >= MOVE else "other"


def experiment(grid, cut, check="base"):
    """Grid in seconds from decision, cut in ms. Waiting never gets a second try."""
    if check not in CHECKS:
        raise ValueError("unknown variant")
    quantity = {"depth20": 20, "depth100": 100}.get(check, LOT) * 1_000_000
    now = grid[0]
    both = check == "both"
    lag = {"instant": 0, "slow": 5}.get(check, 1)
    floor = 2000 if check == "dollar" else 0
    if now is None or not max(floor, 500) <= now.ask <= 9000 or not now.enough(both, quantity):
        return None

    def eligible(t, limit, minimum=0):
        q = grid[t]
        return q is not None and minimum <= q.ask <= limit and q.enough(both, quantity)

    def arrival(t):
        if t is None or not eligible(t + lag, grid[t].ask):
            return None
        q = grid[t + lag]
        if check == "new" and q.stamp <= cut + 1000 * t:
            return None
        return grid[t].ask if check == "limit" else q.ask

    target = next((t for t in range(1, 56) if eligible(t, now.ask - MOVE, floor)), None)
    fallback = target
    if target is None and eligible(55, now.ask, floor):
        fallback = 55
    immediate = arrival(0)
    return {
        policy: compare(now.ask, immediate, t is not None, arrival(t))
        for policy, t in (("wait", target), ("deadline", fallback))
    }
