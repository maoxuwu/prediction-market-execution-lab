"""Exploratory logging diagnostics, specified after reading the primary aggregates."""

from collections import Counter
from decimal import Decimal as D

from .sweep import Ladder, Pair, cost, take, volume


def intervals(small: Ladder, large: Ladder, limit: D):
    """Incremental cost bounds when d is known and k additional tiers are logged."""
    already = dict(small)
    extra = [(p, q - already.get(p, 0)) for p, q in large if q > already.get(p, 0)]
    target = cost(large) - cost(small)
    remaining = volume(large) - volume(small)
    last = small[-1][0]
    paid = D(0)
    lo, hi = D(0), remaining * limit
    for k in range(4):
        if 0 < k <= len(extra):
            last, size = extra[k - 1]
            paid += last * size
            remaining -= size
        low, high = paid + remaining * last, paid + remaining * limit
        if not lo <= low <= target <= high <= hi:
            raise ArithmeticError("invalid logging bounds")
        lo, hi = low, high
        yield lo, hi


def diagnostics(pairs: list[Pair]) -> dict:
    zero = Counter()
    failures = Counter()
    known_cost = [0] * 4
    widths = [D(0)] * 4
    positive, shares = 0, D(0)
    deeper, funded = 0, 0
    for pair in pairs:
        order = pair.request
        if not pair.comparable or order is None:
            continue
        d = volume(pair.large) - volume(pair.small)
        if not d:
            asks = pair.arrival.asks
            if not asks:
                zero["empty"] += 1
            elif asks[0][0] > order.limit:
                zero["above_limit"] += 1
            elif volume(pair.small) == order.small:
                zero["exactly_small"] += 1
            else:
                zero["below_small"] += 1
            wider = min(D(1), order.limit + D("0.03"))
            if volume(take(asks, order.large, wider)) > order.small:
                deeper += 1
                funded += wider * order.small <= 10 and wider * order.large <= 50
            continue
        positive += 1
        shares += d
        original = dict(pair.decision.asks)
        if any(q > original.get(p, 0) for p, q in pair.small):
            failures["small_failed"] += 1
        elif any(p not in original for p, _ in pair.large):
            failures["large_includes_new_price"] += 1
        elif any(q > original[p] for p, q in pair.large):
            failures["large_more_at_existing_price"] += 1
        else:
            failures["both_compatible"] += 1
        for k, (low, high) in enumerate(intervals(pair.small, pair.large, order.limit)):
            known_cost[k] += low == high
            widths[k] += high - low
    return {
        "no_increment": dict(zero),
        "more_depth_with_3c_extra": deeper, "both_requests_still_funded": funded,
        "positive": positive, "separate_on_positive": dict(failures),
        "cost_by_extra_tiers": [
            {"k": k, "exact": known_cost[k], "width": w,
             "cents_per_extra_share": round(100 * w / shares, 9) if shares else None}
            for k, w in enumerate(widths)
        ],
    }
