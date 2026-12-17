"""Replay irreversible withdrawals at a two-cent bid. No network or external packages."""

import argparse
import csv
import json
from collections import defaultdict
from datetime import datetime, timedelta
from fractions import Fraction
from pathlib import Path
from typing import NamedTuple

from .cent_bids import UNIT

DATA = Path(__file__).with_name("data")
VALIDATION = json.loads((DATA / "withdrawal_sources.json").read_text())["validation"]
CAP = 50 * UNIT
NEVER = 172_806
DOLLAR = 100 * UNIT  # Prices are in cents, quantities in microshares.


class Bid(NamedTuple):
    day: str
    event: str
    contract: int
    yes: int
    pays: int  # -1 if unresolved
    prior_cents: int
    paired: int


class Step(NamedTuple):
    # A signal computed five seconds earlier takes effect at 'end'.
    # Flow covers the preceding interval, excluding 'end' itself.
    end: int
    own_low: int = 100
    peer_low: int = 100
    strict: int = 0
    inclusive: int = 0
    direct: int = 0
    buys: int = 0
    bought: int = 0


def check_cutoff(t: int) -> None:
    if type(t) is not int or (t not in (0, NEVER) and not (5 <= t <= 172_805 and t % 300 == 5)):
        raise ValueError("The panel cannot split a five-minute flow interval")


class PathData(NamedTuple):
    bid: Bid
    steps: tuple[Step, ...]

    def alarms(self, level: int = 20) -> tuple[int, int]:
        if type(level) is not int or not 1 <= level <= 100:
            raise ValueError("Use a whole-cent alarm from 1 to 100")
        own = next((s.end for s in self.steps if s.own_low < level), NEVER)
        peer = next((s.end for s in self.steps if s.peer_low < level), NEVER)
        return own, peer

    def filled(self, until: int, route: str = "strict") -> int:
        check_cutoff(until)
        if route not in ("strict", "inclusive", "direct"):
            raise ValueError("Unknown pressure scenario")
        return min(CAP, sum(getattr(s, route) for s in self.steps if s.end <= until))

    def avoided(self, early: int, late: int, *, require_strict: bool = True) -> tuple[int, int]:
        """Bound incremental shares. Couple fills in the part common to the two policies."""
        if early > late:
            raise ValueError("Reversed withdrawals")
        check_cutoff(late)
        gap = [s for s in self.steps if early < s.end <= late]
        if not require_strict:
            return 0, min(CAP, sum(s.inclusive for s in gap))
        lower = min(sum(s.strict for s in gap), CAP - self.filled(early, "inclusive"))
        upper = min(sum(s.inclusive for s in gap), CAP - self.filled(early))
        return lower, upper


def read_csv(path, schema):
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream)
        if next(reader, []) != ["id", *schema._fields]:
            raise ValueError("Unexpected columns")
        for row in reader:
            if len(row) != len(schema._fields) + 1:
                raise ValueError("Missing or surplus fields")
            fields = row[1:3] if schema is Bid else []
            yield int(row[0]), schema(*fields, *map(int, row[1 + len(fields) :]))


def load(directory: Path = DATA) -> list[PathData]:
    bids = {}
    keys = set()
    for i, b in read_csv(directory / "bids.csv", Bid):
        if (
            i != len(bids) + 1
            or b[:4] in keys
            or not b.event
            or not b.day
            or b.contract not in (1, 2)
            or b.yes not in (0, 1)
            or b.paired not in (0, 1)
            or b.pays not in (-1, 0, 1)
            or not 20 <= b.prior_cents < 100
        ):
            raise ValueError("Invalid or duplicate bid")
        keys.add(b[:4])
        bids[i] = b
    paths = defaultdict(list)
    last = {}
    for i, s in read_csv(directory / "bid_paths.csv", Step):
        own, peer = last.get(i, (100, 100))
        if (
            i not in bids
            or not 5 <= s.end <= 172_805
            or s.end % 300 != 5
            or (paths[i] and s.end <= paths[i][-1].end)
            or (s.own_low != 100 and not 0 <= s.own_low < own)
            or (s.peer_low != 100 and not (bids[i].paired and 0 <= s.peer_low < peer))
            or (s.end == 172_805 and min(s.own_low, s.peer_low) < 100)
            or not 0 <= s.direct <= s.strict <= s.inclusive
            or not 0 <= s.buys <= s.bought <= s.inclusive - s.strict
            or bool(s.buys) != bool(s.bought)
            or s.bought % 50
        ):
            raise ValueError("Inconsistent price record, time or quantity")
        paths[i].append(s)
        last[i] = min(own, s.own_low), min(peer, s.peer_low)
    return [PathData(b, tuple(paths[i])) for i, b in bids.items()]


