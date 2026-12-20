"""Conservative alternative to resetting at every snapshot. No ordering inside a millisecond."""

import json
from decimal import Decimal, DecimalException
from typing import NamedTuple

from research.waiting_book import ONE, paired


class Snapshot(NamedTuple):
    time: int
    receipt: int
    yes: bool
    # Depth in Yes coordinates. The first map is bids, the second is asks.
    depth: tuple[dict, dict] | None


def ladder(text, yes):
    rows = json.loads(text)
    if not isinstance(rows, list) or not rows:
        raise ValueError("empty side")
    result = {}
    for level in rows:
        if not isinstance(level, list) or len(level) != 2 or not all(isinstance(x, str) for x in level):
            raise ValueError("expected [price, size] strings")
        price, size = level
        p = Decimal(price) * ONE
        q = Decimal(size) * 1_000_000
        if not (p.is_finite() and 0 < p < ONE and p == int(p)
                and q.is_finite() and q > 0 and q == int(q)):
            raise ValueError("invalid level")
        key = int(p if yes else ONE - p)
        if key in result:
            raise ValueError("duplicate level")
        result[key] = int(q)
    return result


def snapshot(row, base, yes):
    fields = ("bids", "asks") if yes else ("asks", "bids")
    try:
        bids, asks = (ladder(row[k], yes) for k in fields)
        depth = (bids, asks) if max(bids) < min(asks) else None
    except (DecimalException, TypeError, ValueError):
        depth = None
    return Snapshot(row["timestamp"] - base, row["timestamp_received"] - base, yes, depth)


def reset(rows):
    if any(isinstance(r, Snapshot) for r in rows):
        return None
    return paired(rows)


def checked(rows):
    """Accept a complete two-token snapshot only if all visible changes corroborate it."""
    sheets = [r for r in rows if isinstance(r, Snapshot)]
    if not sheets:
        return paired(rows)
    depth = sheets[0].depth
    if (depth is None or {r.yes for r in sheets} != {False, True}
            or any(r.depth != depth for r in sheets)):
        return None
    bids, asks = depth
    b, a = max(bids), min(asks)
    changes = [r for r in rows if not isinstance(r, Snapshot)]
    if changes:
        result = paired(changes)
        if result is None or result[0] != (b, a):
            return None
        touched = set()
        for r in changes:
            buy, price = (r.buy, r.price) if r.yes else (not r.buy, ONE - r.price)
            if (bids if buy else asks).get(price, 0) != r.size:
                return None
            touched.add((r.yes, buy, price))
        if any((not yes, buy, p) not in touched for yes, buy, p in touched):
            return None
    # Supply both top quantities. Nothing needs to carry across this reset.
    return (b, a), {True: {(y, bids[b]) for y in (False, True)},
                    False: {(y, asks[a]) for y in (False, True)}}
