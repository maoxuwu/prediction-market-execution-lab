"""What can the original order log establish about a higher spending cap?

A small finite exercise. Keep the decision tape fixed and recompute each
policy from its own opening wallet under the same arrival books.
"""

from dataclasses import dataclass, replace
from decimal import Decimal
from itertools import product
from math import prod

from .depth import Level, _exact_calculation, sweep
from .replay import FEE, LIMIT, WALLET, WINDOWS, Step, Window, replay

Book = tuple[Level, ...]
Caps = tuple[int, int]
BASE, RAISED = (11, 6), (11, 14)
# This lab exhausts small finite sets. Reject oversized requests rather than
# returning incomplete bounds from the first few cases.
MAX_BOOKS = 1_000
MAX_PATHS = 200_000


def books(window: Window, *, by_tier: bool = False) -> tuple[Book, ...]:
    """Enumerate eligible arrivals from tiny books, with one level per price.

    Normally the cheapest d shares survive. With by_tier, any quantity can
    disappear at each price. An observed arrival fixes that candidate.
    """
    if window.arrival_asks is not None:
        return (window.arrival_asks,)
    tiers = sorted((x for x in window.decision_asks if x.price <= LIMIT),
                   key=lambda x: x.price)
    if len({x.price for x in tiers}) != len(tiers):
        raise ValueError("combine quantities at identical decision prices")
    choices: list[Book] = [()]
    for level in tiers:
        size = len(choices) * (level.quantity + 1) if by_tier else len(choices) + level.quantity
        if size > MAX_BOOKS:
            raise ValueError("too many books for exhaustive enumeration")
        tiers_here = [(Level(level.price, n),) for n in range(1, level.quantity + 1)]
        if by_tier:
            choices = [p + t for p in choices for t in [(), *tiers_here]]
        else:
            # Only a full cheaper prefix can acquire another tier.
            full = choices[-1]
            choices.extend(full + t for t in tiers_here)
    return tuple(choices)


@_exact_calculation
def net(steps: tuple[Step, ...]) -> Decimal:
    """Conditional P&L in credits if every purchased contract pays one."""
    return sum((s.simulated_fill.quantity - s.simulated_fill.debit for s in steps),
               Decimal(0))


@dataclass(frozen=True)
class Bounds:
    worlds: int
    changes: tuple[Decimal, ...]  # Distinct and sorted. Gaps need not be attainable.


@_exact_calculation
def identify(tape: tuple[Window, ...], log: tuple[Step, ...], before: Caps, after: Caps,
             *, by_tier: bool = False) -> Bounds:
    """Find all changes consistent with requests, executed levels and fees.

    A retained book is used as observed. Missing books are varied separately
    at each decision, including decisions where the original request was zero.
    """
    if len(log) != len(tape):
        raise ValueError("keep a record for every candidate")
    choices = []
    for window, step in zip(tape, log):
        # The baseline reserved its full limit and fee, so cash never clips
        # a fill on top of the request. Holding that request fixed here only
        # filters the evidence. The alternative below sizes every order anew.
        fits = [replace(window, arrival_asks=b) for b in books(window, by_tier=by_tier)
                if sweep(b, step.requested, WALLET, FEE, limit_price=LIMIT) == step.simulated_fill]
        if not fits:
            raise ValueError("no compatible arrival book")
        choices.append(fits)

    # All combinations reproduce the same fills by construction. Check timing,
    # identities and requests on one path. Induction fixes all later budgets.
    first = tuple(options[0] for options in choices)
    if replay(*before, first) != log:
        raise ValueError("log disagrees with the baseline policy")
    count = prod(map(len, choices))
    if count > MAX_PATHS:
        raise ValueError("too many compatible paths for exhaustive enumeration")
    reference = net(log)
    values = set()
    for path in product(*choices):
        values.add(net(replay(*after, path)) - reference)
    return Bounds(count, tuple(sorted(values)))


def tier_example(cheap: int) -> tuple[Window, ...]:
    """Keep 10 Otter shares in total. Vary only the split between prices."""
    if type(cheap) is not int or not 6 <= cheap <= 9:
        raise ValueError("the baseline bought six and at most nine were offered")
    heron, otter, lynx, marten = WINDOWS
    two_prices = (Level(Decimal(".68"), cheap), Level(Decimal(".82"), 10 - cheap))
    return (replace(heron, arrival_asks=()), replace(otter, arrival_asks=two_prices),
            replace(lynx, arrival_asks=(Level(Decimal(".78"), 5),)),
            replace(marten, arrival_asks=(Level(Decimal(".85"), 3),)))


def missed_trial() -> tuple[Window, ...]:
    """A second independent batch for A, followed by a different trial B."""
    first = (Level(Decimal(".84"), 7),)
    middle = (Level(Decimal(".88"), 5),)
    last = (Level(Decimal(".86"), 10),)
    return (Window("A", 0, 1, 2, first, first),
            Window("A", 0, 3, 4, middle, None),
            Window("B", 4, 5, 6, last, last))


@_exact_calculation
def main() -> None:
    print("Museum trials | net change if every purchase pays one credit")
    print("Caps (total/trial)    Known tape    Log only: worlds    Min     Max")
    hidden = tuple(replace(w, arrival_asks=None) for w in WINDOWS)
    for old, new in ((BASE, RAISED), ((28, 6), (28, 14)),
                     (BASE, (28, 6)), (RAISED, (28, 14))):
        log = replay(*old)
        actual = net(replay(*new)) - net(log)
        result = identify(hidden, log, old, new)
        policy = f"{old[0]}/{old[1]} -> {new[0]}/{new[1]}"
        print(f"{policy:20} {actual:+10.2f} {result.worlds:19} "
              f"{result.changes[0]:+7.2f} {result.changes[-1]:+7.2f}")

    print("\nSame baseline log and same eligible sizes (0, 10, 5, 3) | 11/6 -> 11/14")
    for cheap in range(6, 10):
        path = tier_example(cheap)
        raised = replay(*RAISED, path)
        sizes = "/".join(str(s.simulated_fill.quantity) for s in raised)
        old_net, new_net = net(replay(*BASE, path)), net(raised)
        print(f"Otter {cheap} cheap + {10-cheap} dear | fills {sizes} | "
              f"{old_net:.2f} -> {new_net:.2f} | {new_net-old_net:+.2f}")

    print("\nSame four baseline orders with different eligible sizes | 11/6 -> 11/14")
    for depths in ((10, 6, 0, 2), (6, 7, 0, 2)):
        path = tuple(replace(w, arrival_asks=books(w)[d]) for w, d in zip(hidden, depths))
        old_net, new_net = net(replay(*BASE, path)), net(replay(*RAISED, path))
        print(f"Arrival sizes {depths} | {old_net:.2f} -> {new_net:.2f} | {new_net-old_net:+.2f}")

    tape = missed_trial()
    empty = (tape[0], replace(tape[1], arrival_asks=()), tape[2])
    log = replay(*BASE, empty)
    missing = identify(tape, log, BASE, RAISED)
    print("\nA second batch of A has no baseline order | 11/6 -> 11/14")
    print(f"Observed empty: {net(replay(*RAISED, empty)) - net(log):+.2f}")
    print("Missing book:  ", " ".join(f"{v:+.2f}" for v in missing.changes))


if __name__ == "__main__":
    main()
