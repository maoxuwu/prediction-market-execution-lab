"""When can a five-second wait cost a buyer more than the price improvement?"""

import csv
from collections import Counter, defaultdict
from decimal import Decimal
from typing import NamedTuple

from research.rebuild_arrivals import AUDIT, SCHEDULE, TRIALS
from research.rebuild_price_breaks import net
from research.waiting import LOT


def table(path, fields):
    with path.open(encoding="utf-8", newline="") as f:
        rows = csv.DictReader(f)
        if rows.fieldnames != fields:
            raise ValueError("unexpected columns")
        yield from rows


class Decision(NamedTuple):
    day: str
    utc: str
    event: int
    market: int
    side: int
    second: int
    ask: int
    now: int
    wait: int
    paid: int


def load(schedule=SCHEDULE):
    hours = {}
    fields = "sample date utc clock events contracts sha256".split()
    for r in table(schedule, fields):
        if r["clock"] in hours:
            raise ValueError("duplicate hour")
        hours[r["clock"]] = r
    grid = {}
    for r in table(schedule.with_name("arrival_grid.csv"), AUDIT):
        k = r["clock"]
        g = {field: int(r[field]) for field in AUDIT[1:]}
        if (k in grid or min(g.values()) < 0 or g["late"] > g["snapshots"]
                or g["changed"] > g["both"] or g["changed"] != sum(g[x] for x in AUDIT[-4:])):
            raise ValueError("inconsistent timing counts")
        grid[k] = g
    if not hours or hours.keys() != grid.keys():
        raise ValueError("grid omits scheduled time")
    cases = list(table(schedule.with_name("arrival_cases.csv"), TRIALS))
    return panels(hours, cases, audit=True), {h["date"] for h in hours.values()}, grid


def panels(hours, cases, audit=False):
    result = defaultdict(list)
    starts, payments = {}, {}
    for r in cases:
        hour = hours[r["clock"]]
        reader, lag = r["reader"], int(r["lag"])
        row = Decision(hour["date"], hour["utc"], *(int(r[k]) for k in TRIALS[2:] if k != "lag"))
        key = reader, row.event, row.utc
        if (reader not in ("observed", "early", "reset", "recheck") or lag not in (1, 5)
                or row.side not in (0, 1) or row.paid not in (0, 1)
                or not 300 <= row.second <= 3300 or str(row.event) not in hour["events"].split()
                or not 500 <= row.ask <= 9000 or not 0 <= row.now <= row.ask
                or not 0 <= row.wait <= row.ask):
            raise ValueError("invalid decision")
        yes = row.paid ^ row.side
        if payments.setdefault(row.market, yes) != yes:
            raise ValueError("inconsistent binary payment")
        lags = starts.setdefault(key, {})
        if lag in lags:
            raise ValueError("duplicate decision")
        lags[lag] = row
        result[reader, lag].append(row)
    for lags in starts.values():
        if lags.keys() != {1, 5} or lags[1][:7] != lags[5][:7]:
            raise ValueError("delay changed the decision")
    if not audit:
        return result
    for lag in (1, 5):
        for reader, other in (("observed", "recheck"), ("recheck", "observed")):
            for row in result[reader, lag]:
                match = starts.get((other, row.event, row.utc), {}).get(lag)
                if match is None or match[:7] != row[:7]:
                    raise ValueError("arrival audit changed an order")
    return result


def once(rows):
    """Stop after the first decision for an event, even if neither attempt qualifies."""
    first = {}
    for row in sorted(rows, key=lambda r: (r.utc, r.second)):
        first.setdefault(row.event, row)
    return list(first.values())


def pnl(price, paid):
    return LOT * (paid - net(price)) if price else Decimal(0)


def score(rows, days):
    """Compare five-share attempts in dollars. Cash is worth zero throughout."""
    by_day = {d: [] for d in days}
    totals = Counter()
    for row in rows:
        x, y = pnl(row.now, row.paid), pnl(row.wait, row.paid)
        group = ("both" if row.wait else "now_only") if row.now else (
            "wait_only" if row.wait else "neither")
        totals[group] += 1
        totals[group + "_delta"] += y - x
        totals["now"] += x
        totals["wait"] += y
        totals["cheaper"] += int(0 < row.wait < row.now)
        by_day[row.day].append(y - x)
    totals["delta"] = totals["wait"] - totals["now"]
    totals["per_day"] = sum((sum(v) / len(v) for v in by_day.values() if v), Decimal(0)) / len(days)
    return totals


def main():
    samples, days, grid = load()
    print("Fixed 5-minute grid. Start counts and changes in the pair of eligibility flags")
    print("  ".join(f"{k}={sum(row[k] for row in grid.values())}" for k in AUDIT[1:]))
    print("First breaks. Net dollars per strategy, W-N in total and averaged within then across days")
    print("reader    lag unit     n  both   N   W  none       Now      Wait       W-N    by day")
    for reader in ("observed", "recheck", "reset", "early"):
        for lag in (1, 5):
            rows = samples[reader, lag]
            for unit, chosen in [("event", once(rows)), ("hour", rows)]:
                x = score(chosen, days)
                print(f"{reader:9s} {lag:>2}s {unit:6s} {len(chosen):3d}"
                      f" {x['both']:5d} {x['now_only']:3d} {x['wait_only']:3d} {x['neither']:5d}"
                      f" {x['now']:9.4f} {x['wait']:9.4f} {x['delta']:9.4f} {x['per_day']:9.4f}")
    x = score(once(samples["observed", 1]), days)
    print("Observed, one second, once per event. Contributions to Wait minus Now in cents")
    for group in ("both", "now_only", "wait_only", "neither"):
        print(f"{group:10s} {100 * x[group + '_delta']:+.5f}")
    print("An eligible arrival only establishes price and size in the archive.")


if __name__ == "__main__":
    main()
