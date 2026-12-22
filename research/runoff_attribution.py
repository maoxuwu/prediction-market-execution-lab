"""Trace one election from independent forecasts to hypothetical net payoffs.

Run with python -m research.runoff_attribution. The fitted blend and settlement
labels are diagnostics only. Neither enters order selection.
"""
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from statistics import fmean

from research import runoff as r

RATES = (Decimal("0.01"), Decimal("0.04"))
LAGS = (30, 90, 300)
OBSERVED = "A0"


def streams(news):
    """F freezes the polls, R resets after a bad edit, V carries valid reports."""
    news = tuple(news)
    return {"F": (), "R": news, "V": tuple(row for row in news if row.votes)}


def paired(news, quotes, lag=30, *, start=r.TIMES[0], stop=None, margin_floor=0.01):
    """Keep every minute with a usable YES quote, even if no order was possible."""
    winners = r.winners_in(OBSERVED)
    groups = {name: [] for name in r.MARKETS}
    for t in r.TIMES:
        if t < start or (stop is not None and t >= stop):
            continue
        q = r.forecast(r.visible(news, t, lag), margin_floor=margin_floor)
        for name, rows in groups.items():
            quote = quotes[t].get((name, "YES"))
            if quote is not None and quote.usable_at(t):
                rows.append((q[name], quote.mid, int(name in winners)))
    return groups


@dataclass(frozen=True)
class Score:
    model: float
    mid: float
    cross: float
    spread: float

    @property
    def unconstrained(self):
        return self.cross / self.spread if self.spread else None

    @property
    def weight(self):
        w = self.unconstrained
        return None if w is None else min(1.0, max(0.0, w))

    @property
    def gain(self):
        """Reduction in Brier loss versus the midpoint at the fitted convex weight."""
        w = self.weight
        return 0.0 if w is None else w * (2 * self.cross - w * self.spread)


def score(groups, *, equal_contracts=False):
    """Fit one common weight after pooling the moments, never average fitted weights."""
    if not groups or not all(groups.values()):
        raise ValueError("Need paired rows in every requested contract")

    def mean(fn):
        if equal_contracts:
            return fmean(fmean(fn(*row) for row in rows) for rows in groups.values())
        return fmean(fn(*row) for rows in groups.values() for row in rows)

    cross = mean(lambda q, m, y: (q - m) * (y - m))
    spread = mean(lambda q, m, y: (q - m) ** 2)
    return Score(mean(lambda q, m, y: (q - y) ** 2),
                 mean(lambda q, m, y: (m - y) ** 2),
                 cross, spread)


def spent(path):
    return sum((a.cost + a.fee for a in path if not a.unknown), Decimal(0))


def held(path):
    return sum((a.intent.reserve for a in path if a.unknown), Decimal(0))


def exposure(left, right):
    """Known shares and cash of left minus right under a common unknown arrival."""
    def pending(path):
        return [(a.second, a.intent) for a in path if a.unknown]

    if pending(left) != pending(right):
        raise ValueError("Unmatched unresolved orders")
    delta = Counter()
    for sign, path in ((1, left), (-1, right)):
        for a in path:
            if not a.unknown:
                delta[a.intent.key] += sign * a.filled
    return spent(right) - spent(left), {k: v for k, v in delta.items() if v}


def fork(t, path, news, quotes, rate, *, token=None, waive_gap=False,
         waive_snapshot=False):
    """Re-rank one minute of the 30-second replay with earlier orders and quotes fixed.

    Apply the exceptions to just one token, or to every token if token is None.
    This diagnostic never advances the account.
    """
    prefix = [a for a in path if a.second < t]
    cash = Decimal(1000) - spent(prefix) - held(prefix)
    last = {a.intent.key: a.second for a in prefix}
    candidates = {}
    for key, quote in quotes[t].items():
        if key in last:
            exempt = token is None or key == token
            if t - last[key] < 600 and not (exempt and waive_gap):
                continue
            if quote.snapshot_ms <= (last[key] + 1) * 1000 and not (exempt and waive_snapshot):
                continue
        candidates[key] = quote
    # Re-entry was checked above. The usual receipt, budget and ranking rules still apply.
    return r.select(t, candidates, r.forecast(r.visible(news, t)), {}, cash, rate)


