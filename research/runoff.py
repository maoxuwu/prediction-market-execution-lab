"""Did a better forecast change the trade? An offline replay of Colombia's 2026 runoff.

Times are seconds relative to 21:00 UTC. Prices in the input are ticks of $0.0001.
The policy sees only eligible quotes. Depth at arrival and payouts are separate inputs.
"""
import csv
import math
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from statistics import NormalDist, fmean, median

DATA = Path(__file__).with_name("data")
TIMES = tuple(range(-300, 6900, 60))
MARKETS = ("A", "B", "A15", "A10", "A5", "A0", "Bmargin")
TOKENS = tuple((market, side) for market in MARKETS for side in ("YES", "NO"))
TICK = Decimal("0.0001")
SIZE = Decimal(50)
# Six published poll rows. Each measures (A - B) / (A + B), excluding other responses.
PRIOR = median([39 / 933, 80 / 968, 76 / 976, 77 / 967, 77 / 929, 804 / 9698])


@dataclass(frozen=True)
class Report:
    second: int
    votes: int
    lead: int
    progress_bp: int

    def __post_init__(self):
        if self.votes == self.lead == self.progress_bp == 0:
            return  # An unusable edition resets the model to its prior.
        if (self.votes <= abs(self.lead) or (self.votes - self.lead) % 2
                or not 0 < self.progress_bp <= 10000):
            raise ValueError("Inconsistent two-candidate tally")


def reports(path=DATA / "runoff-news.csv"):
    with path.open(encoding="utf-8", newline="") as stream:
        rows = [Report(int(r["second"]), int(r["votes"]), int(r["lead"]),
                       int(r["progress_bp"])) for r in csv.DictReader(stream)]
    if not rows or any(a.second >= b.second for a, b in zip(rows, rows[1:])):
        raise ValueError("Expected an ordered stream of distinct publication times")
    return rows


def visible(news, t, lag=30):
    """The latest edition strictly before the read cutoff, including invalidations."""
    if lag < 0:
        raise ValueError("Negative delay")
    return next((r for r in reversed(news) if r.second < t - lag), None)


def forecast(report=None, *, margin_floor=0.01):
    """Use one cumulative report. The floor is in signed two-candidate margin units."""
    if not 0 <= margin_floor <= 1:
        raise ValueError("Expected a margin error floor in [0, 1]")
    mu, variance = PRIOR, 0.08 ** 2
    if report and report.votes:
        remaining = 1 - report.progress_bp / 10000
        noise = (0.20 * remaining) ** 2 + margin_floor ** 2 + 1 / report.votes
        weight = variance / (variance + noise)
        mu += weight * (report.lead / report.votes - mu)
        variance *= 1 - weight

    # The standalone winner uses the sign. Margin contracts also count blank votes.
    dist = NormalDist(mu, math.sqrt(variance))
    bottom = dist.cdf(-1)
    mass = dist.cdf(1) - bottom
    tails = [(dist.cdf(1) - dist.cdf(cut / 0.97)) / mass for cut in (0, .05, .10, .15)]
    a, five, ten, fifteen = tails
    return dict(A=a, B=1-a, A15=fifteen, A10=ten-fifteen, A5=five-ten,
                A0=a-five, Bmargin=1-a)


@dataclass(frozen=True)
class Quote:
    bid: int
    ask: int
    received_ms: int
    snapshot_ms: int

    def __post_init__(self):
        if not (0 < self.bid < self.ask < 10000 and self.snapshot_ms <= self.received_ms):
            raise ValueError("Inconsistent decision quote")

    def usable_at(self, t):
        cutoff = (t - 1) * 1000
        return self.snapshot_ms <= self.received_ms < cutoff <= self.received_ms + 60_000

    @property
    def mid(self):
        return (self.bid + self.ask) / 20000


def levels(cell):
    """Integer ticks and whole microshares, capped at the policy's maximum size."""
    if not cell:
        return None
    book = []
    total = 0
    for tier in cell.split():
        price, micro = map(int, tier.split(":"))
        total += micro
        if (not 0 < price < 10000 or micro <= 0 or total > 50_000_000
                or (book and price <= book[-1][0])):
            raise ValueError("Invalid arrival ladder")
        book.append((price, Decimal(micro) / 1_000_000))
    if not book:
        raise ValueError("Empty arrival ladder")
    return tuple(book)


