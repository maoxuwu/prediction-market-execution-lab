"""Compare observed purchases and modelled bids. All share quantities use microshares."""

import csv
from collections import defaultdict
from dataclasses import dataclass, fields
from pathlib import Path

PANEL = Path(__file__).with_name("data") / "cent_bids.csv"
UNIT = 1_000_000
FIRST = "2024-11-05"


@dataclass(frozen=True)
class Token:
    day: str
    event: str
    contract: int
    yes: int
    pays: int
    eligible: int  # -1 = missing history, 0 = below threshold, 1 = passed
    legs: int
    bought: int
    back1: int
    front1: int
    back2: int
    front2: int
    after30: int  # 2c back, only pressure at least 30s after the first trade through

    def capacity(self, cents: int, front: bool) -> int:
        if cents == 1:
            return self.front1 if front else self.back1
        if cents == 2:
            return self.front2 if front else self.back2
        raise ValueError("Only one and two cents were reconstructed")


def load(path: Path = PANEL) -> list[Token]:
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream)
        columns = [field.name for field in fields(Token)]
        if next(reader, []) != columns:
            raise ValueError("Unexpected panel columns")
        rows = []
        for row in reader:
            if len(row) != len(columns) or not row[0] or not row[1]:
                raise ValueError(f"Invalid panel row at line {reader.line_num}")
            rows.append(Token(row[0], row[1], *map(int, row[2:])))
    by_event = defaultdict(dict)
    for t in rows:
        pair = by_event[t.day, t.event]
        key = t.contract, t.yes
        if key in pair or t.pays not in (0, 1) or t.eligible not in (-1, 0, 1):
            raise ValueError("Duplicate token or invalid label")
        if not 0 <= t.legs <= t.bought or bool(t.legs) != bool(t.bought):
            raise ValueError("Invalid matched quantity")
        if not 0 <= t.back1 <= t.front1 <= t.back2 <= t.front2:
            raise ValueError("Inconsistent flow capacities")
        if not 0 <= t.after30 <= t.back2:
            raise ValueError("Delayed quantity exceeds original flow")
        if t.front1 < t.bought:
            raise ValueError("Front allocation omits observed one-cent buys")
        pair[key] = t
    keys = {(c, y) for c in (1, 2) for y in (0, 1)}
    for pair in by_event.values():
        if pair.keys() != keys:
            raise ValueError("Expected two binary contracts per event")
        for c in (1, 2):
            yes, no = pair[c, 1], pair[c, 0]
            if yes.pays + no.pays != 1:
                raise ValueError("Expected complementary binary payouts")
            if (yes.eligible, no.eligible) not in {(-1, -1), (0, 1), (1, 0), (1, 1)}:
                raise ValueError("Inconsistent price screen for complementary tokens")
    if not rows:
        raise ValueError("Empty panel")
    return rows


@dataclass(frozen=True)
class Replay:
    candidates: int
    reached: int
    paying: int
    units: int
    won: int
    net: int  # millionths of a cent


def replay(
    rows: list[Token],
    cents: int,
    *,
    front: bool,
    screen: bool,
    budget_cents: int = 100,
    wait_30s: bool = False,
) -> Replay:
    """One independent budget per token, no top-ups or reuse of settlement payouts."""
    if type(cents) is not int or cents not in (1, 2):
        raise ValueError("Expected one or two cents")
    if type(budget_cents) is not int or budget_cents < 0:
        raise ValueError("Budget must be non-negative whole cents")
    if wait_30s and (front or cents != 2):
        raise ValueError("The delayed comparison is for 2c at the back only")
    cap = budget_cents * UNIT // cents
    candidates = reached = paying = units = won = 0
    for t in rows:
        if not cap or (screen and t.eligible != 1):
            continue
        candidates += 1
        quantity = min(cap, t.after30 if wait_30s else t.capacity(cents, front))
        if quantity:
            reached += 1
            paying += t.pays
            units += quantity
            won += t.pays * quantity
    return Replay(candidates, reached, paying, units, won, 100 * won - cents * units)


def main() -> None:
    panel = load()
    base = [r for r in panel if r.day == FIRST]
    print(f"{FIRST} | observed passive purchases at 1 cent, marked to settlement")
    bought = sum(t.bought for t in base)
    won = sum(t.bought * t.pays for t in base)
    tokens = [t for t in base if t.legs]
    print(
        f"{sum(t.legs for t in tokens):,} maker legs | {bought / UNIT:,.4f} shares"
        f" | {won / UNIT:,.4f} paying shares"
    )
    print(
        f"{sum(t.pays for t in tokens)}/{len(tokens)} tokens paid | {won / bought:.4%} of shares paid"
        f" | gross {(100 * won - bought) / (100 * UNIT):,.2f} USD"
    )
    print("\nFixed flow | $1 per token, no fees | simulated gross dollars")
    print("                      1c back   1c front    2c back   2c front")
    for day in sorted({r.day for r in panel}):
        group = [r for r in panel if r.day == day]
        for screen in (False, True):
            values = [
                replay(group, p, front=f, screen=screen).net for p in (1, 2) for f in (False, True)
            ]
            print(
                f"{day} {'screen' if screen else 'all':7}"
                + "".join(f"{n / (100 * UNIT):11.2f}" for n in values)
            )
    later = [t for t in panel if t.day != FIRST and t.eligible == 1]
    model = replay(later, 2, front=False, screen=True)
    print(
        f"\nLater dates, 2c back | {sum(t.pays for t in later)}/{model.candidates} screened tokens paid"
        f" | {model.paying}/{model.reached} reached tokens paid"
        f" | gross {model.net / (100 * UNIT):.2f} USD"
    )
    print("\nScreened 2c back | paying tokens / reached tokens | gross USD")
    for label, sample in (("2024", base), ("Later", later)):
        for wait in (False, True):
            result = replay(sample, 2, front=False, screen=True, wait_30s=wait)
            timing = "30s after first trade through" if wait else "resting from start"
            print(
                f"{label:5} {timing:30} {result.paying}/{result.reached}  {result.net / (100 * UNIT):.2f}"
            )
    print("Queue positions are unobserved. The 30-second delay uses block timestamps.")


if __name__ == "__main__":
    main()
