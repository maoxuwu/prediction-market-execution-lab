"""One ask-side counterfactual. Requests are whole, displayed sizes can be fractional."""

from dataclasses import dataclass
from decimal import Decimal as D

from .archive import Ladder, Market, Snapshot


@dataclass(frozen=True)
class Setting:
    side: str = "Up"
    lead: int = 120
    lag: int = 3
    age: int = 2
    cushion: D = D("0.02")


@dataclass(frozen=True)
class Plan:
    limit: D
    small: int
    large: int


def plan(asks: Ladder, cushion: D) -> Plan:
    """The arrival book and final outcome are unavailable here."""
    if not cushion.is_finite() or cushion < 0:
        raise ValueError("invalid cushion")
    if not asks:
        return Plan(D(0), 0, 0)
    limit = min(D(1), asks[0][0] + cushion)
    visible = int(sum(q for p, q in asks if p <= limit))

    def request(budget: int) -> int:
        return min(visible, int(budget // limit)) if limit else visible

    return Plan(limit, request(10), request(50))


def take(asks: Ladder, qty: D | int, limit: D) -> Ladder:
    result = []
    for price, size in asks:
        if qty <= 0 or price > limit:
            break
        used = min(size, D(qty))
        result.append((price, used))
        qty -= used
    return tuple(result)


def volume(tiers: Ladder) -> D:
    return sum((q for _, q in tiers), D(0))


def cost(tiers: Ladder) -> D:
    return sum((p * q for p, q in tiers), D(0))


def support(original: Ladder, taken: Ladder, limit: D) -> tuple[bool, bool]:
    """Could prefix retention or independent deletions generate this price vector?"""
    supply = dict(original)
    prefix = take(original, volume(taken), limit) == taken
    separate = all(p <= limit and q <= supply.get(p, 0) for p, q in taken)
    return prefix, separate


@dataclass(frozen=True)
class Pair:
    decision: Snapshot
    arrival: Snapshot
    request: Plan | None
    small: Ladder = ()
    large: Ladder = ()

    @property
    def paired(self) -> bool:
        return self.request is not None and self.arrival.status == "ok"

    @property
    def extra(self) -> int:
        return 0 if self.request is None else self.request.large - self.request.small

    @property
    def comparable(self) -> bool:
        return self.paired and self.extra > 0


def observe(market: Market, s: Setting) -> Pair:
    decision = market.at(s.side, s.lead, s.age)
    arrival = market.at(s.side, s.lead - s.lag, s.age)
    return compare(decision, arrival, s.cushion)


def compare(decision: Snapshot, arrival: Snapshot, cushion: D = D("0.02")) -> Pair:
    order = plan(decision.asks, cushion) if decision.status == "ok" else None
    if order is None or arrival.status != "ok":
        return Pair(decision, arrival, order)
    small = take(arrival.asks, order.small, order.limit)
    large = take(arrival.asks, order.large, order.limit)
    if take(large, order.small, order.limit) != small or cost(small) > 10 or cost(large) > 50:
        raise ArithmeticError("prefix recovery or budget invariant failed")
    return Pair(decision, arrival, order, small, large)


@dataclass(frozen=True)
class Effect:
    requested: int
    additional: D
    debit: D
    lower: D
    upper: D
    small_ok: tuple[bool, bool]
    large_ok: tuple[bool, bool]
    gap_us: int


def effect(pair: Pair) -> Effect:
    order = pair.request
    if (not pair.comparable or order is None or pair.decision.stamp is None
            or pair.arrival.stamp is None or pair.arrival.stamp < pair.decision.stamp):
        raise ValueError("requires an evaluable expansion")
    d = volume(pair.large) - volume(pair.small)
    debit = cost(pair.large) - cost(pair.small)
    if d > 0 and volume(pair.small) != order.small:
        raise ArithmeticError("positive increment before smaller request fills")
    lower = d * pair.small[-1][0] if d else D(0)
    upper = d * order.limit
    if not (0 <= d <= pair.extra and lower <= debit <= upper):
        raise ArithmeticError("increment outside quantity or price bounds")
    return Effect(pair.extra, d, debit, lower, upper,
                  support(pair.decision.asks, pair.small, order.limit),
                  support(pair.decision.asks, pair.large, order.limit),
                  pair.arrival.stamp - pair.decision.stamp)