def books(path=DATA / "runoff-books.csv"):
    """Keep unavailable states explicit, including quotes with missing arrivals."""
    decisions = {t: {} for t in TIMES}
    arrivals = {}
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream)
        if next(reader, []) != ["second", "market", "side", "age_ms", "seed_age_ms",
                                "bid", "ask", "arrival"]:
            raise ValueError("Unexpected panel schema")
        for when, name, side, age, seed, bid, ask, depth in reader:
            t, key = int(when), (name, side)
            if t not in decisions or key not in TOKENS or (t, key) in arrivals:
                raise ValueError("Unknown or duplicate decision")
            if any((age, seed, bid, ask)):
                old, full, b, a = map(int, (age, seed, bid, ask))
                if not (0 < old <= 60_000 and full >= old and 0 < b < a < 10000):
                    raise ValueError("Stale, crossed or inconsistent quote")
                cutoff_ms = (t - 1) * 1000
                decisions[t][key] = Quote(b, a, cutoff_ms - old, cutoff_ms - full)
            arrivals[t, key] = levels(depth)
    if len(arrivals) != len(TIMES) * len(TOKENS):
        raise ValueError("Incomplete decision grid")
    return decisions, arrivals


@dataclass(frozen=True)
class Intent:
    key: tuple[str, str]
    limit: int
    reserve: Decimal


@dataclass(frozen=True)
class Attempt:
    second: int
    intent: Intent
    filled: Decimal
    cost: Decimal
    fee: Decimal
    unknown: bool


def select(t, quotes, values, last, cash, rate, markets=MARKETS):
    """Pick one limit order using only the current forecasts, known quotes and past state."""
    best = None
    hurdle = Decimal(".02")
    for key in TOKENS:  # Market ID order, YES before NO, retains the first exact tie.
        market, side = key
        if market not in markets or key not in quotes:
            continue
        q = quotes[key]
        if not q.usable_at(t):
            continue
        if key in last and (t - last[key] < 600 or q.snapshot_ms <= (last[key] + 1) * 1000):
            continue
        limit = (q.ask + 99) // 100 * 100
        reserve = SIZE * (limit * TICK + rate / 4)
        if not 200 <= limit <= 9900 or reserve > cash:
            continue
        # Equivalent payoffs can tie. Round once before taking the NO complement,
        # so binary floating point cannot decide which token starts its cooldown.
        value = Decimal(str(values[market])).quantize(Decimal("1e-12"))
        price = q.ask * TICK
        edge = (value if side == "YES" else 1 - value) - price - rate * price * (1 - price)
        if edge > hurdle:
            best = Intent(key, limit, reserve)
            hurdle = edge
    return best


def arrive(t, intent, ladder, rate):
    filled = cost = fee = Decimal(0)
    for tick, amount in ladder or ():
        if tick > intent.limit or filled == SIZE:
            break
        take = min(amount, SIZE - filled)
        price = tick * TICK
        filled += take
        cost += take * price
        fee += take * rate * price * (1 - price)
    if cost + fee > intent.reserve:
        raise ValueError("Reservation breached")
    return Attempt(t, intent, filled, cost, fee, ladder is None)


def independent(t, report, quotes):
    """Default valuation ignores the market. Arrival depth stays outside this interface."""
    return forecast(report)


def compare_minutes(news, decisions, arrivals, rate, markets=MARKETS, start=TIMES[0], *,
                    lag=30, valuation=independent):
    """Fix the book and account state. Only the updated intent advances the path."""
    if not rate.is_finite() or not 0 <= rate <= 1:
        raise ValueError("Invalid fee coefficient")
    cash = Decimal(1000)
    last = {}
    for t in TIMES:
        if t < start:
            continue
        current, previous = visible(news, t, lag), visible(news, t - 60, lag)
        quotes = decisions[t]
        intent = select(t, quotes, valuation(t, current, quotes), last, cash, rate, markets)
        shadow = select(t, quotes, valuation(t, previous, quotes), last, cash, rate, markets)
        trade = None
        if intent is not None:
            cash -= intent.reserve
            last[intent.key] = t
            trade = arrive(t, intent, arrivals[t, intent.key], rate)
            if not trade.unknown:
                cash += intent.reserve - trade.cost - trade.fee
        yield t, current != previous, intent, shadow, trade


