"""Measure creation-time differences on the June two-cent purchases. Offline only."""

import argparse
from collections import Counter
from pathlib import Path
from typing import NamedTuple

from .withdrawals import DATA, UNIT, VALIDATION, load, read_csv


class Fill(NamedTuple):
    order: int
    match: int
    micros: int
    maker_ms: int     # Block timestamp minus maker creation field
    incoming_ms: int  # Same origin. -1 marks a missing incoming clock
    opposite: int
    bid: int          # Thousandths of a dollar, just before the maker clock
    ask: int
    age_ms: int
    fee_micros: int

    @property
    def lead(self) -> int | None:
        return None if self.incoming_ms == -1 else self.maker_ms - self.incoming_ms

    def position(self, max_age_ms: int = 1_000) -> str:
        if not 0 < self.age_ms <= max_age_ms:
            return "unknown"
        if self.ask <= 20:
            return "marketable"
        if self.bid < 20:
            return "improve"
        return "join" if self.bid == 20 else "behind"


def panel(directory: Path = DATA) -> list[tuple[int, Fill]]:
    expected = {
        i: (sum(s.buys for s in p.steps), sum(s.bought for s in p.steps))
        for i, p in enumerate(load(directory), 1) if p.bid.day in VALIDATION
    }
    rows = list(read_csv(directory / "order_clocks.csv", Fill))
    counts, volumes = Counter(), Counter()
    orders, matches, seen = {}, {}, set()
    for i, r in rows:
        if (
            i not in expected or min(r.order, r.match, r.micros) <= 0 or r.micros % 50
            or r.maker_ms < 0 or r.incoming_ms < -1 or r.opposite not in (0, 1)
            or r.fee_micros < 0 or (r.match, r.order) in seen
        ):
            raise ValueError("Invalid or duplicate two-cent leg")
        if (r.bid, r.ask, r.age_ms) != (-1, -1, -1) and not (
            0 < r.bid < r.ask < 1_000 and r.age_ms > 0
        ):
            raise ValueError("Invalid prior quote")
        maker = i, r.bid, r.ask, r.age_ms
        incoming = i, r.incoming_ms, r.opposite
        if orders.setdefault(r.order, maker) != maker or matches.setdefault(r.match, incoming) != incoming:
            raise ValueError("Inconsistent order or match")
        seen.add((r.match, r.order))
        counts[i] += 1
        volumes[i] += r.micros
    if any((counts[i], volumes[i]) != totals for i, totals in expected.items()):
        raise ValueError("June totals differ from bid_paths.csv")
    return rows


def bounds(fills: list[Fill], threshold_ms: int, error_ms: int) -> tuple[int, int]:
    """Microshares at or above the threshold. Each clock can move by error_ms."""
    if any(type(x) is not int or x < 0 for x in (threshold_ms, error_ms)):
        raise ValueError("Use nonnegative integer milliseconds")
    low = high = 0
    for r in fills:
        if r.lead is None:
            high += r.micros
        else:
            if r.lead - 2 * error_ms >= threshold_ms:
                low += r.micros
            if r.lead + 2 * error_ms >= threshold_ms:
                high += r.micros
    return low, high


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--error-ms", type=int, default=5_000, help="absolute error on each order clock")
    args = parser.parse_args()
    if args.error_ms < 0:
        parser.error("Use nonnegative milliseconds")
    rows = panel()
    fills = [r for _, r in rows]
    total = sum(r.micros for r in fills)
    print(f"{len(fills)} legs, {len({r.order for r in fills})} maker orders, "
          f"{len({r.match for r in fills})} matches, {total / UNIT:.6f} shares.")
    print(f"Missing incoming clock: {sum(r.micros for r in fills if r.lead is None) / UNIT:.6f} shares.")
    print(f"Shares by maker lead. Bounds allow +/-{args.error_ms} ms per clock and missing data.")
    print("Seconds   Observed       Lower       Upper")
    for seconds in (1, 10, 60, 300, 3600):
        threshold = seconds * 1000
        observed, _ = bounds(fills, threshold, 0)
        low, high = bounds(fills, threshold, args.error_ms)
        print(f"{seconds:7} {observed / UNIT:11.6f} {low / UNIT:11.6f} {high / UNIT:11.6f}")
    print("At the last paired top strictly before maker creation, age <= 1000 ms:")
    for tag in ("improve", "join", "behind", "marketable", "unknown"):
        subset = [f for f in fills if f.position() == tag]
        print(f"  {tag:10} {len({f.order for f in subset}):2} orders, "
              f"{sum(f.micros for f in subset) / UNIT:.6f} purchased shares")
    print(f"Reported maker fees: {sum(r.fee_micros for r in fills) / UNIT:.6f} USD.")
    print("Order fields and quote times do not establish time in the queue.")


if __name__ == "__main__":
    main()
