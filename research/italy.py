"""Can a resting bid compete with one observed sweep? No queue or fill inference."""

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal as D
from math import erfc, isfinite, sqrt
from pathlib import Path

INPUT = Path(__file__).with_name("data") / "italy.json"
GUARD = D(".02")
STRESS = D(".04")
SHARES = 5


def instant(stamp: str) -> datetime:
    moment = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError("timestamp needs a UTC offset")
    return moment


def probability(mean: float, needed: float, sd: float = 0.05) -> D:
    """Exceedance probability for the remaining YES share, truncated to [0,1]."""
    if not all(map(isfinite, (mean, needed, sd))) or not 0 <= mean <= 1 or sd <= 0:
        raise ValueError("invalid share or dispersion")

    def tail(x):
        return erfc((x - mean) / (sqrt(2) * sd))

    threshold = min(1.0, max(0.0, needed))
    scale = tail(0) - tail(1)
    if scale == 0:
        raise ValueError("dispersion exceeds floating point resolution")
    p = (tail(threshold) - tail(1)) / scale
    return D(str(round(p, 10)))


def cost(mills: int, rate: D = STRESS) -> D:
    """One mill is $0.001. The fee is an assumed stress, not a historical tariff."""
    if type(mills) is not int or not 0 < mills < 1000 or not rate.is_finite() or not 0 <= rate <= 1:
        raise ValueError("invalid price or cost rate")
    p = D(mills) / 1000
    return p + rate * p * (1 - p)


def bid(p_yes: D, best_bid: int, step: int, rate: D = STRESS) -> int | None:
    """A passive NO bid that stays at least 1 cent below the observed best bid."""
    if not p_yes.is_finite() or not 0 <= p_yes <= 1 or step not in (1, 10) or type(step) is not int:
        raise ValueError("probability or grid")
    if type(best_bid) is not int or not 0 < best_bid < 1000:
        raise ValueError("best bid")
    for px in range(990, 899, -step):
        if px <= best_bid - 10 and 1 - p_yes - cost(px, rate) > GUARD:
            return px
    return None


def loss_given_fill(p_yes: D, ratio: D) -> D:
    """ratio = Pr(full fill | YES) / Pr(full fill | NO), assuming both are possible."""
    if not p_yes.is_finite() or not 0 < p_yes < 1 or not ratio.is_finite() or ratio <= 0:
        raise ValueError("interior prior and positive finite likelihood ratio required")
    return ratio * p_yes / (1 - p_yes + ratio * p_yes)


def critical_ratio(p_yes: D, limit: D) -> D:
    if not p_yes.is_finite() or not limit.is_finite() or not 0 < limit < 1 or not 0 < p_yes < 1:
        raise ValueError("use interior probabilities")
    return limit * (1 - p_yes) / (p_yes * (1 - limit))


@dataclass(frozen=True)
class Level:
    no_mills: int
    no_buy: D
    yes_sell: D
    reduction: D

    @property
    def shares(self) -> D:
        return self.no_buy + self.yes_sell


def ladder(case: dict) -> tuple[Level, ...]:
    levels = tuple(Level(k, D(x), D(y), D(z)) for k, x, y, z in case["levels"])
    previous = 1000
    for row in levels:
        if type(row.no_mills) is not int or not 0 < row.no_mills < previous:
            raise ValueError("expected distinct descending NO prices")
        previous = row.no_mills
        if not all(v.is_finite() for v in (row.no_buy, row.yes_sell, row.reduction)):
            raise ValueError("nonfinite size")
        if min(row.no_buy, row.yes_sell) < 0 or row.shares <= 0 or row.reduction <= 0:
            raise ValueError("invalid size")
        if abs(row.shares - row.reduction) >= D(".005"):
            raise ValueError("cannot reconcile book to matched quantity")
    residual = D(case["residual"])
    if not levels or not residual.is_finite() or residual <= 0:
        raise ValueError("expected a partially consumed final level")
    return levels


@dataclass(frozen=True)
class Opportunity:
    quote: int
    at: D
    through: D
    direct_through: D


def first_window(
    case: dict, model: str, step: int, ttl: int = 600, sd: float = 0.05, rate: D = STRESS
) -> Opportunity | None:
    """One slot. An absent row is untested. A confirmed fill is never assumed."""
    if type(ttl) is not int or ttl <= 0:
        raise ValueError("positive lifetime required")
    levels = ladder(case)
    block = instant(case["block"])
    pushes = [instant(r["push"]) for r in case["releases"]]
    if not pushes or pushes != sorted(set(pushes)):
        raise ValueError("duplicate or unordered release")
    previous = D(".5")
    reserved_until = None
    for r in case["releases"]:
        current = probability(r["regional"], r["needed"], sd)
        lag, previous = previous, current
        if "no_bid" not in r:
            continue
        decision = instant(r["push"]) + timedelta(seconds=60)
        if reserved_until is not None and decision < reserved_until:
            continue
        forecasts = {
            "regional": current,
            "simple": probability(r["simple"], r["needed"], sd),
            "lag": lag,
            "mid": D(str(r["yes_mid_mills"])) / 1000,
        }
        px = bid(forecasts[model], r["no_bid"], step, rate)
        if px is None or px >= r["arrival_no_ask"]:
            continue
        arrival = decision + timedelta(seconds=1)
        reserved_until = arrival + timedelta(seconds=ttl)
        if arrival <= block < reserved_until:
            at = sum((x.shares for x in levels if x.no_mills == px), D(0))
            through = [x for x in levels if x.no_mills < px]
            return Opportunity(
                px,
                at,
                sum((x.shares for x in through), D(0)),
                sum((x.no_buy for x in through), D(0)),
            )
    return None


def main() -> None:
    case = json.loads(INPUT.read_text(encoding="utf8"))
    levels = ladder(case)
    total = sum(x.shares for x in levels)
    paid = sum((1000 - x.no_mills) * x.shares for x in levels) / 1000
    print("One historical YES purchase. All competing NO bids are hypothetical.")
    print(f"{case['legs']} matches, {len(levels)} prices, {total} shares")
    print(
        f"YES average {100 * paid / total:.4f} cents, highest {(1000 - levels[-1].no_mills) / 10:.1f} cents"
    )
    print(f"{case['reversed_rows']} reversed records: timing is conditional throughout.")
    print("Rule       grid    NO bid   at price   strictly below   NO-only subset")
    for name in ("regional", "simple", "lag", "mid"):
        for step in (10, 1):
            x = first_window(case, name, step)
            if x:
                print(
                    f"{name:10} {step / 10:.1f}c    {x.quote / 10:.1f}c {x.at:10.2f} {x.through:16.2f} {x.direct_through:16.2f}"
                )
    first = case["releases"][1]
    prior = probability(first["regional"], first["needed"])
    ceiling = 1 - cost(first["arrival_no_ask"])
    print(
        f"Immediate NO at first priced arrival, per share: best case {ceiling:.8f}, regional EV {ceiling - prior:.8f}."
    )
    px = bid(prior, first["no_bid"], 1)
    if px is None:
        return
    k = cost(px)
    print(
        f"Regional, fine grid, five filled: NO +{SHARES * (1 - k):.6f}, YES -{SHARES * k:.6f}. Zero if unfilled."
    )
    print(
        f"Fill likelihood ratio (YES / NO) exhausting 2c: {critical_ratio(prior, 1 - k - GUARD):.3f}"
    )
    print(f"Fill likelihood ratio (YES / NO) exhausting profit: {critical_ratio(prior, 1 - k):.3f}")
    print("No fill, queue rank or likelihood ratio was observed for these bids.")


if __name__ == "__main__":
    main()