def omit_one(groups, *, equal_contracts=False):
    """Refit on each remaining panel. No changes to the trading universe."""
    return {drop: score({k: rows for k, rows in groups.items() if k != drop},
                        equal_contracts=equal_contracts) for drop in groups}


def action(intent):
    return " ".join(intent.key) if intent is not None else "skip"


def report():
    quotes, arrivals = r.books()
    policies = streams(r.reports())
    panel = {p: paired(news, quotes) for p, news in policies.items()}
    print("Colombia, 21 June 2026 | hypothetical depth | dollars | observed A0")
    print("Common YES rows", {k: len(v) for k, v in panel["F"].items()})
    print("Brier | F | R | V | midpoint | R raw weight | V raw weight")
    for label, equal in (("Row", False), ("Contract", True)):
        f, reset, valid = (score(groups, equal_contracts=equal) for groups in panel.values())
        print(f"| {label} | {f.model:.6f} | {reset.model:.6f} | {valid.model:.6f} "
              f"| {f.mid:.6f} | {reset.unconstrained:+.6f} | {valid.unconstrained:+.6f} |")
        print("Constrained weights R, V", reset.weight, valid.weight)
        for p in ("R", "V"):
            for name, fit in omit_one(panel[p], equal_contracts=equal).items():
                print(f"  {p} without {name} | weight {fit.weight:.6f} | gain {fit.gain:.6f}")
    print("Contract | YES rows | V loss | midpoint loss | fitted weight")
    for name, rows in panel["V"].items():
        s = score({name: rows})
        print(f"| {name} | {len(rows)} | {s.model:.6f} | {s.mid:.6f} | {s.weight:.4f} |")

    for rate in RATES:
        print(f"Fee coefficient {rate} | 30 s | all seven | attempts, known net, held")
        paths = {p: r.replay(news, quotes, arrivals, rate) for p, news in policies.items()}
        for p, path in paths.items():
            print(f"| {rate} | {p} | {len(path)} | {r.settlement(path, OBSERVED):+.5f} "
                  f"| {held(path):.3f} |")
        for p, control in (("V", "F"), ("R", "V")):
            saved, shares = exposure(paths[p], paths[control])
            print(f"{p} minus {control} | saved {saved:+.8f} | shares",
                  {key: str(size) for key, size in shares.items()})
            for state in r.MARKETS[2:]:
                delta = r.settlement(paths[p], state) - r.settlement(paths[control], state)
                print(f"  {state} {delta:+.8f}")
        print("UTC | R | V | different orders only")
        orders = [{a.second: a.intent for a in paths[p]} for p in ("R", "V")]
        for t in r.TIMES:
            left, right = (d.get(t) for d in orders)
            if left != right:
                print(f"{(21+t//3600):02d}:{t//60%60:02d}", action(left), "/", action(right))
        print("22:24 V | waive gap, snapshot | Bmargin YES only | all tokens")
        for gap, snap in ((False, False), (False, True), (True, False), (True, True)):
            choices = [fork(5040, paths["V"], policies["V"], quotes, rate, token=key,
                            waive_gap=gap, waive_snapshot=snap)
                       for key in (("Bmargin", "YES"), None)]
            label = {(False, False): "Neither", (False, True): "Snapshot",
                     (True, False): "Cooldown", (True, True): "Both"}[gap, snap]
            print(f"| {label} | {action(choices[0])} | {action(choices[1])} |")

    print("Lag | policy | Brier | attempts / known net at 0.01 and 0.04")
    for lag in LAGS:
        for p, news in policies.items():
            if p == "F" and lag != LAGS[0]:
                continue
            loss = score(paired(news, quotes, lag)).model
            results = []
            for rate in RATES:
                path = r.replay(news, quotes, arrivals, rate, lag=lag)
                results.append(f"{len(path)} / {r.settlement(path, OBSERVED):+.5f}")
            delay = "Fixed" if p == "F" else f"{lag} s"
            print(f"| {delay} | {p} | {loss:.6f} | {results[0]} | {results[1]} |")
    print("A only | rate | frozen attempts | known net | identical paths across all lags")
    for rate in RATES:
        base = r.replay((), quotes, arrivals, rate, ("A",))
        same = all(r.replay(news, quotes, arrivals, rate, ("A",), lag=lag) == base
                   for news in policies.values() for lag in LAGS)
        print(rate, len(base), r.settlement(base, OBSERVED), same)


if __name__ == "__main__":
    report()