def replay(news, decisions, arrivals, rate, markets=MARKETS, start=TIMES[0], *,
           lag=30, valuation=independent):
    """Pass an empty news stream for the frozen control. Hold unknown debits to the end."""
    path = compare_minutes(news, decisions, arrivals, rate, markets, start,
                           lag=lag, valuation=valuation)
    return [trade for *_, trade in path if trade is not None]


def winners_in(state):
    if state not in MARKETS[2:]:
        raise ValueError("Unknown margin state")
    return {state, "B" if state == "Bmargin" else "A"}


def settlement(attempts, state):
    """Conditional net of known quantities in one normal margin state. No interim cash reuse."""
    winners = winners_in(state)
    net = Decimal(0)
    for a in attempts:
        name, side = a.intent.key
        if (name in winners) == (side == "YES"):
            net += a.filled
        net -= a.cost + a.fee
    return net


def brier(news, decisions, markets=MARKETS, state="A0"):
    winners = winners_in(state)
    losses = []
    for t in TIMES:
        dynamic = forecast(visible(news, t))
        for market in markets:
            if (market, "YES") not in decisions[t]:
                continue
            values = (forecast()[market], dynamic[market], decisions[t][market, "YES"].mid)
            losses.append(tuple((p - int(market in winners)) ** 2 for p in values))
    if not losses:
        raise ValueError("No comparable observations")
    return len(losses), tuple(fmean(v) for v in zip(*losses))


def main():
    stream = reports()
    decisions, arrivals = books()
    first = next(t for t in TIMES if visible(stream, t) and visible(stream, t).votes)
    print("2026 Colombia runoff | one event | hypothetical displayed depth")
    for universe in (("A",), MARKETS):
        n, scores = brier(stream, decisions, universe)
        print(f"\n{len(universe)} contract(s), {n} paired rows | Brier (lower is better)")
        print("Frozen %.6f  Updated %.6f  Midpoint %.6f" % scores)
        for rate in (Decimal(".01"), Decimal(".04")):
            fixed = replay((), decisions, arrivals, rate, universe)
            minutes = list(compare_minutes(stream, decisions, arrivals, rate, universe))
            live = [a for *_, a in minutes if a is not None]
            shared = len(set(live) & set(fixed))
            held = sum(a.intent.reserve for a in live if a.unknown)
            print(f"Rate {rate} | common {shared} | attempts {len(live)} updated, {len(fixed)} frozen")
            print(f"Known net {settlement(live, 'A0'):+.5f} vs {settlement(fixed, 'A0'):+.5f} "
                  f"| unresolved reserve {held:.3f}")
            changes = [row for row in minutes if row[1]]
            switches = [t for t, _, a, b, _ in changes if a != b]
            print(f"  {len(changes)} input changes, {len(switches)} different choices vs one minute old")
            for t in switches:
                label = "valid tally" if visible(stream, t).votes else "invalid edition"
                print(f"    At {t/60:+g} min ({label})")
            for start in (0, first):
                fresh = replay(stream, decisions, arrivals, rate, universe, start)
                print(f"  Reset at 21:00 UTC {start/60:+g} min | net {settlement(fresh, 'A0'):+.5f}")
            if len(universe) == 1:
                for j in range(1, len(live) + 1):
                    low = min(settlement(live[:j], state) for state in ("A0", "Bmargin"))
                    if low > 0:
                        print(f"  Both outcomes positive after attempt {j} at {live[j-1].second/60:+g} min")
                        break
            else:
                print("  Updated minus frozen, holding both paths fixed")
                for s in MARKETS[2:]:
                    print(f"  {s:8} {settlement(live, s) - settlement(fixed, s):+.5f}")


if __name__ == "__main__":
    main()