def saving(bid: Bid, low: int, high: int) -> tuple[int, int]:
    """Gross value of avoiding purchases, including uncertain payout labels."""
    if not 0 <= low <= high:
        raise ValueError("Invalid range of avoided shares")
    if bid.pays == 0:
        return 2 * low, 2 * high
    if bid.pays == 1:
        return -98 * high, -98 * low
    return -98 * high, 2 * high


def report(paths: list[PathData], level: int = 20, route: str = "strict") -> dict:
    # Both comparisons use the identical order, capital limit and time series.
    out = defaultdict(int)
    for path in paths:
        own, peer = path.alarms(level)
        either = min(own, peer)
        out["bids"] += 1
        out["paired"] += path.bid.paired
        out["peer_first"] += peer < own
        for name, cutoff in (("standing", NEVER), ("day", 86405), ("own", own), ("either", either)):
            q = path.filled(cutoff, route)
            lo, hi = saving(path.bid, q, q)
            out[name + "_hits"] += q > 0
            out[name + "_wins"] += q > 0 and path.bid.pays == 1
            out[name + "_min"] -= hi
            out[name + "_max"] -= lo
        for name, early, late in (("own", own, NEVER), ("extra", either, own)):
            diff = path.filled(late, route) - path.filled(early, route)
            out[name + "_changed"] += diff > 0
            if path.bid.pays in (0, 1):
                kind = "_lost_winners" if path.bid.pays else "_saved_losers"
                out[name + kind] += diff
            lo, hi = saving(path.bid, diff, diff)
            out[name + "_change_min"] += lo
            out[name + "_change_max"] += hi
            # These bounds concern the full equivalent flow, even in the direct diagnostic.
            lo, hi = saving(path.bid, *path.avoided(early, late))
            out[name + "_queue_min"] += lo
            out[name + "_queue_max"] += hi
            lo, hi = saving(path.bid, *path.avoided(early, late, require_strict=False))
            out[name + "_optional_min"] += lo
            out[name + "_optional_max"] += hi
        for s in path.steps:
            group = "before" if s.end <= own else "after"
            out[group + "_legs"] += s.buys
            out[group + "_qty"] += s.bought
            lo, hi = saving(path.bid, s.bought, s.bought)
            out[group + "_min"] -= hi
            out[group + "_max"] -= lo
    return out


def money(r, name):
    a, b = (r[name + end] / DOLLAR for end in ("_min", "_max"))
    return f"{a:+.2f}" if a == b else f"[{a:+.2f}, {b:+.2f}]"


def timing_control(paths, level=20):
    """Reassign peer times within strata. Enumerate the conditional mean, no p-value."""
    groups = defaultdict(list)
    for path in paths:
        b = path.bid
        if b.paired:
            band = int(b.prior_cents >= 50) + int(b.prior_cents >= 80)
            groups[b.day, b.yes, band].append(path)
    movable = affected = 0
    mean = Fraction(0)
    for group in groups.values():
        times = [p.alarms(level)[1] for p in group]
        if len(set(times)) > 1:
            movable += len(group)
        for p in group:
            own, _ = p.alarms(level)
            avoided = [p.filled(own) - p.filled(min(own, t)) for t in times]
            affected += len(set(avoided)) > 1
            lo, hi = saving(p.bid, sum(avoided), sum(avoided))
            if lo != hi:
                raise ValueError("Unresolved payout affects timing control")
            mean += Fraction(lo, len(group))
    return movable, affected, float(mean / DOLLAR)


def volume_breakdown(paths: list[PathData], route: str = "strict") -> dict:
    """Separate observed buys, their reweighting and redirected flow. No alarms."""
    rows = {k: defaultdict(int) for k in ("observed", "capped", "standing")}
    for path in paths:
        observed = sum(s.bought for s in path.steps)
        for name, q in (
            ("observed", observed),
            ("capped", min(CAP, observed)),  # Once per direction, across all matches.
            ("standing", path.filled(NEVER, route)),
        ):
            row = rows[name]
            row["active"] += q > 0
            row["paying"] += q > 0 and path.bid.pays == 1
            row["shares"] += q
            row["paid"] += q if path.bid.pays == 1 else 0
            row["unknown"] += q if path.bid.pays == -1 else 0
            low, high = saving(path.bid, q, q)
            row["gross_min"] -= high
            row["gross_max"] -= low
    return rows


