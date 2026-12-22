"""Check which Colombia results survive changing the model or the starting history.

Run with python -m research.runoff_sensitivity. The scenarios are retrospective.
Only dated reports and decision quotes reach the valuation function.
"""
from decimal import Decimal
from itertools import product

from research import runoff as r
from research import runoff_attribution as a

WEIGHTS = (0, .25, .5, 1)
FLOORS = (.01, .005)


def first_count(news, lag=30):
    for t in r.TIMES:
        report = r.visible(news, t, lag)
        if report and report.votes:
            return t
    raise ValueError("No usable count in the decision window")


def blended(t, quotes, model, weight):
    """One YES valuation per contract. An available NO can supply a missing midpoint."""
    if not 0 <= weight <= 1:
        raise ValueError("Expected a model weight in [0, 1]")
    if weight == 1:
        return model
    w = Decimal(str(weight))
    values = {}
    for name, q in model.items():
        yes = quotes.get((name, "YES"))
        no = quotes.get((name, "NO"))
        if yes and yes.usable_at(t):
            mid = Decimal(yes.bid + yes.ask) / 20_000
        elif no and no.usable_at(t):
            mid = 1 - Decimal(no.bid + no.ask) / 20_000
        else:
            continue
        values[name] = mid + w * (Decimal(str(q)) - mid)
    return values


def rule(weight=1, *, margin_floor=.01, switch=None):
    """Optionally change the weight at (second, new_weight) without resetting cash."""
    def valuation(t, report, quotes):
        w = switch[1] if switch is not None and t >= switch[0] else weight
        model = r.forecast(report, margin_floor=margin_floor)
        return blended(t, quotes, model, w)

    return valuation


def brier(fit, w):
    """Score a fixed weight on the whole YES panel, including skipped minutes."""
    return fit.mid + w * (w * fit.spread - 2 * fit.cross)


def net(path):
    return r.settlement(path, a.OBSERVED)


def windows(news, quotes, lag=30, margin_floor=.01):
    cut = first_count(news, lag)
    for label, start, stop in (("All", r.TIMES[0], None), ("Before", r.TIMES[0], cut),
                               ("From first count", cut, None)):
        groups = a.paired(news, quotes, lag, start=start, stop=stop, margin_floor=margin_floor)
        yield label, groups


def report():
    quotes, arrivals = r.books()
    streams = a.streams(r.reports())
    valid = streams["V"]
    cut = first_count(valid)
    low, high = a.RATES
    print("Colombia | hypothetical depth | 30 s news delay | observed A0")
    print("First usable count in seconds from 21:00 UTC", cut)
    print("A only | floor in percentage points | fee coefficient | F, R, V attempts / net")
    for floor, rate in product(FLOORS, a.RATES):
        results = []
        for news in streams.values():
            path = r.replay(news, quotes, arrivals, rate, ("A",),
                            valuation=rule(margin_floor=floor))
            results.append(f"{len(path)} / {net(path):+.5f}")
        print(f"| {100*floor:.1f} | {rate} | " + " | ".join(results) + " |")

    print("V | YES rows | model | midpoint | raw weight | rows and raw weight without A0")
    for label, groups in windows(valid, quotes):
        sub = {k: v for k, v in groups.items() if k != "A0"}
        full = a.score(groups)
        print(f"| {label} | {sum(map(len, groups.values()))} | {full.model:.6f} "
              f"| {full.mid:.6f} | {full.unconstrained:+.6f} | {sum(map(len, sub.values()))} "
              f"| {a.score(sub).unconstrained:+.6f} |")

    print("V | weight | Brier | attempts | positive fills | known net | held")
    fit = a.score(a.paired(valid, quotes))
    for w in WEIGHTS:
        path = r.replay(valid, quotes, arrivals, low, valuation=rule(w))
        print(f"| {w:.2f} | {brier(fit, w):.6f} | {len(path)} "
              f"| {sum(x.filled > 0 for x in path)} | {net(path):+.5f} | {a.held(path):.3f} |")

    print("V | before | from first count | attempts / known net at each fee")
    for early, late in product((.5, 1), repeat=2):
        valuation = rule(early, switch=(cut, late))
        row = []
        for rate in (low, high):
            path = r.replay(valid, quotes, arrivals, rate, valuation=valuation)
            row.append(f"{len(path)} / {net(path):+.5f}")
        print(f"| {early:.2f} | {late:.2f} | {row[0]} | {row[1]} |")
    for w in (.5, 1):
        path = r.replay(valid, quotes, arrivals, low, start=cut, valuation=rule(w))
        print(f"Fresh start at first count | {w:.2f} | {len(path)} / {net(path):+.5f}")


if __name__ == "__main__":
    report()
