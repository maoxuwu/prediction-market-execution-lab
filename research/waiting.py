"""When does a cheaper offer compensate for missing a purchase? Offline, no orders."""

import argparse
import csv
from decimal import Decimal as D
from pathlib import Path
from typing import NamedTuple

DATA = Path(__file__).with_name("data") / "waiting.csv"
CHECKS = ("base", "new", "both", "recent", "slow", "first", "instant", "limit", "dollar",
          "depth20", "depth100")
BUCKETS = ("jump", "other", "unknown", "narrow")
LOT = 5


class Savings(NamedTuple):
    """Five-share equivalent for every depth test. Keep the fee slope separate."""

    price: D = D(0)
    curve: D = D(0)

    def at(self, fee):
        return self.price + fee * self.curve


def saved(high, low):
    """Price ticks are $0.0001. Sign can be negative on a common purchase."""
    a, b = D(high) / 10000, D(low) / 10000
    return Savings(LOT * (a - b), LOT * (a * (1 - a) - b * (1 - b)))


class Tally(NamedTuple):
    starts: int
    attempts: int  # delayed policy, including attempts that fail on arrival
    both: int
    now_only: int
    later_only: int
    cheaper: int  # delayed arrival strictly cheaper than immediate on a common purchase
    common: Savings
    missed: Savings
    extra: Savings

    @property
    def later(self):
        return self.both + self.later_only

    @property
    def neither(self):
        return self.starts - self.both - self.now_only - self.later_only

    def difference(self, edge_cents, fee):
        """Total dollars (delayed less immediate) at the supplied net edge per share."""
        price_gain = self.common.at(fee) + self.extra.at(fee) - self.missed.at(fee)
        return price_gain + LOT * (self.later_only - self.now_only) * edge_cents / 100

    def cross(self, fee):
        """Per-share edge in cents where the two totals tie, if waiting loses volume."""
        lost = self.now_only - self.later_only
        if lost > 0:
            return 100 * self.difference(D(0), fee) / (LOT * lost)
        return None


def compare(start, now, attempted, later):
    """One intention. None denotes no qualifying arrival, never a zero price."""
    if not 500 <= start <= 9000 or (later is not None and not attempted):
        raise ValueError("bad start or missing attempt")
    if any(p is not None and not 0 < p <= start for p in (now, later)):
        raise ValueError("arrival exceeded cap")
    shared = now is not None and later is not None
    missed = now is not None and later is None
    extra = now is None and later is not None
    return Tally(
        1, int(attempted), int(shared), int(missed), int(extra),
        int(shared and later < now),
        saved(now, later) if shared else Savings(),
        saved(start, now) if missed else Savings(),
        saved(start, later) if extra else Savings(),
    )


def total(items):
    rows = list(items)
    counts = [sum(r[i] for r in rows) for i in range(6)]
    savings = [Savings(*(sum((r[i][j] for r in rows), D(0)) for j in (0, 1))) for i in range(6, 9)]
    return Tally(*counts, *savings)


KEY = ("sample", "date", "clock", "check", "group", "policy")
HEADER = KEY + Tally._fields[:6] + tuple(
    name + "_" + kind for name in Tally._fields[6:] for kind in Savings._fields
)


def load(path=DATA):
    cells = {}
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream)
        if tuple(next(reader, ())) != HEADER:
            raise ValueError("unexpected columns")
        for row in reader:
            key = tuple(row[:6])
            if (len(row) != len(HEADER) or key in cells or key[3] not in CHECKS
                    or key[4] not in BUCKETS or key[5] not in ("wait", "deadline")):
                raise ValueError("ambiguous record")
            amounts = [Savings(D(row[i]), D(row[i + 1])) for i in (12, 14, 16)]
            t = Tally(*map(int, row[6:12]), *amounts)
            if (t.starts < 1 or min(*t[:6], t.neither) < 0 or not t.later <= t.attempts <= t.starts
                    or t.cheaper > t.both or not all(v.is_finite() for s in amounts for v in s)):
                raise ValueError("inconsistent record")
            cells[key] = t
    if not cells:
        raise ValueError("no evidence")
    for k, t in cells.items():
        other = cells.get(k[:-1] + ("deadline" if k[-1] == "wait" else "wait",))
        if not other or (other.starts, other.both + other.now_only) != (t.starts, t.both + t.now_only):
            raise ValueError("missing or inconsistent comparison")
        if k[-1] == "wait" and (t.attempts > other.attempts or t.both > other.both
                                or t.later_only > other.later_only):
            raise ValueError("fallback cannot remove an earlier attempt")
    return cells


def report(cells, edge, fee, check):
    print(f"Net edge {edge} cents/share, fee coefficient {fee}, evidence {check}")
    print("Cents per eligible start, normalized to five shares. Missing arrival = no purchase.")
    print("Sample     Group   Plan       N  Try  Both  NowOnly LaterOnly Neither   Diff   Tie(c/share)")
    for sample in sorted({key[0] for key in cells}):
        sub = {key: t for key, t in cells.items() if key[0] == sample and key[3] == check}
        for group in ("jump", "other", "all"):
            for plan in ("wait", "deadline"):
                t = total(v for k, v in sub.items() if k[5] == plan and (group == "all" or k[4] == group))
                if not t.starts:
                    continue
                diff = 100 * t.difference(edge, fee) / t.starts
                tie = t.cross(fee)
                label = "    -" if tie is None else f"{tie:5.2f}"
                print(f"{sample:10} {group:6} {plan:8} {t.starts:3} {t.attempts:4} {t.both:5} {t.now_only:8}"
                      f" {t.later_only:9} {t.neither:7} {diff:+7.2f}   {label}")


def by_hour(cells, edge, fee, check):
    """Keep empty hours in the audit. These are local election dates, not UTC dates."""
    with DATA.with_name("waiting_hours.csv").open(encoding="utf-8", newline="") as f:
        hours = list(csv.DictReader(f))
    print("Wait vs now after a jump, cents per five shares. A dash denotes no eligible start.")
    print("Sample     Local date Clock   N  Try Both OnlyNow OnlyWait  Diff")
    for h in hours:
        key = (h["sample"], h["date"], h["clock"], check, "jump", "wait")
        t = cells.get(key)
        prefix = f"{key[0]:10} {key[1]} {key[2]:5}"
        if t is None:
            print(prefix + "   0    -    -       -        -     -")
        else:
            value = 100 * t.difference(edge, fee) / t.starts
            print(f"{prefix} {t.starts:3} {t.attempts:4} {t.both:4} {t.now_only:7}"
                  f" {t.later_only:8} {value:+7.2f}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edge", type=D, default=D("2.5"), help="net cents per share at the initial offer")
    parser.add_argument("--fee", type=D, default=D(".04"), help="coefficient on p(1-p)")
    parser.add_argument("--check", choices=CHECKS, default="base")
    parser.add_argument("--by-hour", action="store_true", help="show each scheduled jump comparison")
    args = parser.parse_args()
    if not args.edge.is_finite() or not -5 <= args.edge <= 9:
        parser.error("edge must be between -5 and 9 cents so valuations stay in [0,1]")
    if not args.fee.is_finite() or not 0 <= args.fee <= D(".05"):
        parser.error("coefficient must be between 0 and 0.05")
    (by_hour if args.by_hour else report)(load(), args.edge, args.fee, args.check)


if __name__ == "__main__":
    main()
