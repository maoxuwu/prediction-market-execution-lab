"""What would we have to record to rule out opposite policy rankings?

Exhaust the two museum models. The recorder observes depths after the decision.
The trading rule never gets this information ahead of time.
"""

from collections import defaultdict
from dataclasses import dataclass, replace
from decimal import Decimal
from itertools import product
from math import prod
from typing import Callable, Iterable

from .bounds import BASE, MAX_PATHS, RAISED, Book, books, net
from .depth import _exact_calculation
from .replay import WINDOWS, replay


@dataclass(frozen=True)
class Arrival:
    books: tuple[Book, ...]
    sizes: tuple[int, ...]
    change: Decimal


@dataclass(frozen=True)
class Summary:
    conflicts: int    # Original logs with at least one subgroup spanning both signs
    widest: Decimal   # Largest range within any subgroup
    pinned: int       # Worlds whose subgroup determines the exact change


@_exact_calculation
def summarise(groups: Iterable[list[Arrival]], observe: Callable[[Arrival], object]) -> Summary:
    """Refine each original log separately. Zero plus one sign is not a reversal."""
    conflicts = pinned = 0
    widest = Decimal(0)
    for group in groups:
        cells = defaultdict(list)
        for row in group:
            cells[observe(row)].append(row.change)
        conflict = False
        for changes in cells.values():
            low, high = min(changes), max(changes)
            conflict |= low < 0 < high
            widest = max(widest, high - low)
            if low == high:
                pinned += len(changes)
        conflicts += conflict
    return Summary(conflicts, widest, pinned)


@_exact_calculation
def census(*, by_tier: bool) -> dict:
    choices = []
    for window in WINDOWS:
        hidden = replace(window, arrival_asks=None)
        choices.append([replace(window, arrival_asks=b)
                        for b in books(hidden, by_tier=by_tier)])
    worlds = prod(map(len, choices))
    if worlds > MAX_PATHS:
        raise ValueError("too many paths for exhaustive enumeration")

    groups = defaultdict(list)
    for tape in product(*choices):
        log = replay(*BASE, tape)
        delta = net(replay(*RAISED, tape)) - net(log)
        asks = tuple(w.arrival_asks for w in tape)
        sizes = tuple(sum(x.quantity for x in book) for book in asks)
        groups[log].append(Arrival(asks, sizes, delta))

    ambiguous = []
    exact = 0
    for group in groups.values():
        values = {row.change for row in group}
        if min(values) < 0 < max(values):
            ambiguous.append(group)
        if len(values) == 1:
            exact += 1

    checks = {
        "Log alone": lambda r: None,
        "Heron book": lambda r: r.books[0],
        "Otter book": lambda r: r.books[1],
        "Lynx book": lambda r: r.books[2],
        "Marten book": lambda r: r.books[3],
        "All four sizes": lambda r: r.sizes,
        "Heron + Otter books": lambda r: r.books[:2],
        "All four books": lambda r: r.books,
    }
    fields = {name: summarise(groups.values(), key) for name, key in checks.items()}
    # A threshold is fixed across all records. Refinement cannot introduce
    # a sign conflict in a log that didn't already contain one.
    bits = {}
    for i, options in enumerate(choices):
        maximum = sum(x.quantity for x in options[-1].arrival_asks)
        for k in range(1, maximum + 1):
            score = summarise(ambiguous, lambda r: r.sizes[i] >= k)
            bits[f"{WINDOWS[i].trial} >= {k}"] = score.conflicts
    return dict(worlds=worlds, logs=len(groups), exact=exact, fields=fields,
                both_worlds=sum(map(len, ambiguous)), bits=bits)


def main() -> None:
    print("11/6 -> 11/14 | opposite signs within the same baseline log")
    for mode in (False, True):
        print("\n" + ("Separate price tiers" if mode else "Cheapest prefix"), flush=True)
        report = census(by_tier=mode)
        print(f"{report['worlds']} worlds | {report['logs']} unique logs | "
              f"{report['exact']} logs with a unique change")
        print(f"{report['both_worlds']} worlds belong to logs admitting both signs")
        print("Extra data              Conflicting logs    Max width    Worlds with exact change")
        for field, row in report["fields"].items():
            print(f"{field:21} {row.conflicts:18} {row.widest:12.2f} {row.pinned:27}")
        bits = report["bits"]
        best = min(bits.values())
        labels = ", ".join(label for label, n in bits.items() if n == best)
        print(f"Best of {len(bits)} single flags: {labels} | {best} logs still admit both signs")


if __name__ == "__main__":
    main()