def show_weights(paths, route):
    print(f"  No withdrawals. Observed buys at 2 cents vs {route} standing replay.")
    for label, r in volume_breakdown(paths, route).items():
        if not r["shares"]:
            print(f"    {label:8} no volume")
            continue
        rate = f"{r['paid'] / r['shares']:.2%}" if not r["unknown"] else "unresolved"
        print(
            f"    {label:8} {r['paying']}/{r['active']} directions known to pay,"
            f" {r['paid'] / UNIT:.6f} of {r['shares'] / UNIT:.6f} shares known to pay"
            f" ({rate}), {money(r, 'gross')} USD"
        )


def show_event(paths, event, level, route):
    rows = [p for p in paths if p.bid.event == event]
    if not rows:
        raise SystemExit("No eligible bids for that event")
    print("UTC cutoffs. Quantities in shares for standing / own / either.")
    for p in rows:
        b = p.bid
        own, peer = p.alarms(level)
        label = "YES" if b.yes else "NO"
        print(f"{b.day} contract {b.contract} {label}, payout {b.pays}")
        times = []
        for t in (own, peer):
            stamp = datetime.fromisoformat(b.day) + timedelta(seconds=t)
            times.append("none" if t == NEVER else str(stamp))
        print(f"  own {times[0]}, peer {times[1]}")
        sizes = [p.filled(t, route) for t in (NEVER, own, min(own, peer))]
        print("  " + " / ".join(f"{q / UNIT:.6f}".rstrip("0").rstrip(".") for q in sizes))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--level", type=int, default=20, help="alarm in cents, bid stays at 2")
    parser.add_argument("--route", choices=["strict", "inclusive", "direct"], default="strict")
    parser.add_argument("--event", help="show eligible bids for one event slug")
    parser.add_argument(
        "--weights", action="store_true", help="compare recorded buys, a 50-share cap and standing"
    )
    args = parser.parse_args()
    if not 1 <= args.level <= 100:
        parser.error("level must be between 1 and 100")
    paths = load()
    print(f"Alarm < {args.level} cents. {args.route.title()} pressure. Gross change vs cash in USD.")
    if args.event:
        show_event(paths, args.event, args.level, args.route)
        if args.weights:
            show_weights([p for p in paths if p.bid.event == args.event], args.route)
        return
    print("UTC start     bids   standing        own     either    peer first   size changed")
    for day in sorted({p.bid.day for p in paths}):
        daily = [p for p in paths if p.bid.day == day]
        r = report(daily, args.level, args.route)
        amounts = " ".join(f"{money(r, name):>10}" for name in ("standing", "own", "either"))
        print(f"{day}   {len(daily):4} {amounts} {r['peer_first']:12} {r['extra_changed']:14}")
    for sample, test in (("Development", False), ("June transfer", True)):
        subset = [p for p in paths if (p.bid.day in VALIDATION) == test]
        r = report(subset, args.level, args.route)
        print(f"\n{sample} ({len(subset)} bids, {r['paired']} paired)")
        for k in ("standing", "day", "own", "either"):
            label = "24 hours" if k == "day" else k
            print(
                f"  {label:9} {r[k + '_hits']:3} reached, {r[k + '_wins']:2} winners, {money(r, k)} USD"
            )
        for k in ("own", "extra"):
            label = "own gain" if k == "own" else "peer gain"
            print(
                f"  {label:9} {money(r, k + '_change')} USD, {r[k + '_changed']} quantities changed"
            )
            if args.route != "direct":
                print(f"            with uncertain queue priority {money(r, k + '_queue')} USD")
                print(f"            if strict flow can also bypass {money(r, k + '_optional')} USD")
        print(
            f"  Own cutoff removed {r['own_saved_losers'] / UNIT:.6f} losing shares"
            f" and {r['own_lost_winners'] / UNIT:.6f} winning shares"
        )
        if args.route == "strict":
            movable, affected, mean = timing_control(subset, args.level)
            print(
                f"  Reassigning peer times can move {movable} clocks and change {affected} sizes."
                f" Mean effect {mean:+.2f} USD."
            )
        print("  Recorded passive buys at exactly 2 cents (uncapped, no queue model)")
        for k in ("before", "after"):
            print(
                f"    {k} own cutoff  {r[k + '_legs']} legs, {r[k + '_qty'] / UNIT:.2f} shares,"
                f" {money(r, k)} USD at settlement"
            )
        if args.weights:
            show_weights(subset, args.route)


if __name__ == "__main__":
    main()
